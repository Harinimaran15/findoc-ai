"""Persistence via SQLAlchemy: PostgreSQL in production, SQLite for local runs and tests.

Functions take a `conn` (a SQLAlchemy Session) from `connect()`.
"""
import json
from datetime import datetime, timezone
from typing import Optional

import numpy as np
from sqlalchemy import Float, ForeignKey, LargeBinary, String, Text, create_engine, event, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship

import config
from schemas.invoice import ExtractedInvoice, Issue, LineItem

INV_FIELDS = [f for f in ExtractedInvoice.model_fields if f != "line_items"]


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)  # naive UTC: portable across SQLite/Postgres/Excel


class Base(DeclarativeBase):
    pass


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    filename: Mapped[str] = mapped_column(String(255))
    file_hash: Mapped[str] = mapped_column(String(64), unique=True)
    uploaded_at: Mapped[datetime] = mapped_column(default=_now)
    status: Mapped[str] = mapped_column(String(32), default="uploaded")
    error: Mapped[Optional[str]] = mapped_column(Text)
    ocr_method: Mapped[Optional[str]] = mapped_column(String(16))
    raw_text: Mapped[Optional[str]] = mapped_column(Text, deferred=True)
    invoice: Mapped[Optional["Invoice"]] = relationship(
        back_populates="document", cascade="all, delete-orphan", uselist=False)
    chunks: Mapped[list["Chunk"]] = relationship(cascade="all, delete-orphan")


class Invoice(Base):
    __tablename__ = "invoices"
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), unique=True)
    invoice_number: Mapped[Optional[str]] = mapped_column(String(128))
    vendor_name: Mapped[Optional[str]] = mapped_column(String(255))
    invoice_date: Mapped[Optional[str]] = mapped_column(String(32))
    due_date: Mapped[Optional[str]] = mapped_column(String(32))
    gstin: Mapped[Optional[str]] = mapped_column(String(32))
    # shortcut: Float for money. Switch to Numeric(14, 2) before using this for real accounting.
    subtotal: Mapped[Optional[float]] = mapped_column(Float)
    tax_amount: Mapped[Optional[float]] = mapped_column(Float)
    total_amount: Mapped[Optional[float]] = mapped_column(Float)
    currency: Mapped[Optional[str]] = mapped_column(String(8))
    issues_json: Mapped[str] = mapped_column(Text, default="[]")
    document: Mapped["Document"] = relationship(back_populates="invoice")
    line_items: Mapped[list["LineItemRow"]] = relationship(
        cascade="all, delete-orphan", order_by="LineItemRow.id")


class LineItemRow(Base):
    __tablename__ = "line_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"))
    description: Mapped[Optional[str]] = mapped_column(Text)
    quantity: Mapped[Optional[float]] = mapped_column(Float)
    unit_price: Mapped[Optional[float]] = mapped_column(Float)
    amount: Mapped[Optional[float]] = mapped_column(Float)


class Chunk(Base):
    __tablename__ = "chunks"
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    chunk_index: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[bytes] = mapped_column(LargeBinary)  # float32 vector; FAISS index is built from these


_engines: dict = {}


def _engine(url: str):
    if url not in _engines:
        if url.startswith("sqlite"):
            engine = create_engine(url, connect_args={"check_same_thread": False})

            @event.listens_for(engine, "connect")
            def _fk_on(dbapi_conn, _):
                dbapi_conn.execute("PRAGMA foreign_keys=ON")
        else:
            engine = create_engine(url, pool_pre_ping=True)
        Base.metadata.create_all(engine)  # shortcut: no migrations; add Alembic when the schema starts changing
        _engines[url] = engine
    return _engines[url]


def connect(url: str | None = None) -> Session:
    """Open a session. `url` may be a SQLAlchemy URL or a plain SQLite file path."""
    url = url or config.DATABASE_URL
    if "://" not in url:
        url = f"sqlite:///{url}"
    return Session(_engine(url))


# ---- documents
def _doc_dict(d: Document) -> dict:
    return {"id": d.id, "filename": d.filename, "uploaded_at": d.uploaded_at, "status": d.status,
            "error": d.error, "ocr_method": d.ocr_method}


def add_document(conn, filename, file_hash, ocr_method, raw_text) -> int:
    d = Document(filename=filename, file_hash=file_hash, status="extracted",
                 ocr_method=ocr_method, raw_text=raw_text)
    conn.add(d)
    conn.flush()
    doc_id = d.id
    conn.commit()
    return doc_id


def get_document(conn, doc_id) -> dict | None:
    d = conn.get(Document, doc_id)
    return _doc_dict(d) if d else None


def get_document_by_hash(conn, file_hash) -> dict | None:
    d = conn.scalar(select(Document).where(Document.file_hash == file_hash))
    return _doc_dict(d) if d else None


def set_status(conn, doc_id, status, error=None) -> None:
    d = conn.get(Document, doc_id)
    d.status, d.error = status, error
    conn.commit()


def delete_document(conn, doc_id) -> bool:
    d = conn.get(Document, doc_id)
    if not d:
        return False
    conn.delete(d)  # cascades to invoice, line items and chunks
    conn.commit()
    return True


# ---- invoices
def save_invoice(conn, doc_id, inv: ExtractedInvoice, issues: list[Issue]) -> None:
    """Insert or replace the invoice (and its line items) for a document."""
    old = conn.scalar(select(Invoice).where(Invoice.document_id == doc_id))
    if old:
        conn.delete(old)
        conn.flush()
    conn.add(Invoice(
        document_id=doc_id,
        **{f: getattr(inv, f) for f in INV_FIELDS},
        issues_json=json.dumps([i.model_dump() for i in issues]),
        line_items=[LineItemRow(**li.model_dump()) for li in inv.line_items],
    ))
    conn.commit()


def get_invoice(conn, doc_id) -> tuple[ExtractedInvoice, list[Issue]] | None:
    row = conn.scalar(select(Invoice).where(Invoice.document_id == doc_id))
    if not row:
        return None
    inv = ExtractedInvoice(
        **{f: getattr(row, f) for f in INV_FIELDS},
        line_items=[LineItem(description=i.description, quantity=i.quantity,
                             unit_price=i.unit_price, amount=i.amount) for i in row.line_items],
    )
    return inv, [Issue(**i) for i in json.loads(row.issues_json)]


def list_invoices(conn) -> list[dict]:
    rows = conn.execute(
        select(Document, Invoice).outerjoin(Invoice, Invoice.document_id == Document.id)
        .order_by(Document.id.desc())
    ).all()
    return [{
        "document_id": d.id, "filename": d.filename, "status": d.status, "uploaded_at": d.uploaded_at,
        "invoice_number": i.invoice_number if i else None, "vendor_name": i.vendor_name if i else None,
        "invoice_date": i.invoice_date if i else None, "due_date": i.due_date if i else None,
        "total_amount": i.total_amount if i else None, "currency": i.currency if i else None,
        "issue_count": len(json.loads(i.issues_json)) if i else 0,
    } for d, i in rows]


def list_line_items(conn) -> list[dict]:
    rows = conn.execute(
        select(LineItemRow, Invoice.document_id, Document.filename)
        .join(Invoice, Invoice.id == LineItemRow.invoice_id)
        .join(Document, Document.id == Invoice.document_id)
        .order_by(Document.id, LineItemRow.id)
    ).all()
    return [{"document_id": did, "filename": fn, "description": li.description, "quantity": li.quantity,
             "unit_price": li.unit_price, "amount": li.amount} for li, did, fn in rows]


# ---- RAG chunks
def add_chunks(conn, doc_id, texts, vectors) -> None:
    conn.add_all([
        Chunk(document_id=doc_id, chunk_index=i, text=t, embedding=np.asarray(v, dtype="float32").tobytes())
        for i, (t, v) in enumerate(zip(texts, vectors))
    ])
    conn.commit()


def load_chunks(conn, doc_id=None):
    q = select(Chunk, Document.filename).join(Document, Document.id == Chunk.document_id)
    if doc_id is not None:
        q = q.where(Chunk.document_id == doc_id)
    rows = conn.execute(q).all()
    if not rows:
        return [], None
    meta = [{"document_id": c.document_id, "chunk_index": c.chunk_index, "text": c.text, "filename": fn}
            for c, fn in rows]
    return meta, np.vstack([np.frombuffer(c.embedding, dtype="float32") for c, _ in rows])
