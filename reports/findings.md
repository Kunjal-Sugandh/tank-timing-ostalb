# Findings

_Filled in after running the notebooks on the real data. One section per step, with the key numbers and charts._

## Data (step 1 – 4)

**Loading (step 3, notebook `03_load`):** 1,096 daily price files (2023 – 2025) became one Delta table
`prices_raw` with **439,720,427 price changes**, partitioned by month.

| Format | Size | Files |
|---|---|---|
| CSV (unpacked, estimated from May 2024 x 36) | about 38 GB | 1,096 |
| CSV.gz in the Databricks Volume | 10.7 GB | 1,096 |
| **Delta table** `prices_raw` | **1.96 GB** | 38 |

Delta (Parquet, columnar + compressed) is about **19x smaller than the CSV** and 5.5x smaller than the gzipped files,
and 1,096 small files became 38 larger ones. Later queries only read the columns and months they need.
## Price patterns (step 5)
## Aalen – Ulm route (step 6)
## School holidays (step 7)
## Rockets and feathers (step 8)
## Cheapest hour model (step 9)
