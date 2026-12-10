"""Recompute a ranking without fit.py's percentile function, as a second check
of the website's arithmetic. Uses pandas rank(pct=True): with method="max",
the rank of x divided by n is the share of counties at or below x.

Usage: python scripts/check_ranking.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fit  # noqa: E402

counties, temps, _ = fit.load()
weights = {"rent": 0, "jobs": 5, "weather": 2, "edu": 3, "culture": 4, "family": 1}
lo, hi, family = 50, 70, "05007"

df = counties.copy()
t = temps.set_index("GEOID")[[f"tavg_{m:02d}" for m in range(1, 13)]]
df["comfy_months"] = df["GEOID"].map(((t >= lo) & (t <= hi)).sum(axis=1))
home = df.loc[df["GEOID"] == family, ["lat", "lon"]].iloc[0]
la, lo_, hl, hlo = map(np.radians, (df["lat"], df["lon"], home["lat"], home["lon"]))
df["family_miles"] = 2 * 3958.8 * np.arcsin(np.sqrt(np.sin((la - hl) / 2) ** 2 +
                                                     np.cos(la) * np.cos(hl) * np.sin((lo_ - hlo) / 2) ** 2))
used = [k for k, w in weights.items() if w > 0]
cols = [fit.FACTORS[k]["column"] for k in used]
r = df.dropna(subset=cols).copy()
print(f"ranked counties: {len(r)}")
r["fit_check"] = 0.0
for k in used:
    c = fit.FACTORS[k]["column"]
    asc = fit.FACTORS[k]["better"] == "higher"
    r["s_" + k] = 100 * r[c].rank(method="max", pct=True, ascending=asc)
    r["fit_check"] += weights[k] * r["s_" + k]
r["fit_check"] /= sum(weights[k] for k in used)

site, _ = fit.score(fit.build_table(counties, temps, lo, hi, family), weights)
m = site.merge(r[["GEOID", "fit_check"]], on="GEOID")
print(f"largest difference between the two methods: {np.abs(m['fit'] - m['fit_check']).max():.10f}")
print(m[["us_rank", "label", "fit", "fit_check"]].head(5).round(2).to_string(index=False))
