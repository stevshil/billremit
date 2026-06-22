#!/usr/bin/env python

import pdfplumber
import os, sys, re
import pandas as pd


# ---------------------------------------------------------
# INVOICE EXTRACTION
# ---------------------------------------------------------
def find_column_index(headers, keywords):
    normalized = [(h or "").strip().lower() for h in headers]
    for i, h in enumerate(normalized):
        for kw in keywords:
            if kw in h:
                return i
    return None


def extract_invoice_pdf_data(pdf_path):
    wo_id = None
    invoice_no = None

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            tables = page.extract_tables()

            # Try tables first
            for table in tables:
                headers = table[0]

                # WO Id
                if not wo_id:
                    idx = find_column_index(headers, ["wo id", "work order", "wo"])
                    if idx is not None:
                        for row in table[1:]:
                            if len(row) > idx and row[idx]:
                                wo_id = row[idx].strip()
                                break

                # Invoice No.
                if not invoice_no:
                    idx = find_column_index(headers, ["invoice no", "invoice number", "invoice #"])
                    if idx is not None:
                        for row in table[1:]:
                            if len(row) > idx and row[idx]:
                                invoice_no = row[idx].strip()
                                break

            # Fallback text search
            text = page.extract_text() or ""

            if not invoice_no:
                m = re.search(r"Supplier Invoice #\s*:\s*([A-Za-z0-9\-\/]+)", text, re.I)
                if m:
                    invoice_no = m.group(1)

            if not wo_id:
                m = re.search(r"Totam WO #\s*:\s*([A-Za-z0-9\-\/]+)", text, re.I)
                if m:
                    wo_id = m.group(1)

    return wo_id, invoice_no


# ---------------------------------------------------------
# REMITTANCE EXTRACTION (MULTI-PAGE + MULTI-TABLE + FILENAME)
# ---------------------------------------------------------
def extract_bill_no(pdf_path, filename):
    bill_no = None

    # 1. Extract from filename (guaranteed fallback)
    m = re.search(r"Bill\s*([0-9]{3,})", filename, re.I)
    if m:
        bill_no = m.group(1)

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:

            # 2. Extract from ALL text on the page
            text = page.extract_text() or ""

            patterns = [
                r"Bill\s*No\.?\s*[:\-]?\s*([0-9]+)",
                r"Bill\s*Number\s*[:\-]?\s*([0-9]+)",
                r"Bill#\s*([0-9]+)",
                r"Bill\s*([0-9]{3,})",
            ]

            for p in patterns:
                m = re.search(p, text, re.I)
                if m:
                    return m.group(1)

            # 3. Extract from ALL tables on the page
            tables = page.extract_tables()
            for table in tables:
                for row in table:
                    for cell in row:
                        if not cell:
                            continue
                        cell_text = str(cell)

                        for p in patterns:
                            m = re.search(p, cell_text, re.I)
                            if m:
                                return m.group(1)

    return bill_no  # fallback to filename value


# ---------------------------------------------------------
# MAIN PROCESSING
# ---------------------------------------------------------
def process_all_pdfs(folder_path):
    invoice_records = []
    remittance_records = []

    for filename in os.listdir(folder_path):
        if not filename.lower().endswith(".pdf"):
            continue

        full_path = os.path.join(folder_path, filename)

        # Detect remittance files
        is_remittance = any(word in filename.lower() for word in [
            "remittance", "remmitance", "remmittance", "remit"
        ])

        if is_remittance:
            bill_no = extract_bill_no(full_path, filename)
            remittance_records.append({
                "Remittance File": filename,
                "Bill No.": bill_no
            })
        else:
            wo_id, invoice_no = extract_invoice_pdf_data(full_path)
            invoice_records.append({
                "Invoice File": filename,
                "WO Id": wo_id,
                "Invoice No.": invoice_no
            })

    df_invoices = pd.DataFrame(invoice_records)
    df_remit = pd.DataFrame(remittance_records)

    # Merge: Invoice No ↔ Bill No
    final_df = df_invoices.merge(
        df_remit,
        left_on="Invoice No.",
        right_on="Bill No.",
        how="left"
    )

    # REMOVE rows where Bill No is NaN
    final_df = final_df[final_df["Bill No."].notna()]

    return final_df


# ---------------------------------------------------------
# RUN
# ---------------------------------------------------------
folder = sys.argv[1]

final_table = process_all_pdfs(folder)

print(final_table)
