"""Read the county gazetteer straight from its zip (nothing is extracted, so the
raw file stays as sent), record its row count in the manifest, describe it,
and look up Washington County, Arkansas.

Usage: python scripts/gazetteer_summary.py ZIPFILE
"""
import io
import sys
import zipfile
from pathlib import Path

import pandas as pd

from describe import describe
from pull import set_rows

path = Path(sys.argv[1])
with zipfile.ZipFile(path) as z:
    print("inside the zip:", [(i.filename, i.file_size) for i in z.infolist()])
    text = z.read(z.namelist()[0]).decode("utf-8-sig")

header = text.splitlines()[0]
counts = {name: header.count(sep) for name, sep in [("vertical bar", "|"), ("tab", "\t"), ("comma", ",")]}
print("separators in the header line:", counts)
sep = {"vertical bar": "|", "tab": "\t", "comma": ","}[max(counts, key=counts.get)]

d = pd.read_csv(io.StringIO(text), sep=sep, dtype=str)
d.columns = d.columns.str.strip()
set_rows(path.name, len(d))
describe(d)
print("Arkansas rows:", (d["USPS"] == "AR").sum())
print(d[(d["USPS"] == "AR") & (d["NAME"] == "Washington County")][["USPS", "GEOID", "NAME"]].to_string(index=False))
