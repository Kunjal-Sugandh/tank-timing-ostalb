# Databricks notebook source
# MAGIC %md
# MAGIC # Step 3: Load prices and stations into Delta tables
# MAGIC
# MAGIC Input: gzipped daily CSVs in the Volume (uploaded with `scripts/upload_to_databricks.sh`).
# MAGIC Output:
# MAGIC - `prices_raw`: every price change 2023 - 2025, **partitioned by month**
# MAGIC - `stations_monthly`: the last station snapshot of every month
# MAGIC - `load_sizes`: file sizes before (CSV) and after (Delta)

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

from pyspark.sql import functions as F
from pyspark.sql.types import StructType, StructField, StringType, DoubleType, IntegerType

# COMMAND ----------

# MAGIC %md
# MAGIC ## Prices
# MAGIC We give Spark the schema ourselves. Otherwise `inferSchema` would read every file once just to guess the
# MAGIC types: for 1,000+ files that is a full extra pass over the data.

# COMMAND ----------

price_schema = StructType([
    StructField("date", StringType()),          # e.g. "2024-05-01 06:31:12+02", parsed below
    StructField("station_uuid", StringType()),
    StructField("diesel", DoubleType()),
    StructField("e5", DoubleType()),
    StructField("e10", DoubleType()),
    StructField("dieselchange", IntegerType()),
    StructField("e5change", IntegerType()),
    StructField("e10change", IntegerType()),
])

# One glob pattern reads all 36 months. Nothing is read yet: this is LAZY, Spark only builds a plan.
prices_csv = (
    spark.read
    .option("header", True)
    .schema(price_schema)
    .csv(f"{RAW_PATH}/prices/*/*/*.csv.gz")
    .withColumn("source_file", F.col("_metadata.file_name"))   # handy for debugging bad rows
)

# How many partitions will Spark use when it reads? A .gz file cannot be split, so 1 file = 1 input partition.
# (On serverless compute the old df.rdd API is not available, so we count the files instead.)
n_files = sum(len(dbutils.fs.ls(m.path)) for y in dbutils.fs.ls(f"{RAW_PATH}/prices/") for m in dbutils.fs.ls(y.path))
print("Price files = input partitions:", n_files)

# COMMAND ----------

# Parse the time stamp. The offset (+01 / +02) tells us winter or summer time, so this gives the correct instant.
prices = (
    prices_csv
    .withColumn("ts", F.to_timestamp("date", "yyyy-MM-dd HH:mm:ssX"))
    .withColumn("month", F.date_format("ts", "yyyy-MM"))      # partition column
    .drop("date")
)

# Still lazy! Let's look at the plan Spark built so far.
prices.explain()

# COMMAND ----------

# MAGIC %md
# MAGIC ### Why partition by month and not by day?
# MAGIC Partitioning by day would create 1,096 folders with small files (about 10 - 20 MB each).
# MAGIC Too many small files make Spark slow (each file = overhead), the "small files problem".
# MAGIC 36 monthly partitions of a few hundred MB are a better size, and every analysis that filters on a date
# MAGIC range can still skip the months it does not need (**partition pruning**).

# COMMAND ----------

# The write is the ACTION: now Spark really reads all CSVs, parses them and writes Delta files.
# On Free Edition this takes a while. If you hit the daily limit, load one year at a time by changing the
# glob above to prices/2023/*/*.csv.gz and using mode("append") for the next years.
(
    prices.write
    .format("delta")
    .mode("overwrite")
    .partitionBy("month")
    .saveAsTable("prices_raw")
)

# COMMAND ----------

display(spark.sql("""
    SELECT month, COUNT(*) AS rows, COUNT(DISTINCT station_uuid) AS stations
    FROM prices_raw
    GROUP BY month
    ORDER BY month
"""))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Stations
# MAGIC One snapshot per month (the last day). Small: about 15,000 rows per file.

# COMMAND ----------

stations_csv = (
    spark.read
    .option("header", True)
    .option("multiLine", True)     # opening times are JSON text that can contain commas and quotes
    .option("escape", '"')
    .csv(f"{RAW_PATH}/stations/*/*/*.csv.gz")
    .withColumn("snapshot_date", F.to_date(F.regexp_extract(F.col("_metadata.file_name"), r"(\d{4}-\d{2}-\d{2})", 1)))
)

stations_monthly = (
    stations_csv
    .select(
        F.col("uuid").alias("station_uuid"),
        "name", "brand", "street", "house_number", "post_code", "city",
        F.col("latitude").cast("double").alias("lat"),
        F.col("longitude").cast("double").alias("lon"),
        "openingtimes_json",
        "snapshot_date",
    )
)
stations_monthly.write.format("delta").mode("overwrite").saveAsTable("stations_monthly")

display(spark.sql("SELECT snapshot_date, COUNT(*) AS stations FROM stations_monthly GROUP BY 1 ORDER BY 1"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Size before and after

# COMMAND ----------

def folder_size(path):
    """Total size in bytes of all files below a Volume folder (walks the folders recursively)."""
    total = 0
    for item in dbutils.fs.ls(path):
        if item.isDir():
            total += folder_size(item.path)
        else:
            total += item.size
    return total

csv_gz_bytes = folder_size(f"{RAW_PATH}/prices/")
delta_bytes = spark.sql("DESCRIBE DETAIL prices_raw").collect()[0]["sizeInBytes"]
delta_files = spark.sql("DESCRIBE DETAIL prices_raw").collect()[0]["numFiles"]
rows = spark.table("prices_raw").count()

sizes = spark.createDataFrame(
    [("prices CSV.gz in Volume", csv_gz_bytes / 1e9, None, None),
     ("prices Delta table", delta_bytes / 1e9, delta_files, rows)],
    "what string, size_gb double, files long, rows long",
)
sizes.write.mode("overwrite").saveAsTable("load_sizes")
display(sizes)
# The raw CSV size (unzipped) comes from scripts/measure_month.py on the laptop.
