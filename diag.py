#!/usr/bin/env python

import pdfplumber
import os

folder = "../2026"

for filename in os.listdir(folder):
    if not filename.lower().endswith(".pdf"):
        continue

    # Detect remittance files
    is_remittance = any(word in filename.lower() for word in [
        "remittance", "remmitance", "remmittance", "remit"
    ])

    if not is_remittance:
        continue

    print("\n==============================")
    print("FILE:", filename)
    print("==============================")

    full_path = os.path.join(folder, filename)

    with pdfplumber.open(full_path) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            print(f"\n--- Page {page_num} ---")

            tables = page.extract_tables()

            if not tables:
                print("No tables found on this page.")
                continue

            for t_index, table in enumerate(tables):
                print(f"\nTable {t_index + 1} headers:")
                print(table[0])  # print header row
