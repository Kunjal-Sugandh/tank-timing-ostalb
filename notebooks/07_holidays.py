# Databricks notebook source
# MAGIC %md
# MAGIC # Step 7: Do prices rise when the BW school holidays start?
# MAGIC
# MAGIC Problem: if prices rise in the week a holiday starts, it could just be the oil price.
# MAGIC Solution: compare BW with the **other states**, which (mostly) have their holidays at other times.
# MAGIC If the BW price rises *relative to the other states* around the BW start date, that points to a holiday effect.
# MAGIC This is a simple **difference-in-differences** event study.
# MAGIC
# MAGIC Output: `holiday_event_study`, `holiday_effects`

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

from pyspark.sql import functions as F

# COMMAND ----------

# Daily average price per group: BW vs. other states (10 % sample). Autobahn stations left out.
daily = (
    spark.table("prices_hourly")
    .filter(~F.col("is_autobahn"))
    .withColumn("group", F.when(F.col("region") == "other states", "other").otherwise("bw"))
    .groupBy("fuel", "date")
    .pivot("group", ["bw", "other"])           # one column per group
    .agg(F.avg("price"))
    .withColumn("bw_minus_other_cent", 100 * (F.col("bw") - F.col("other")))
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Event window: 14 days before to 14 days after every holiday start
# MAGIC A **range join**: each day is matched to every holiday whose start is at most 14 days away.
# MAGIC The holidays table has only 15 rows, so Spark broadcasts it.

# COMMAND ----------

holidays = spark.table("bw_school_holidays").filter(F.col("start_date").between(START_DATE, END_DATE))

events = (
    daily.join(
        F.broadcast(holidays),
        F.abs(F.datediff(daily["date"], holidays["start_date"])) <= 14,
    )
    .withColumn("day", F.datediff("date", "start_date"))          # -14 ... +14, 0 = first holiday day
)

# Make every holiday comparable: subtract the average spread of the week before (days -14 to -8)
baseline = events.filter(F.col("day").between(-14, -8)).groupBy("fuel", "holiday", "start_date") \
                 .agg(F.avg("bw_minus_other_cent").alias("baseline_cent"))
events = events.join(baseline, ["fuel", "holiday", "start_date"]) \
               .withColumn("change_cent", F.col("bw_minus_other_cent") - F.col("baseline_cent"))

event_study = events.groupBy("fuel", "day").agg(
    F.round(F.avg("change_cent"), 2).alias("avg_change_cent"),
    F.round(F.stddev("change_cent") / F.sqrt(F.count("*")), 2).alias("std_error"),
    F.count("*").alias("holidays"),
)
event_study.write.mode("overwrite").saveAsTable("holiday_event_study")
display(event_study.orderBy("fuel", "day"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## One number per holiday: the week before vs. the first holiday week

# COMMAND ----------

effects = (
    events.groupBy("fuel", "holiday", "start_date")
    .agg(
        F.avg(F.when(F.col("day").between(-7, -1), F.col("bw_minus_other_cent"))).alias("week_before"),
        F.avg(F.when(F.col("day").between(-3, 3), F.col("bw_minus_other_cent"))).alias("around_start"),
        F.avg(F.when(F.col("day").between(0, 6), F.col("bw_minus_other_cent"))).alias("first_week"),
        # Plain BW price change too, without comparing to other states
        F.avg(F.when(F.col("day").between(-7, -1), F.col("bw"))).alias("bw_price_week_before"),
        F.avg(F.when(F.col("day").between(0, 6), F.col("bw"))).alias("bw_price_first_week"),
    )
    .withColumn("relative_change_cent", F.round(F.col("first_week") - F.col("week_before"), 2))
    .withColumn("plain_change_cent", F.round(100 * (F.col("bw_price_first_week") - F.col("bw_price_week_before")), 2))
)
effects.write.mode("overwrite").saveAsTable("holiday_effects")
display(effects.orderBy("fuel", "start_date"))

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Average over all holidays, summer separately (the big travel holiday)
# MAGIC SELECT fuel,
# MAGIC        CASE WHEN holiday = 'Sommer' THEN 'summer' ELSE 'other holidays' END AS kind,
# MAGIC        COUNT(*) AS holidays,
# MAGIC        ROUND(AVG(plain_change_cent), 2) AS plain_change_cent,
# MAGIC        ROUND(AVG(relative_change_cent), 2) AS change_vs_other_states_cent
# MAGIC FROM holiday_effects
# MAGIC GROUP BY 1, 2 ORDER BY 1, 2

# COMMAND ----------

# MAGIC %md
# MAGIC **How to read it:** `plain_change_cent` mixes the holiday with everything else (oil, the euro).
# MAGIC `change_vs_other_states_cent` removes what happened in all of Germany. With only ~5 holidays per type,
# MAGIC compare the effect with its standard error before calling it real. Caveat: some other states (e.g. Bavaria at
# MAGIC Pentecost) have holidays at the same time, which makes the comparison weaker.
