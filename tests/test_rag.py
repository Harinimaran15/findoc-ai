import pytest

from database import db
from rag import qa, store
from tests.helpers import fake_embed


@pytest.fixture
def conn(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "embed", fake_embed)
    c = db.connect(str(tmp_path / "r.db"))
    yield c
    c.close()


def test_chunking_respects_size():
    chunks = store.chunk_text("word " * 400)
    assert len(chunks) > 1 and all(len(c) <= 500 for c in chunks)


def test_search_ranks_and_scopes(conn):
    d1 = db.add_document(conn, "a.pdf", "h1", "pdf_text", "x")
    d2 = db.add_document(conn, "b.pdf", "h2", "pdf_text", "x")
    store.index_document(conn, d1, "Vendor Acme Supplies invoice total 1180")
    store.index_document(conn, d2, "Zenith Traders freight charges due")
    assert store.search(conn, "acme supplies", k=1)[0]["filename"] == "a.pdf"
    assert store.search(conn, "zenith", k=1, doc_id=d1)[0]["document_id"] == d1


def test_search_empty_db(conn):
    assert store.search(conn, "anything") == []


def test_answer_is_grounded_in_context(conn, monkeypatch):
    d = db.add_document(conn, "a.pdf", "h1", "pdf_text", "x")
    store.index_document(conn, d, "Vendor Acme Supplies total 1180")
    seen = {}
    monkeypatch.setattr(qa, "ask_llm", lambda p: seen.update(prompt=p) or "Acme")
    out = qa.answer(conn, "who is the vendor")
    assert "Acme Supplies" in seen["prompt"] and "ONLY" in seen["prompt"]
    assert out["answer"] == "Acme" and out["sources"][0]["filename"] == "a.pdf"
