"""The upload endpoint against the real database, with a fake parser."""

import json
import logging
from collections.abc import Iterator
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session

from app.api.main import create_app
from app.config import Settings, UploadSettings
from app.db.models import DOCUMENT_TYPES, AuditEvent, Document
from app.db.session import make_engine
from app.documents.parser import ParsedDocument, ParseError
from app.documents.seed import seed

pytestmark = pytest.mark.integration


def make_pdf(content: str = "Invoice", **options) -> bytes:
    buffer = BytesIO()
    canvas = Canvas(buffer, **options)
    canvas.drawString(72, 720, content)
    canvas.save()
    return buffer.getvalue()


class FakeParser:
    def __init__(self) -> None:
        self.error: Exception | None = None

    def parse(self, path: Path) -> ParsedDocument:
        if self.error:
            raise self.error
        return ParsedDocument("PARSED-TEXT", {"pages": 1}, "fake 1")


@pytest.fixture
def parser() -> FakeParser:
    return FakeParser()


@pytest.fixture
def database(app_settings: Settings, migration_config) -> Iterator[Engine]:
    """Shipments for the test; every table is emptied afterwards."""
    engine = make_engine(app_settings.url())
    with Session(engine) as session, session.begin():
        seed(session, 2)
    yield engine
    engine.dispose()
    # The API role cannot delete, so clean up as the owner.
    owner = make_engine(migration_config.attributes["url"])
    with owner.begin() as connection:
        connection.execute(text("TRUNCATE shipments CASCADE"))
    owner.dispose()


@pytest.fixture
def client(
    database: Engine, app_settings: Settings, parser: FakeParser, tmp_path: Path
) -> Iterator[TestClient]:
    uploads = UploadSettings(directory=tmp_path, busy_wait_seconds=0)
    with TestClient(create_app(app_settings, uploads, parser)) as test_client:
        yield test_client


def post(
    client: TestClient,
    data: bytes | None = None,
    document_type: str = "commercial_invoice",
    reference: str = "SHP-0001",
    name: str = "a.pdf",
):
    return client.post(
        f"/shipments/{reference}/documents",
        data={"document_type": document_type},
        files={"file": (name, data or make_pdf(), "application/pdf")},
    )


def documents(database: Engine) -> list[Document]:
    with Session(database) as session:
        return list(session.scalars(select(Document)))


def events(database: Engine) -> list[str]:
    with Session(database) as session:
        query = select(AuditEvent.event_type).order_by(AuditEvent.occurred_at)
        return list(session.scalars(query))


@pytest.mark.parametrize("document_type", DOCUMENT_TYPES)
def test_each_document_type_is_stored_and_recorded(
    client: TestClient, database: Engine, tmp_path: Path, document_type: str
) -> None:
    response = post(client, document_type=document_type)
    assert response.status_code == 201
    body = response.json()
    assert (body["parser_status"], body["parser_error"]) == ("parsed", None)
    assert body["page_count"] == 1

    (row,) = documents(database)
    assert (row.document_type, row.parser_version) == (document_type, "fake 1")
    assert row.size_bytes == body["size_bytes"]
    stored = json.loads((tmp_path / f"{row.id.hex}.json").read_text("utf-8"))
    assert stored["markdown"] == "PARSED-TEXT"
    assert (tmp_path / f"{row.id.hex}.pdf").is_file()
    assert events(database) == ["document_uploaded", "document_parsed"]


def test_an_unknown_shipment_stores_nothing(
    client: TestClient, database: Engine, tmp_path: Path
) -> None:
    response = post(client, reference="SHP-9999")
    assert response.status_code == 404
    assert documents(database) == []
    assert list(tmp_path.iterdir()) == []


def test_a_traversal_filename_cannot_move_the_file(
    client: TestClient, database: Engine, tmp_path: Path
) -> None:
    assert post(client, name="../../evil.pdf").status_code == 201
    (row,) = documents(database)
    assert row.original_filename == "evil.pdf"
    assert {p.name for p in tmp_path.iterdir()} == {
        f"{row.id.hex}.pdf",
        f"{row.id.hex}.json",
    }


def test_a_parsed_document_is_not_replaced(client: TestClient) -> None:
    assert post(client).status_code == 201
    again = post(client, make_pdf("Different"))
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "document_exists"


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"%PDF-1.7\nbroken", "corrupt_pdf"),
        (make_pdf(encrypt="secret"), "encrypted_pdf"),
    ],
)
def test_a_bad_pdf_is_recorded_as_failed_and_can_be_retried(
    client: TestClient, database: Engine, data: bytes, code: str
) -> None:
    failed = post(client, data)
    assert failed.status_code == 201
    assert failed.json()["parser_status"] == "failed"
    assert failed.json()["parser_error"] == code

    retry = post(client)
    assert retry.json()["parser_status"] == "parsed"
    assert retry.json()["document_id"] == failed.json()["document_id"]
    assert [row.parser_error for row in documents(database)] == [None]


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (ParseError("incomplete"), "incomplete"),
        (RuntimeError("SECRET-DOCUMENT-TEXT"), "parser_error"),
    ],
)
def test_a_parser_failure_is_recorded_and_the_api_keeps_working(
    client: TestClient,
    database: Engine,
    parser: FakeParser,
    caplog: pytest.LogCaptureFixture,
    error: Exception,
    code: str,
) -> None:
    parser.error = error
    with caplog.at_level(logging.DEBUG):
        response = post(client)
    assert response.json()["parser_error"] == code
    assert "SECRET-DOCUMENT-TEXT" not in caplog.text
    assert events(database)[-1] == "document_parse_failed"

    parser.error = None
    assert post(client, reference="SHP-0002").json()["parser_status"] == "parsed"
    assert client.get("/health").status_code == 200


def test_a_busy_parser_returns_503_and_records_nothing(
    client: TestClient, database: Engine
) -> None:
    lock = client.app.state.intake._lock
    with lock:
        response = post(client)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "parser_busy"
    assert documents(database) == []


def test_seeding_twice_adds_nothing(database: Engine) -> None:
    with Session(database) as session, session.begin():
        assert seed(session, 2) == 0
