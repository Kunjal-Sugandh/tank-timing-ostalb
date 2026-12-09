#!/usr/bin/env bash
# Step 2: download the small reference files into data/reference/.
# Run from the project folder:   bash scripts/download_reference.sh
set -euo pipefail

mkdir -p data/reference
cd data/reference

# Brent crude, daily, US dollars per barrel (FRED series DCOILBRENTEU, source: EIA)
curl -sSL -o brent_daily.csv "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILBRENTEU&cosd=2022-12-01&coed=2025-12-31"

# Euro exchange rate, daily, US dollars per 1 euro (FRED series DEXUSEU)
curl -sSL -o eurusd_daily.csv "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXUSEU&cosd=2022-12-01&coed=2025-12-31"

# Borders of the German states as GeoJSON (medium detail, Unlicense), used to find stations in Baden-Wuerttemberg
curl -sSL -o german_states.geo.json "https://raw.githubusercontent.com/isellsoap/deutschlandGeoJSON/main/2_bundeslaender/3_mittel.geo.json"

# School holidays are small enough to live in git (reference/), copy them next to the others
cp ../../reference/bw_school_holidays.csv .

echo "Downloaded:"
wc -l *.csv
ls -lh
