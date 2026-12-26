"""Creates 3 PDFs (one deliberately wrong) and a scanned-style PNG."""
from pathlib import Path

import fitz

OUT = Path(__file__).parent


def make(name, vendor, gstin, number, items, total=None, png=False):
    subtotal = sum(q * p for _, q, p in items)
    tax = round(subtotal * 0.18, 2)
    total = subtotal + tax if total is None else total
    lines = ["TAX INVOICE", f"Vendor: {vendor}", f"GSTIN: {gstin}", f"Invoice No: {number}",
             "Invoice Date: 2025-03-01", "Due Date: 2025-03-31", "",
             "Description          Qty   Unit Price   Amount"]
    lines += [f"{d:<20}{q:>4}{p:>13.2f}{q * p:>10.2f}" for d, q, p in items]
    lines += ["", f"Subtotal: {subtotal:.2f}", f"GST (18%): {tax:.2f}", f"Total: INR {total:.2f}"]
    doc = fitz.open()
    page = doc.new_page()
    for n, line in enumerate(lines):
        page.insert_text((72, 72 + 18 * n), line, fontsize=11)
    doc.save(OUT / f"{name}.pdf")
    if png:
        page.get_pixmap(dpi=200).save(OUT / f"{name}.png")


make("invoice_acme", "Acme Synthetic Supplies Pvt Ltd", "27ABCDE1234F1Z5", "INV-2025-0042",
     [("Widget A", 2, 300.0), ("Widget B", 1, 400.0)], png=True)
make("invoice_zenith", "Zenith Traders LLP", "29ZXCVB5678K1Z2", "ZT-0099",
     [("Consulting hours", 10, 150.0)])
make("invoice_bad_total", "Globex Demo Ltd", "07QWERT9012L1Z8", "GX-7",
     [("Gadget", 4, 250.0)], total=1300.0)  # should be 1180: shows validation catching it
