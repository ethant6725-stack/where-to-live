"""Print rows, columns, and one line per column (name, plain type, example)
for a table. Every column is read as text first so identifiers keep their
leading zeros; the type is then judged from the values.

Usage: python scripts/describe.py FILE [--sep SEP] [--encoding ENC]
"""
import sys

import pandas as pd


def plain_type(s):
    s = s.dropna()
    s = s[s.str.strip() != ""]
    if s.empty:
        return "empty"
    if s.str.match(r"^0\d+$").any():
        return "text (identifier with leading zeros)"
    if pd.to_numeric(s, errors="coerce").notna().all():
        return "whole number" if s.str.match(r"^-?\d+$").all() else "decimal"
    if s.str.match(r"^\d{4}-\d{2}-\d{2}").all() and pd.to_datetime(s, errors="coerce").notna().all():
        return "date"
    return "text"


def describe(df):
    print(f"rows: {len(df)}  columns: {df.shape[1]}")
    for col in df.columns:
        s = df[col]
        nonblank = s.dropna()
        example = nonblank.iloc[0] if len(nonblank) else ""
        print(f"{col} | {plain_type(s)} | {example}")


if __name__ == "__main__":
    sep = sys.argv[sys.argv.index("--sep") + 1] if "--sep" in sys.argv else ","
    enc = sys.argv[sys.argv.index("--encoding") + 1] if "--encoding" in sys.argv else "utf-8"
    describe(pd.read_csv(sys.argv[1], dtype=str, sep=sep, encoding=enc, keep_default_na=False, na_values=[""]))
