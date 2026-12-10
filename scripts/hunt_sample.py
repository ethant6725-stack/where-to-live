"""Write a random sample of the HMDA loan file to output/hunt_sample.xlsx,
sheet raw_sample, for finding defects by eye in Excel.

Every value is written as the text it has in the raw file (so 05007,
00360, Exempt and 245000.0 appear exactly as stored); blank cells stay
blank. row_number is the row's position in the raw file, counting the
first data row after the header as 1. Rows are listed in raw-file order.

Usage: python scripts/hunt_sample.py LOAN_FILE [--n 1000] [--seed 9]
"""
import sys
from pathlib import Path

import pandas as pd

PROJECT = Path(__file__).resolve().parent.parent
OUT = PROJECT / "output" / "hunt_sample.xlsx"
COLUMNS = [
    "activity_year", "county_code", "census_tract", "action_taken",
    "loan_purpose", "occupancy_type", "loan_amount", "property_value",
    "interest_rate", "income", "debt_to_income_ratio", "applicant_age",
    "co-applicant_age",
]

args = sys.argv
n = int(args[args.index("--n") + 1]) if "--n" in args else 1000
seed = int(args[args.index("--seed") + 1]) if "--seed" in args else 9

df = pd.read_csv(args[1], dtype=str, keep_default_na=False, na_values=[""])
df.insert(0, "row_number", range(1, len(df) + 1))
sample = df.sample(n=n, random_state=seed).sort_values("row_number")[["row_number"] + COLUMNS]

with pd.ExcelWriter(OUT, engine="openpyxl") as xw:
    sample.to_excel(xw, sheet_name="raw_sample", index=False)
    ws = xw.sheets["raw_sample"]
    for row in ws.iter_rows(min_row=2, min_col=2):
        for cell in row:
            cell.number_format = "@"  # keep Excel from re-reading the text as numbers
    ws.freeze_panes = "B2"

print(f"wrote {OUT} | sheet raw_sample | data rows {len(sample)} | columns {sample.shape[1]}")
