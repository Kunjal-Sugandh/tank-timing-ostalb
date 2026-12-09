# Databricks notebook source
# MAGIC %md
# MAGIC # Step 8: Rockets and feathers
# MAGIC "Prices go up like a rocket and come down like a feather." Do fuel prices in BW react faster to rising
# MAGIC oil prices than to falling ones?
# MAGIC
# MAGIC The daily data is small (about 750 trading days), so we aggregate in Spark and then use pandas + statsmodels.
# MAGIC
# MAGIC 1. **Simple regression:** daily fuel price change on oil price rises and falls (and their lags).
# MAGIC 2. **Asymmetric error-correction model (ECM):** the same, plus a term that pulls the fuel price back to its
# MAGIC    long-run relation with oil. This is the standard model in the rockets-and-feathers literature.
# MAGIC
# MAGIC Output: `rf_coefficients`, `rf_cumulative`, `rf_daily`

# COMMAND ----------

# MAGIC %pip install statsmodels matplotlib

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from pyspark.sql import functions as F

LAGS = 5    # how many trading days the oil price change may take to reach the pump

# COMMAND ----------

# Daily average pump price in BW (no Autobahn), joined with Brent in EUR per litre.
# Spark does the heavy part (190 million hourly rows -> 2 x 1,096 daily rows), then toPandas() is safe.
daily = (
    spark.table("prices_hourly")
    .filter((F.col("region") != "other states") & ~F.col("is_autobahn"))
    .groupBy("fuel", "date").agg(F.avg("price").alias("pump_price"))
    .join(spark.table("brent_daily").select("date", "brent_eur_per_litre"), "date")   # inner join: trading days only
)
daily.write.mode("overwrite").saveAsTable("rf_daily")
df_all = spark.table("rf_daily").toPandas().sort_values(["fuel", "date"])
df_all.head()

# COMMAND ----------

def prepare(df):
    """Add the variables for the models. Differences are in cent per litre to make coefficients readable."""
    df = df.sort_values("date").reset_index(drop=True).copy()
    df["year"] = pd.to_datetime(df["date"]).dt.year.astype(str)   # CO2 levy went up every January
    df["dp"] = 100 * df["pump_price"].diff()                       # change of the pump price (cent)
    dc = 100 * df["brent_eur_per_litre"].diff()                    # change of the oil price (cent)
    df["dc_up"] = dc.clip(lower=0)                                 # only the rises
    df["dc_down"] = dc.clip(upper=0)                               # only the falls (negative numbers)
    for k in range(1, LAGS + 1):
        df[f"dc_up_l{k}"] = df["dc_up"].shift(k)
        df[f"dc_down_l{k}"] = df["dc_down"].shift(k)
    df["dp_l1"] = df["dp"].shift(1)
    return df

up_terms = ["dc_up"] + [f"dc_up_l{k}" for k in range(1, LAGS + 1)]
down_terms = ["dc_down"] + [f"dc_down_l{k}" for k in range(1, LAGS + 1)]

# COMMAND ----------

# MAGIC %md
# MAGIC ## The ECM in two steps (Engle-Granger)
# MAGIC 1. **Long run:** `pump_price = a + b * brent + year effects`. The residual says how far the pump price is
# MAGIC    above (or below) where it "should" be given the oil price.
# MAGIC 2. **Short run:** `dp = c + sum(up_k * rise_{t-k}) + sum(down_k * fall_{t-k}) + phi * dp_{t-1} + gamma * residual_{t-1}`.
# MAGIC    gamma should be negative: if the pump price is too high, it falls back.
# MAGIC
# MAGIC **Test:** is the sum of the "up" coefficients equal to the sum of the "down" coefficients? We use
# MAGIC Newey-West (HAC) standard errors because daily price changes are correlated over time.

# COMMAND ----------

coef_rows, cum_rows = [], []

for fuel in FUELS:
    df = prepare(df_all[df_all["fuel"] == fuel])

    # Step 1: long-run relation
    long_run = smf.ols("pump_price ~ brent_eur_per_litre + C(year)", data=df).fit()
    df["ect_l1"] = 100 * long_run.resid.shift(1)       # yesterday's gap in cent
    df = df.dropna()

    # Model A: simple asymmetric regression (no error correction)
    simple = smf.ols("dp ~ " + " + ".join(up_terms + down_terms), data=df).fit(cov_type="HAC", cov_kwds={"maxlags": 5})

    # Model B: asymmetric ECM
    ecm = smf.ols("dp ~ " + " + ".join(up_terms + down_terms + ["dp_l1", "ect_l1"]), data=df) \
             .fit(cov_type="HAC", cov_kwds={"maxlags": 5})

    for model_name, model in [("simple", simple), ("ecm", ecm)]:
        test = model.wald_test(" + ".join(up_terms) + " = " + " + ".join(down_terms), scalar=True)
        coef_rows.append({
            "fuel": fuel, "model": model_name,
            "sum_up": model.params[up_terms].sum(),
            "sum_down": model.params[down_terms].sum(),
            "p_value_equal": float(test.pvalue),
            "gamma_ect": model.params.get("ect_l1", np.nan),
            "r2": model.rsquared,
            "n_days": int(model.nobs),
        })
        # Cumulative pass-through after k days of a 1 cent rise / fall (short-run coefficients only)
        for k in range(LAGS + 1):
            cum_rows.append({
                "fuel": fuel, "model": model_name, "days": k,
                "cum_up": model.params[up_terms[: k + 1]].sum(),
                "cum_down": model.params[down_terms[: k + 1]].sum(),
            })

    print(f"=== {fuel}: long-run pass-through b = {long_run.params['brent_eur_per_litre']:.2f} "
          f"(1.19 would mean the oil price + 19 % VAT reaches the pump)")
    print(ecm.summary().tables[1])

coefs = pd.DataFrame(coef_rows)
cumulative = pd.DataFrame(cum_rows)
display(coefs.round(3))

# COMMAND ----------

spark.createDataFrame(coefs).write.mode("overwrite").saveAsTable("rf_coefficients")
spark.createDataFrame(cumulative).write.mode("overwrite").saveAsTable("rf_cumulative")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Picture: how much of a 1 cent oil price change has reached the pump after k days?

# COMMAND ----------

import matplotlib.pyplot as plt
import os

fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
for ax, fuel in zip(axes, FUELS):
    c = cumulative[(cumulative["fuel"] == fuel) & (cumulative["model"] == "ecm")]
    ax.plot(c["days"], c["cum_up"], marker="o", label="oil price rises")
    ax.plot(c["days"], c["cum_down"], marker="o", label="oil price falls")
    ax.set_title(fuel.upper())
    ax.set_xlabel("trading days after the oil price change")
axes[0].set_ylabel("cent at the pump per 1 cent oil")
axes[0].legend()
plt.tight_layout()

os.makedirs(f"{EXPORT_PATH}/figures", exist_ok=True)
plt.savefig(f"{EXPORT_PATH}/figures/rockets_feathers.png", dpi=150)
plt.show()

# COMMAND ----------

# MAGIC %md
# MAGIC **How to read it:** if the "rises" line is above the "falls" line in the first days, rises reach the pump
# MAGIC faster: rockets and feathers. `p_value_equal` < 0.05 means the difference is statistically significant.
# MAGIC Brent is only part of the cost: refinery margins (crack spreads), the CO2 levy and the euro also matter.
