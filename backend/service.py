import hashlib
import logging

from database import db
from document_processing.extractor import extract_text
from llm.extractor import extract_invoice
from rag.store import index_document
from schemas.validation import validate_invoice

log = logging.getLogger(__name__)


def status_for(issues) -> str:
    return "needs_review" if any(i.severity == "error" for i in issues) else "validated"


def process_upload(conn, data: bytes, filename: str) -> int:
    """Upload -> OCR -> Gemini -> validate -> store -> index. Returns the document id."""
    file_hash = hashlib.sha256(data).hexdigest()
    existing = db.get_document_by_hash(conn, file_hash)
    if existing and existing["status"] != "failed":
        return existing["id"]  # same file already processed
    if existing:
        db.delete_document(conn, existing["id"])  # retry a failed one

    result = extract_text(data, filename)  # raises DocumentError before anything is stored
    doc_id = db.add_document(conn, filename, file_hash, result.method, result.text)
    try:
        inv = extract_invoice(result.text)
        issues = validate_invoice(inv)
        db.save_invoice(conn, doc_id, inv, issues)
        index_document(conn, doc_id, result.text)
    except Exception as e:
        log.exception("Processing failed for %s", filename)
        conn.rollback()  # the session may be mid-failure if the error came from the database
        db.set_status(conn, doc_id, "failed", str(e)[:500])
        raise
    db.set_status(conn, doc_id, status_for(issues))
    return doc_id
