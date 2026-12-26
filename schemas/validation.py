import re
from datetime import date

from schemas.invoice import ExtractedInvoice, Issue

TOL = 0.02  # rounding tolerance in currency units
GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
MANDATORY = ("invoice_number", "vendor_name", "invoice_date", "total_amount")
NUMERIC = ("subtotal", "tax_amount", "total_amount")


def _parse(s: str | None):
    try:
        return date.fromisoformat(s)
    except (TypeError, ValueError):
        return None


def validate_invoice(inv: ExtractedInvoice) -> list[Issue]:
    issues: list[Issue] = []

    def add(field, msg, sev="error"):
        issues.append(Issue(field=field, message=msg, severity=sev))

    for f in MANDATORY:
        v = getattr(inv, f)
        if v is None or (isinstance(v, str) and not v.strip()):
            add(f, "Missing required value")

    dates = {}
    for f in ("invoice_date", "due_date"):
        v = getattr(inv, f)
        if v:
            dates[f] = _parse(v)
            if dates[f] is None:
                add(f, f"'{v}' is not a valid YYYY-MM-DD date")
    if dates.get("invoice_date") and dates.get("due_date") and dates["due_date"] < dates["invoice_date"]:
        add("due_date", "Due date is before the invoice date")

    for f in NUMERIC:
        v = getattr(inv, f)
        if v is not None and v < 0:
            add(f, "Must not be negative")

    if inv.gstin and not GSTIN_RE.match(inv.gstin.strip().upper()):
        add("gstin", "Does not look like a valid 15-character GSTIN", "warning")

    for n, li in enumerate(inv.line_items, 1):
        if None not in (li.quantity, li.unit_price, li.amount) and abs(li.quantity * li.unit_price - li.amount) > TOL:
            add(f"line_items[{n}]", "Quantity x unit price does not equal amount", "warning")

    amounts = [li.amount for li in inv.line_items]
    if inv.subtotal is not None and amounts and None not in amounts and abs(sum(amounts) - inv.subtotal) > TOL:
        add("subtotal", f"Line items sum to {sum(amounts):.2f} but subtotal is {inv.subtotal:.2f}")

    if None not in (inv.subtotal, inv.tax_amount, inv.total_amount):
        expected = inv.subtotal + inv.tax_amount
        if abs(expected - inv.total_amount) > TOL:
            add("total_amount", f"Subtotal + tax is {expected:.2f} but total is {inv.total_amount:.2f}")
    return issues
