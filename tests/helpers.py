import zlib

import numpy as np

from schemas.invoice import ExtractedInvoice, LineItem


def good(**kw) -> ExtractedInvoice:
    base = dict(
        invoice_number="INV-1", vendor_name="Acme", invoice_date="2025-03-01",
        due_date="2025-03-31", gstin="27ABCDE1234F1Z5", subtotal=1000, tax_amount=180,
        total_amount=1180, currency="INR",
        line_items=[
            LineItem(description="A", quantity=2, unit_price=300, amount=600),
            LineItem(description="B", quantity=1, unit_price=400, amount=400),
        ],
    )
    return ExtractedInvoice(**{**base, **kw})


def fake_embed(texts):
    """Deterministic bag-of-words hashing, so tests never download a model."""
    out = np.zeros((len(texts), 64), dtype="float32")
    for i, t in enumerate(texts):
        for w in t.lower().split():
            out[i, zlib.crc32(w.encode()) % 64] += 1
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
