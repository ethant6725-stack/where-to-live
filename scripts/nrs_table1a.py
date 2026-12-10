"""Turn Table 1a (seasonally adjusted) on page 3 of the Census New Residential
Sales PDF into a CSV with one row per month, then cross-check it against the
page 1 text.

Usage: python scripts/nrs_table1a.py PDFFILE OUTCSV
"""
import re
import sys

import pandas as pd
import pdfplumber

from describe import describe

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
COLUMNS = ["sold_us", "sold_northeast", "sold_midwest", "sold_south", "sold_west",
           "for_sale_us", "for_sale_northeast", "for_sale_midwest", "for_sale_south",
           "for_sale_west", "months_supply", "median_price", "average_price"]

with pdfplumber.open(sys.argv[1]) as pdf:
    page1 = pdf.pages[0].extract_text()
    page3 = pdf.pages[2].extract_text()

# Table 1a runs from its title to its "Average RSE" line
block = page3[page3.index("Table 1a"):page3.index("Average RSE")]
rows, year = [], None
for line in block.splitlines():
    line = line.strip()
    if re.fullmatch(r"\d{4}", line):
        year = int(line)
        continue
    m = re.match(r"(" + "|".join(MONTHS) + r")\s*(\((r|p)\))?[\s.]*(.*)$", line)
    if not m:
        continue
    values = m.group(4).split()
    if len(values) != len(COLUMNS):
        sys.exit(f"{m.group(1)} {year}: expected {len(COLUMNS)} values, found {len(values)}: {values}")
    status = {"r": "revised", "p": "preliminary"}.get(m.group(3), "")
    rows.append([f"{year}-{MONTHS.index(m.group(1)) + 1:02d}", status] +
                ["" if v == "X" else v.replace(",", "") for v in values])

t = pd.DataFrame(rows, columns=["month", "status"] + COLUMNS)
t.to_csv(sys.argv[2], index=False)
print(f"saved {sys.argv[2]}")
describe(t.replace("", None))
print("columns that are X (not applicable) in every month:", [c for c in COLUMNS if (t[c] == "").all()])

# Cross-checks against the page 1 text and the table's own arithmetic
def num(s):
    return float(s.replace(",", ""))

last = t.iloc[-1]
print("latest month:", last.to_dict())
checks = {
    "houses sold matches page 1": num(re.search(r"Houses Sold1?: ([\d,]+)", page1).group(1)) == float(last.sold_us) * 1000,
    "houses for sale matches page 1": num(re.search(r"For Sale2?: ([\d,]+)", page1).group(1)) == float(last.for_sale_us) * 1000,
    "months' supply matches page 1": float(re.search(r"supply of ([\d.]+) months", page1).group(1)) == float(last.months_supply),
    "previous month sold matches page 1": float(t.iloc[-2].sold_us) * 1000 == num(re.search(r"above the \w+ \d{4} rate of ([\d,]+)", page1).group(1)),
    "year-ago month sold matches page 1": float(t.iloc[0].sold_us) * 1000 == num(re.search(r"below\s+the \w+ \d{4} rate of ([\d,]+)", page1).group(1)),
}
for name, ok in checks.items():
    print(f"{name}: {ok}")
regions = t[["sold_northeast", "sold_midwest", "sold_south", "sold_west"]].astype(int).sum(axis=1)
gap = (regions - t.sold_us.astype(int)).abs()
print("months where the four regions add to the U.S. total exactly:", (gap == 0).sum(), "of", len(t), "; largest gap:", gap.max())
