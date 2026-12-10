"""Extract the table of counties from the saved Wikipedia page into a CSV.
Cells are taken as text, exactly as the page shows them (FIPS codes keep any
leading zeros); only footnote markers like [1] are removed from headers.

Usage: python scripts/wiki_ar_counties.py HTMLFILE OUTCSV
"""
import re
import sys
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

from describe import describe
from pull import set_rows


def clean(cell):
    return re.sub(r"\s+", " ", cell.get_text()).strip()


soup = BeautifulSoup(Path(sys.argv[1]).read_text(encoding="utf-8"), "lxml")
for ref in soup.select("sup.reference"):  # footnote links such as [1]
    ref.decompose()
for br in soup.find_all("br"):  # keep line breaks inside a cell as spaces
    br.replace_with(" ")
table = next(t for t in soup.select("table.wikitable")
             if "FIPS code" in [clean(th) for th in t.select("tr")[0].find_all("th")])
lines = table.select("tr")
header = [re.sub(r"\s*\[\s*\d+\s*\]", "", clean(c)) for c in lines[0].find_all(["th", "td"])]
rows = [[clean(c) for c in tr.find_all(["th", "td"])] for tr in lines[1:]]
rows = [r for r in rows if len(r) == len(header)]

t = pd.DataFrame(rows, columns=header)
t.to_csv(sys.argv[2], index=False)
set_rows(Path(sys.argv[1]).name, len(t))
print(f"saved {sys.argv[2]}")
describe(t.replace("", None))
print(t[t["County"].str.startswith(("Benton", "Pulaski", "Washington"))][["County", "FIPS code", "Population"]].to_string(index=False))
