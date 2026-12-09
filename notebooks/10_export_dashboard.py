# Databricks notebook source
# MAGIC %md
# MAGIC # Step 10: Export summary tables for the Tableau Public dashboard
# MAGIC All result tables are small (at most a few thousand rows), so we convert them to pandas and write one CSV
# MAGIC each into the Volume. Then download them to the laptop:
# MAGIC
# MAGIC ```
# MAGIC databricks fs cp -r --overwrite dbfs:/Volumes/workspace/tank_timing/raw/exports exports
# MAGIC ```
# MAGIC The dashboard design is in `docs/dashboard_design.md`.

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

import os
from pyspark.sql import functions as F

os.makedirs(EXPORT_PATH, exist_ok=True)

# COMMAND ----------

# One extra table for the trend chart: daily average price per region (no Autobahn)
(
    spark.table("prices_hourly")
    .filter(~F.col("is_autobahn"))
    .groupBy("fuel", "region", "date")
    .agg(F.round(F.avg("price"), 4).alias("avg_price"))
    .write.mode("overwrite").saveAsTable("daily_by_region")
)

# Route stations with their average 2025 price and cheapest hour, for the map
spark.sql("""
    SELECT s.station_uuid, s.name, s.brand, s.city, s.lat, s.lon, s.is_autobahn, s.km_from_aalen, h.fuel,
           ROUND(AVG(h.avg_price), 3) AS avg_price_2025,
           MIN_BY(h.hour, h.avg_price) AS cheapest_hour
    FROM route_stations s
    JOIN route_station_hour h ON s.station_uuid = h.station_uuid
    WHERE h.hour BETWEEN 6 AND 21
    GROUP BY ALL
""").write.mode("overwrite").saveAsTable("route_map")

# COMMAND ----------

EXPORTS = {
    # file name               : table
    "price_by_hour"           : "sql_by_hour",
    "price_by_weekday"        : "sql_by_weekday",
    "heatmap_hour_weekday"    : "sql_hour_weekday",
    "aalen_vs_bw"             : "sql_aalen_vs_bw",
    "aalen_vs_bw_monthly"     : "sql_aalen_vs_bw_monthly",
    "autobahn_by_hour"        : "sql_autobahn",
    "autobahn_premium"        : "sql_autobahn_premium",
    "brands"                  : "sql_brands",
    "daily_by_region"         : "daily_by_region",
    "route_map"               : "route_map",
    "route_station_hour"      : "route_station_hour",
    "holiday_event_study"     : "holiday_event_study",
    "holiday_effects"         : "holiday_effects",
    "rockets_daily"           : "rf_daily",
    "rockets_cumulative"      : "rf_cumulative",
    "rockets_coefficients"    : "rf_coefficients",
    "model_results"           : "model_results",
    "model_savings"           : "model_savings",
    "model_station_gap"       : "model_station_gap",
    "model_hour_choice"       : "model_hour_choice",
    "data_quality"            : "data_quality",
    "station_churn"           : "dq_station_churn",
    "load_sizes"              : "load_sizes",
}

for file_name, table in EXPORTS.items():
    pdf = spark.table(table).toPandas()      # small tables only! toPandas() collects everything to the driver
    pdf.to_csv(f"{EXPORT_PATH}/{file_name}.csv", index=False)
    print(f"{file_name}.csv: {len(pdf):,} rows")

# COMMAND ----------

# The exported tables are derived from Tankerkoenig data, so they must keep the same licence (CC BY-NC-SA 4.0)
with open(f"{EXPORT_PATH}/LICENSE_DATA.md", "w") as f:
    f.write(
        "The CSV files in this folder are derived from Tankerkoenig historical price data "
        "(https://creativecommons.tankerkoenig.de) and are licensed under CC BY-NC-SA 4.0 "
        "(https://creativecommons.org/licenses/by-nc-sa/4.0/). Brent crude: EIA via FRED (DCOILBRENTEU).\n"
    )

display(dbutils.fs.ls(EXPORT_PATH))
