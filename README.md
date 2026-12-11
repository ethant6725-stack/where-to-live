# The Relocation Terminal: where should a finance graduate live?

**Live site:** https://ethant6725-stack-where-to-live-app-oeujky.streamlit.app/

A Streamlit website for the FINN 43203 (Financial Data Analytics I) capstone. A visitor opens an "account"
(family's county, comfortable temperatures, expected salary) and allocates $100 across seven factors, in $5
steps; each factor's dollars are its weight. An optional six-question risk profile suggests an allocation the
visitor can edit. Every US county then gets a fit score from 0 to 100. The site ranks the counties, plots fit
against rent, maps them, compares any two head to head, checks rent against the visitor's salary, flags
counties over budget and rents running hot or cooling, and explains its method on a "How this works" tab.

## The seven factors

| Factor | What it measures | Better when | Source and date |
|---|---|---|---|
| Rent | typical monthly rent, September 2026 | lower | Zillow Observed Rent Index, county file |
| Local rent burden | a year of rent as a percent of the county's median household income | lower | Zillow rent (Sep 2026) / USDA ERS median household income (2022) |
| Job outlook | change in employed residents, 2018 to 2023 (%) | higher | USDA Economic Research Service (BLS LAUS) |
| Comfortable weather | months whose 2015-2024 average temperature is in the visitor's range | more months | NOAA nClimDiv county temperatures (Dec 2026 file) |
| Education | adults 25-44 with some education after high school (%) | higher | County Health Rankings & Roadmaps, 2025 |
| Culture | arts, entertainment, and recreation businesses per 10,000 residents | higher | Census County Business Patterns 2023, Census population estimates 2024 |
| Family | straight-line miles to the visitor's family's county | closer | Census 2025 county gazetteer |

## Fit score

Counties missing a value for any factor with a weight above 0 are left out. On each factor, a county's score
is the percent of remaining counties whose value is as bad as or worse than its own (the best scores 100).
The fit score is the dollar-weighted average of those scores: the sum of (dollars on a factor x its score)
divided by the dollars invested. The risk-profile quiz awards points per answer and converts them to dollars in
proportion, in $5 steps, with largest-remainder rounding so the total is exactly $100. Visitors can rebalance
the dollars at any time. Rent change from September 2025 to September 2026 is shown as information, not scored.

## Files

- `app.py`: the website. `fit.py`: factors, percentile scores, and the fit score.
- `data_clean/site_*.csv`, `data_clean/site_counties.geojson`: the data the site reads.
- `scripts/build_site_data.py`: rebuilds those files from the raw downloads (kept out of this repository) and
  writes `output/cleaning_log.md` and `output/memo_site_data.md`.
- `scripts/check_fit.py`, `scripts/check_ranking.py`: checks of the arithmetic against the course's worked
  example (Benton County, AR, fit 63.5, rank 205 of 1,358) and against an independent recomputation.

## Run it

```
pip install -r requirements.txt
streamlit run app.py
```
