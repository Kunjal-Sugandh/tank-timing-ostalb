#!/usr/bin/env bash
# Step 3: download the Tankerkoenig prices and stations for 2023 - 2025, one file per day.
#
# The full git repository is about 25 GB (over 100 GB unpacked, every day since 2014), so instead of cloning it
# we download only the files we need through Tankerkoenig's direct file links, and gzip them right away
# (about 4-5x smaller on disk, and Spark reads .csv.gz directly).
#
# Before running, put your personal login from the Tankerkoenig email in two environment variables.
# They are personal: never write them into a file in this repo.
#   export TK_USER="<Benutzername from the email>"
#   read -s TK_PASS && export TK_PASS        # paste the password, press Enter (nothing is shown)
#
# Run from the project folder:
#   bash scripts/download_tankerkoenig.sh 2024 05     # one month (test first!)
#   bash scripts/download_tankerkoenig.sh all         # 2023 - 2025, takes a few hours, can be restarted
set -euo pipefail

: "${TK_USER:?Please export TK_USER (see the top of this script)}"
: "${TK_PASS:?Please export TK_PASS (see the top of this script)}"

BASE="https://data.tankerkoenig.de/tankerkoenig-organization/tankerkoenig-data/raw/branch/master"
OUT="data/tankerkoenig-data"

download_file () {
  local path=$1                                   # e.g. prices/2024/05/2024-05-01-prices.csv
  local target="$OUT/$path.gz"
  [ -s "$target" ] && return 0                    # already downloaded -> skip (so you can restart)
  mkdir -p "$(dirname "$target")"
  # -f: fail on 404, -u: login, --retry: try again on network hiccups. Write to .tmp first, rename when complete.
  if curl -sSf --retry 3 -u "$TK_USER:$TK_PASS" "$BASE/$path" | gzip > "$target.tmp"; then
    mv "$target.tmp" "$target"
  else
    rm -f "$target.tmp"
    echo "  ! missing: $path"
  fi
}

download_month () {
  local y=$1 m=$2
  local days
  days=$(python3 -c "import calendar; print(calendar.monthrange($y, int('$m'))[1])")
  for d in $(seq -w 1 "$days"); do
    download_file "prices/$y/$m/$y-$m-$d-prices.csv"
  done
  # Stations: only the last snapshot of the month is needed (stations rarely change)
  download_file "stations/$y/$m/$y-$m-$days-stations.csv"
  echo "$y-$m done: $(du -sh "$OUT/prices/$y/$m" | cut -f1)"
}

case "${1:-}" in
  all)
    for y in 2023 2024 2025; do
      for m in 01 02 03 04 05 06 07 08 09 10 11 12; do download_month $y $m; done
    done
    ;;
  [0-9][0-9][0-9][0-9])
    download_month "$1" "$2"
    ;;
  *)
    echo "usage: $0 all | <year> <month>"; exit 1
    ;;
esac
echo "Total: $(du -sh "$OUT" | cut -f1)"
