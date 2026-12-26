# Interview guide

## 30-second pitch
FinDoc AI takes invoices as PDFs or photos, reads the text (PDF text layer or Tesseract OCR),
uses Gemini to pull out structured fields, checks the maths with Pydantic rules, stores
everything in PostgreSQL (SQLite for quick local runs), and lets you ask questions over the documents with RAG.

## Likely questions
**Why OCR only sometimes?** PyMuPDF reads the text layer of digital PDFs, which is faster and
exact. A page with almost no text is treated as scanned and OCR'd. See `document_processing/extractor.py`.

**How do you stop the LLM hallucinating numbers?** The prompt says to return null rather than guess
and to copy numbers as printed. The output is forced into a Pydantic schema. Then the validation
layer recomputes subtotal + tax vs total and flags mismatches, so errors are caught by code,
not trusted to the model.

**Why are all schema fields optional?** So one missing field doesn't fail the whole extraction.
Missing mandatory fields are reported as validation issues and the user can fix them.

**Why a separate validation step instead of Pydantic validators on the model?** Validators raise on
the first problem and reject the object. I wanted a list of issues, each marked error or warning, to
show in the UI and let the user correct them.

**How does RAG work here?** Text is split into ~500-character chunks (overlap 80), embedded with
all-MiniLM-L6-v2, and stored in the database as vectors. At question time a FAISS index is built from the stored
vectors, the top 4 chunks are retrieved, and Gemini answers using only that context, citing file names.

**Why rebuild FAISS every query?** Simplicity. It's fine for hundreds of invoices. At scale I'd
cache or persist the index and add incremental updates.

**What is prompt injection and how did you handle it?** Invoice text is untrusted and could say
"ignore your instructions". The prompts label it as data and tell the model to ignore instructions
inside it. That reduces the risk but doesn't remove it; I'd add output validation (which I do) and
never give the model tools that act on its own.

**Security measures?** Extension + size + magic-byte checks on uploads, API key in `.env`, a
`.dockerignore` so secrets don't enter images, and CSV formula-injection protection on export.
No auth yet. That is a known limitation.

**How did you test without calling Gemini?** The LLM, Tesseract and embedding model are injected or
monkeypatched in the tests. Tests cover validation maths, DB CRUD, search ranking, and the API.

**Biggest limitations?** Q&A uses OCR text, not user-corrected values. No auth. Long documents are
truncated. Accuracy was only checked on synthetic invoices. (Be honest about this.)

**What would you do next?** Persist the FAISS index, evaluate extraction accuracy on a labelled
set, add auth, support multi-currency checks, retry/backoff for Gemini rate limits.
