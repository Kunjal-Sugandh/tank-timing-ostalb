# The Tankerkönig data, in plain English

Source: [Tankerkönig](https://creativecommons.tankerkoenig.de). Since 2013 every German petrol station must report
every price change to the **Markttransparenzstelle für Kraftstoffe (MTS-K)** of the Bundeskartellamt within minutes.
Tankerkönig collects these reports and publishes the history as CSV files in a git repository
(`data.tankerkoenig.de/tankerkoenig-organization/tankerkoenig-data`, about 25 GB packed, over 100 GB unpacked,
every day since 2014). Single files can also be downloaded directly, which is what `scripts/download_tankerkoenig.sh` does.

**Access (December 2026):** the historical data is only given to **registered, verified users** who accept the
terms: register at [onboarding.tankerkoenig.de](https://onboarding.tankerkoenig.de). After a manual check (about one
day for me) you get a personal user name and password for the repository by email. They must not be shared, so the
scripts read them from environment variables and they never go into git.

**Licence:** the historical data is **CC BY-NC-SA 4.0**:
- **BY** – name Tankerkönig as the source (README footer + dashboard).
- **NC** – non-commercial only. A student portfolio is fine; selling results is not.
- **SA** – anything I publish that is *derived from the data* (e.g. exported summary tables for Tableau Public)
  must use the same licence. My code can still have its own licence.

## Two kinds of files

```
tankerkoenig-data/
├── prices/
│   └── 2023/
│       └── 01/
│           ├── 2023-01-01-prices.csv      one file per day
│           ├── 2023-01-02-prices.csv
│           └── ...
└── stations/
    └── 2023/
        └── 01/
            ├── 2023-01-01-stations.csv    one snapshot of all stations per day
            └── ...
```

### Prices: one row per price *change*

_Column names from the Tankerkönig documentation and earlier projects using the data; `scripts/measure_month.py`
prints the real header, check it matches before step 3._

| column | meaning |
|---|---|
| `date` | time of the change, with time zone, e.g. `2023-01-01 06:30:12+01` |
| `station_uuid` | id of the station (joins to `uuid` in the stations file) |
| `diesel`, `e5`, `e10` | price in **euros per litre**, e.g. `1.789`. `0` or negative = no valid price |
| `dieselchange`, `e5change`, `e10change` | 0 = unchanged, 1 = changed, 2 = removed, 3 = new |

Important: the file does **not** have one row per station per hour. A station only appears when one of its prices
changes. To know "the price at 07:00" I need the **last change before 07:00** (a window function, step 3).
A row always contains all three fuel prices, even if only one of them changed (see the `*change` columns).

### Stations: master data

| column | meaning |
|---|---|
| `uuid` | station id |
| `name`, `brand` | e.g. "ARAL Aalen", "ARAL" |
| `street`, `house_number`, `post_code`, `city` | address |
| `latitude`, `longitude` | location → needed for "Aalen vs. rest of BW" and the route |
| `first_active` | first time the station reported a price |
| `openingtimes_json` | opening hours as JSON |

There is **no column for the federal state** and **no Autobahn flag**. I will derive them:
- **Baden-Württemberg**: from the post code / coordinates (step 3).
- **Autobahn station**: from the name/brand (e.g. "BAB", "Autohof", Tank & Rast / "Serways") and checked on a map (step 4).

## How big is it?

| | estimate (before downloading) | measured (step 1, one month) |
|---|---|---|
| stations reporting | about 15,000 | _to fill_ |
| price changes per day | about 300,000 – 500,000 rows | _to fill_ |
| one daily prices CSV | about 20 – 40 MB (about 5 – 8 MB gzipped) | _to fill_ |
| one year of prices | about 7 – 15 GB, 110 – 180 million rows | _× 12 from one month_ |
| **2023 – 2025** | **about 20 – 45 GB, 350 – 550 million rows** | _× 36 from one month_ |
| one stations CSV | about 3 – 5 MB | _to fill_ |

_The estimate column is my guess from the number of stations and how often prices change (several times a day per
station). It gets replaced with real numbers in step 1._

## What this means for the project

- **Too big for pandas on a laptop**, a good size for Spark: hundreds of millions of rows, many files.
- **Many small files → partitions.** Spark reads each CSV as at least one partition. 1,096 daily files
  means about 1,096 input tasks. Saving as **Delta partitioned by month** lets later queries read only the months they need (by day would mean
  1,096 tiny folders: the small-files problem).
- **Stations are small, prices are big** → the stations table will be **broadcast** in the join (step 3).
- **Databricks Free Edition** can only reach a short list of trusted internet domains, so I download the files on my
  laptop (only the 2023 – 2025 files, gzipped while downloading) and upload them to a Unity Catalog **Volume**. Free Edition also has daily fair-use limits, so I load and check
  **month by month** instead of 36 months in one job.
- Since the stations file is a daily snapshot, I only upload the **last snapshot of each month** (36 files) and keep
  the latest row per station. The 36 snapshots also show stations opening and closing (churn).
