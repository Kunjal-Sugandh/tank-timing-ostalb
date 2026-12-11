# Databricks notebook source
# MAGIC %md
# MAGIC # Step 4: Cleaning, join with stations, data quality
# MAGIC
# MAGIC Output tables:
# MAGIC - `stations`: one row per station, with `in_bw`, `region`, `is_autobahn`, first and last month seen
# MAGIC - `price_changes`: clean E10 and Diesel price changes (long format), with how long each price was valid
# MAGIC - `prices_hourly`: the price at hh:30 of every hour, for BW stations and a 10 % sample of the rest of Germany
# MAGIC - `data_quality`: what was removed and why

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

import json
import math
from pyspark.sql import functions as F
from pyspark.sql.window import Window

dq = []   # data quality numbers, collected as (check, fuel, value) and saved at the end

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Stations: one row per station

# COMMAND ----------

snapshots = spark.table("stations_monthly")

# Keep the newest snapshot of each station (window function: number the rows per station, newest = 1)
newest_first = Window.partitionBy("station_uuid").orderBy(F.col("snapshot_date").desc())
stations_latest = (
    snapshots
    .withColumn("rn", F.row_number().over(newest_first))
    .filter("rn = 1")
    .drop("rn")
)

# Station churn: in which snapshots does a station appear?
churn = snapshots.groupBy("station_uuid").agg(
    F.min("snapshot_date").alias("first_snapshot"),
    F.max("snapshot_date").alias("last_snapshot"),
)
stations_latest = stations_latest.join(churn, "station_uuid")

# The stations table is small (about 15,000 rows), so we can bring it to the driver as pandas.
stations_pd = stations_latest.toPandas()
print(len(stations_pd), "stations")

# COMMAND ----------

# MAGIC %md
# MAGIC ### Which stations are in Baden-Württemberg?
# MAGIC The data has no "state" column. We check if the station's coordinates lie inside the border of BW
# MAGIC (point-in-polygon with the ray casting method). This is small data, so plain Python is fine.

# COMMAND ----------

with open(f"{RAW_PATH}/reference/german_states.geo.json") as f:
    states = json.load(f)
bw = [s for s in states["features"] if s["properties"]["name"] == "Baden-Württemberg"][0]["geometry"]

# A MultiPolygon is a list of polygons; a Polygon is one. We only use the outer ring of each polygon.
outer_rings = [p[0] for p in bw["coordinates"]] if bw["type"] == "MultiPolygon" else [bw["coordinates"][0]]

def inside_ring(lon, lat, ring):
    """Ray casting: count how often a line going east from the point crosses the border. Odd = inside."""
    inside = False
    for i in range(len(ring) - 1):
        x1, y1 = ring[i]
        x2, y2 = ring[i + 1]
        if (y1 > lat) != (y2 > lat):                       # this edge crosses the point's latitude
            x_cross = x1 + (lat - y1) * (x2 - x1) / (y2 - y1)
            if x_cross > lon:
                inside = not inside
    return inside

def in_bw(lon, lat):
    if lon is None or lat is None or not (47.4 < lat < 49.9 and 7.4 < lon < 10.6):   # quick box check first
        return False
    return any(inside_ring(lon, lat, ring) for ring in outer_rings)

def distance_km(lat1, lon1, lat2, lon2):
    """Haversine distance between two points on earth, in km."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(a))

stations_pd["in_bw"] = [in_bw(lon, lat) for lon, lat in zip(stations_pd["lon"], stations_pd["lat"])]
stations_pd["km_to_aalen"] = [
    distance_km(lat, lon, *AALEN) if lat == lat and lon == lon else None    # lat == lat is False for NaN
    for lat, lon in zip(stations_pd["lat"], stations_pd["lon"])
]
print("Stations in BW:", stations_pd["in_bw"].sum())

# COMMAND ----------

# MAGIC %md
# MAGIC ### Autobahn stations
# MAGIC There is no Autobahn flag either. Motorway service stations show it in the name or street:
# MAGIC "A5 Bruchsal West", "BAB A81 Wunnenstein Ost", "Hardtwald West - A 5", Aral's "BAT ..." (Bundesautobahntankstelle,
# MAGIC street just "A"), or "Raststätte" / "Tank & Rast". Stations that are only **near** the Autobahn are priced like
# MAGIC normal stations, so we exclude "Autohof", "Truckstop", "Autobahnzubringer", "Autobahnkreuz" and streets like
# MAGIC "An der BAB" / "An der A81". (The first version only looked at name + brand and found 1 station in BW; checking
# MAGIC the 60 most expensive BW stations showed that the motorway info is mostly in the street.)

# COMMAND ----------

AUTOBAHN_PATTERN = r"(?i)(\bbat\b|\bbab\b|\ba ?[0-9]{1,2}\b|autobahn|rastst[aä]tte|rastanlage|tank\s*(&|und)\s*rast|serways)"
NEAR_AUTOBAHN_PATTERN = r"(?i)(zubringer|autohof|autobahnkreuz|truckstop|an der (bab|autobahn)\b|an der a ?[0-9]+$)"

stations = (
    spark.createDataFrame(stations_pd)
    .withColumn("is_autobahn",
                (F.concat_ws(" ", "name", "brand", "street").rlike(AUTOBAHN_PATTERN)
                 | (F.trim("street") == "A"))                                   # Aral motorway stations: street "A"
                & ~F.concat_ws(" ", "name", "street").rlike(NEAR_AUTOBAHN_PATTERN))
    .withColumn("is_autobahn", F.coalesce("is_autobahn", F.lit(False)))
    .withColumn("region",
                F.when(F.col("in_bw") & (F.col("km_to_aalen") <= AALEN_RADIUS_KM), "Aalen area")
                 .when(F.col("in_bw"), "rest of BW")
                 .otherwise("other states"))
)
stations.write.mode("overwrite").option("overwriteSchema", True).saveAsTable("stations")

# Check the Autobahn flag by eye: these names should all be motorway service stations
display(spark.sql("SELECT name, brand, street, city FROM stations WHERE in_bw AND is_autobahn ORDER BY city"))

# COMMAND ----------

display(spark.sql("""
    SELECT region, COUNT(*) AS stations, SUM(CAST(is_autobahn AS INT)) AS autobahn_stations
    FROM stations GROUP BY region ORDER BY region
"""))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Prices: wide to long, remove invalid prices

# COMMAND ----------

raw = spark.table("prices_raw").filter(F.col("ts").between(START_DATE, f"{END_DATE} 23:59:59"))

# One row has all 3 fuels. We want one row per fuel ("long" format), and only for the fuels whose price changed.
long = (
    raw.select(
        "station_uuid", "ts", "month",
        F.explode(F.array(
            F.struct(F.lit("e10").alias("fuel"), F.col("e10").alias("price"), F.col("e10change").alias("change")),
            F.struct(F.lit("diesel").alias("fuel"), F.col("diesel").alias("price"), F.col("dieselchange").alias("change")),
        )).alias("x"),
    )
    .select("station_uuid", "ts", "month", "x.*")
    .filter(F.col("change").isin(1, 3))       # 1 = changed, 3 = new. 0 = not changed, 2 = removed.
)

# Label every row: is the price valid, and if not, why?
labelled = long.withColumn(
    "problem",
    F.when(F.col("price").isNull(), "missing")
     .when(F.col("price") <= 0, "zero or negative")
     .when(F.col("price") < MIN_PRICE, f"below {MIN_PRICE} EUR")
     .when(F.col("price") > MAX_PRICE, f"above {MAX_PRICE} EUR")
     .otherwise(None),
)

# We use `labelled` twice (counting problems + filtering). Because of lazy evaluation, Spark repeats the whole
# plan (read + explode) for each action. On a normal cluster we would call labelled.cache() to keep it in memory,
# but serverless compute (Free Edition) does not support cache(), so we accept the second read: Delta + column
# pruning makes it fast enough.

problems = labelled.groupBy("fuel", F.coalesce("problem", F.lit("ok")).alias("problem")).count().collect()
for r in problems:
    dq.append((f"price rows: {r['problem']}", r["fuel"], float(r["count"])))
display(spark.createDataFrame(problems))

# COMMAND ----------

valid = labelled.filter(F.col("problem").isNull()).drop("problem", "change")

# Duplicates: the same station, fuel and second reported twice
before = valid.count()
valid = valid.dropDuplicates(["station_uuid", "fuel", "ts"])
dq.append(("duplicate rows removed", "both", float(before - valid.count())))

# COMMAND ----------

# MAGIC %md
# MAGIC ### Short spikes (outliers)
# MAGIC A typo like 1.789 -> 2.789 -> 1.789 within minutes. We compare each price with the previous and the next
# MAGIC price of the same station and fuel. Window functions `lag` and `lead` look one row back and forward.

# COMMAND ----------

by_station = Window.partitionBy("station_uuid", "fuel").orderBy("ts")

with_neighbours = (
    valid
    .withColumn("prev_price", F.lag("price").over(by_station))
    .withColumn("next_price", F.lead("price").over(by_station))
    .withColumn("next_ts", F.lead("ts").over(by_station))
    .withColumn("is_spike",
                (F.abs(F.col("price") - F.col("prev_price")) > 0.30)
                & (F.abs(F.col("price") - F.col("next_price")) > 0.30)
                & ((F.col("next_ts").cast("long") - F.col("ts").cast("long")) < 2 * 3600))
)
spikes = with_neighbours.groupBy("fuel").agg(F.sum(F.col("is_spike").cast("int")).alias("n")).collect()
for r in spikes:
    dq.append(("short spikes removed", r["fuel"], float(r["n"] or 0)))

clean = with_neighbours.filter(~F.coalesce(F.col("is_spike"), F.lit(False))).select("station_uuid", "fuel", "ts", "price", "month")

# COMMAND ----------

# MAGIC %md
# MAGIC ### How long was each price valid?
# MAGIC A price is valid from its time stamp until the next change. If a station does not report for more than
# MAGIC 72 hours it was probably closed, so we stop trusting the old price after 72 hours.

# COMMAND ----------

price_changes = (
    clean
    .withColumn("next_ts", F.lead("ts").over(by_station))
    .withColumn("hours_valid", (F.col("next_ts").cast("long") - F.col("ts").cast("long")) / 3600)
    .withColumn("valid_to",
                F.least(F.coalesce("next_ts", F.col("ts") + F.expr(f"INTERVAL {MAX_VALID_HOURS} HOURS")),
                        F.col("ts") + F.expr(f"INTERVAL {MAX_VALID_HOURS} HOURS")))
)

# JOIN with stations. The stations table is tiny compared to 400+ million price rows, so we BROADCAST it:
# every executor gets a full copy and no shuffle of the big table is needed.
price_changes = price_changes.join(
    F.broadcast(spark.table("stations").select("station_uuid", "region", "in_bw", "is_autobahn", "brand")),
    on="station_uuid",
    how="left",
)

price_changes.write.format("delta").mode("overwrite").partitionBy("month").saveAsTable("price_changes")

# COMMAND ----------

pc = spark.table("price_changes")
dq.append(("clean price changes", "both", float(pc.count())))
dq.append(("price changes without station data", "both", float(pc.filter(F.col("region").isNull()).count())))
gaps = pc.filter(F.col("hours_valid") > MAX_VALID_HOURS).groupBy("fuel").count().collect()
for r in gaps:
    dq.append((f"gaps longer than {MAX_VALID_HOURS} h", r["fuel"], float(r["count"])))

# Changes per station and day: how busy is the market?
display(spark.sql("""
    SELECT fuel, region, ROUND(COUNT(*) / COUNT(DISTINCT station_uuid) / 1096, 1) AS changes_per_station_per_day
    FROM price_changes GROUP BY fuel, region ORDER BY fuel, region
"""))

# COMMAND ----------

# MAGIC %md
# MAGIC ### Station churn: stations opening and closing

# COMMAND ----------

churn_by_month = spark.sql("""
    WITH active AS (
        SELECT station_uuid, MIN(month) AS first_month, MAX(month) AS last_month
        FROM price_changes GROUP BY station_uuid
    )
    SELECT m.month,
           SUM(CASE WHEN a.first_month = m.month THEN 1 ELSE 0 END) AS new_stations,
           SUM(CASE WHEN a.last_month = m.month THEN 1 ELSE 0 END) AS last_seen_stations
    FROM (SELECT DISTINCT month FROM price_changes) m
    CROSS JOIN active a
    GROUP BY m.month ORDER BY m.month
""")
churn_by_month.write.mode("overwrite").saveAsTable("dq_station_churn")
display(churn_by_month)
# Note: in the first month every station is "new" and in the last month every station is "last seen".

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Hourly prices
# MAGIC "What does a driver pay at 07:30?" = the last price change before 07:30.
# MAGIC For every price we create one row per hour it was valid (at minute :30), using `sequence` + `explode`.
# MAGIC
# MAGIC To keep this affordable on Free Edition we do it for all **BW** stations plus a **10 % random sample** of
# MAGIC the other states (enough for national averages). That is still about 190 million rows.

# COMMAND ----------

sample = spark.table("price_changes").filter(
    F.col("in_bw") | (F.abs(F.hash("station_uuid")) % 10 == 0)      # hash = same "random" sample every run
)

first_snap = F.date_trunc("hour", "ts") + F.expr("INTERVAL 30 MINUTES")
first_snap = F.when(first_snap < F.col("ts"), first_snap + F.expr("INTERVAL 1 HOUR")).otherwise(first_snap)

prices_hourly = (
    sample
    .withColumn("first_snap", first_snap)
    .filter(F.col("first_snap") < F.col("valid_to"))           # price changed again before hh:30 -> no row
    .withColumn("hour_ts", F.explode(F.expr("sequence(first_snap, valid_to - INTERVAL 1 SECOND, INTERVAL 1 HOUR)")))
    .filter(F.col("hour_ts").between(START_DATE, f"{END_DATE} 23:59:59"))
    .select(
        "station_uuid", "fuel", "region", "is_autobahn", "brand", "price", "hour_ts",
        F.to_date("hour_ts").alias("date"),
        F.hour("hour_ts").alias("hour"),
        F.dayofweek("hour_ts").alias("weekday"),        # 1 = Sunday ... 7 = Saturday
        F.date_format("hour_ts", "yyyy-MM").alias("month"),
    )
)
prices_hourly.write.format("delta").mode("overwrite").partitionBy("month").saveAsTable("prices_hourly")

# COMMAND ----------

dq.append(("hourly rows", "both", float(spark.table("prices_hourly").count())))

data_quality = spark.createDataFrame(dq, "check string, fuel string, value double")
data_quality.write.mode("overwrite").saveAsTable("data_quality")
display(data_quality)
