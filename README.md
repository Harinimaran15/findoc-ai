# FinDoc AI: Financial Document Intelligence Platform

An AI-powered financial document processing platform built with Generative AI, OCR and
intelligent automation.

## Problem
Businesses spend significant time manually processing invoices, extracting financial information
and checking invoice details.

## Solution
FinDoc AI automates invoice processing with LLM-based extraction, OCR, structured data validation,
human review and automated reporting.

## Key features
- Invoice PDF and image upload (with file type, size and content checks)
- OCR-based text extraction (PyMuPDF for digital PDFs, Tesseract for scans and images)
- LLM-powered structured extraction (Gemini + LangChain, JSON enforced by Pydantic)
- Financial validation: mandatory fields, dates, subtotal/tax/total consistency
- Human review and correction UI (React) with re-validation on save
- PostgreSQL storage (SQLite fallback for quick local runs)
- REST API (FastAPI)
- CSV and Excel reports
- RAG question answering over uploaded invoices (Sentence Transformers + FAISS)
- Docker Compose setup and GCP (Cloud Run) deployment files

## Technology stack
Python, Google Gemini API, LangChain, FastAPI, PostgreSQL (SQLAlchemy), Pydantic, React (Vite),
Docker, Google Cloud Platform (deployment prepared), PyMuPDF, Tesseract, Sentence Transformers, FAISS, Pytest.

## Architecture

### Document processing workflow
![Financial document processing workflow](docs/images/architecture-1.png)

### RAG workflow
![RAG workflow](docs/images/architecture-2.png)

### Technology layers
![Technology architecture diagram](docs/images/architecture-3.png)

Upload -> OCR -> LLM extraction -> validation -> human review -> PostgreSQL -> dashboard and reports.
A text version of the diagram is in [docs/architecture.md](docs/architecture.md).

## Quick start with Docker (PostgreSQL + API + React)
```bash
cp .env.example .env            # set GEMINI_API_KEY (free key: https://aistudio.google.com/apikey)
docker compose up --build
```
Open http://localhost:3000 (UI) and http://localhost:8000/docs (API docs).

## Run locally without Docker
Needs Python 3.12, Node 20 and Tesseract (`brew install tesseract` or `sudo apt install tesseract-ocr`).
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                      # set GEMINI_API_KEY; without DATABASE_URL it uses SQLite
python sample_invoices/generate_samples.py
uvicorn backend.main:app --reload         # terminal 1: API on :8000

cd frontend-react && npm install && npm run dev   # terminal 2: UI on :5173
```
Try `sample_invoices/invoice_bad_total.pdf` to see a validation error and the correction flow, and
`invoice_acme.png` to exercise OCR. The first question you ask downloads the embedding model (~90 MB).

An optional Streamlit UI is in `frontend/` (`pip install -r requirements-streamlit.txt`, then
`streamlit run frontend/app.py`).

## API
| Method | Path | Purpose |
|---|---|---|
| POST | /invoices | upload and process a file |
| GET | /invoices | list invoices |
| GET | /invoices/{id} | one invoice + validation issues |
| PUT | /invoices/{id} | save corrections, re-validate |
| DELETE | /invoices/{id} | delete invoice, chunks, embeddings |
| GET | /invoices/export.csv | CSV report |
| GET | /invoices/export.xlsx | Excel report (invoices + line items sheets) |
| POST | /ask | RAG question `{question, document_id?}` |

## Tests
```bash
pytest
```
All tests mock Gemini, Tesseract and the embedding model, and use a temporary SQLite database, so they
need no key, network, PostgreSQL or Tesseract.

## Deploying to Google Cloud
See [docs/DEPLOY_GCP.md](docs/DEPLOY_GCP.md) (Cloud Run + Cloud SQL + Secret Manager, via `cloudbuild.yaml`).

## Project status
Under development. The core pipeline works locally; GCP deployment is prepared but not yet done by the author.

## Limits
- No authentication. Do not expose it publicly as is.
- Free-tier Gemini may use your prompts to improve Google's models, so use synthetic data only.
- Money is stored as floating point; switch to `Numeric` before real accounting use.
- No database migrations (tables are created on startup); add Alembic when the schema changes.
- The FAISS index is rebuilt from stored vectors per question, which is fine for hundreds of invoices.
- Q&A searches the original OCR text, not user-corrected values.
- Long documents are truncated at 30k characters for extraction.

## Future enhancements
- Multi-agent document processing
- Invoice fraud detection
- Advanced RAG-based financial document search
- Production monitoring and evaluation

More: [demo script](docs/DEMO.md), [interview guide](docs/INTERVIEW_GUIDE.md).
