"""Build data_clean/county_table.csv: the county gazetteer (the spine) with
2024 population figures joined onto it, following the cleaning and joining
rules in CLAUDE.md.

Steps:
  F1  population file: keep the county rows (SUMLEV 050), dropping the
      state rows so the file is at one level before the join
  C1  population file: build GEOID, a five-character text key, from STATE
      and COUNTY (both text, so leading zeros are kept)
  J1  left join of the population columns onto the gazetteer on GEOID

Every column is read as text. The control total is the sum of
POPESTIMATE2024. Writes the "County table" section of
output/cleaning_log.md, replacing an earlier copy of that section.

Usage: python scripts/county_table.py GAZETTEER_ZIP POPULATION_CSV
"""
import io
import sys
import zipfile
from pathlib import Path

import pandas as pd

PROJECT = Path(__file__).resolve().parent.parent
OUT = PROJECT / "data_clean" / "county_table.csv"
LOG = PROJECT / "output" / "cleaning_log.md"
SECTION = "## County table"
CONTROL = "POPESTIMATE2024"
KEEP = ["POPESTIMATE2024", "NPOPCHG2024", "BIRTHS2024", "DEATHS2024",
        "DOMESTICMIG2024", "INTERNATIONALMIG2024"]


def control_total(df):
    return pd.to_numeric(df[CONTROL]).sum()


def status(label, df):
    print(f"{label}: rows {len(df)}, columns {df.shape[1]}, control total ({CONTROL}) {control_total(df):,.0f}")


def key_report(name, s):
    print(f"  {name}: type text, lengths {s.str.len().value_counts().to_dict()}, "
          f"rows {len(s)}, distinct {s.nunique()}, unique {s.is_unique}, blank {s.isna().sum()}")


gaz_zip, pop_csv = Path(sys.argv[1]), Path(sys.argv[2])
with zipfile.ZipFile(gaz_zip) as z:
    text = z.read(z.namelist()[0]).decode("utf-8-sig")
gaz = pd.read_csv(io.StringIO(text), sep="|", dtype=str)  # the 2025 gazetteer uses vertical bars, not tabs
gaz.columns = gaz.columns.str.strip()
spine = gaz[["GEOID", "USPS", "NAME"]]

pop = pd.read_csv(pop_csv, dtype=str, encoding="latin-1", keep_default_na=False, na_values=[""])
status("Population file as read", pop)
state_rows = pop[pop["SUMLEV"] == "040"]
print(f"  state rows (SUMLEV 040): {len(state_rows)}, sum of {CONTROL} {control_total(state_rows):,.0f}")

before = len(pop)
pop = pop[pop["SUMLEV"] == "050"].copy()
status(f"F1 keep SUMLEV = 050: rows before {before}, after {len(pop)}, removed {before - len(pop)};", pop)
f1 = (before, len(pop), pop.shape[1], control_total(pop))

pop["GEOID"] = pop["STATE"] + pop["COUNTY"]
status("C1 GEOID = STATE + COUNTY;", pop)
c1 = (len(pop), pop.shape[1], control_total(pop))
other = pop[["GEOID"] + KEEP]

print("\nJoin key GEOID")
key_report("spine (gazetteer)", spine["GEOID"])
key_report("other (population)", other["GEOID"])
assert spine["GEOID"].is_unique and other["GEOID"].is_unique, "a key is not unique; aggregate first"
print(f"Expected rows after a left join onto the spine: {len(spine)} (one row per spine row, since the population key is unique)")

joined = spine.merge(other, on="GEOID", how="left", indicator=True, validate="one_to_one")
matched = (joined["_merge"] == "both").sum()
spine_only = joined[joined["_merge"] == "left_only"]
other_only = other[~other["GEOID"].isin(spine["GEOID"])]
joined = joined.drop(columns="_merge")
print(f"\nJ1 left join: rows in spine {len(spine)}, rows in other {len(other)}, rows out {len(joined)}, matched {matched}")
print(f"  unmatched spine rows: {len(spine_only)}; by state {spine_only['USPS'].value_counts().to_dict()}; "
      f"examples {spine_only[['GEOID', 'NAME']].head(3).values.tolist()}")
other_names = pop.set_index("GEOID").loc[other_only["GEOID"], ["STNAME", "CTYNAME"]]
print(f"  unmatched population rows: {len(other_only)}; examples "
      f"{[[g, *r] for g, r in zip(other_only['GEOID'].head(3), other_names.head(3).values.tolist())]}")
status("Joined table", joined)

joined.to_csv(OUT, index=False)
print(f"wrote {OUT.relative_to(PROJECT).as_posix()}")

print(f"\nSum of {CONTROL}: county rows {control_total(pop):,.0f}; state rows {control_total(state_rows):,.0f}; "
      f"joined table {control_total(joined):,.0f}")
mig = joined.assign(DOMESTICMIG2024=pd.to_numeric(joined["DOMESTICMIG2024"])).dropna(subset=["DOMESTICMIG2024"])
cols = ["GEOID", "NAME", "USPS", "DOMESTICMIG2024"]
print("Largest DOMESTICMIG2024:\n" + mig.nlargest(5, "DOMESTICMIG2024")[cols].to_string(index=False))
print("Smallest DOMESTICMIG2024:\n" + mig.nsmallest(5, "DOMESTICMIG2024")[cols].to_string(index=False))

src = pop_csv.name
lines = [
    SECTION, "",
    f"Sources: {src} (Latin-1) and {gaz_zip.name}. Result: {OUT.relative_to(PROJECT).as_posix()}. "
    f"Control total: sum of {CONTROL}.", "",
    "| Step | Column | What changed | Rows before | Rows after | Rows affected | Columns after | Control total after |",
    "|---|---|---|---|---|---|---|---|",
    f"| F1 | SUMLEV | filter: keep SUMLEV = 050 (county rows), state rows removed | {f1[0]} | {f1[1]} | "
    f"{f1[0] - f1[1]} removed | {f1[2]} | {f1[3]:,.0f} |",
    f"| C1 | STATE, COUNTY → GEOID | five-character text key built as STATE + COUNTY | {c1[0]} | {c1[0]} | "
    f"{c1[0]} | {c1[1]} | {c1[2]:,.0f} |",
    f"| J1 | GEOID | left join of {', '.join(KEEP)} onto the gazetteer (spine, {len(spine)} rows); "
    f"{matched} matched, {len(spine_only)} spine rows unmatched, {len(other_only)} population rows unmatched | "
    f"{len(spine)} | {len(joined)} | {matched} matched | {joined.shape[1]} | {control_total(joined):,.0f} |",
]
log = LOG.read_text(encoding="utf-8") if LOG.exists() else ""
head, _, tail = log.partition(SECTION)
rest = tail.split("\n## ", 1)[1] if "\n## " in tail else ""
log = head.rstrip("\n") + "\n\n" + "\n".join(lines) + "\n" + ("\n## " + rest if rest else "")
LOG.write_text(log, encoding="utf-8")
print(f"wrote the county table section of {LOG.relative_to(PROJECT).as_posix()}")
