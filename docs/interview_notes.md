# Interview notes: Tank-Timing Ostalb

Plain-English explanations of every step, and how each connects to Spark concepts from the Big Data course.

## Step 1: Understanding the data before loading it
**What:** read the Tankerkönig docs, checked the licence, measured one month on the laptop (`scripts/measure_month.py`).
**Why:** the price file stores *changes*, not hourly prices. Averaging raw rows would give stations that change their
price 20 times a day 20 times more weight. Knowing this first avoids a wrong "average price by hour".
**Spark:** the size decides the design: ~1,100 files and hundreds of millions of rows → many partitions, Delta,
broadcast join with the small stations table.

## Step 2: Databricks setup and reference data
**What:** created a schema and a Volume, loaded Brent, EUR/USD and the BW school holidays as small Delta tables.
**Why:** Free Edition cannot download from most websites, so files come from the laptop through a Volume.
Brent is converted to €/litre so it has the same unit as pump prices.
**Spark:** `spark.read.csv(...)` and `withColumn(...)` are **lazy**: they only build a plan. `saveAsTable` is the
**action** that runs it.

## Step 3: Loading into Delta
**What:** all daily CSVs → one Delta table `prices_raw`, partitioned by month.
**Why:** CSV is slow (text, no types, no statistics). Delta/Parquet is columnar and compressed, so later queries only
read the columns and months they need.
**Spark:** a `.gz` file cannot be split → 1 file = 1 input **partition** = 1 task. We give the schema ourselves so Spark
does not scan all files to guess types. **Partitioning by month** (36 folders) instead of by day (1,096 small folders)
avoids the small-files problem but still allows **partition pruning**. `explain()` shows the plan before anything runs.

## Step 4: Cleaning, join, data quality
**What:** wide → long (one row per fuel), removed invalid prices, duplicates and short spikes; joined with stations;
built an hourly price table.
**Why:** "the price at 07:30" = the last change before 07:30. Each price row is expanded to one row per hour it was valid.
Prices older than 72 h are not trusted (station probably closed).
**Spark:**
- **Broadcast join:** stations (15,000 rows) are copied to every executor, so the 400-million-row price table is not shuffled.
- **Window functions** (`lag`, `lead`, `row_number`) partitioned by station and fuel: Spark shuffles once so that all
  rows of one station end up in the same partition.
- **Lazy evaluation without cache:** `labelled` is used twice, so Spark runs its plan twice. On a normal cluster
  `cache()` would help; serverless does not allow it.
- Small data stays small: the point-in-polygon check for BW runs in plain Python on 15,000 stations, not in Spark.

## Step 5: Spark SQL analysis
**What:** SQL queries for price by hour and weekday, Aalen vs. rest of BW, Autobahn vs. not, brands.
**Why:** comparing each hour with the same station's daily average removes the effect of oil price changes over 3 years.
**Spark:** SQL and the DataFrame API create the same plan (Catalyst optimizer). Filters on `month` use partition pruning.
**Result:** 7:00 is the most expensive hour, 21:00 the cheapest (9.9 ct Diesel, 9.0 ct E10 apart). Autobahn +46 – 48 ct.
**Lesson (good interview story):** the first Autobahn premium came out *negative*. I checked the most expensive BW
stations and saw that the motorway is written in the street ("A5 Bruchsal West"), not in the name. Fixed the rule,
re-ran steps 4 – 5. Always sanity-check a surprising number against what you know about the real world.

## Step 6: Commuter route
**What:** route = 7 towns, densified to one point per km; stations ≤ 3 km from the route; cheapest stations and hours.
**Spark:** a **cross join** (every station x every route point) is dangerous with big tables, but 2,500 x 70 rows is
fine. Joining the small route table to the big hourly table → automatic broadcast.
**Result:** refuelling on the way home (17 – 19 h) instead of on the way to work (6 – 8 h) saves 6.9 ct/L, about 127 € a year.

## Step 7: School holidays
**What:** event study ±14 days around each BW holiday start, BW compared with other states (difference-in-differences).
**Why:** a plain before/after comparison mixes the holiday with oil price movements. Other states (mostly) have no
holiday at the same time, so they show what would have happened without it.
**Spark:** a **range join** (`|date - start| <= 14`) with a broadcast of the 15-row holiday table, and `pivot`.
**Result:** no effect (Diesel −0.01 ± 0.09 ct). Prices do rise a little, but in all states at once. A "no" is a result too.

## Step 8: Rockets and feathers
**What:** asymmetric error-correction model: pump price changes on Brent rises and falls (lags 0–5) plus the gap to the
long-run relation. Wald test: sum of "rise" effects = sum of "fall" effects?
**Why:** a simple regression ignores that prices drift back to a long-run level; the ECM is the standard model in this literature.
Year effects absorb the CO2 levy increases every January. Newey-West errors because daily changes are correlated.
**Spark:** Spark aggregates 190 million rows to ~750 daily rows; then pandas/statsmodels is the right tool.
**Result:** no rockets and feathers in 2023 – 2025: rises and falls reach the pump at the same speed (p = 0.89 Diesel, 0.37 E10).

## Step 9: Cheapest hour model
**What:** gradient boosting predicts each hour's price relative to the day's average; the lowest prediction = recommended hour.
Train 2023–2024, test 2025. Compared with the best fixed hour, yesterday's cheapest hour, the station's usual cheapest
hour and refuelling at 7:00. Result in € per year for a commuter (~1,850 L/year).
**Why:** a model only matters if it beats a simple rule. "Always refuel at 20:00" is a strong baseline.
**No leakage:** all features use only days before the predicted day; time-based split.
**Result:** the model hits the cheapest hour on 64 % of days (fixed 21:00: 39 %), but in money it adds only 15 € a year
over "refuel at 21:00". Honest takeaway: the simple rule gets most of the benefit; the big saving (about 200 €) is
not refuelling at 7:00.

## Step 10: Dashboard
**What:** 23 small summary CSVs → result charts (`scripts/make_figures.py`, matplotlib) and a Tableau Public dashboard
(when, where, why).
**Spark:** `toPandas()` collects to the driver, only safe because these tables are small.
