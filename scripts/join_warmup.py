"""Write output/join_warmup.xlsx with two sheets for a join exercise:

  counties  the Arkansas rows of the county gazetteer: GEOID, NAME, ALAND_SQMI
  rents     the Arkansas rows of the Zillow county rent file: RegionName,
            StateCodeFIPS, MunicipalCodeFIPS, and the last month's column

Every column is read as text, so GEOID and the two FIPS code columns keep
exactly the characters they have in the raw files, and are written to Excel
as text cells. ALAND_SQMI and the rent are written as numbers.

Usage: python scripts/join_warmup.py GAZETTEER_ZIP ZILLOW_CSV
"""
import io
import sys
import zipfile
from pathlib import Path

import pandas as pd

PROJECT = Path(__file__).resolve().parent.parent
OUT = PROJECT / "output" / "join_warmup.xlsx"

with zipfile.ZipFile(sys.argv[1]) as z:
    text = z.read(z.namelist()[0]).decode("utf-8-sig")
gaz = pd.read_csv(io.StringIO(text), sep="|", dtype=str)  # the 2025 gazetteer uses vertical bars, not tabs
gaz.columns = gaz.columns.str.strip()
counties = gaz[gaz["USPS"] == "AR"][["GEOID", "NAME", "ALAND_SQMI"]].copy()
counties["ALAND_SQMI"] = pd.to_numeric(counties["ALAND_SQMI"])

zori = pd.read_csv(sys.argv[2], dtype=str, keep_default_na=False, na_values=[""])
last_month = zori.columns[-1]
rents = zori[zori["State"] == "AR"][["RegionName", "StateCodeFIPS", "MunicipalCodeFIPS", last_month]].copy()
rents[last_month] = pd.to_numeric(rents[last_month])

with pd.ExcelWriter(OUT, engine="openpyxl") as xw:
    for name, df, text_cols in [("counties", counties, ["GEOID"]),
                                ("rents", rents, ["StateCodeFIPS", "MunicipalCodeFIPS"])]:
        df.to_excel(xw, sheet_name=name, index=False)
        ws = xw.sheets[name]
        for j, col in enumerate(df.columns, start=1):
            if col in text_cols:
                for (cell,) in ws.iter_rows(min_row=2, min_col=j, max_col=j):
                    cell.number_format = "@"  # keep Excel from re-reading the codes as numbers
        ws.freeze_panes = "A2"

print(f"counties: {len(counties)} rows; GEOID lengths {counties['GEOID'].str.len().value_counts().to_dict()}")
print(f"rents: {len(rents)} rows; last month column {last_month}; blank rents {rents[last_month].isna().sum()}")
print(f"wrote {OUT}")
