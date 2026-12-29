"""Upload checks that need neither a database nor Docling."""

import logging
import uuid
from collections.abc import Iterator
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen.canvas import Canvas

from app.api.main import create_app
from app.config import Settings, UploadSettings
from app.documents.errors import UploadError
from app.documents.parser import (
    ParseError,
    inspect_pdf,
    missing_words,
    read_text_layer,
)
from app.documents.storage import Storage
from app.documents.validation import check_file, display_name
from app.synthetic.dataset import generate
from app.synthetic.layouts import STYLES
from app.synthetic.render import render_pdf

ROOT = Path(__file__).resolve().parents[2]
UNREACHABLE = Settings(host="127.0.0.1", port=1, password="not-a-real-password")
PDF = "application/pdf"
URL = "/shipments/SHP-0001/documents"


def make_pdf(pages: int = 1, text: str | None = "Invoice", **options) -> bytes:
    buffer = BytesIO()
    canvas = Canvas(buffer, **options)
    for _ in range(pages):
        if text:
            canvas.drawString(72, 720, text)
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    uploads = UploadSettings(directory=tmp_path / "uploads", max_bytes=20_000)
    with TestClient(create_app(UNREACHABLE, uploads)) as test_client:
        yield test_client


def post(
    client: TestClient,
    data: bytes,
    name: str = "a.pdf",
    content_type: str = PDF,
    url: str = URL,
):
    return client.post(
        url,
        data={"document_type": "commercial_invoice"},
        files={"file": (name, data, content_type)},
    )


@pytest.mark.parametrize(
    ("data", "name", "content_type", "status", "code"),
    [
        (make_pdf(), "a.exe", PDF, 415, "unsupported_extension"),
        (make_pdf(), "a.pdf", "text/plain", 415, "unsupported_media_type"),
        (b"MZ not a pdf", "a.pdf", PDF, 415, "not_a_pdf"),
        (b"", "a.pdf", PDF, 422, "empty_file"),
        (b"%PDF-" + b"0" * 20_000, "a.pdf", PDF, 413, "file_too_large"),
        (b"%PDF-" + b"0" * 200_000, "a.pdf", PDF, 413, "file_too_large"),
    ],
)
def test_invalid_files_are_refused(
    client: TestClient,
    tmp_path: Path,
    data: bytes,
    name: str,
    content_type: str,
    status: int,
    code: str,
) -> None:
    response = post(client, data, name, content_type)
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert not (tmp_path / "uploads").exists()


@pytest.mark.parametrize("reference", ["SHP-1", "abc", "SHP-0001%20x"])
def test_a_malformed_shipment_id_is_refused(client: TestClient, reference: str) -> None:
    response = post(client, make_pdf(), url=f"/shipments/{reference}/documents")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_shipment_id"


def test_a_missing_shipment_id_is_not_found(client: TestClient) -> None:
    assert post(client, make_pdf(), url="/shipments//documents").status_code == 404


def test_an_unknown_document_type_is_refused(client: TestClient) -> None:
    response = client.post(
        URL,
        data={"document_type": "passport"},
        files={"file": ("a.pdf", make_pdf(), PDF)},
    )
    assert response.status_code == 422


def test_a_valid_file_with_no_database_gives_a_safe_503(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG):
        response = post(client, make_pdf(text="SECRET-TEXT"), name="private-name.pdf")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
    assert "SECRET-TEXT" not in caplog.text
    assert "private-name" not in caplog.text


@pytest.mark.parametrize(
    ("given", "label"),
    [
        ("../../etc/passwd.pdf", "passwd.pdf"),
        ("..\\..\\windows\\x.pdf", "x.pdf"),
        ("C:\\temp\\y.pdf", "y.pdf"),
        ("a\x00b\n.pdf", "ab.pdf"),
        ("x" * 300 + ".pdf", "x" * 251 + ".pdf"),
    ],
)
def test_filenames_are_reduced_to_a_label(given: str, label: str) -> None:
    assert display_name(given) == label


@pytest.mark.parametrize("name", [None, "", "..", "folder/"])
def test_a_filename_is_required(name: str | None) -> None:
    with pytest.raises(UploadError):
        display_name(name)


def test_media_type_parameters_and_capitals_are_accepted() -> None:
    check_file("A.PDF", "Application/PDF; x=1", b"%PDF-1.7", 100)


def test_storage_names_come_only_from_the_document_id(tmp_path: Path) -> None:
    storage = Storage(tmp_path)
    document_id = uuid.uuid4()
    path = storage.write(document_id, ".pdf", b"data")
    assert path == tmp_path / f"{document_id.hex}.pdf"
    assert [p.name for p in tmp_path.iterdir()] == [path.name]
    with pytest.raises(TypeError):
        storage.path_for("../escape", ".pdf")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="suffix"):
        storage.path_for(document_id, "/../x")


def save(tmp_path: Path, data: bytes) -> Path:
    path = tmp_path / "f.pdf"
    path.write_bytes(data)
    return path


def test_a_good_pdf_passes_inspection(tmp_path: Path) -> None:
    assert inspect_pdf(save(tmp_path, make_pdf(pages=2)), max_pages=5) == 2


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"%PDF-1.7\nnot really a pdf", "corrupt_pdf"),
        (make_pdf(encrypt="secret"), "encrypted_pdf"),
        (make_pdf(text=None), "no_text"),
        (make_pdf(pages=3), "too_many_pages"),
    ],
)
def test_bad_pdfs_get_a_reason(tmp_path: Path, data: bytes, code: str) -> None:
    with pytest.raises(ParseError) as caught:
        inspect_pdf(save(tmp_path, data), max_pages=2)
    assert caught.value.code == code


@pytest.mark.parametrize(
    "pin",
    [
        "docling-slim[format-pdf,models-local,convert-core]==2.159.2",
        "opencv-python-headless==5.1.0.95",
    ],
)
def test_docker_and_project_pin_the_same_parser(pin: str) -> None:
    for name in ("Dockerfile", "pyproject.toml"):
        assert pin in (ROOT / name).read_text(encoding="utf-8"), name


def test_words_lost_by_the_parser_are_detected() -> None:
    text_layer = "PACKING LIST\nPL-03002\nSKU-1 10\nSKU-2 10"
    assert missing_words(text_layer, "## PACKING LIST\n\n<!-- image -->") == [
        "PL-03002",
        "SKU-1",
        "10",
        "SKU-2",
    ]
    complete = "## PACKING LIST PL-03002\n| SKU-1 | 10 |\n| SKU-2 | 10 |"
    assert missing_words(text_layer, complete) == []
    # A repeated value must appear as often as it is printed.
    assert missing_words(text_layer, complete.replace("| 10 |", "|  |", 1)) == ["10"]


@pytest.mark.parametrize("style", list(STYLES))
def test_the_text_layer_holds_every_printed_value(tmp_path: Path, style: str) -> None:
    shipment = next(s for s in generate() if s.split == "train")
    path = tmp_path / "document.pdf"
    printed = render_pdf(shipment.documents["packing_list"], STYLES[style], path)
    text = "".join(read_text_layer(path).split())
    for field in printed:
        assert "".join(field.printed_text.split()) in text
