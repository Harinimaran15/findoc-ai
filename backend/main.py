import csv
import io

from fastapi import Depends, FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from openpyxl import Workbook
from pydantic import BaseModel, Field

import config
from backend.service import process_upload, status_for
from database import db
from document_processing.errors import DocumentError
from llm.client import LLMError
from rag.qa import answer
from schemas.invoice import ExtractedInvoice
from schemas.validation import validate_invoice

config.setup_logging()
app = FastAPI(title="FinDoc AI API")
if config.CORS_ORIGINS:
    app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS,
                       allow_methods=["*"], allow_headers=["*"])

INVOICE_COLS = ["document_id", "filename", "status", "uploaded_at", "invoice_number", "vendor_name",
                "invoice_date", "due_date", "total_amount", "currency", "issue_count"]
ITEM_COLS = ["document_id", "filename", "description", "quantity", "unit_price", "amount"]
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def get_conn():
    conn = db.connect()
    try:
        yield conn
    finally:
        conn.close()


def record(conn, doc_id: int) -> dict:
    doc = db.get_document(conn, doc_id)
    if not doc:
        raise HTTPException(404, "Invoice not found")
    found = db.get_invoice(conn, doc_id)
    inv, issues = found if found else (None, [])
    return {"document": doc, "invoice": inv, "issues": issues}


def _safe(v):
    # Stop Excel/CSV apps from running a vendor name like "=HYPERLINK(...)" as a formula.
    return "'" + v if isinstance(v, str) and v and v[0] in "=+-@\t\r" else v


@app.post("/invoices", status_code=201)
def upload(file: UploadFile, conn=Depends(get_conn)):
    data = file.file.read(config.MAX_UPLOAD_BYTES + 1)
    try:
        doc_id = process_upload(conn, data, file.filename or "")
    except DocumentError as e:
        raise HTTPException(400, str(e))
    except LLMError as e:
        raise HTTPException(502, str(e))
    return record(conn, doc_id)


@app.get("/invoices")
def list_all(conn=Depends(get_conn)):
    return db.list_invoices(conn)


# The two export routes must stay above /invoices/{doc_id}.
@app.get("/invoices/export.csv")
def export_csv(conn=Depends(get_conn)):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(INVOICE_COLS)
    for row in db.list_invoices(conn):
        w.writerow([_safe(row[k]) for k in INVOICE_COLS])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=invoices.csv"})


@app.get("/invoices/export.xlsx")
def export_xlsx(conn=Depends(get_conn)):
    wb = Workbook()
    ws = wb.active
    ws.title = "Invoices"
    ws.append(INVOICE_COLS)
    for row in db.list_invoices(conn):
        ws.append([_safe(row[k]) for k in INVOICE_COLS])
    items = wb.create_sheet("Line items")
    items.append(ITEM_COLS)
    for row in db.list_line_items(conn):
        items.append([_safe(row[k]) for k in ITEM_COLS])
    buf = io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(), media_type=XLSX,
                    headers={"Content-Disposition": "attachment; filename=invoices.xlsx"})


@app.get("/invoices/{doc_id}")
def get_one(doc_id: int, conn=Depends(get_conn)):
    return record(conn, doc_id)


@app.put("/invoices/{doc_id}")
def update(doc_id: int, inv: ExtractedInvoice, conn=Depends(get_conn)):
    """Save user corrections (human review), re-run validation."""
    if not db.get_document(conn, doc_id):
        raise HTTPException(404, "Invoice not found")
    issues = validate_invoice(inv)
    db.save_invoice(conn, doc_id, inv, issues)
    db.set_status(conn, doc_id, status_for(issues))
    return record(conn, doc_id)


@app.delete("/invoices/{doc_id}", status_code=204)
def delete(doc_id: int, conn=Depends(get_conn)):
    if not db.delete_document(conn, doc_id):
        raise HTTPException(404, "Invoice not found")


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    document_id: int | None = None


@app.post("/ask")
def ask(req: AskRequest, conn=Depends(get_conn)):
    try:
        return answer(conn, req.question, req.document_id)
    except LLMError as e:
        raise HTTPException(502, str(e))
