#!/usr/bin/env bash
# get_data.sh — download the competition data into data/raw.
#
# Needs a Kaggle API token in ~/.kaggle/kaggle.json (or KAGGLE_USERNAME and
# KAGGLE_KEY in the environment) and the competition rules accepted on Kaggle.
# Never commit the token or the data. Both are gitignored.

set -euo pipefail

cd "$(dirname "$0")/.."
mkdir -p data/raw
uv run kaggle competitions download -c nfl-big-data-bowl-2027 -p data/raw
cd data/raw
for z in *.zip; do
  unzip -o -q "$z" && rm "$z"
done
ls -lh
