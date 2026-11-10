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
shopt -s nullglob
for z in *.zip; do
  unzip -o -q "$z" && rm "$z"
done
# Kaggle CLI 2.x can extract into a subfolder named after the competition.
# Flatten it so every environment reads the CSVs from data/raw directly,
# the same layout as the Kaggle notebook mount.
if [ -d nfl-big-data-bowl-2027 ]; then
  mv nfl-big-data-bowl-2027/*.csv . && rmdir nfl-big-data-bowl-2027
fi
ls -lh
