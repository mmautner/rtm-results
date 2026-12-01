# RTM results

How the five Bay Area counties voted on the November 3, 2026 Regional Transit Measure (Measure RTM), precinct by precinct. Served at [maxmautner.com/rtm-results/](https://maxmautner.com/rtm-results/).

## Data

Everything the site is built from is in `data/raw/`:

| County | Results | Precinct shapes |
|---|---|---|
| San Mateo | `smc/52_ElectionResults_SF_11-23.csv`: Assessor-County Clerk-Recorder precinct results (Nov 23) | `smc/JURISDICTIONAL_BOUNDARIES_GEOJSON.json` (county GIS) merged by `smc/cons_all.json`, the county's November 2026 consolidation list |
| San Francisco | `sf/sov_20261123.xlsx`: Statement of Vote from `https://www.sfelections.gov/results/20261103/data/<YYYYMMDD>/sov.xlsx` | `swdb/mprec_075_p26_v01.geojson` (Statewide Database, June 2026; same 2022 lines) |
| Alameda | `ac/electionResults.json`: `https://electionmaps.alamedacountyca.gov/json/electionResults.json` (race 131) | `ac/prec.geojson`: the Registrar's `Consolidated_Precincts_20261103` ArcGIS layer |
| Contra Costa | `cc/cc_ALL.json`, `cc/cc_summary.json`: Clarity election 127405, `json/ALL.json` and `json/en/summary.json` | `cc/p0.geojson`, `cc/p1000.geojson`: the Elections Division's `Precinct_Boundary` ArcGIS layer |
| Santa Clara | `scc/detail.xml`: Clarity precinct detail XML (downloaded by hand; the county site blocks scripts) | `swdb/mprec_085_p26_v01.geojson` base precincts, regrouped (see below) |

Also: `ac/sov_certified.xlsx` (Alameda's certified Statement of Vote, every contest by precinct; the analysis reads its Governor race, since the results-map feed has only RTM and one House race), `tiger/` (Census TIGER 2024 places and water, cartographic county outlines), `swdb/c085_*` (Santa Clara June 2026 registration by base precinct, and base precinct to city).

### Santa Clara precinct shapes are approximate

Santa Clara reports 708 consolidated precincts but doesn't publish which base precincts make up each one. `pipeline/assemble.py` rebuilds them: each starts from the base precinct whose ID it carries and adds neighboring base precincts in the same city until its June 2026 registration matches the precinct's November registered-voter count. About half land within 10% of their real registration. Vote totals are exact. If the consolidation list turns up, replace that step with a lookup.

## Analysis

`analysis/` joins Census commuting, income and education data, the Governor race and distance to rail onto the precincts, and tests what predicted the vote. See `analysis/README.md`.

## Rebuilding

```sh
pipeline/run.sh            # data/raw -> build/: region.pkl, map PNGs, GeoJSON, pagedata.json (creates pipeline/.venv)
python3 build_site.py      # build/ + site/ -> dist/rtm-results/
python3 build_site.py --dev   # also writes a local copy of maxmautner.com's stylesheet from ../maxmautner/_site
```

To refresh results (counties certify by December 3, 2026): replace the county's file in `data/raw/`, update `counts_as_of` (and `certified`, `updated`) in `site/config.json`, then rebuild. If San Francisco's file name changes, update the path in `pipeline/assemble.py`. The pipeline prints each county's totals; check them against the county's own summary.

## Site

`build_site.py` writes an index (interactive MapLibre map on OpenFreeMap tiles, county table, regional and county maps, sortable city table) and a methodology page. It uses the same header, Google Analytics tag and stylesheet as maxmautner.com. `site/static/analytics.js` sends events prefixed `rtm_`.

`./deploy.sh` builds, renders the 1200×630 preview image (`site/og/make_og.py`), and uploads changed files to `s3://maxmautner.com/rtm-results/`, then invalidates that path on CloudFront. It never deletes anything. `./deploy.sh --dry-run` shows what would upload. The blog's `s3_website.yml` must list `^rtm-results/` under `ignore_on_server`, or a blog deploy will delete this prefix.
