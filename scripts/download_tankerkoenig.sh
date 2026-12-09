#!/usr/bin/env bash
# Step 3: download the Tankerkoenig prices and stations for 2023 - 2025.
#
# The full repository has every day since 2014 and is far too big to clone completely.
# So we use a "sparse checkout": git only downloads the folders we ask for.
#
# Before running:
#   1. You need the clone URL and access token from the Tankerkoenig registration email.
#   2. export TK_REPO_URL="<clone URL from the email>"
#
# Run from the project folder:   bash scripts/download_tankerkoenig.sh
set -euo pipefail

: "${TK_REPO_URL:?Please set TK_REPO_URL to the clone URL from the Tankerkoenig email}"
YEARS="2023 2024 2025"

mkdir -p data
cd data

if [ ! -d tankerkoenig-data ]; then
  # --filter=blob:none : do not download file contents until they are needed
  # --no-checkout      : do not unpack any files yet
  git clone --filter=blob:none --no-checkout "$TK_REPO_URL" tankerkoenig-data
fi

cd tankerkoenig-data
git sparse-checkout init --cone
FOLDERS=""
for y in $YEARS; do FOLDERS="$FOLDERS prices/$y stations/$y"; done
git sparse-checkout set $FOLDERS
git checkout   # now only the chosen years are downloaded

echo "Done. Size per folder:"
du -sh prices/* stations/*
