"""Compute the evidence for the Section 8 Judgment questions from the raw files.

Usage: python scripts/judgment_numbers.py
"""
import zipfile
import io

import pandas as pd

from pull import RAW

print("== Q1: course county table")
c = pd.read_csv(RAW / "counties_2026-10-22.csv", dtype={"fips": str})
with zipfile.ZipFile(RAW / "2025_Gaz_counties_national_2026-10-21.zip") as z:
    gaz = pd.read_csv(io.StringIO(z.read(z.namelist()[0]).decode("utf-8-sig")), sep="|", dtype=str)
print("missing values in any column:", int(c.isna().sum().sum()))
print(f"counties in table: {len(c)} of {len(gaz)} in the gazetteer ({len(c) / len(gaz):.0%})")
print("states represented:", c.state.nunique())
in_table = gaz.GEOID.isin(c.fips)
ar = gaz[gaz.USPS == "AR"]
print(f"Arkansas counties in table: {ar.GEOID.isin(c.fips).sum()} of {len(ar)}")
print("distinct salary values per state (max over states):", c.groupby("state").salary.nunique().max())
print("distinct cost_of_living values per state (max over states):", c.groupby("state").cost_of_living.nunique().max())
z = pd.read_csv(RAW / "County_zori_uc_sfrcondomfr_sm_month_2026-10-21.csv", dtype=str)
print("Zillow rent file counties:", len(z))

print("\n== Q2: 30-year mortgage rate (file pulled 2026-10-13, ends 2026-10-08)")
f = pd.read_csv(RAW / "MORTGAGE30US_2026-10-13.csv", parse_dates=["observation_date"])
r = f.MORTGAGE30US
latest = r.iloc[-1]
print(f"latest {latest} on {f.observation_date.iloc[-1].date()}; mean since 1971 {r.mean():.2f}; median {r.median():.2f}")
hi = f.loc[r.idxmax()]; lo = f.loc[r.idxmin()]
print(f"highest {hi.MORTGAGE30US} ({hi.observation_date.date()}); lowest {lo.MORTGAGE30US} ({lo.observation_date.date()})")
print(f"share of all weeks with a lower rate than latest: {(r < latest).mean():.0%}")
for start in ["1971", "1990", "2000", "2008", "2010"]:
    s = f[f.observation_date >= start]
    print(f"  since {start}: mean {s.MORTGAGE30US.mean():.2f}; weeks at or above {latest}: {(s.MORTGAGE30US >= latest).mean():.0%}")
s = f[f.observation_date >= "2001-01-01"]
print(f"weeks since 2001 at or above {latest}: {(s.MORTGAGE30US >= latest).sum()} of {len(s)}; last week before 2022 at or above it: "
      f"{f[(f.observation_date < '2022-01-01') & (r >= latest)].observation_date.max().date()}")
by_decade = f.groupby(f.observation_date.dt.year // 10 * 10).MORTGAGE30US.mean().round(2)
print("mean by decade:", by_decade.to_dict())

print("\n== Q4: FEMA declarations since 2015")
d = pd.read_csv(RAW / "DisasterDeclarationsSummaries_2015on_2026-10-22.csv", dtype=str)
names = gaz.assign(st=gaz.GEOID.str[:2])[["st", "USPS"]].drop_duplicates()
d = d.merge(names, left_on="fipsStateCode", right_on="st", how="left")
counties_per_state = gaz.groupby("USPS").size()
t = d.groupby("USPS").agg(rows=("disasterNumber", "size"), disasters=("disasterNumber", "nunique"))
t["major_disasters_DR"] = d[d.declarationType == "DR"].groupby("USPS").disasterNumber.nunique()
t["counties_in_state"] = counties_per_state
t["rows_per_disaster"] = (t.rows / t.disasters).round(1)
t["rank_by_rows"] = t.rows.rank(ascending=False, method="min").astype(int)
t["rank_by_disasters"] = t.disasters.rank(ascending=False, method="min").astype(int)
print(t.sort_values("rows", ascending=False).head(6).to_string())
print("top by distinct disasters:")
print(t.sort_values("disasters", ascending=False).head(6)[["disasters", "major_disasters_DR", "rows"]].to_string())
print("Texas incident types (rows):", d[d.USPS == "TX"].incidentType.value_counts().head(4).to_dict())
covid = d[d.incidentType.str.contains("Biological", na=False)]
print(f"rows that are Biological (COVID-19 era): {len(covid)} of {len(d)}")

print("\n== Q5: matching FEMA codes to the course table")
benton = d[(d.fipsStateCode == "05") & (d.fipsCountyCode == "007")]
print("Benton County AR rows in FEMA file (codes as text):", len(benton))
as_numbers = (d.fipsStateCode.astype(int).astype(str) + d.fipsCountyCode.astype(int).astype(str))
print("Benton written as joined whole numbers:", "5" + "7", "| course fips:", c[c.county.eq("Benton County") & c.state.eq("AR")].fips.tolist())
print("FEMA rows that would match the course table if codes were read as numbers and glued:", as_numbers.isin(c.fips).sum())
gaz["glued"] = gaz.GEOID.str[:2].astype(int).astype(str) + gaz.GEOID.str[2:].astype(int).astype(str)
amb = gaz.groupby("glued").filter(lambda x: len(x) > 1)
print("counties whose glued number-code is shared with another county:", len(amb), "in", amb.glued.nunique(), "codes;",
      "e.g. 121 ->", gaz[gaz.glued == "121"][["GEOID", "NAME", "USPS"]].values.tolist())
padded = d.fipsStateCode.str.zfill(2) + d.fipsCountyCode.str.zfill(3)
print("FEMA rows that match the course table with 2+3 digit text codes:", padded.isin(c.fips).sum())
