"""The parser interface, and cheap PDF checks made before the real parser runs.

Anything with a matching `parse` method can be used as the parser, so tests can
use a small fake and Docling can be replaced without touching the rest.
"""

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import pypdfium2


class ParseError(Exception):
    """Parsing failed. `code` is stored in the database and shown to the client."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class ParsedDocument:
    markdown: str
    structured: dict[str, Any]
    parser_version: str
    # Where `markdown` came from: "docling" or "pdf_text_layer".
    text_source: str = "docling"


class DocumentParser(Protocol):
    def parse(self, path: Path) -> ParsedDocument: ...


def read_text_layer(path: Path) -> str:
    """The text the PDF itself holds, page by page.

    PDFium is not thread safe: call this while holding the parser lock.
    """
    pdf = pypdfium2.PdfDocument(path)
    try:
        pages = [pdf[i].get_textpage().get_text_bounded() for i in range(len(pdf))]
    finally:
        pdf.close()
    return "\n\n".join(page.replace("\r\n", "\n").strip() for page in pages).strip()


def missing_words(text_layer: str, parsed_text: str) -> list[str]:
    """Words the PDF holds more often than the parsed text does.

    Spacing is ignored, because a parser may join or split words differently.
    """
    haystack = "".join(parsed_text.split())
    return [
        word
        for word, count in Counter(text_layer.split()).items()
        if haystack.count(word) < count
    ]


def inspect_pdf(path: Path, max_pages: int) -> int:
    """Return the page count, or raise ParseError for a file not worth parsing.

    PDFium is not thread safe: call this while holding the parser lock.
    """
    try:
        pdf = pypdfium2.PdfDocument(path)
    except pypdfium2.PdfiumError as error:
        encrypted = "password" in str(error).lower()
        raise ParseError("encrypted_pdf" if encrypted else "corrupt_pdf") from error
    try:
        pages = len(pdf)
        if pages == 0:
            raise ParseError("corrupt_pdf")
        if pages > max_pages:
            raise ParseError("too_many_pages")
        # OCR is off, so a PDF with no text layer cannot be read.
        if not any(
            pdf[i].get_textpage().get_text_bounded().strip() for i in range(pages)
        ):
            raise ParseError("no_text")
        return pages
    except pypdfium2.PdfiumError as error:
        raise ParseError("corrupt_pdf") from error
    finally:
        pdf.close()
