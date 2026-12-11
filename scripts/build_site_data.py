"""Build the data files the website reads, from the raw files in data_raw/.

Spine: data_clean/county_table.csv (built by scripts/county_table.py), one row
per county in the Census Bureau's 2025 county gazetteer, 3,222 rows. Every
join below is a left join onto the spine, so all 3,222 rows survive.

Writes
  data_clean/site_counties.csv      one row per county: factors and labels
  data_clean/site_temps.csv         one row per county: mean temperature of
                                    each calendar month, 2015 to 2024
  data_clean/site_rent_history.csv  one row per county with a Zillow rent:
                                    typical monthly rent, 2015-01 to 2026-09
  data_clean/site_counties.geojson  county outlines for the map
  output/cleaning_log.md            the "Site data" section (replaced on rerun)
  output/memo_site_data.md          the data memo for these files

Every identifier is read as text, so leading zeros survive. The control
total on the spine is the sum of POPESTIMATE2024.

Usage: python scripts/build_site_data.py
"""
import io
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT = Path(__file__).resolve().parent.parent
RAW = PROJECT / "data_raw"
CLEAN = PROJECT / "data_clean"
OUTPUT = PROJECT / "output"
LOG = OUTPUT / "cleaning_log.md"
MEMO = OUTPUT / "memo_site_data.md"
SECTION = "## Site data"

F_SPINE = CLEAN / "county_table.csv"
F_GAZ = RAW / "2025_Gaz_counties_national_2026-10-21.zip"
F_POP = RAW / "co-est2024-alldata_2026-11-03.csv"
F_ZORI = RAW / "County_zori_uc_sfrcondomfr_sm_month_2026-10-21.csv"
F_ERS = RAW / "Unemployment2023_2026-11-03.xlsx"
F_CHR = RAW / "analytic_data2025_v2_2026-12-10.csv"
F_CBP = RAW / "cbp23co_2026-12-10.zip"
F_NOAA = RAW / "climdiv-tmpccy-v1.0.0-20261207_2026-12-10.txt"
F_NOAA_README = RAW / "county-readme_2026-12-10.txt"
F_KML = RAW / "cb_2024_us_county_20m_kml_2026-12-10.zip"

RENT_MONTH = "2026-09-30"
WEATHER_YEARS = ("2015", "2024")
CONTROL = "POPESTIMATE2024"

steps = []      # rows of the cleaning log table
joins = []      # rows of the Combining section
missing = []    # lines of the Missing and duplicates section
columns = {}    # source name -> (rows, cols, [(column, type, example)])


def ctl(df):
    return pd.to_numeric(df[CONTROL], errors="coerce").sum()


def say(msg):
    print(msg)


def plain_type(s):
    """Type of a text column in plain words, judged from its values."""
    v = s.dropna().astype(str).str.strip()
    v = v[v != ""]
    if v.empty:
        return "text (empty)"
    if v.str.fullmatch(r"\d{4}-\d{2}-\d{2}").all():
        return "date"
    if v.str.fullmatch(r"-?\d+").all():
        return "text (code)" if v.str.startswith("0").any() and v.str.len().nunique() == 1 else "whole number"
    if v.str.fullmatch(r"-?\d*\.\d+|-?\d+").all():
        return "decimal"
    return "text"


def describe(name, df, cols=None):
    cols = cols or list(df.columns)
    out = []
    for c in cols:
        ex = df[c].dropna()
        out.append((c, plain_type(df[c]), str(ex.iloc[0]) if len(ex) else ""))
    columns[name] = (len(df), df.shape[1], out)


def step(kind, source, column, what, before, after, affected, df_cols, control):
    steps.append((kind, source, column, what, before, after, affected, df_cols, control))
    say(f"{kind} [{source}] {column}: {what} | rows {before} -> {after} | affected {affected} | "
        f"columns {df_cols} | control {control}")


def key_report(name, s):
    return (f"{name}: text, lengths {sorted(s.str.len().unique().tolist())}, rows {len(s)}, "
            f"distinct {s.nunique()}, unique {s.is_unique}")


def left_join(spine, other, key, label, other_names=None):
    """Left join `other` onto the spine with the reports the project rules ask for."""
    assert spine[key].is_unique
    assert other[key].is_unique, f"{label}: the other side has more than one row per key"
    say(f"\nJOIN {label}")
    say("  " + key_report("spine", spine[key]))
    say("  " + key_report("other", other[key]))
    say(f"  expected rows after left join: {len(spine)}")
    before_ctl = ctl(spine)
    out = spine.merge(other, on=key, how="left", indicator=True, validate="one_to_one")
    matched = int((out["_merge"] == "both").sum())
    spine_only = out.loc[out["_merge"] == "left_only", [key, "NAME", "USPS"]]
    other_only = other[~other[key].isin(spine[key])]
    out = out.drop(columns="_merge")
    assert len(out) == len(spine) and ctl(out) == before_ctl
    ex_spine = [f"{g} {n}, {s}" for g, n, s in spine_only.head(3).values]
    if other_names is not None:
        ex_other = [f"{g} {other_names.get(g, '')}".strip() for g in other_only[key].head(3)]
    else:
        ex_other = other_only[key].head(3).tolist()
    by_state = spine_only["USPS"].value_counts().to_dict()
    say(f"  rows in: spine {len(spine)}, other {len(other)}; rows out {len(out)}; matched {matched}")
    say(f"  unmatched spine rows {len(spine_only)} (by state {by_state}); examples {ex_spine}")
    say(f"  unmatched other rows {len(other_only)}; examples {ex_other}")
    say(f"  columns {out.shape[1]}, control total {ctl(out):,.0f}")
    joins.append(dict(label=label, key=key, spine_in=len(spine), other_in=len(other), out=len(out),
                      matched=matched, spine_un=len(spine_only), other_un=len(other_only),
                      ex_spine=ex_spine, ex_other=ex_other, by_state=by_state))
    step("J", label, key, f"left join onto the spine; {matched} matched", len(spine), len(out),
         f"{matched} matched", out.shape[1], f"{ctl(out):,.0f}")
    return out


# ---------------------------------------------------------------- spine
spine = pd.read_csv(F_SPINE, dtype=str)
say(f"Spine {F_SPINE.name}: rows {len(spine)}, columns {spine.shape[1]}, control total {ctl(spine):,.0f}")
missing.append(f"The spine has {len(spine)} rows and {spine['GEOID'].nunique()} distinct GEOIDs, so no "
               f"duplicates; {spine[CONTROL].isna().sum()} rows have no 2024 population (Puerto Rico's "
               "municipios, which the county population file does not cover).")

# ---------------------------------------------------------------- gazetteer: center points
with zipfile.ZipFile(F_GAZ) as z:
    gaz = pd.read_csv(io.StringIO(z.read(z.namelist()[0]).decode("utf-8-sig")), sep="|", dtype=str)
gaz.columns = gaz.columns.str.strip()
describe("Census county gazetteer 2025", gaz)
gaz = gaz[["GEOID", "INTPTLAT", "INTPTLONG", "ALAND_SQMI"]]
spine = left_join(spine, gaz, "GEOID", "Gazetteer center points")
before = len(spine)
spine["lat"] = pd.to_numeric(spine["INTPTLAT"])
spine["lon"] = pd.to_numeric(spine["INTPTLONG"])
step("C", "Gazetteer center points", "INTPTLAT, INTPTLONG -> lat, lon", "text to decimal degrees",
     before, len(spine), int(spine["lat"].notna().sum()), spine.shape[1], f"{ctl(spine):,.0f}")

# ---------------------------------------------------------------- population file: state names and regions
pop = pd.read_csv(F_POP, dtype=str, encoding="latin-1", keep_default_na=False, na_values=[""])
before = len(pop)
states = pop[pop["SUMLEV"] == "040"][["STATE", "STNAME", "REGION"]].copy()
step("F", "Population file (state rows)", "SUMLEV", "keep SUMLEV = 040 (state rows) for the state lookup",
     before, len(states), f"{before - len(states)} removed", states.shape[1], "n/a (lookup table)")
REGION_NAMES = {"1": "Northeast", "2": "Midwest", "3": "South", "4": "West"}  # CO-EST2024 file layout
states["region"] = states["REGION"].map(REGION_NAMES)
step("C", "Population file (state rows)", "REGION -> region", "Census region code relabeled with its name "
     "(1 Northeast, 2 Midwest, 3 South, 4 West)", len(states), len(states), int(states["region"].notna().sum()),
     states.shape[1], "n/a (lookup table)")
spine["STATE"] = spine["GEOID"].str[:2]
step("C", "Spine", "GEOID -> STATE", "two-character state code taken from GEOID", len(spine), len(spine),
     len(spine), spine.shape[1], f"{ctl(spine):,.0f}")
say("\nJOIN state lookup (many spine rows per state, one lookup row per state)")
say("  " + key_report("spine STATE", spine["STATE"]))
say("  " + key_report("lookup STATE", states["STATE"]))
say(f"  expected rows after left join: {len(spine)}")
b = len(spine)
spine = spine.merge(states[["STATE", "STNAME", "region"]], on="STATE", how="left", validate="many_to_one",
                    indicator=True)
m = int((spine["_merge"] == "both").sum())
un = spine.loc[spine["_merge"] == "left_only"]
spine = spine.drop(columns="_merge")
st_un = states[~states["STATE"].isin(spine["STATE"])]
say(f"  rows in: spine {b}, lookup {len(states)}; rows out {len(spine)}; matched {m}; unmatched spine {len(un)} "
    f"(states {un['USPS'].unique().tolist()}); unmatched lookup {len(st_un)}")
joins.append(dict(label="State lookup (state name, Census region)", key="STATE (first two characters of GEOID)",
                  spine_in=b, other_in=len(states), out=len(spine), matched=m, spine_un=len(un),
                  other_un=len(st_un), ex_spine=[f"{g} {n}, {s}" for g, n, s in un[["GEOID", "NAME", "USPS"]].head(3).values],
                  ex_other=st_un["STNAME"].head(3).tolist(), by_state=un["USPS"].value_counts().to_dict(),
                  note="many-to-one: one lookup row per state"))
step("J", "State lookup", "STATE", f"left join, many spine rows to one state row; {m} matched", b, len(spine),
     f"{m} matched", spine.shape[1], f"{ctl(spine):,.0f}")

# ---------------------------------------------------------------- Zillow rent
zori = pd.read_csv(F_ZORI, dtype=str)
describe("Zillow Observed Rent Index, county", zori,
         ["RegionID", "SizeRank", "RegionName", "RegionType", "StateName", "State", "Metro", "StateCodeFIPS",
          "MunicipalCodeFIPS", "2015-01-31", RENT_MONTH])
say(f"\nZillow file: rows {len(zori)}, columns {zori.shape[1]}, sum of {RENT_MONTH} "
    f"{pd.to_numeric(zori[RENT_MONTH]).sum():,.2f}")
zori["GEOID"] = zori["StateCodeFIPS"] + zori["MunicipalCodeFIPS"]
step("C", "Zillow rent", "StateCodeFIPS, MunicipalCodeFIPS -> GEOID", "five-character text key built as "
     "StateCodeFIPS + MunicipalCodeFIPS", len(zori), len(zori), len(zori), zori.shape[1],
     f"{pd.to_numeric(zori[RENT_MONTH]).sum():,.2f} (sum of {RENT_MONTH})")
missing.append(f"Zillow: {len(zori)} rows, {zori['GEOID'].nunique()} distinct GEOIDs; "
               f"{zori[RENT_MONTH].isna().sum()} blank rents in {RENT_MONTH}.")
months = [c for c in zori.columns if re.fullmatch(r"\d{4}-\d{2}-\d{2}", c)]
zori["rent"] = pd.to_numeric(zori[RENT_MONTH])
step("C", "Zillow rent", f"{RENT_MONTH} -> rent", "text to decimal dollars", len(zori), len(zori),
     int(zori["rent"].notna().sum()), zori.shape[1], f"{zori['rent'].sum():,.2f}")
zori["rent_2025_09"] = pd.to_numeric(zori["2025-09-30"])
zori["rent_change_1y"] = (zori["rent"] / zori["rent_2025_09"] - 1) * 100
step("C", "Zillow rent", "2025-09-30, rent -> rent_change_1y", "percent change in rent, September 2025 to "
     "September 2026; blank when the county's series starts after September 2025 (shown on the site as "
     "information, not used as a factor)", len(zori), len(zori), int(zori["rent_change_1y"].notna().sum()),
     zori.shape[1], f"{zori['rent'].sum():,.2f}")
hist = zori[["GEOID"] + months].copy()
hist.columns = ["GEOID"] + [c[:7] for c in months]
zori_names = dict(zip(zori["GEOID"], zori["RegionName"] + ", " + zori["State"]))
spine = left_join(spine, zori[["GEOID", "rent", "rent_change_1y"]], "GEOID", "Zillow rent, September 2026",
                  zori_names)

# ---------------------------------------------------------------- USDA ERS employment and income
ers = pd.read_excel(F_ERS, sheet_name=0, header=4, dtype=str)
describe("USDA ERS unemployment and median household income", ers,
         ["FIPS_Code", "State", "Area_Name", "Metro_2023", "Employed_2018", "Employed_2023",
          "Median_Household_Income_2022"])
ectl = lambda d: f"{pd.to_numeric(d['Employed_2023'], errors='coerce').sum():,.0f} (sum of Employed_2023)"
say(f"\nERS file: rows {len(ers)}, columns {ers.shape[1]}, control {ectl(ers)}")
before = len(ers)
ers = ers[~ers["FIPS_Code"].str.endswith("000")].copy()
step("F", "USDA ERS", "FIPS_Code", "keep county rows; national and state rows (codes ending in 000) removed",
     before, len(ers), f"{before - len(ers)} removed", ers.shape[1], ectl(ers))
missing.append(f"USDA ERS: {len(ers)} county rows, {ers['FIPS_Code'].nunique()} distinct codes; "
               f"{ers['Employed_2018'].isna().sum()} blank Employed_2018, {ers['Employed_2023'].isna().sum()} blank "
               f"Employed_2023, {ers['Median_Household_Income_2022'].isna().sum()} blank median income "
               "(Connecticut's planning regions have no 2018 or 2023 employment in this file).")
e18 = pd.to_numeric(ers["Employed_2018"]); e23 = pd.to_numeric(ers["Employed_2023"])
ers["job_growth"] = (e23 / e18 - 1) * 100
step("C", "USDA ERS", "Employed_2018, Employed_2023 -> job_growth", "percent change in employed residents, "
     "2018 to 2023; blank when either year is blank", len(ers), len(ers), int(ers["job_growth"].notna().sum()),
     ers.shape[1], ectl(ers))
ers["median_income"] = pd.to_numeric(ers["Median_Household_Income_2022"])
step("C", "USDA ERS", "Median_Household_Income_2022 -> median_income", "text to whole dollars", len(ers),
     len(ers), int(ers["median_income"].notna().sum()), ers.shape[1], ectl(ers))
ers = ers.rename(columns={"FIPS_Code": "GEOID"})
ers_names = dict(zip(ers["GEOID"], ers["Area_Name"]))
spine = left_join(spine, ers[["GEOID", "Employed_2018", "Employed_2023", "job_growth", "Metro_2023",
                              "Median_Household_Income_2022", "median_income"]],
                  "GEOID", "USDA ERS employment and income", ers_names)
spine["rent_burden"] = 12 * spine["rent"] / spine["median_income"] * 100
step("C", "Spine", "rent, median_income -> rent_burden", "a year of rent (12 x September 2026 rent) as a percent "
     "of the county's 2022 median household income; blank when either is blank", len(spine), len(spine),
     int(spine["rent_burden"].notna().sum()), spine.shape[1], f"{ctl(spine):,.0f}")

# ---------------------------------------------------------------- County Health Rankings: some college
chr_ = pd.read_csv(F_CHR, dtype=str, low_memory=False)
cctl = lambda d: f"{pd.to_numeric(d['Some College raw value'], errors='coerce').sum():,.4f} (sum of Some College raw value)"
say(f"\nCHR file: rows {len(chr_)}, columns {chr_.shape[1]}")
before = len(chr_)
chr_ = chr_[chr_["5-digit FIPS Code"] != "fipscode"].copy()
step("F", "County Health Rankings", "5-digit FIPS Code", "drop the second header row (variable codes such as "
     "fipscode and v069_rawvalue), which is not a county", before, len(chr_), f"{before - len(chr_)} removed",
     chr_.shape[1], cctl(chr_))
describe("County Health Rankings 2025 (columns used)", chr_,
         ["State FIPS Code", "County FIPS Code", "5-digit FIPS Code", "State Abbreviation", "Name", "Release Year",
          "Some College raw value", "Some College numerator", "Some College denominator"])
before = len(chr_)
chr_ = chr_[chr_["County FIPS Code"] != "000"].copy()
step("F", "County Health Rankings", "County FIPS Code", "keep county rows; national and state rows "
     "(county code 000) removed", before, len(chr_), f"{before - len(chr_)} removed", chr_.shape[1], cctl(chr_))
missing.append(f"County Health Rankings: {len(chr_)} county rows, {chr_['5-digit FIPS Code'].nunique()} distinct "
               f"codes; {chr_['Some College raw value'].isna().sum()} blank Some College values (Connecticut's old "
               "counties, kept in the file without values).")
chr_["some_college"] = pd.to_numeric(chr_["Some College raw value"]) * 100
step("C", "County Health Rankings", "Some College raw value -> some_college", "share (0 to 1) times 100, "
     "in percent", len(chr_), len(chr_), int(chr_["some_college"].notna().sum()), chr_.shape[1], cctl(chr_))
chr_ = chr_.rename(columns={"5-digit FIPS Code": "GEOID"})
chr_names = dict(zip(chr_["GEOID"], chr_["Name"] + ", " + chr_["State Abbreviation"]))
spine = left_join(spine, chr_[["GEOID", "Some College raw value", "some_college"]], "GEOID",
                  "County Health Rankings, some college", chr_names)

# ---------------------------------------------------------------- County Business Patterns: arts businesses
with zipfile.ZipFile(F_CBP) as z:
    cbp = pd.read_csv(z.open("cbp23co.txt"), dtype=str)
describe("Census County Business Patterns 2023", cbp)
say(f"\nCBP file: rows {len(cbp)}, columns {cbp.shape[1]}")
cbp["GEOID"] = cbp["fipstate"] + cbp["fipscty"]
step("C", "County Business Patterns", "fipstate, fipscty -> GEOID", "five-character text key built as "
     "fipstate + fipscty", len(cbp), len(cbp), len(cbp), cbp.shape[1], "n/a")
before = len(cbp)
allind = cbp[cbp["naics"] == "------"].copy()
step("F", "County Business Patterns (all industries)", "naics", "keep naics ------ (all industries), one row "
     "per county, to list the counties in the file", before, len(allind), f"{before - len(allind)} removed",
     allind.shape[1], f"{pd.to_numeric(allind['est']).sum():,.0f} (sum of est)")
arts = cbp[cbp["naics"] == "71----"].copy()
step("F", "County Business Patterns (arts)", "naics", "keep naics 71---- (arts, entertainment, and recreation)",
     before, len(arts), f"{before - len(arts)} removed", arts.shape[1],
     f"{pd.to_numeric(arts['est']).sum():,.0f} (sum of est)")
b = len(allind)
allind = allind[allind["fipscty"] != "999"]
step("F", "County Business Patterns (all industries)", "fipscty", "drop county code 999 (statewide, no county)",
     b, len(allind), f"{b - len(allind)} removed", allind.shape[1], f"{pd.to_numeric(allind['est']).sum():,.0f}")
b = len(arts)
arts = arts[arts["fipscty"] != "999"]
step("F", "County Business Patterns (arts)", "fipscty", "drop county code 999 (statewide, no county)",
     b, len(arts), f"{b - len(arts)} removed", arts.shape[1], f"{pd.to_numeric(arts['est']).sum():,.0f}")
assert allind["GEOID"].is_unique and arts["GEOID"].is_unique
cb = allind[["GEOID"]].merge(arts[["GEOID", "est"]], on="GEOID", how="left", validate="one_to_one")
nozero = int(cb["est"].isna().sum())
cb["arts_estab"] = pd.to_numeric(cb["est"]).fillna(0)
step("C", "County Business Patterns", "est -> arts_estab", "a county in the file with no naics 71---- row has "
     "no arts business with paid employees, so its count is 0 (the original est stays blank)", len(cb), len(cb),
     nozero, cb.shape[1], f"{cb['arts_estab'].sum():,.0f} (sum of arts_estab)")
missing.append(f"County Business Patterns: {len(allind)} counties with a row for all industries, {len(arts)} with "
               f"an arts row; the {nozero} counties without an arts row get 0 arts businesses.")
cb = cb.rename(columns={"est": "arts_est_raw"})
spine = left_join(spine, cb, "GEOID", "County Business Patterns, arts businesses")
pop24 = pd.to_numeric(spine[CONTROL])
spine["arts_per_10k"] = spine["arts_estab"] / pop24 * 10000
step("C", "Spine", "arts_estab, POPESTIMATE2024 -> arts_per_10k", "arts businesses per 10,000 residents; blank "
     "when either is blank", len(spine), len(spine), int(spine["arts_per_10k"].notna().sum()), spine.shape[1],
     f"{ctl(spine):,.0f}")

# ---------------------------------------------------------------- NOAA monthly temperatures
lines = F_NOAA.read_text().splitlines()
noaa = pd.DataFrame({"code": [l[:11] for l in lines]})
for i, m in enumerate(range(1, 13)):
    noaa[f"t{m:02d}"] = [l[11 + 7 * i: 18 + 7 * i].strip() for l in lines]
noaa["noaa_state"] = noaa["code"].str[:2]
noaa["county"] = noaa["code"].str[2:5]
noaa["element"] = noaa["code"].str[5:7]
noaa["year"] = noaa["code"].str[7:11]
tcols = [f"t{m:02d}" for m in range(1, 13)]
describe("NOAA nClimDiv county average temperature", noaa, ["code", "noaa_state", "county", "element", "year"] + tcols)
tctl = lambda d: f"{pd.to_numeric(d['t07'], errors='coerce').where(lambda x: x > -99).sum():,.1f} (sum of July)"
say(f"\nNOAA file: rows {len(noaa)}, columns {noaa.shape[1]}")
before = len(noaa)
noaa = noaa[(noaa["year"] >= WEATHER_YEARS[0]) & (noaa["year"] <= WEATHER_YEARS[1])].copy()
step("F", "NOAA temperatures", "year", f"keep {WEATHER_YEARS[0]} to {WEATHER_YEARS[1]}", before, len(noaa),
     f"{before - len(noaa)} removed", noaa.shape[1], tctl(noaa))
codes = 0
for c in tcols:
    v = pd.to_numeric(noaa[c])
    bad = v <= -99
    codes += int(bad.sum())
    noaa[c + "_f"] = v.where(~bad)
step("C", "NOAA temperatures", "t01..t12 -> t01_f..t12_f", "text to degrees F; the missing code -99.90 "
     f"becomes blank ({codes} cells)", len(noaa), len(noaa), codes, noaa.shape[1], tctl(noaa))
missing.append(f"NOAA: {codes} monthly values carry the missing code -99.90 in {WEATHER_YEARS[0]} to "
               f"{WEATHER_YEARS[1]}; the code is used only for months not yet observed.")
# NOAA's state numbers (alphabetical, 01-50) -> Census state codes, matched by state name
readme = F_NOAA_README.read_text(encoding="latin-1")
table = readme.split("STATE CODE TABLE:")[1].split("FILE FORMAT:")[0]
noaa_states = {c: n.strip() for c, n in re.findall(r"(\d{2}) ([A-Z][A-Za-z ]+?)(?=\s{2,}|\s*$|\s+\d{2} )", table, re.M)}
name_to_census = dict(zip(states["STNAME"], states["STATE"]))
xlate = {c: name_to_census.get(n) for c, n in noaa_states.items()}
assert len(xlate) == 50 and all(xlate.values()), xlate
say(f"NOAA state translation, examples: 03 {noaa_states['03']} -> {xlate['03']}, "
    f"49 {noaa_states['49']} -> {xlate['49']}, 50 {noaa_states['50']} -> {xlate['50']}")
noaa["GEOID"] = noaa["noaa_state"].map(xlate) + noaa["county"]
step("C", "NOAA temperatures", "noaa_state, county -> GEOID", "NOAA's state number translated to the Census "
     "state code by state name (NOAA 03 Arkansas -> 05), then + county code", len(noaa), len(noaa),
     int(noaa["GEOID"].notna().sum()), noaa.shape[1], tctl(noaa))
before = len(noaa)
fcols = [c + "_f" for c in tcols]
temps = noaa.groupby("GEOID")[fcols].mean().round(2).reset_index()
temps.columns = ["GEOID"] + [f"tavg_{m:02d}" for m in range(1, 13)]
nyears = noaa.groupby("GEOID")["year"].nunique()
say(f"NOAA aggregated to one row per county (mean of each month over {WEATHER_YEARS[0]}-{WEATHER_YEARS[1]}): "
    f"rows before {before}, after {len(temps)}; years per county {nyears.value_counts().to_dict()}")
step("A", "NOAA temperatures", "t01_f..t12_f -> tavg_01..tavg_12", f"aggregate to one row per county: mean of "
     f"each calendar month over {WEATHER_YEARS[0]} to {WEATHER_YEARS[1]}", before, len(temps), f"{len(temps)} counties",
     temps.shape[1], f"{temps['tavg_07'].sum():,.1f} (sum of July means)")
spine = left_join(spine, temps, "GEOID", "NOAA monthly temperatures, 2015-2024")

# ---------------------------------------------------------------- labels
spine["label"] = spine["NAME"] + ", " + spine["USPS"]
step("C", "Spine", "NAME, USPS -> label", "display label such as Benton County, AR", len(spine), len(spine),
     len(spine), spine.shape[1], f"{ctl(spine):,.0f}")
assert spine["GEOID"].is_unique and len(spine) == 3222

site_cols = ["GEOID", "USPS", "STNAME", "region", "NAME", "label", "lat", "lon", CONTROL, "ALAND_SQMI",
             "rent", "rent_change_1y", "rent_burden", "Employed_2018", "Employed_2023", "job_growth", "Some College raw value", "some_college",
             "arts_est_raw", "arts_estab", "arts_per_10k", "Metro_2023", "Median_Household_Income_2022",
             "median_income"]
site = spine[site_cols]
site.to_csv(CLEAN / "site_counties.csv", index=False)
tmp = spine[["GEOID"] + [f"tavg_{m:02d}" for m in range(1, 13)]].dropna(subset=["tavg_01"])
tmp.to_csv(CLEAN / "site_temps.csv", index=False)
hist[hist["GEOID"].isin(spine["GEOID"])].to_csv(CLEAN / "site_rent_history.csv", index=False)
say(f"\nwrote site_counties.csv {site.shape}, site_temps.csv {tmp.shape}, site_rent_history.csv "
    f"{hist[hist['GEOID'].isin(spine['GEOID'])].shape}")

# ---------------------------------------------------------------- map outlines from the Census KML
NS = {"k": "http://www.opengis.net/kml/2.2"}
with zipfile.ZipFile(F_KML) as z:
    kml = ET.fromstring(z.read("cb_2024_us_county_20m.kml"))


def ring(el):
    pts = []
    for tok in el.text.split():
        x, y = tok.split(",")[:2]
        pts.append([round(float(x), 3), round(float(y), 3)])
    return pts


def signed_area(pts):
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1])) / 2


def wind(pts, clockwise):
    """The map library (d3-geo, inside Plotly) reads a counterclockwise outer ring as
    'the whole globe except this county', so outer rings are made clockwise and holes
    counterclockwise. Only the order of the points changes."""
    is_cw = signed_area(pts) < 0
    return pts if is_cw == clockwise else pts[::-1]


features = []
rewound = 0
for pm in kml.iter("{http://www.opengis.net/kml/2.2}Placemark"):
    geoid = pm.find(".//k:SimpleData[@name='GEOID']", NS).text
    polys = []
    for pg in pm.iter("{http://www.opengis.net/kml/2.2}Polygon"):
        raw_outer = ring(pg.find("k:outerBoundaryIs/k:LinearRing/k:coordinates", NS))
        outer = wind(raw_outer, clockwise=True)
        rewound += outer is not raw_outer
        holes = [wind(ring(h), clockwise=False) for h in pg.findall("k:innerBoundaryIs/k:LinearRing/k:coordinates", NS)]
        polys.append([outer] + holes)
    geom = {"type": "Polygon", "coordinates": polys[0]} if len(polys) == 1 else \
        {"type": "MultiPolygon", "coordinates": polys}
    features.append({"type": "Feature", "id": geoid, "properties": {"GEOID": geoid}, "geometry": geom})
gj = {"type": "FeatureCollection", "features": features}
(CLEAN / "site_counties.geojson").write_text(json.dumps(gj, separators=(",", ":")))
kml_ids = {f["id"] for f in features}
say(f"map: {rewound} outer rings reordered to clockwise for the map library")
say(f"map: {len(features)} county outlines; in spine {len(kml_ids & set(spine['GEOID']))}; "
    f"spine without outline {len(set(spine['GEOID']) - kml_ids)}; size "
    f"{(CLEAN / 'site_counties.geojson').stat().st_size:,} bytes")

# ---------------------------------------------------------------- Benton County check
b = site[site["GEOID"] == "05007"].iloc[0]
benton = (f"Benton County, AR (05007): rent ${b['rent']:,.2f} a month in September 2026; employed residents "
          f"{int(b['Employed_2018']):,} in 2018 and {int(b['Employed_2023']):,} in 2023, a change of "
          f"{b['job_growth']:.1f} percent; some college {b['some_college']:.1f} percent; {b['arts_estab']:.0f} arts "
          f"businesses for {int(b[CONTROL]):,} residents, {b['arts_per_10k']:.2f} per 10,000; July mean "
          f"temperature {tmp.set_index('GEOID').loc['05007', 'tavg_07']:.1f} F; median household income "
          f"${b['median_income']:,.0f}; a year of rent is {b['rent_burden']:.1f} percent of that income.")
say("\n" + benton)
counts = {"rent": site["rent"].notna().sum(), "rent_burden": site["rent_burden"].notna().sum(), "job_growth": site["job_growth"].notna().sum(),
          "some_college": site["some_college"].notna().sum(), "arts_per_10k": site["arts_per_10k"].notna().sum(),
          "weather": len(tmp), "center point": site["lat"].notna().sum()}
say(f"counties with a value: {counts}")
all6 = site.dropna(subset=["rent", "rent_burden", "job_growth", "some_college", "arts_per_10k", "lat"])
all6 = all6[all6["GEOID"].isin(tmp["GEOID"])]
say(f"counties with all seven factors: {len(all6)}")

# ---------------------------------------------------------------- cleaning log section
hdr = ["| Step | Source | Column | What changed | Rows before | Rows after | Rows affected | Columns after | Control total after |",
       "|---|---|---|---|---|---|---|---|---|"]
body = [f"| {i}{k} | {s} | {c} | {w} | {b0} | {a0} | {af} | {co} | {ct} |"
        for i, (k, s, c, w, b0, a0, af, co, ct) in enumerate(steps, 1)]
lines_out = [SECTION, "",
             "Script: scripts/build_site_data.py. Spine: data_clean/county_table.csv (3,222 rows). Results: "
             "data_clean/site_counties.csv, site_temps.csv, site_rent_history.csv, site_counties.geojson. "
             "Control total on the spine: sum of POPESTIMATE2024. Step letters: F filter, C cleaning, "
             "A aggregate, J join.", ""] + hdr + body
log = LOG.read_text(encoding="utf-8") if LOG.exists() else ""
head, _, tail = log.partition(SECTION)
rest = tail.split("\n## ", 1)[1] if "\n## " in tail else ""
LOG.write_text(head.rstrip("\n") + "\n\n" + "\n".join(lines_out) + "\n" + ("\n## " + rest if rest else ""),
               encoding="utf-8")

# ---------------------------------------------------------------- data memo
md = ["# Data memo: the website's county data", "",
      "Built by scripts/build_site_data.py from the raw files in data_raw/ (see data_raw/manifest.csv for the "
      "URL, time, size, and hash of each pull). Question: where in the United States is a home still affordable "
      "on a finance salary, and what does it cost to live there?", "",
      "## Sources and columns", ""]
for name, (r, c, cols) in columns.items():
    md += [f"### {name}", "", f"{r:,} rows, {c} columns" + (" (columns used listed)" if len(cols) < c else "") + ".",
           "", "| Column | Type | Example |", "|---|---|---|"]
    md += [f"| {a} | {t} | {e} |" for a, t, e in cols] + [""]
md += ["## Missing and duplicates", ""] + [f"- {m}" for m in missing]
md += [f"- Counties with a value, out of 3,222: " + ", ".join(f"{k} {v:,}" for k, v in counts.items()) + ".",
       f"- Counties with a value in all seven factors: {len(all6):,}.", ""]
md += ["## Cleaning", "", "Every step, in order, with its row counts. Filter steps are the only steps that "
       "remove rows, and they report the count before and after.", ""] + hdr + body + [""]
md += ["## Combining", ""]
for j in joins:
    md += [f"- **{j['label']}**: key {j['key']} (text on both sides), left join onto the spine"
           + (f", {j['note']}" if j.get("note") else "") + f". Rows in: spine {j['spine_in']:,}, other "
           f"{j['other_in']:,}; rows out {j['out']:,}; matched {j['matched']:,}. Unmatched spine rows "
           f"{j['spine_un']:,} (by state {j['by_state']}), examples {j['ex_spine']}. Unmatched other rows "
           f"{j['other_un']:,}, examples {j['ex_other']}."]
md += ["", "## Check against one county", "", benton, ""]
MEMO.write_text("\n".join(md), encoding="utf-8")
say(f"wrote {LOG.relative_to(PROJECT).as_posix()} (Site data section) and {MEMO.relative_to(PROJECT).as_posix()}")
