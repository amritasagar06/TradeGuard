"""Real Docling on generated documents. Slow, and needs the models.

Uses a training shipment only: held-out documents are not read while building.
"""

import os
from pathlib import Path

import pytest

from app.config import UploadSettings
from app.documents.docling_parser import DoclingParser
from app.documents.parser import inspect_pdf
from app.synthetic.dataset import generate
from app.synthetic.layouts import STYLES
from app.synthetic.models import DOCUMENT_TYPES
from app.synthetic.render import render_pdf

pytestmark = [
    pytest.mark.parser,
    pytest.mark.skipif(
        os.environ.get("RUN_PARSER_TESTS") != "1", reason="set RUN_PARSER_TESTS=1"
    ),
]

NUMBER_FIELDS = {
    "purchase_order": "po_number",
    "commercial_invoice": "invoice_number",
    "packing_list": "packing_list_number",
    "bill_of_lading": "bl_number",
}


@pytest.fixture(scope="module")
def parser() -> DoclingParser:
    settings = UploadSettings()
    return DoclingParser(
        artifacts_path=settings.artifacts_path,
        timeout_seconds=settings.parse_timeout_seconds,
        max_pages=settings.max_pages,
        max_bytes=settings.max_bytes,
    )


def squash(value: str) -> str:
    return "".join(value.split()).replace("\\", "")


@pytest.mark.parametrize("style", list(STYLES))
@pytest.mark.parametrize("document_type", DOCUMENT_TYPES)
def test_generated_documents_are_parsed(
    parser: DoclingParser, tmp_path: Path, document_type: str, style: str
) -> None:
    shipment = next(s for s in generate() if s.split == "train")
    document = shipment.documents[document_type]
    path = tmp_path / "document.pdf"
    printed = render_pdf(document, STYLES[style], path)

    assert inspect_pdf(path, parser.max_pages) == 1
    parsed = parser.parse(path)

    text = squash(parsed.markdown)
    assert squash(str(document.header[NUMBER_FIELDS[document_type]])) in text
    for line in document.lines:
        if "sku" in line.values:
            assert squash(str(line.values["sku"])) in text
    # Nothing printed on the page may be lost.
    for field in printed:
        for word in field.printed_text.split():
            assert word in text
    print(f"text_source={parsed.text_source}")
    assert parsed.structured
