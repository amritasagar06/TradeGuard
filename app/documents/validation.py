"""Checks made before anything is stored. Everything from the client is untrusted."""

import re

from app.documents.errors import UploadError

SHIPMENT_REFERENCE = re.compile(r"SHP-[0-9]{4}")
PDF_MEDIA_TYPE = "application/pdf"
PDF_SIGNATURE = b"%PDF-"


def check_reference(reference: str) -> str:
    if not SHIPMENT_REFERENCE.fullmatch(reference):
        raise UploadError(
            422, "invalid_shipment_id", "Use a shipment ID such as SHP-0001."
        )
    return reference


def display_name(filename: str | None) -> str:
    """The client's filename, kept only as a label. It is never used as a path."""
    last = re.split(r"[\\/]", filename or "")[-1]
    cleaned = "".join(c for c in last if c.isprintable()).strip()
    if cleaned in ("", ".", ".."):
        raise UploadError(422, "invalid_filename", "The file needs a name.")
    if len(cleaned) > 255:
        cleaned = cleaned[-255:]  # Keep the end, which holds the extension.
    return cleaned


def check_file(
    name: str, content_type: str | None, data: bytes, max_bytes: int
) -> None:
    """Check size, extension, declared type and the first bytes, in that order."""
    if len(data) > max_bytes:
        raise UploadError(413, "file_too_large", f"The limit is {max_bytes} bytes.")
    if not data:
        raise UploadError(422, "empty_file", "The file is empty.")
    if not name.lower().endswith(".pdf"):
        raise UploadError(415, "unsupported_extension", "Only .pdf is accepted.")
    declared = (content_type or "").split(";")[0].strip().lower()
    if declared != PDF_MEDIA_TYPE:
        raise UploadError(
            415, "unsupported_media_type", "Send the file as application/pdf."
        )
    if not data.startswith(PDF_SIGNATURE):
        raise UploadError(415, "not_a_pdf", "The content is not a PDF.")
