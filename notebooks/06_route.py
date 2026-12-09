# Databricks notebook source
# MAGIC %md
# MAGIC # Step 6: Commuter route Aalen -> Ulm
# MAGIC Which stations are on the way (at most 3 km from the route), which are cheapest, and at what hour?
# MAGIC
# MAGIC Output: `route_stations`, `route_station_hour`

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

from pyspark.sql import functions as F
from pyspark.sql.window import Window

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Turn the route into points every ~1 km
# MAGIC We only have 7 towns as waypoints. Between two towns we add points on a straight line, so that we can
# MAGIC measure "distance to the route" as "distance to the nearest route point". Simple and good enough for 3 km.

# COMMAND ----------

route_points = []
km_so_far = 0.0
for (name1, lat1, lon1), (name2, lat2, lon2) in zip(ROUTE_WAYPOINTS[:-1], ROUTE_WAYPOINTS[1:]):
    # rough distance in km between the two towns (1 degree latitude = 111 km, longitude shrinks with cos(lat))
    leg_km = ((lat2 - lat1) * 111) ** 2 + ((lon2 - lon1) * 111 * 0.66) ** 2
    leg_km = leg_km ** 0.5
    steps = max(1, int(leg_km))                 # one point per km
    for i in range(steps):
        t = i / steps
        route_points.append((lat1 + t * (lat2 - lat1), lon1 + t * (lon2 - lon1), km_so_far + t * leg_km))
    km_so_far += leg_km
route_points.append((ROUTE_WAYPOINTS[-1][1], ROUTE_WAYPOINTS[-1][2], km_so_far))
print(len(route_points), "route points, straight-line length", round(km_so_far), "km")

route_df = spark.createDataFrame(route_points, "r_lat double, r_lon double, route_km double")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Stations near the route
# MAGIC A **cross join** pairs every BW station with every route point (2,500 x 70 = about 175,000 pairs, small).
# MAGIC Cross joins explode quickly, so we only do this with small tables. Then we keep each station's nearest point.

# COMMAND ----------

def haversine_km(lat1, lon1, lat2, lon2):
    """Haversine distance as a Spark column expression."""
    dlat = F.radians(lat2 - lat1)
    dlon = F.radians(lon2 - lon1)
    a = F.sin(dlat / 2) ** 2 + F.cos(F.radians(lat1)) * F.cos(F.radians(lat2)) * F.sin(dlon / 2) ** 2
    return 2 * 6371 * F.asin(F.sqrt(a))

bw_stations = spark.table("stations").filter("in_bw").select("station_uuid", "name", "brand", "city", "lat", "lon", "is_autobahn")

pairs = bw_stations.crossJoin(F.broadcast(route_df)).withColumn(
    "dist_km", haversine_km(F.col("lat"), F.col("lon"), F.col("r_lat"), F.col("r_lon"))
)
nearest = Window.partitionBy("station_uuid").orderBy("dist_km")
route_stations = (
    pairs.withColumn("rn", F.row_number().over(nearest))
    .filter("rn = 1")
    .filter(F.col("dist_km") <= ROUTE_BUFFER_KM)
    .select("station_uuid", "name", "brand", "city", "lat", "lon", "is_autobahn",
            F.round("dist_km", 2).alias("km_from_route"), F.round("route_km", 1).alias("km_from_aalen"))   # straight-line km along the route
)
route_stations.write.mode("overwrite").saveAsTable("route_stations")
display(spark.table("route_stations").orderBy("km_from_aalen"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Average price per station and hour (2025 = the most recent full year)
# MAGIC Joining the small `route_stations` with the big `prices_hourly`: Spark broadcasts the small side
# MAGIC automatically (it is below the broadcast threshold), and the filter on `month` uses partition pruning.

# COMMAND ----------

route_hour = (
    spark.table("prices_hourly")
    .filter(F.col("month").between("2025-01", "2025-12"))
    .join(spark.table("route_stations").select("station_uuid", "name", "city", "km_from_aalen"), "station_uuid")
    .groupBy("station_uuid", "name", "city", "km_from_aalen", "is_autobahn", "fuel", "hour")
    .agg(F.avg("price").alias("avg_price"), F.count("*").alias("hours_observed"))
)
route_hour.write.mode("overwrite").saveAsTable("route_station_hour")

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Cheapest 10 station + hour combinations per fuel (only hours from 6:00 to 21:00, when commuters drive)
# MAGIC SELECT * FROM (
# MAGIC   SELECT fuel, name, city, km_from_aalen, hour, ROUND(avg_price, 3) AS avg_price,
# MAGIC          ROW_NUMBER() OVER (PARTITION BY fuel ORDER BY avg_price) AS rank
# MAGIC   FROM route_station_hour
# MAGIC   WHERE hour BETWEEN 6 AND 21 AND hours_observed > 300
# MAGIC ) WHERE rank <= 10 ORDER BY fuel, rank

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Per station: average price, cheapest hour and how much cheaper than its most expensive hour
# MAGIC SELECT fuel, name, city, km_from_aalen, is_autobahn,
# MAGIC        ROUND(AVG(avg_price), 3) AS avg_price,
# MAGIC        MIN_BY(hour, avg_price) AS cheapest_hour,
# MAGIC        ROUND(100 * (MAX(avg_price) - MIN(avg_price)), 1) AS daily_spread_cent
# MAGIC FROM route_station_hour
# MAGIC WHERE hour BETWEEN 6 AND 21
# MAGIC GROUP BY fuel, name, city, km_from_aalen, is_autobahn
# MAGIC ORDER BY fuel, avg_price

# COMMAND ----------

# MAGIC %sql
# MAGIC -- The commuter's real choice: refuel on the way to work (6-8) or on the way home (17-19)?
# MAGIC SELECT fuel,
# MAGIC        CASE WHEN hour BETWEEN 6 AND 8 THEN 'morning 6-8' ELSE 'evening 17-19' END AS trip,
# MAGIC        ROUND(AVG(avg_price), 3) AS avg_price
# MAGIC FROM route_station_hour
# MAGIC WHERE (hour BETWEEN 6 AND 8 OR hour BETWEEN 17 AND 19) AND NOT is_autobahn
# MAGIC GROUP BY 1, 2 ORDER BY 1, 2
