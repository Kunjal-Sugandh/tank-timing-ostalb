# Databricks notebook source
# MAGIC %md
# MAGIC # Step 9: Predict the cheapest hour to refuel
# MAGIC For a given station on the Aalen -> Ulm route and a given day: at which hour (6:00 - 21:00) will the price
# MAGIC be lowest? We predict every hour's price **relative to the day's average** and pick the lowest prediction.
# MAGIC
# MAGIC - Train: 2023 - 2024. Test: 2025 (never seen in training).
# MAGIC - Compare with simple rules, especially the best **fixed hour** ("always refuel at 20:00").
# MAGIC - Turn the result into **euros per year** for the Aalen - Ulm commuter.
# MAGIC
# MAGIC Output: `model_results`, `model_savings`, `model_hour_choice`

# COMMAND ----------

# MAGIC %pip install scikit-learn

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

import numpy as np
import pandas as pd
from pyspark.sql import functions as F
from sklearn.ensemble import HistGradientBoostingRegressor

FIRST_HOUR, LAST_HOUR = 6, 21

# COMMAND ----------

# Spark part: only route stations and daytime hours. Small enough for pandas (about 1.5 million rows).
hourly = (
    spark.table("prices_hourly")
    .join(spark.table("route_stations").select("station_uuid", "name"), "station_uuid")
    .filter(F.col("hour").between(FIRST_HOUR, LAST_HOUR))
    .select("station_uuid", "name", "fuel", "date", "hour", "weekday", "is_autobahn", "price")
)
pdf = hourly.toPandas()
pdf["date"] = pd.to_datetime(pdf["date"])

# Keep only complete days (a price for all 16 hours), otherwise "cheapest hour" is not fair
n_hours = LAST_HOUR - FIRST_HOUR + 1
complete = pdf.groupby(["station_uuid", "fuel", "date"])["hour"].transform("count") == n_hours
pdf = pdf[complete].copy()
print(len(pdf), "rows,", pdf["station_uuid"].nunique(), "stations")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Features
# MAGIC Target: `dev` = price at this hour minus the station's average price of that day (in cent).
# MAGIC All features only use information from **before** the day we predict (no leakage).

# COMMAND ----------

pdf["dev"] = 100 * (pdf["price"] - pdf.groupby(["station_uuid", "fuel", "date"])["price"].transform("mean"))
pdf = pdf.sort_values(["station_uuid", "fuel", "hour", "date"]).reset_index(drop=True)

g = pdf.groupby(["station_uuid", "fuel", "hour"])["dev"]
pdf["dev_yesterday"] = g.shift(1)                     # same hour, previous day with data
pdf["dev_last_week"] = g.shift(7)                     # same hour, about one week ago
pdf["dev_avg_28d"] = g.transform(lambda s: s.shift(1).rolling(28, min_periods=7).mean())
pdf["month"] = pdf["date"].dt.month
pdf["is_diesel"] = (pdf["fuel"] == "diesel").astype(int)
pdf["autobahn"] = pdf["is_autobahn"].astype(int)

FEATURES = ["hour", "weekday", "month", "is_diesel", "autobahn", "dev_yesterday", "dev_last_week", "dev_avg_28d"]
pdf = pdf.dropna(subset=FEATURES)

train = pdf[pdf["date"] < "2025-01-01"]
test = pdf[pdf["date"] >= "2025-01-01"].copy()
print("train rows:", len(train), " test rows:", len(test))

# COMMAND ----------

model = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, random_state=42)
model.fit(train[FEATURES], train["dev"])
test["pred_dev"] = model.predict(test[FEATURES])

# COMMAND ----------

# MAGIC %md
# MAGIC ## Strategies to compare
# MAGIC For every station, fuel and test day each strategy picks one hour. We then look up the **real** price at that hour.

# COMMAND ----------

day_keys = ["station_uuid", "fuel", "date"]

# Best fixed hour, learned on the training years: the hour with the lowest average dev over all route stations
fixed_hour = train.groupby("hour")["dev"].mean().idxmin()
print("Best fixed hour from 2023-2024:", fixed_hour)

# Station's own historically cheapest hour (training years)
station_hour = train.groupby(["station_uuid", "fuel", "hour"])["dev"].mean().reset_index()
station_best = station_hour.loc[station_hour.groupby(["station_uuid", "fuel"])["dev"].idxmin(), ["station_uuid", "fuel", "hour"]]
station_best = station_best.rename(columns={"hour": "hour_station_history"})
test = test.merge(station_best, on=["station_uuid", "fuel"], how="left")

def pick(df, score_col):
    """For each day, the hour with the lowest value of score_col."""
    idx = df.groupby(day_keys)[score_col].idxmin()
    return df.loc[idx, day_keys + ["hour"]]

choices = {
    "model": pick(test, "pred_dev"),
    "yesterday's cheapest hour": pick(test, "dev_yesterday"),
    f"fixed hour {fixed_hour}:00": test[test["hour"] == fixed_hour][day_keys + ["hour"]],
    "station's usual cheapest hour": test[test["hour"] == test["hour_station_history"]][day_keys + ["hour"]],
    "morning commute 7:00": test[test["hour"] == 7][day_keys + ["hour"]],
}

# Real outcome per day: the true cheapest price and the price at the chosen hour
truth = test.groupby(day_keys).agg(min_dev=("dev", "min")).reset_index()
results = []
for name, chosen in choices.items():
    r = chosen.merge(test[day_keys + ["hour", "dev"]], on=day_keys + ["hour"]).merge(truth, on=day_keys)
    results.append({
        "strategy": name,
        "days": len(r),
        "hit_rate": float(((r["dev"] - r["min_dev"]) <= 0.5).mean()),   # within 0.5 cent of the cheapest hour
        "cent_vs_day_avg": float(r["dev"].mean()),                      # negative = cheaper than the day's average
        "overpay_vs_best_cent": float((r["dev"] - r["min_dev"]).mean()),
    })
model_results = pd.DataFrame(results).sort_values("overpay_vs_best_cent")
display(model_results.round(3))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Euros per year for the Aalen - Ulm commuter

# COMMAND ----------

litres = LITRES_PER_YEAR
r = model_results.set_index("strategy")
fixed_name = f"fixed hour {fixed_hour}:00"

savings = pd.DataFrame([
    {"comparison": "model vs. refuelling at a random hour",
     "eur_per_year": -r.loc["model", "cent_vs_day_avg"] / 100 * litres},
    {"comparison": f"model vs. best fixed hour ({fixed_hour}:00)",
     "eur_per_year": (r.loc[fixed_name, "cent_vs_day_avg"] - r.loc["model", "cent_vs_day_avg"]) / 100 * litres},
    {"comparison": "best fixed hour vs. random hour",
     "eur_per_year": -r.loc[fixed_name, "cent_vs_day_avg"] / 100 * litres},
    {"comparison": "model vs. morning commute 7:00",
     "eur_per_year": (r.loc["morning commute 7:00", "cent_vs_day_avg"] - r.loc["model", "cent_vs_day_avg"]) / 100 * litres},
    {"comparison": "perfect knowledge vs. random hour (upper limit)",
     "eur_per_year": -truth["min_dev"].mean() / 100 * litres},
])
savings["litres_per_year"] = litres
display(savings.round(0))

# COMMAND ----------

# Station choice matters too: cheapest normal station on the route vs. the average route station (2025)
station_avg = test.groupby(["fuel", "name"])["price"].mean().reset_index()
station_gap = station_avg.groupby("fuel")["price"].agg(lambda s: 100 * (s.mean() - s.min())).rename("cent_cheapest_vs_avg_station")
station_gap = station_gap.reset_index()
station_gap["eur_per_year"] = station_gap["cent_cheapest_vs_avg_station"] / 100 * litres
display(station_gap.round(2))

# COMMAND ----------

spark.createDataFrame(model_results).write.mode("overwrite").saveAsTable("model_results")
spark.createDataFrame(savings).write.mode("overwrite").saveAsTable("model_savings")
spark.createDataFrame(station_gap).write.mode("overwrite").saveAsTable("model_station_gap")

# Which hour does the model pick, how often? (for the dashboard)
hour_choice = choices["model"].groupby(["fuel", "hour"]).size().reset_index(name="days")
spark.createDataFrame(hour_choice).write.mode("overwrite").saveAsTable("model_hour_choice")

# COMMAND ----------

# MAGIC %md
# MAGIC **Headline for the README:** take `model vs. refuelling at a random hour` (Diesel) plus the station gap, e.g.
# MAGIC *"Refuelling Diesel at the right hour and station on the Aalen - Ulm route saves about X € per year."*
# MAGIC Note: all numbers are for 2025 prices and the commuter assumptions in `00_config` (about 1,850 litres a year).
