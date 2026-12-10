"""Run the ten inspection checks (Week 8 lab checklist) on one CSV file,
reading every column as text so identifiers keep their leading zeros.
Only blank cells count as missing; placeholder words such as NA or Exempt
are kept as values and reported separately.

Usage: python scripts/inspect_checklist.py FILE [--key COL] [--encoding ENC]
"""
import sys

import pandas as pd

from describe import plain_type

path = sys.argv[1]
key = sys.argv[sys.argv.index("--key") + 1] if "--key" in sys.argv else None
enc = sys.argv[sys.argv.index("--encoding") + 1] if "--encoding" in sys.argv else "utf-8"
df = pd.read_csv(path, dtype=str, encoding=enc, keep_default_na=False, na_values=[""])
n = len(df)


def section(title):
    print(f"\n=== {title}")


section("1. rows and columns")
print(f"rows: {n}  columns: {df.shape[1]}")

types = {c: plain_type(df[c]) for c in df.columns}

section("3. key candidates (columns with all values unique and none blank)")
unique_cols = [c for c in df.columns if df[c].notna().all() and df[c].is_unique]
print(unique_cols or "none")
if key:
    print(f"{key}: type {types[key]}, unique {df[key].is_unique}, distinct {df[key].nunique()}")
for c in df.columns:
    if types[c].startswith("text (identifier"):
        lens = df[c].dropna().str.len().value_counts().to_dict()
        print(f"identifier {c}: lengths {lens}, distinct {df[c].nunique()}")

section("4. column table: name | type | example")
for c in df.columns:
    s = df[c].dropna()
    print(f"{c} | {types[c]} | {s.iloc[0] if len(s) else ''}")
datelike = [c for c in df.columns if any(w in c.lower() for w in ("date", "year", "month", "period"))]
print("date-like columns:", {c: types[c] for c in datelike})

section("5. period")
for c in datelike:
    vc = df[c].value_counts().sort_index()
    print(f"{c}: first {vc.index[0]}, last {vc.index[-1]}; rows per value {vc.to_dict()}")

section("6. missing (blank) values by column: count | share")
miss = df.isna().sum()
print(f"columns with any blank: {(miss > 0).sum()} of {df.shape[1]}")
for c in miss[miss > 0].index:
    print(f"{c} | {miss[c]} | {miss[c] / n:.1%}")
placeholders = {}
for c in df.columns:
    for word in ("NA", "Exempt"):
        k = (df[c] == word).sum()
        if k:
            placeholders.setdefault(c, {})[word] = int(k)
print("placeholder words (not counted as missing):")
for c, d in placeholders.items():
    print(f"{c} | {d}")

section("7. duplicates")
print(f"exact duplicate rows (copies of an earlier row): {df.duplicated().sum()}")
print(f"rows involved in any exact duplicate group: {df.duplicated(keep=False).sum()}")
if key:
    print(f"duplicate values of {key}: {df[key].duplicated().sum()}")

section("8. numeric columns: min | median | mean | max")
for c in df.columns:
    if types[c] in ("whole number", "decimal"):
        x = pd.to_numeric(df[c])
        print(f"{c} | {x.min():g} | {x.median():g} | {x.mean():.4g} | {x.max():g}")
print("text columns that are mostly numbers (non-number values listed):")
for c in df.columns:
    if types[c] == "text":
        s = df[c].dropna()
        num = pd.to_numeric(s, errors="coerce")
        if num.notna().mean() > 0.5:
            other = s[num.isna()].value_counts().head(8).to_dict()
            print(f"{c} | numbers {num.notna().sum()} | min {num.min():g} median {num.median():g} "
                  f"mean {num.mean():.4g} max {num.max():g} | other {other}")

section("9. text columns with fewer than 60 distinct values: counts")
for c in df.columns:
    if types[c].startswith("text") and df[c].nunique() < 60:
        print(f"{c}: {df[c].value_counts(dropna=False).to_dict()}")

section("10. shape")
print({c: df[c].nunique() for c in datelike})
