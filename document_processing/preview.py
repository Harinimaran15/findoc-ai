import fitz

from document_processing.errors import DocumentError


def preview_image(data: bytes, ext: str) -> bytes:
    """Bytes of an image Streamlit can display: the file itself, or page 1 of a PDF."""
    if ext != ".pdf":
        return data
    try:
        with fitz.open(stream=data, filetype="pdf") as doc:
            return doc[0].get_pixmap(dpi=100).tobytes("png")
    except Exception as e:
        raise DocumentError("Could not read this PDF.") from e
