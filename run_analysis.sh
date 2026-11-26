#!/usr/bin/env bash
# Rebuild the derived datasets (requires the retrieved texts in data/raw) and all statistics.
set -euo pipefail
cd "$(dirname "$0")"
if [ -f data/raw/pairs_ft.json ]; then
  python src/build_features.py --raw data/raw --derived data/derived
fi
python src/analyse.py --derived data/derived --validation data/validation --out results
