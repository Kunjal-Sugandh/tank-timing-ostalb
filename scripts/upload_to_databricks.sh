#!/usr/bin/env bash
# Upload local files to the Databricks Volume /Volumes/workspace/tank_timing/raw/
#
#   bash scripts/upload_to_databricks.sh reference     # step 2: Brent, EUR/USD, holidays, state borders
#   bash scripts/upload_to_databricks.sh 2024 05       # step 3: one month of prices + stations
#   bash scripts/upload_to_databricks.sh all           # step 3: all of 2023 - 2025, month by month
#
# Needs the Databricks CLI, logged in once with:  databricks auth login --host <your workspace URL>
#
# Price files are gzipped before upload: about 4-5x smaller, and Spark reads .csv.gz directly.
set -euo pipefail

VOLUME="dbfs:/Volumes/workspace/tank_timing/raw"
SRC="data/tankerkoenig-data"
GZ="data/upload"

upload_month () {
  local y=$1 m=$2
  for kind in prices stations; do
    mkdir -p "$GZ/$kind/$y/$m"
    for f in "$SRC/$kind/$y/$m"/*.csv; do
      out="$GZ/$kind/$y/$m/$(basename "$f").gz"
      [ -f "$out" ] || gzip -c "$f" > "$out"      # gzip once, skip if already done
    done
  done
  # Stations: only the last snapshot of each month is needed (stations rarely change)
  last=$(ls "$GZ/stations/$y/$m" | sort | tail -1)
  databricks fs cp --overwrite "$GZ/stations/$y/$m/$last" "$VOLUME/stations/$y/$m/$last"
  databricks fs cp -r --overwrite "$GZ/prices/$y/$m" "$VOLUME/prices/$y/$m"
  echo "uploaded $y-$m"
}

case "${1:-}" in
  reference)
    databricks fs cp -r --overwrite data/reference "$VOLUME/reference"
    ;;
  all)
    for y in 2023 2024 2025; do
      for m in 01 02 03 04 05 06 07 08 09 10 11 12; do upload_month $y $m; done
    done
    ;;
  [0-9][0-9][0-9][0-9])
    upload_month "$1" "$2"
    ;;
  *)
    echo "usage: $0 reference | all | <year> <month>"; exit 1
    ;;
esac
