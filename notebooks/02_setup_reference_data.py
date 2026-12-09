# Databricks notebook source
# MAGIC %md
# MAGIC # Step 2: Databricks setup and reference data
# MAGIC
# MAGIC Creates the schema and Volume for the project, then loads two small tables:
# MAGIC - **Brent crude** daily prices (FRED, DCOILBRENTEU) and the **EUR/USD** rate (FRED, DEXUSEU), for rockets and feathers.
# MAGIC - **Baden-Württemberg school holidays** 2023 - 2025, for the holiday analysis.
# MAGIC
# MAGIC Run the first cell once, then upload the reference files with `scripts/upload_to_databricks.sh reference`
# MAGIC (see `docs/databricks_setup.md`), then run the rest.

# COMMAND ----------

# Create the schema (a folder for tables) and a Volume (a folder for raw files).
# IF NOT EXISTS makes the cell safe to run again. This must run before 00_config (which does USE schema).
spark.sql("CREATE SCHEMA IF NOT EXISTS workspace.tank_timing")
spark.sql("CREATE VOLUME IF NOT EXISTS workspace.tank_timing.raw")

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

# Show what is in the Volume. After the upload you should see 4 files: brent, eurusd, holidays and the BW border.
display(dbutils.fs.ls(f"{RAW_PATH}/reference/"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Brent crude

# COMMAND ----------

from pyspark.sql import functions as F

# Read the FRED file. This line is lazy: Spark only reads the header to learn the columns.
brent_raw = spark.read.option("header", True).csv(f"{RAW_PATH}/reference/brent_daily.csv")
brent_raw.printSchema()

# COMMAND ----------

# FRED calls the columns "observation_date" and "DCOILBRENTEU". Rename them by position,
# so the code also works if FRED changes the header name.
brent = (
    brent_raw.toDF("date", "brent_usd")
    .withColumn("date", F.to_date("date"))
    .withColumn("brent_usd", F.col("brent_usd").cast("double"))  # empty or "." becomes null
    .filter(F.col("brent_usd").isNotNull())                       # drop days without a price
    .filter(F.col("date").between("2022-12-01", "2025-12-31"))    # 1 month extra for lags
)

# Still lazy: nothing has been read yet. The write further down is the "action" that runs the plan.

# COMMAND ----------

# Same for the exchange rate: FRED gives US dollars per 1 euro
eurusd = (
    spark.read.option("header", True).csv(f"{RAW_PATH}/reference/eurusd_daily.csv")
    .toDF("date", "usd_per_eur")
    .withColumn("date", F.to_date("date"))
    .withColumn("usd_per_eur", F.col("usd_per_eur").cast("double"))
    .filter(F.col("usd_per_eur").isNotNull())
)

# Join on date and convert Brent to euro per litre (1 barrel = 158.987 litres),
# so it has the same unit as the fuel prices later.
brent_eur = (
    brent.join(eurusd, on="date", how="inner")
    .withColumn("brent_eur_per_litre", F.col("brent_usd") / F.col("usd_per_eur") / 158.987)
)
brent_eur.write.mode("overwrite").saveAsTable("brent_daily")

# COMMAND ----------

# Quick checks: row count, first and last day, price range
display(spark.sql("""
    SELECT COUNT(*) AS days, MIN(date) AS first_day, MAX(date) AS last_day,
           ROUND(MIN(brent_usd), 2) AS min_usd, ROUND(AVG(brent_usd), 2) AS avg_usd, ROUND(MAX(brent_usd), 2) AS max_usd,
           ROUND(AVG(brent_eur_per_litre), 3) AS avg_eur_per_litre
    FROM brent_daily
"""))

# COMMAND ----------

# MAGIC %md
# MAGIC ## School holidays

# COMMAND ----------

holidays = (
    spark.read.option("header", True).csv(f"{RAW_PATH}/reference/bw_school_holidays.csv")
    .withColumn("start_date", F.to_date("start_date"))
    .withColumn("end_date", F.to_date("end_date"))
    .withColumn("days", F.datediff("end_date", "start_date") + 1)
)
holidays.write.mode("overwrite").saveAsTable("bw_school_holidays")

display(spark.table("bw_school_holidays").orderBy("start_date"))
