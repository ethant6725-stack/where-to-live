"""Filter the cleaned HMDA loan file down to originated home-purchase loans
on one-unit principal residences, one filter step at a time, following the
cleaning rules in CLAUDE.md.

Reads data_clean/hmda_nwa_2020_2024_clean.csv with every column as text,
applies the filters in order, and prints the row count before and after
each one with the column count and control total (sum of loan_amount).
Writes data_clean/hmda_nwa_purchases.csv and replaces the "Filter steps"
section of output/cleaning_log.md (one line per step). Run it after
scripts/clean_lar.py, which rewrites the log without this section.

Usage: python scripts/filter_purchases.py
"""
from pathlib import Path

import pandas as pd

PROJECT = Path(__file__).resolve().parent.parent
SOURCE = PROJECT / "data_clean" / "hmda_nwa_2020_2024_clean.csv"
OUT = PROJECT / "data_clean" / "hmda_nwa_purchases.csv"
LOG = PROJECT / "output" / "cleaning_log.md"
CONTROL = "loan_amount"
SECTION = "## Filter steps"

FILTERS = [
    ("action_taken", "1", "loan originated"),
    ("total_units", "1", "one unit"),
    ("occupancy_type", "1", "principal residence"),
    ("loan_purpose", "1", "home purchase"),
]


def control_total(df):
    return pd.to_numeric(df[CONTROL]).sum()


df = pd.read_csv(SOURCE, dtype=str, keep_default_na=False, na_values=[""])
print(f"Start: rows {len(df)}, columns {df.shape[1]}, control total ({CONTROL}) {control_total(df):,.0f}")
lines = [
    SECTION, "",
    f"Source: {SOURCE.relative_to(PROJECT).as_posix()}. Result: {OUT.relative_to(PROJECT).as_posix()}.", "",
    "| Step | Column | Rule | Rows before | Rows after | Rows removed | Columns after | Control total after |",
    "|---|---|---|---|---|---|---|---|",
]
for number, (column, code, meaning) in enumerate(FILTERS, start=1):
    before = len(df)
    df = df[df[column] == code]
    print(f"Filter {number} {column} = {code} ({meaning}): rows before {before}, after {len(df)}, "
          f"removed {before - len(df)}, columns {df.shape[1]}, control total {control_total(df):,.0f}")
    lines.append(f"| F{number} | {column} | keep {column} = {code} ({meaning}) | {before} | {len(df)} | "
                 f"{before - len(df)} | {df.shape[1]} | {control_total(df):,.0f} |")

df.to_csv(OUT, index=False)
log = LOG.read_text(encoding="utf-8")
log = log.split(SECTION)[0].rstrip("\n") + "\n\n" + "\n".join(lines) + "\n"
LOG.write_text(log, encoding="utf-8")
print(f"wrote {OUT.relative_to(PROJECT)} and the filter section of {LOG.relative_to(PROJECT)}")
