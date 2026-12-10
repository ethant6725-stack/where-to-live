"""Download one file into data_raw/ exactly as the server sent it and log it in
data_raw/manifest.csv.

Usage: python scripts/pull.py URL NAME EXT [--browser | --identify]
  NAME  file name stem, e.g. MORTGAGE30US
  EXT   file extension, e.g. csv
  --browser   send browser-like headers (for servers that refuse scripts)
  --identify  send a descriptive User-Agent naming this project (for sites
              such as Wikipedia whose policy asks scripts to identify themselves)

Row count is filled in for CSV files; for other formats it is left blank and
set later with set_rows() once the file has been read correctly.
"""
import csv
import hashlib
import sys
from datetime import datetime
from pathlib import Path

import requests

PROJECT = Path(__file__).resolve().parent.parent
RAW = PROJECT / "data_raw"
MANIFEST = RAW / "manifest.csv"
FIELDS = ["file_name", "url", "pulled_at", "size_bytes", "sha256", "row_count"]
BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
IDENTIFY_HEADERS = {
    "User-Agent": "fda1-housing/1.0 (university course project, one-off data pull) "
    f"python-requests/{requests.__version__}",
}


def target_path(name, ext, day):
    """Raw files are never overwritten: a second pull on the same day gets _2, _3, ..."""
    path = RAW / f"{name}_{day}.{ext}"
    n = 2
    while path.exists():
        path = RAW / f"{name}_{day}_{n}.{ext}"
        n += 1
    return path


def csv_rows(path):
    # Some publishers (Census population estimates) send Latin-1, not UTF-8.
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            with open(path, newline="", encoding=encoding) as f:
                return sum(1 for _ in csv.reader(f)) - 1
        except UnicodeDecodeError:
            continue


def read_manifest():
    if not MANIFEST.exists():
        return []
    with open(MANIFEST, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_manifest(rows):
    with open(MANIFEST, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def set_rows(file_name, row_count):
    rows = read_manifest()
    for r in rows:
        if r["file_name"] == file_name:
            r["row_count"] = str(row_count)
    write_manifest(rows)


def pull(url, name, ext, headers=None):
    RAW.mkdir(exist_ok=True)
    resp = requests.get(url, headers=headers, timeout=120)
    resp.raise_for_status()
    body = resp.content
    now = datetime.now().astimezone()
    path = target_path(name, ext, now.date().isoformat())
    path.write_bytes(body)
    entry = {
        "file_name": path.name,
        "url": url,
        "pulled_at": now.isoformat(timespec="seconds"),
        "size_bytes": len(body),
        "sha256": hashlib.sha256(body).hexdigest(),
        "row_count": csv_rows(path) if ext == "csv" else "",
    }
    write_manifest(read_manifest() + [entry])
    for k, v in entry.items():
        print(f"{k}: {v}")
    return path


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    headers = BROWSER_HEADERS if "--browser" in sys.argv else IDENTIFY_HEADERS if "--identify" in sys.argv else None
    pull(args[0], args[1], args[2], headers=headers)
