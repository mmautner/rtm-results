#!/usr/bin/env bash
# Download the Census inputs join_covariates.py needs into analysis/census/ (about 280 MB; not committed).
# ACS 2019-23 5-year table-based summary file, all geographies, one file per table; 2023 cartographic tract boundaries.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p census/tracts
base=https://www2.census.gov/programs-surveys/acs/summary_file/2023/table-based-SF/data/5YRData
# B19013 median household income, B01003 population, B08301 means of transportation to work,
# B25044 tenure by vehicles available, B15003 educational attainment
for t in b19013 b01003 b08301 b25044 b15003; do
  [[ -s census/acsdt5y2023-$t.dat ]] || curl -fL -o census/acsdt5y2023-$t.dat "$base/acsdt5y2023-$t.dat"
done
if [[ ! -s census/tracts/cb_2023_06_tract_500k.shp ]]; then
  curl -fL -o census/tracts.zip https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_06_tract_500k.zip
  unzip -o -q census/tracts.zip -d census/tracts && rm census/tracts.zip
fi
