# What predicts the RTM vote

Precinct results joined to Census data, the Governor race and distance to rail, to test which places voted yes.

## Data

`precincts.csv` has one row per precinct with any RTM votes (2,797 precincts). The scripts use the 2,242 precincts with at least 100 RTM votes and Census values, about 2.14 million votes.

| Column | Meaning |
|---|---|
| `county`, `id`, `city` | County, the county's precinct ID, city (blank if unincorporated) |
| `yes`, `no` | RTM votes, semi-official counts as of November 23, 2026 |
| `reg`, `ballots` | Registered voters and ballots cast, where the county reports them |
| `gov_d`, `gov_r` | Becerra and Hilton votes for Governor (Alameda's from its certified Statement of Vote; blank in 43 small Alameda precincts it suppresses for voter privacy) |
| `pop`, `sqmi`, `density` | Population (ACS), land area, people per square mile |
| `income` | Median household income: tract medians, population-weighted (ACS top-codes at $250k) |
| `transit_share`, `walk_share`, `wfh_share` | Share of workers who commute by transit, walk, or work from home |
| `zerocar` | Share of households with no vehicle |
| `ba_plus` | Share of adults 25+ with a bachelor's degree or higher |
| `rail_mi`, `rail_name`, `rail_net` | Miles to the nearest BART or Caltrain station, its name and network |

Census values are ACS 2019–23 5-year estimates by tract, allocated to precincts by land area. Distance to rail is measured from a point inside each precinct.

## Scripts

Run from the repo root with the pipeline's Python (`pipeline/run.sh` creates it):

```sh
pipeline/.venv/bin/python -I analysis/check_transit_fifths.py
```

- `check_transit_fifths.py`: yes share and net votes by fifths of transit commute share, for all five counties, without San Francisco, and within each county.
- `check_becerra_gap.py`: how far RTM ran behind Becerra, by thirds of transit commute share, overall, without San Francisco, within each county, and among precincts with similar Becerra shares. Also gives a floor on Becerra voters who did not vote yes.
- `check_rich_towns.py`: how wealthy cities did against what their income, transit commuting, county and Becerra share predict, and whether distance to rail adds anything.
- `explore.py`: the full exploratory run (regressions, county breakdowns, partisanship, outliers, turnout).
- `common.py`: loading and shared helpers. Groups like "fifths" hold equal numbers of RTM votes, not equal numbers of precincts. Regressions are weighted by RTM votes, and coefficients are points of yes share per standard deviation of each predictor.

## Rebuilding `precincts.csv`

```sh
pipeline/run.sh                                         # builds build/region.pkl from data/raw/
analysis/fetch_census.sh                                # about 280 MB of Census files into analysis/census/ (not committed)
pipeline/.venv/bin/python -I analysis/join_covariates.py
```

## Limits

- These are patterns across places, not how individuals voted.
- Commute share measures use, not service quality, and the 2019–23 survey years include the pandemic.
- Santa Clara's precinct shapes are reconstructed (see the main README), so its Census values are noisier.
- Counts are semi-official until certification on December 3, 2026.
