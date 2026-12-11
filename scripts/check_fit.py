"""Check the website's fit score against the worked example in the capstone
slides: rent, job outlook and education, weights 3, 2, 1. The slides give
Benton County, AR rent 41.3, jobs 97.5, education 62.2, fit 63.5, rank 205,
and Pulaski County, AR fit 70.6, rank 67, out of 1,358 counties; with weights
2, 3, 1 Benton ranks 60 and Pulaski 158.

Usage: python scripts/check_fit.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fit  # noqa: E402

counties, temps, _ = fit.load()
df = fit.build_table(counties, temps, 55, 75)
# The site weights are dollars out of $100; $30/$20/$10 is the same 3:2:1 ratio and must give the same result.
for w in ({"rent": 3, "jobs": 2, "edu": 1}, {"rent": 30, "jobs": 20, "edu": 10}, {"rent": 2, "jobs": 3, "edu": 1}):
    ranked, unranked = fit.score(df, w)
    print(f"weights {w}: ranked {len(ranked)}, unranked {len(unranked)}")
    for g in ("05007", "05119"):
        r = ranked[ranked["GEOID"] == g].iloc[0]
        print(f"  {r['label']}: rent {r['score_rent']:.1f}, jobs {r['score_jobs']:.1f}, "
              f"education {r['score_edu']:.1f}, fit {r['fit']:.1f}, rank {r['us_rank']}")
    b = ranked[ranked["GEOID"] == "05007"].iloc[0]
    by_hand = sum(w[k] * b[f"score_{k}"] for k in w) / sum(w.values())
    print(f"  Benton by hand: {by_hand:.4f} vs site {b['fit']:.4f}")
