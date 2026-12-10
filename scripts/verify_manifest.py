"""Check every raw file against data_raw/manifest.csv: each file has a row,
each row has a file, and each file's size and SHA-256 hash still match what
was recorded at the pull. A mismatch means the file changed after it was
downloaded (for example, saved from Excel). Nothing is ever modified.

Usage: python scripts/verify_manifest.py
Exit code is 0 when everything matches, 1 otherwise.
"""
import hashlib
import sys

from pull import MANIFEST, RAW, read_manifest


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


rows = read_manifest()
listed = [r["file_name"] for r in rows]
on_disk = sorted(p.name for p in RAW.iterdir() if p.is_file() and p != MANIFEST)
problems = 0

for name in sorted(set(on_disk) - set(listed)):
    print(f"NOT IN MANIFEST  {name}")
    problems += 1
for name in sorted({n for n in listed if listed.count(n) > 1}):
    print(f"DUPLICATE ROW    {name}")
    problems += 1

for r in rows:
    path = RAW / r["file_name"]
    if not path.exists():
        status = "MISSING"
    else:
        try:
            size_ok = path.stat().st_size == int(r["size_bytes"])
            hash_ok = sha256(path) == r["sha256"]
            status = "ok" if size_ok and hash_ok else "CHANGED" + ("" if size_ok else " (size differs)")
        except PermissionError:
            status = "LOCKED (open in another program, such as Excel)"
    if status != "ok":
        problems += 1
    print(f"{status:<16} {r['file_name']}")

print(f"\n{len(rows)} manifest rows, {len(on_disk)} files, {problems} problem(s)")
sys.exit(1 if problems else 0)
