import pytest
from sqlalchemy import text

from database import db
from tests.helpers import good


@pytest.fixture
def conn(tmp_path):
    c = db.connect(str(tmp_path / "t.db"))
    yield c
    c.close()


def count(conn, table):
    return conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()


def test_roundtrip(conn):
    doc = db.add_document(conn, "a.pdf", "h1", "pdf_text", "text")
    db.save_invoice(conn, doc, good(), [])
    inv, issues = db.get_invoice(conn, doc)
    assert inv == good() and issues == []


def test_save_again_replaces_items(conn):
    doc = db.add_document(conn, "a.pdf", "h1", "pdf_text", "text")
    db.save_invoice(conn, doc, good(), [])
    db.save_invoice(conn, doc, good(line_items=[], vendor_name="New"), [])
    inv, _ = db.get_invoice(conn, doc)
    assert inv.vendor_name == "New" and inv.line_items == []
    assert count(conn, "line_items") == 0


def test_list_and_lookup_by_hash(conn):
    doc = db.add_document(conn, "a.pdf", "h1", "pdf_text", "text")
    assert db.get_document_by_hash(conn, "h1")["id"] == doc
    rows = db.list_invoices(conn)
    assert rows[0]["filename"] == "a.pdf" and rows[0]["issue_count"] == 0


def test_list_line_items(conn):
    doc = db.add_document(conn, "a.pdf", "h1", "pdf_text", "text")
    db.save_invoice(conn, doc, good(), [])
    items = db.list_line_items(conn)
    assert [i["description"] for i in items] == ["A", "B"] and items[0]["filename"] == "a.pdf"


def test_set_status(conn):
    doc = db.add_document(conn, "a.pdf", "h1", "pdf_text", "text")
    db.set_status(conn, doc, "failed", "boom")
    d = db.get_document(conn, doc)
    assert d["status"] == "failed" and d["error"] == "boom"


def test_delete_cascades(conn):
    doc = db.add_document(conn, "a.pdf", "h1", "pdf_text", "text")
    db.save_invoice(conn, doc, good(), [])
    db.add_chunks(conn, doc, ["c"], [[0.1, 0.2]])
    assert db.delete_document(conn, doc)
    for t in ("invoices", "line_items", "chunks"):
        assert count(conn, t) == 0
    assert not db.delete_document(conn, doc)
