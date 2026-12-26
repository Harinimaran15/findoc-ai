import fitz
import pytest

from document_processing import extractor
from document_processing.errors import DocumentError


def make_pdf(text: str | None) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    if text:
        page.insert_text((72, 72), text)
    return doc.tobytes()


def test_digital_pdf_uses_text_layer():
    r = extractor.extract_text(make_pdf("Invoice INV-1 Total 100.00 USD"), "a.pdf")
    assert r.method == "pdf_text" and "INV-1" in r.text and r.pages == 1


def test_blank_pdf_falls_back_to_ocr(monkeypatch):
    monkeypatch.setattr(extractor.pytesseract, "image_to_string", lambda img: "SCANNED TEXT")
    r = extractor.extract_text(make_pdf(None), "a.pdf")
    assert r.method == "ocr" and r.text == "SCANNED TEXT"


def test_image_goes_through_ocr(monkeypatch):
    monkeypatch.setattr(extractor.pytesseract, "image_to_string", lambda img: "IMG TEXT")
    png = fitz.open(stream=make_pdf("x"), filetype="pdf")[0].get_pixmap(dpi=50).tobytes("png")
    assert extractor.extract_text(png, "a.png").text == "IMG TEXT"


def test_ocr_returning_nothing_is_an_error(monkeypatch):
    monkeypatch.setattr(extractor.pytesseract, "image_to_string", lambda img: "  ")
    with pytest.raises(DocumentError):
        extractor.extract_text(make_pdf(None), "a.pdf")


def test_corrupt_pdf():
    with pytest.raises(DocumentError):
        extractor.extract_text(b"%PDF-not really", "a.pdf")


def test_tesseract_missing(monkeypatch):
    def boom(img):
        raise extractor.pytesseract.TesseractNotFoundError()
    monkeypatch.setattr(extractor.pytesseract, "image_to_string", boom)
    with pytest.raises(DocumentError, match="Tesseract"):
        extractor.extract_text(make_pdf(None), "a.pdf")
