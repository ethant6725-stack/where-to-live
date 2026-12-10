"""Answer the 3c questions about a Zillow ZORI county file.

Usage: python scripts/zori_summary.py FILE
"""
import re
import sys

import pandas as pd

d = pd.read_csv(sys.argv[1], dtype=str)
months = [c for c in d.columns if re.fullmatch(r"\d{4}-\d{2}-\d{2}", c)]
print(f"rows: {len(d)}  columns: {d.shape[1]}")
print("first twelve columns:", list(d.columns[:12]))
print("last column:", d.columns[-1])
print(f"month columns: {len(months)}, {months[0]} to {months[-1]}")
print("other columns:", [c for c in d.columns if c not in months])
print("rows with a value in the last month:", d[months[-1]].notna().sum())
