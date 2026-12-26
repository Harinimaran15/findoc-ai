from schemas.validation import validate_invoice
from tests.helpers import good


def fields(issues):
    return {i.field for i in issues}


def test_valid_invoice_has_no_issues():
    assert validate_invoice(good()) == []


def test_missing_mandatory():
    f = fields(validate_invoice(good(invoice_number=None, vendor_name=" ", total_amount=None)))
    assert {"invoice_number", "vendor_name", "total_amount"} <= f


def test_bad_date():
    assert "invoice_date" in fields(validate_invoice(good(invoice_date="01/03/2025")))


def test_due_before_invoice():
    assert "due_date" in fields(validate_invoice(good(due_date="2025-02-01")))


def test_negative_number():
    assert "tax_amount" in fields(validate_invoice(good(tax_amount=-5)))


def test_total_mismatch():
    assert "total_amount" in fields(validate_invoice(good(total_amount=1300)))


def test_subtotal_vs_line_items():
    assert "subtotal" in fields(validate_invoice(good(subtotal=900)))


def test_bad_gstin_is_warning_only():
    issues = validate_invoice(good(gstin="BAD"))
    assert [(i.field, i.severity) for i in issues] == [("gstin", "warning")]


def test_rounding_within_tolerance():
    assert validate_invoice(good(total_amount=1180.01)) == []
