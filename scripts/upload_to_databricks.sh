#!/usr/bin/env bash
# Upload local files to the Databricks Volume /Volumes/workspace/tank_timing/raw/
#
#   bash scripts/upload_to_databricks.sh reference     # step 2: Brent, EUR/USD, holidays, state borders
#   bash scripts/upload_to_databricks.sh 2024 05       # step 3: one month of prices + stations
#   bash scripts/upload_to_databricks.sh all           # step 3: all of 2023 - 2025, month by month
#
# Needs the Databricks CLI, logged in once with:  databricks auth login --host <your workspace URL>
#
# The files are already gzipped by download_tankerkoenig.sh: Spark reads .csv.gz directly.
set -euo pipefail

VOLUME="dbfs:/Volumes/workspace/tank_timing/raw"
SRC="data/tankerkoenig-data"

upload_month () {
  local y=$1 m=$2
  databricks fs cp -r --overwrite "$SRC/stations/$y/$m" "$VOLUME/stations/$y/$m"
  databricks fs cp -r --overwrite "$SRC/prices/$y/$m" "$VOLUME/prices/$y/$m"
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
