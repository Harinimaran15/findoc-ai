import config
from document_processing.errors import DocumentError

# Magic bytes, so a renamed .exe can't pass as a .pdf
SIGNATURES = {
    ".pdf": b"%PDF",
    ".png": b"\x89PNG\r\n\x1a\n",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
}


def validate_upload(filename: str, data: bytes, max_bytes: int | None = None) -> str:
    """Return the lowercase extension if the upload is acceptable, else raise DocumentError."""
    max_bytes = max_bytes or config.MAX_UPLOAD_BYTES
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in SIGNATURES:
        raise DocumentError(f"Unsupported file type '{ext}'. Use PDF, JPG or PNG.")
    if not data:
        raise DocumentError("The file is empty.")
    if len(data) > max_bytes:
        raise DocumentError(f"File exceeds the {max_bytes // (1024 * 1024)} MB limit.")
    if not data.startswith(SIGNATURES[ext]):
        raise DocumentError("File content does not match its extension.")
    return ext
