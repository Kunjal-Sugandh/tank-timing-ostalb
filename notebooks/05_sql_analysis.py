# Databricks notebook source
# MAGIC %md
# MAGIC # Step 5: Spark SQL analysis
# MAGIC Runs the queries in `sql/price_patterns.sql` and saves each result as a table `sql_<name>`:
# MAGIC average price by hour and weekday, Aalen vs. the rest of BW, Autobahn vs. not Autobahn, brands.

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

import re

# The notebook runs from notebooks/, the SQL file is one folder up (works in a Databricks Git folder or
# after `databricks workspace import-dir`).
with open("../sql/price_patterns.sql") as f:
    sql_text = f.read()

# Split the file at every "-- name: xxx" line -> {name: query}
parts = re.split(r"^-- name: (\w+)\s*$", sql_text, flags=re.MULTILINE)
queries = {parts[i]: parts[i + 1].strip().rstrip(";") for i in range(1, len(parts), 2)}
print(list(queries))

# COMMAND ----------

# spark.sql() is lazy too: it only returns a plan. saveAsTable() is the action that runs the query.
for name, query in queries.items():
    spark.sql(query).write.mode("overwrite").saveAsTable(f"sql_{name}")
    print("saved", f"sql_{name}")

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Cheapest and most expensive hour per fuel
# MAGIC SELECT fuel,
# MAGIC        MIN_BY(hour, avg_price) AS cheapest_hour, MAX_BY(hour, avg_price) AS most_expensive_hour,
# MAGIC        MAX(cent_above_cheapest_hour) AS spread_cent
# MAGIC FROM sql_by_hour GROUP BY fuel

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT * FROM sql_by_hour

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT * FROM sql_hour_weekday

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT * FROM sql_aalen_vs_bw

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT * FROM sql_autobahn_premium

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT * FROM sql_brands

# COMMAND ----------

# MAGIC %md
# MAGIC Tip: click **+** above a result and choose *Visualization* to make a quick line chart or heatmap.
# MAGIC Write the main numbers into `reports/findings.md`.
