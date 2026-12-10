"""Scoring logic for the website: factors, percentile scores, fit score.

Kept apart from app.py so the arithmetic can be checked on its own
(see scripts/check_fit.py).
"""
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data_clean"

# One entry per factor. "better" is the direction: higher, lower.
FACTORS = {
    "rent": dict(name="Rent", column="rent", better="lower", unit="dollars a month",
                 measures="Typical monthly rent, September 2026",
                 source="Zillow Observed Rent Index (ZORI), county file, smoothed, all homes plus multifamily",
                 date="September 2026"),
    "jobs": dict(name="Job outlook", column="job_growth", better="higher", unit="percent",
                 measures="Change in the number of employed residents, 2018 to 2023",
                 source="USDA Economic Research Service, county unemployment and median household income file "
                        "(from BLS Local Area Unemployment Statistics)",
                 date="2018 and 2023 annual averages"),
    "weather": dict(name="Comfortable weather", column="comfy_months", better="higher", unit="months a year",
                    measures="Months a year whose average temperature, 2015 to 2024, falls in your comfortable range",
                    source="NOAA National Centers for Environmental Information, nClimDiv county average "
                           "temperature file (climdiv-tmpccy, version of 7 December 2026)",
                    date="monthly averages, 2015 to 2024"),
    "edu": dict(name="Education", column="some_college", better="higher", unit="percent",
                measures="Share of adults aged 25 to 44 with some education after high school",
                source="County Health Rankings & Roadmaps, 2025 analytic data (measure: Some College, "
                       "from the American Community Survey 2019-2023)",
                date="2025 release"),
    "culture": dict(name="Culture", column="arts_per_10k", better="higher", unit="per 10,000 residents",
                    measures="Arts, entertainment, and recreation businesses (NAICS 71) per 10,000 residents",
                    source="Census Bureau County Business Patterns 2023, divided by Census Bureau population "
                           "estimates for July 2024",
                    date="2023 businesses, 2024 population"),
    "family": dict(name="Family", column="family_miles", better="lower", unit="miles",
                   measures="Straight-line miles between the center of a county and the center of your "
                            "family's county",
                   source="Census Bureau 2025 county gazetteer (county center points)",
                   date="2025"),
}
ORDER = ["rent", "jobs", "weather", "edu", "culture", "family"]

# Fixed color per factor (dark-mode categorical palette, validated adjacent order).
COLORS = {"rent": "#338ced", "jobs": "#e76624", "weather": "#00a888", "edu": "#d28e05",
          "culture": "#e24d8b", "family": "#0aac23"}

EARTH_MILES = 3958.8


def load():
    counties = pd.read_csv(DATA / "site_counties.csv", dtype={"GEOID": str, "Metro_2023": str})
    temps = pd.read_csv(DATA / "site_temps.csv", dtype={"GEOID": str})
    rent_hist = pd.read_csv(DATA / "site_rent_history.csv", dtype={"GEOID": str})
    return counties, temps, rent_hist


def miles_from(df, geoid):
    """Great-circle miles from the center of county `geoid` to every county center."""
    home = df.loc[df["GEOID"] == geoid].iloc[0]
    lat1, lon1 = np.radians(home["lat"]), np.radians(home["lon"])
    lat2, lon2 = np.radians(df["lat"].to_numpy()), np.radians(df["lon"].to_numpy())
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_MILES * np.arcsin(np.sqrt(a))


def comfy_months(temps, lo, hi):
    """Number of calendar months whose 2015-2024 mean temperature is within [lo, hi]."""
    t = temps[[f"tavg_{m:02d}" for m in range(1, 13)]]
    out = temps[["GEOID"]].copy()
    out["comfy_months"] = ((t >= lo) & (t <= hi)).sum(axis=1)
    return out


def build_table(counties, temps, lo, hi, family_geoid=None):
    """County table with one column per factor, for this visitor's settings."""
    df = counties.merge(comfy_months(temps, lo, hi), on="GEOID", how="left", validate="one_to_one")
    df["family_miles"] = miles_from(df, family_geoid) if family_geoid else np.nan
    return df


def percentile(values, better):
    """Score 0-100: the share of counties whose value is as bad as or worse than this one.
    The best county scores 100. Ties share a score."""
    v = values.to_numpy(dtype=float)
    s = np.sort(v)
    n = len(v)
    if better == "higher":
        worse_or_equal = np.searchsorted(s, v, side="right")          # count <= v
    else:
        worse_or_equal = n - np.searchsorted(s, v, side="left")      # count >= v
    return pd.Series(100.0 * worse_or_equal / n, index=values.index)


def score(df, weights):
    """Rank counties. `weights` maps factor key -> weight (>= 0); a weight of 0
    leaves the factor out. Returns (ranked, unranked): ranked has one score
    column per factor (score_<key>), one points column per factor (pts_<key>,
    what that factor adds to the fit score), fit, and us_rank."""
    used = [k for k in ORDER if weights.get(k, 0) > 0]
    cols = [FACTORS[k]["column"] for k in used]
    complete = df[cols].notna().all(axis=1)
    ranked = df[complete].copy()
    unranked = df[~complete].copy()
    total = sum(weights[k] for k in used)
    ranked["fit"] = 0.0
    for k in used:
        ranked[f"score_{k}"] = percentile(ranked[FACTORS[k]["column"]], FACTORS[k]["better"])
        ranked[f"pts_{k}"] = weights[k] * ranked[f"score_{k}"] / total
        ranked["fit"] += ranked[f"pts_{k}"]
    ranked = ranked.sort_values(["fit", "label"], ascending=[False, True]).reset_index(drop=True)
    ranked["us_rank"] = ranked["fit"].rank(method="min", ascending=False).astype(int)
    return ranked, unranked


def weights_from_order(order):
    """Quiz order (best first) -> weights N, N-1, ..., 1."""
    n = len(order)
    return {k: n - i for i, k in enumerate(order)}
