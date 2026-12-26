import logging
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
EMBED_MODEL = os.getenv("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
# PostgreSQL in Docker/GCP (postgresql+psycopg://...); SQLite file for quick local runs and tests.
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{ROOT / 'findoc.db'}")
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
API_URL = os.getenv("API_URL", "http://localhost:8000")  # used by the optional Streamlit UI
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024
TESSERACT_CMD = os.getenv("TESSERACT_CMD")


def setup_logging() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
