import io
import logging
from dataclasses import dataclass

import fitz  # PyMuPDF
import pytesseract
from PIL import Image, UnidentifiedImageError

import config
from document_processing.errors import DocumentError
from document_processing.validators import validate_upload

log = logging.getLogger(__name__)

if config.TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_CMD

MIN_PAGE_CHARS = 20  # fewer chars than this on a PDF page => treat it as scanned


@dataclass
class ExtractionResult:
    text: str
    method: str  # "pdf_text" | "ocr" | "mixed"
    pages: int


def _ocr(img: Image.Image) -> str:
    try:
        return pytesseract.image_to_string(img).strip()
    except pytesseract.TesseractNotFoundError as e:
        raise DocumentError("Tesseract OCR is not installed or not on PATH.") from e


def _from_pdf(data: bytes) -> ExtractionResult:
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as e:
        raise DocumentError("Could not read this PDF.") from e
    with doc:
        if doc.needs_pass:
            raise DocumentError("Password-protected PDFs are not supported.")
        parts, used_ocr, used_text = [], False, False
        for page in doc:
            text = page.get_text().strip()
            if len(text) >= MIN_PAGE_CHARS:
                used_text = True
            else:
                log.info("Page %d has no text layer, running OCR", page.number + 1)
                img = Image.open(io.BytesIO(page.get_pixmap(dpi=200).tobytes("png")))
                text, used_ocr = _ocr(img), True
            parts.append(text)
        method = "mixed" if used_ocr and used_text else "ocr" if used_ocr else "pdf_text"
        return ExtractionResult("\n\n".join(parts), method, len(parts))


def _from_image(data: bytes) -> ExtractionResult:
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, OSError) as e:
        raise DocumentError("Could not read this image.") from e
    return ExtractionResult(_ocr(img), "ocr", 1)


def extract_text(data: bytes, filename: str) -> ExtractionResult:
    """Validate the upload, then extract text via PDF text layer or OCR."""
    ext = validate_upload(filename, data)
    result = _from_pdf(data) if ext == ".pdf" else _from_image(data)
    if not result.text.strip():
        raise DocumentError("No readable text found in this document.")
    log.info("Extracted %d chars from %s via %s", len(result.text), filename, result.method)
    return result
