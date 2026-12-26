# 3-minute demo

1. **Problem (15s):** "Finance teams re-type invoice data by hand. FinDoc AI automates it and flags mistakes."
2. **Digital PDF (30s):** Upload `invoice_acme.pdf`. Say it was read from the PDF text layer, no OCR.
3. **Scanned image (30s):** Upload `invoice_acme.png`. Say it went through Tesseract OCR and Gemini returned the same fields.
4. **Validation (45s):** Upload `invoice_bad_total.pdf`. Show the red error: subtotal + tax does not equal the total.
   Fix the total in the form, save, and show it flip to "validated". Stress the human-in-the-loop point.
5. **History + CSV (15s):** Open History and download the CSV.
6. **RAG (30s):** Ask "Who is the vendor?" and "Which invoices are from Zenith?". Open "Sources used" and show the answer is grounded in retrieved chunks.
7. **Close (15s):** Mention the tests, CI, and that it runs on free tools only.
