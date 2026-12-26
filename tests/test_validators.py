import pytest

from document_processing.errors import DocumentError
from document_processing.validators import validate_upload

PDF = b"%PDF-1.4 rest"
PNG = b"\x89PNG\r\n\x1a\n rest"


def test_valid_pdf():
    assert validate_upload("a.PDF", PDF) == ".pdf"


def test_valid_png():
    assert validate_upload("a.png", PNG) == ".png"


@pytest.mark.parametrize("name,data", [
    ("a.txt", b"hello"),       # bad extension
    ("a", PDF),                # no extension
    ("a.pdf", b""),            # empty
    ("a.pdf", PNG),            # content/extension mismatch
])
def test_rejected(name, data):
    with pytest.raises(DocumentError):
        validate_upload(name, data)


def test_too_large():
    with pytest.raises(DocumentError):
        validate_upload("a.pdf", PDF + b"x" * 100, max_bytes=50)
