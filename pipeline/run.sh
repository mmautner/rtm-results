#!/usr/bin/env bash
# Rebuild everything the site needs from data/raw/: precinct shapes + results -> maps, GeoJSON, page data (build/).
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -x pipeline/.venv/bin/python ]]; then
  python3 -m venv pipeline/.venv
  pipeline/.venv/bin/pip install -q -r pipeline/requirements.txt
fi
pipeline/.venv/bin/python -I -W ignore pipeline/assemble.py
pipeline/.venv/bin/python -I -W ignore pipeline/render.py
