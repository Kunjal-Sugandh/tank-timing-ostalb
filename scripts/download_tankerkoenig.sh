#!/usr/bin/env bash
# Step 3: download the Tankerkoenig prices and stations for 2023 - 2025, one file per day.
#
# The full git repository is about 25 GB (over 100 GB unpacked, every day since 2014), so instead of cloning it
# we download only the files we need through Tankerkoenig's direct file links, and gzip them right away
# (about 4-5x smaller on disk, and Spark reads .csv.gz directly).
#
# The script asks for your personal Tankerkoenig login (from the email) when it starts.
# The password is only kept in memory while the script runs, never written to a file.
# (You can also set TK_USER and TK_PASS as environment variables before running it.)
#
# Run from the project folder:
#   bash scripts/download_tankerkoenig.sh 2024 05     # one month (test first!)
#   bash scripts/download_tankerkoenig.sh all         # 2023 - 2025, takes a few hours, can be restarted
set -euo pipefail

if [ -z "${TK_USER:-}" ]; then
  read -r -p "Tankerkoenig Benutzername: " TK_USER
fi
if [ -z "${TK_PASS:-}" ]; then
  read -r -s -p "Tankerkoenig Passwort (paste, then Enter; nothing is shown): " TK_PASS
  echo
fi
# The password has the form xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx. If more text was pasted by accident
# (e.g. the whole line from the email), keep only that part.
TK_PASS=$(printf '%s' "$TK_PASS" | grep -oE '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}' | head -1 || true)
if [ -z "$TK_PASS" ]; then
  echo "Could not find the password in what you pasted. Copy only the Passwort from the email and try again."
  exit 1
fi

# Quick login test with one small file before downloading a whole month
if ! curl -sSf -o /dev/null -u "$TK_USER:$TK_PASS" \
     "https://data.tankerkoenig.de/tankerkoenig-organization/tankerkoenig-data/raw/branch/master/stations/2025/11/2025-11-09-stations.csv"; then
  echo "Login failed: check the Benutzername and Passwort from the email."
  exit 1
fi
echo "Login OK"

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
    echo "  $path"                                # show progress, one line per file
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
