"""Print the text of chosen pages of a PDF, as pdfplumber lays it out.

Usage: python scripts/pdf_text.py FILE PAGE [PAGE ...]   (pages count from 1)
"""
import sys

import pdfplumber

with pdfplumber.open(sys.argv[1]) as pdf:
    print("pages in file:", len(pdf.pages))
    for n in map(int, sys.argv[2:]):
        print(f"===== page {n} =====")
        print(pdf.pages[n - 1].extract_text(layout=True))
