import io

import fitz
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

import config
from backend import main, service
from rag import qa, store
from tests.helpers import fake_embed, good


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite:///{tmp_path / 'api.db'}")
    monkeypatch.setattr(store, "embed", fake_embed)
    monkeypatch.setattr(service, "extract_invoice", lambda text: good())
    return TestClient(main.app)


def pdf(text="Invoice INV-1 from Acme total 1180.00 INR"):
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), text)
    return doc.tobytes()


def upload(client, data=None, name="a.pdf"):
    return client.post("/invoices", files={"file": (name, data or pdf())})


def test_upload_validates_and_stores(client):
    r = upload(client)
    assert r.status_code == 201
    body = r.json()
    assert body["document"]["status"] == "validated" and body["invoice"]["vendor_name"] == "Acme"
    assert len(client.get("/invoices").json()) == 1


def test_duplicate_upload_is_not_reprocessed(client):
    upload(client)
    upload(client)
    assert len(client.get("/invoices").json()) == 1


def test_rejects_bad_file(client):
    assert upload(client, b"not a pdf", "a.pdf").status_code == 400


def test_update_revalidates(client):
    doc_id = upload(client).json()["document"]["id"]
    bad = good(total_amount=5).model_dump()
    r = client.put(f"/invoices/{doc_id}", json=bad)
    assert r.json()["document"]["status"] == "needs_review" and r.json()["issues"]


def test_csv_export_and_formula_guard(client):
    doc_id = upload(client).json()["document"]["id"]
    client.put(f"/invoices/{doc_id}", json=good(vendor_name="=HYPERLINK(1)").model_dump())
    text = client.get("/invoices/export.csv").text
    assert text.startswith("document_id,") and "'=HYPERLINK(1)" in text


def test_xlsx_export_has_two_sheets_and_formula_guard(client):
    doc_id = upload(client).json()["document"]["id"]
    client.put(f"/invoices/{doc_id}", json=good(vendor_name="=HYPERLINK(1)").model_dump())
    r = client.get("/invoices/export.xlsx")
    wb = load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames == ["Invoices", "Line items"]
    vendor_col = [c.value for c in wb["Invoices"][1]].index("vendor_name")
    assert wb["Invoices"][2][vendor_col].value == "'=HYPERLINK(1)"
    assert wb["Line items"].max_row == 3  # header + 2 items


def test_delete(client):
    doc_id = upload(client).json()["document"]["id"]
    assert client.delete(f"/invoices/{doc_id}").status_code == 204
    assert client.get(f"/invoices/{doc_id}").status_code == 404


def test_ask(client, monkeypatch):
    upload(client)
    monkeypatch.setattr(qa, "ask_llm", lambda prompt: "Acme [a.pdf]")
    r = client.post("/ask", json={"question": "who is the vendor?"})
    assert r.json()["answer"] == "Acme [a.pdf]" and r.json()["sources"]
