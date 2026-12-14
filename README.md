# ⛽ Tank-Timing Ostalb: When to refuel in Baden-Württemberg

A big data analysis of German fuel prices with **PySpark and Spark SQL on Databricks Free Edition**,
using every price change at every German petrol station in 2023 – 2025 (Tankerkönig, E10 and Diesel).
It answers a practical question for a commuter on the **Aalen – Ulm** route: *where and when should I refuel?*

> **Headline:** an Aalen – Ulm commuter who refuels in the evening instead of at 7:00 on the way to work saves **about 200 € per year**
> (1,850 L, test year 2025). Choosing the cheapest station on the route adds about 140 € more. A machine learning model adds only 15 € on top of the simple rule "refuel at 21:00".

![Average fuel price by hour of the day in BW](reports/figures/price_by_hour.png)

📊 **Interactive dashboard:** [Tank-Timing Ostalb on Tableau Public](https://public.tableau.com/app/profile/kunjal.sugandh/viz/Tank-TimingOstalb-WhentorefuelinBaden-Wuerttemberg/Dashboard1) (hour x weekday heatmap, station map of the Aalen – Ulm route, refuel strategies compared).

## How it works

```
Tankerkönig file links ──► download_tankerkoenig.sh (2023-2025, gzipped) ──────────► upload_to_databricks.sh
FRED Brent + EUR/USD, BW border, school holidays ──► download_reference.sh ─────────────────────┘
                                                                                                 ▼
                                                     Unity Catalog Volume  /Volumes/workspace/tank_timing/raw
                                                                                                 │
 03_load   CSV.gz ──► prices_raw (Delta, partitioned by month), stations_monthly                 │
 04_clean  long format, invalid prices, spikes, broadcast join ──► price_changes ──► prices_hourly (price at hh:30)
                                          │
        ┌─────────────────┬───────────────┼─────────────────┬─────────────────────┐
 05 Spark SQL        06 route          07 holidays       08 rockets & feathers   09 cheapest-hour model
 hour, weekday,      Aalen – Ulm       event study,      asymmetric ECM          gradient boosting vs.
 Aalen vs BW,        stations ≤ 3 km   BW vs. other      vs. Brent (statsmodels)  fixed-hour rule, € / year
 Autobahn                              states
        └─────────────────┴───────────────┴─────────────────┴─────────────────────┘
                                          ▼
                       10 exports ──► 23 CSVs ──► charts (scripts/make_figures.py) + Tableau Public dashboard
```

| Step | Files | What it does | Skills |
|---|---|---|---|
| 1. Data structure | `docs/data_structure.md`, `scripts/measure_month.py` | understand the files and their size before loading | – |
| 2. Setup + reference data | `notebooks/02_setup_reference_data.py`, `scripts/download_reference.sh` | schema, Volume, Brent, EUR/USD, BW school holidays | Unity Catalog, lazy evaluation |
| 3. Load | `notebooks/03_load.py`, `scripts/download_tankerkoenig.sh`, `scripts/upload_to_databricks.sh` | CSV.gz → Delta, partitioned by month, sizes before/after | schema, partitions, partition pruning |
| 4. Clean + join | `notebooks/04_clean.py` | invalid prices, spikes, BW border, Autobahn flag, hourly prices, data quality | broadcast join, window functions, explode |
| 5. SQL analysis | `sql/price_patterns.sql`, `notebooks/05_sql_analysis.py` | hour x weekday, Aalen vs. rest of BW, Autobahn premium, brands | GROUP BY, window functions, CASE |
| 6. Commuter route | `notebooks/06_route.py` | cheapest stations and hours on Aalen – Ulm | cross join, haversine distance |
| 7. School holidays | `notebooks/07_holidays.py` | price change around BW holiday starts vs. other states | range join, pivot, difference-in-differences |
| 8. Rockets and feathers | `notebooks/08_rockets_feathers.py` | do prices rise faster than they fall? | asymmetric ECM, Wald test, HAC errors |
| 9. Cheapest hour | `notebooks/09_cheapest_hour_model.py` | predict the cheapest hour, compare with simple rules, € per year | time-based split, baselines, scikit-learn |
| 10. Charts + dashboard | `notebooks/10_export_dashboard.py`, `scripts/make_figures.py`, `docs/dashboard_design.md` | summary CSVs, result charts, Tableau Public design | pandas, matplotlib |

Plain-English explanations of every step: [`docs/interview_notes.md`](docs/interview_notes.md).

## Choices I made

- **Period:** 01.01.2023 – 31.12.2025, three full years.
- **Fuels:** E10 and Diesel, the two most common fuels. E5 is dropped in cleaning.
- **Big data part on all of Germany, analysis on BW:** all ~15,000 stations are loaded and cleaned. The hourly price
  table covers all BW stations plus a fixed 10 % sample of the other states (enough for national comparisons and
  affordable on Free Edition).
- **Price at hh:30:** the price a driver would pay in the middle of each hour = the last change before hh:30.
- **Aalen area:** stations within 15 km of Aalen centre. **BW:** station coordinates inside the state border.
- **Autobahn:** name, brand or **street** shows a motorway service station ("A5 Bruchsal West", "BAB A81 ...", Aral's
  street "A", Raststätte, Tank & Rast). Stations only *near* the motorway (Autohof, Autobahnzubringer, "An der BAB")
  are not Autobahn. A first version only looked at the name and found 1 station in BW; see `reports/findings.md`.
- **Route:** Aalen – Oberkochen – Königsbronn – Heidenheim – Herbrechtingen – Langenau – Ulm, stations at most 3 km away.
- **Commuter:** 70 km each way, 220 working days, 6 L/100 km → about **1,850 litres a year**.
- **Partitioning by month, not by day:** 36 partitions of a few hundred MB instead of 1,096 small ones.

## Results

All numbers come from the real data (Databricks run, December 2026). Details and more tables: [`reports/findings.md`](reports/findings.md).

| Question | Result |
|---|---|
| Data loaded (step 3) | 439.7 million price changes, 38 GB CSV → 1.96 GB Delta |
| Data cleaned (step 4) | 663 million clean fuel prices, only 0.001 % invalid; 161.9 million hourly prices |
| Cheapest / most expensive hour in BW | 21:00 / 7:00 (9.9 ct Diesel, 9.0 ct E10 apart) |
| Aalen area vs. rest of BW (without Autobahn) | about the same: Diesel +0.1 ct/L, E10 +1.0 ct/L |
| Autobahn premium | +45.8 ct/L Diesel, +48.4 ct/L E10 |
| Aalen – Ulm commuter: refuel on the way home (17–19 h) instead of to work (6–8 h) | 6.9 ct/L cheaper, about 127 € per year |
| Price change at the start of BW school holidays (vs. other states) | no effect: Diesel −0.01 ± 0.09 ct/L, E10 −0.07 ± 0.13 ct/L |
| Rockets and feathers: rises vs. falls passed on after 1 day | Diesel 31 % vs. 26 %, E10 19 % vs. 24 %: no significant asymmetry (p = 0.89 / 0.37) |
| Cheapest hour model (2025 test year) vs. best fixed hour 21:00 / vs. 7:00 | +15 € / +217 € per year; picks the cheapest hour (±0.5 ct) on 64 % of days |

### What the data shows

**When:** every day of the week has the same pattern: a price jump at 7:00 and the lowest price at 21:00.

![Hour x weekday heatmap](reports/figures/heatmap_hour_weekday.png)

**Where:** the Aalen area moves with the rest of BW; motorway stations are about 46 – 48 ct more expensive all day and
don't even follow the 7:00 / 21:00 pattern.

![Daily trend](reports/figures/daily_trend.png)
![Autobahn vs. other stations](reports/figures/autobahn_by_hour.png)

**The commuter route:** the cheapest stations are in Langenau and Heidenheim; the A7 service station is the outlier.

![Stations on the Aalen - Ulm route](reports/figures/route_stations.png)

**Myths tested:** no price jump when the BW school holidays start, and no rockets and feathers.

![Holiday event study](reports/figures/holiday_event_study.png)
![Rockets and feathers](reports/figures/rockets_feathers_passthrough.png)

**The model:** best of all strategies, but only slightly better than the simple rule "refuel at 21:00".

![Model vs. simple rules](reports/figures/model_strategies.png)

## Run it yourself

```bash
git clone https://github.com/Kunjal-Sugandh/tank-timing-ostalb.git
cd tank-timing-ostalb

# 1. Reference data (no registration needed)
bash scripts/download_reference.sh

# 2. Tankerkönig data (needs a free registration, see docs/data_structure.md)
bash scripts/download_tankerkoenig.sh 2024 05     # one month first; asks for the login from the email
python3 scripts/measure_month.py 2024 05          # size of one month, before downloading everything
bash scripts/download_tankerkoenig.sh all

# 3. Databricks (setup once: docs/databricks_setup.md)
bash scripts/upload_to_databricks.sh reference
bash scripts/upload_to_databricks.sh all          # or month by month: ... 2024 05
```

Then run the notebooks in Databricks in order: `02` → `03` → … → `10`, download the summary tables and draw the charts:

```bash
databricks fs cp -r --overwrite dbfs:/Volumes/workspace/tank_timing/raw/exports exports
python3 scripts/make_figures.py                   # writes reports/figures/*.png
```

To check the code without Databricks, `tests/run_local.py` runs every notebook on fake data with local PySpark.

## Project structure

```
├── notebooks/            Databricks notebooks, one per step (00_config is shared)
├── sql/                  Spark SQL queries for step 5
├── scripts/              download, measure and upload scripts (run on the laptop)
├── reference/            BW school holidays (in git) + sources
├── docs/                 data structure, Databricks setup, dashboard design, interview notes
├── reports/              findings.md and figures (made by scripts/make_figures.py)
├── exports/              summary CSVs for the charts and the dashboard (CC BY-NC-SA, like the source data)
├── tests/                fake data + local runner to test the notebooks
└── data/                 raw downloads (not in git)
```

## Limitations

- **Opening hours are ignored.** A closed station still "has" its last price, so night hours include stations nobody
  can use. Most analysis uses 6:00 – 21:00 for this reason.
- **The Autobahn flag is a name + street rule.** It finds 64 BW motorway stations; a few with unusual addresses
  (e.g. "Jagsttal-Ost") are still missed. Checked against the most expensive BW stations.
- **The BW border is simplified** (about 1 km precision), stations right at the border can be misclassified.
- **The route is approximated** by straight lines between 7 towns, not the real road.
- **Brent is only part of the cost.** Refinery margins, the CO2 levy and the euro also move pump prices.
- **School holidays:** only ~15 events in 3 years, and some other states share holiday dates with BW, which weakens
  the comparison.
- **The model is tested on one year** (2025) and only for stations on the route.
- **Licence:** the data may only be used non-commercially (CC BY-NC-SA 4.0).

---
Data: [Tankerkönig](https://creativecommons.tankerkoenig.de), historical price data licensed under
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Raw data is **not** stored in this repository.
Brent crude and EUR/USD: U.S. EIA and Federal Reserve via FRED ([DCOILBRENTEU](https://fred.stlouisfed.org/series/DCOILBRENTEU),
[DEXUSEU](https://fred.stlouisfed.org/series/DEXUSEU)). School holidays: KMK holiday calendars (see `reference/README.md`).
State borders: [deutschlandGeoJSON](https://github.com/isellsoap/deutschlandGeoJSON) (Unlicense).
