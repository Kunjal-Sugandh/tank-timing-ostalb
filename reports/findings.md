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

**Cleaning (step 4, notebook `04_clean`):** each row holds up to two fuels, so the 439.7M rows became
about 663M single fuel prices (E10 + Diesel). Results from the `data_quality` table:

| Check | E10 | Diesel |
|---|---|---|
| Prices OK (1.00 – 3.00 EUR) | 323,991,493 | 338,975,735 |
| Prices above 3.00 EUR (removed) | 210 | 321 |
| Prices zero or negative (removed) | 266 | 590 |
| Short spikes removed (jump of more than 30 cents that goes back within 2 h) | 2,115 | 3,732 |
| Gaps longer than 72 h without a price (station closed or not reporting) | 83,687 | 108,747 |

- Duplicate rows removed: 649 (both fuels).
- Price changes from stations missing in the station lists: 59,680 (0.01 %), dropped by the join.
- **Clean price changes: 662,960,732.** Only about 7,200 rows (0.001 %) were removed as invalid: the data is very clean.
- **Hourly price table:** 161,889,626 rows (price at hh:30 for every BW station, plus a 10 % sample of the other states).
  Gaps over 72 h are not filled, so a closed station does not show an old price.

## Price patterns (step 5)
## Aalen – Ulm route (step 6)
## School holidays (step 7)
## Rockets and feathers (step 8)
## Cheapest hour model (step 9)
