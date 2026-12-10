"""Step 3: measure one month of Tankerkoenig data on the laptop, before uploading anything.

Run from the project folder:
    python3 scripts/measure_month.py 2024 05

Prints the file sizes, row counts and number of stations, and estimates the size of all 36 months.
Only uses the Python standard library, so it works without installing anything.
"""
import csv
import gzip
import os
import sys

year, month = sys.argv[1], sys.argv[2]
base = "data/tankerkoenig-data"

# Prices: one file per day
price_dir = f"{base}/prices/{year}/{month}"
price_files = sorted(f for f in os.listdir(price_dir) if f.endswith(".csv.gz"))

total_bytes = 0      # gzipped size on disk
raw_bytes = 0        # unpacked CSV size
total_rows = 0
stations = set()
for name in price_files:
    path = f"{price_dir}/{name}"
    total_bytes += os.path.getsize(path)
    with gzip.open(path, "rt", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            raw_bytes += len(",".join(row.values())) + 1
            total_rows += 1
            stations.add(row["station_uuid"])

print(f"Columns: {reader.fieldnames}")
print(f"Price files in {year}-{month}: {len(price_files)}")
print(f"Size: {raw_bytes / 1e6:.0f} MB as CSV, {total_bytes / 1e6:.0f} MB gzipped, rows: {total_rows:,}, "
      f"stations with a price change: {len(stations):,}")
print(f"Per day: {raw_bytes / len(price_files) / 1e6:.1f} MB CSV, {total_rows / len(price_files):,.0f} rows")
print(f"Changes per station and day: {total_rows / len(price_files) / len(stations):.1f}")
print(f"Estimate for 36 months: {raw_bytes * 36 / 1e9:.1f} GB CSV, {total_bytes * 36 / 1e9:.1f} GB gzipped, "
      f"{total_rows * 36 / 1e6:.0f} million rows")

# Stations: one snapshot per day, look at the last one of the month
station_dir = f"{base}/stations/{year}/{month}"
last = sorted(os.listdir(station_dir))[-1]
with gzip.open(f"{station_dir}/{last}", "rt", newline="") as f:
    reader = csv.DictReader(f)
    rows = list(reader)
print(f"\nStations file {last}: {os.path.getsize(f'{station_dir}/{last}') / 1e6:.1f} MB gzipped, {len(rows):,} stations")
print(f"Columns: {reader.fieldnames}")
print("First row:", rows[0])
