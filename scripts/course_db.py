"""List the tables in a DuckDB file with their row counts and columns, then run
any SQL given on the command line. The database is opened read-only, so the
raw file is never changed.

Usage: python scripts/course_db.py DBFILE ["SQL"]
"""
import sys
from pathlib import Path

import duckdb

from pull import set_rows

con = duckdb.connect(sys.argv[1], read_only=True)
tables = [r[0] for r in con.execute("select table_name from information_schema.tables order by table_name").fetchall()]
total = 0
for t in tables:
    n = con.execute(f'select count(*) from "{t}"').fetchone()[0]
    total += n
    cols = con.execute(f"select column_name, data_type from information_schema.columns where table_name = '{t}' order by ordinal_position").fetchall()
    print(f"{t}: {n} rows; columns: " + ", ".join(f"{c} ({d})" for c, d in cols))
set_rows(Path(sys.argv[1]).name, total)

if len(sys.argv) > 2:
    print("---")
    print(con.sql(sys.argv[2]))
