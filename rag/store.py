import logging
from functools import lru_cache

import faiss
from langchain_text_splitters import RecursiveCharacterTextSplitter

import config
from database import db

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer  # slow import, load lazily

    return SentenceTransformer(config.EMBED_MODEL)


def embed(texts: list[str]):
    return _model().encode(texts, normalize_embeddings=True).astype("float32")


def chunk_text(text: str) -> list[str]:
    return RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=80).split_text(text)


def index_document(conn, doc_id: int, text: str) -> None:
    chunks = chunk_text(text)
    if chunks:
        db.add_chunks(conn, doc_id, chunks, embed(chunks))
        log.info("Indexed %d chunks for document %d", len(chunks), doc_id)


def search(conn, query: str, k: int = 4, doc_id: int | None = None) -> list[dict]:
    # shortcut: the FAISS index is rebuilt from stored vectors on every query. Fine for
    # hundreds of invoices; persist/cache the index when you outgrow that.
    meta, mat = db.load_chunks(conn, doc_id)
    if not meta:
        return []
    index = faiss.IndexFlatIP(mat.shape[1])  # inner product == cosine (vectors are normalised)
    index.add(mat)
    scores, ids = index.search(embed([query]), min(k, len(meta)))
    return [{**meta[i], "score": float(s)} for s, i in zip(scores[0], ids[0]) if i >= 0]
