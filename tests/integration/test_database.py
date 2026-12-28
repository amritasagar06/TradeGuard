"""Connectivity, migrations, constraints and data access on real PostgreSQL."""

from decimal import Decimal

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, inspect, select, text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.orm import Session

from app.api.main import create_app
from app.config import Settings
from app.db import repository
from app.db.models import (
    AuditEvent,
    Base,
    Document,
    ExtractionRecord,
    Finding,
    FindingSource,
    Shipment,
)

pytestmark = pytest.mark.integration


def make_document(session: Session, shipment: Shipment, **changes) -> Document:
    values = {
        "shipment_id": shipment.id,
        "document_type": "commercial_invoice",
        "original_filename": "synthetic-invoice.pdf",
        "sha256": "a" * 64,
    } | changes
    document = Document(**values)
    session.add(document)
    session.flush()
    return document


def make_field(session: Session, document: Document, **changes) -> ExtractionRecord:
    values = {
        "document_id": document.id,
        "field_name": "currency",
        "raw_value": "USD",
        "status": "extracted",
        "extractor_version": "test-1",
    } | changes
    record = ExtractionRecord(**values)
    session.add(record)
    session.flush()
    return record


def new_finding(shipment: Shipment, **changes) -> Finding:
    values = {
        "shipment_id": shipment.id,
        "category": "currency",
        "result": "mismatch",
        "detail": "Synthetic example",
        "rule_version": "test-1",
    } | changes
    return Finding(**values)


def test_ready_when_migrated(app_settings: Settings) -> None:
    with TestClient(create_app(app_settings)) as client:
        response = client.get("/ready")
    assert (response.status_code, response.json()) == (200, {"status": "ready"})


def test_not_ready_when_schema_is_behind(
    app_settings: Settings, migration_config: Config
) -> None:
    command.downgrade(migration_config, "base")
    try:
        with TestClient(create_app(app_settings)) as client:
            response = client.get("/ready")
    finally:
        command.upgrade(migration_config, "head")
    assert response.status_code == 503
    assert response.json()["reason"] == "schema_out_of_date"


def test_migration_creates_and_removes_every_table(
    engine: Engine, migration_config: Config
) -> None:
    expected = set(Base.metadata.tables) | {"alembic_version"}
    assert set(inspect(engine).get_table_names()) == expected
    command.downgrade(migration_config, "base")
    try:
        assert set(inspect(engine).get_table_names()) == {"alembic_version"}
    finally:
        command.upgrade(migration_config, "head")


def test_models_match_the_migration(engine: Engine, migration_config: Config) -> None:
    command.check(migration_config)  # Raises if Alembic would generate changes.


def test_expected_indexes_exist(engine: Engine) -> None:
    for table in Base.metadata.sorted_tables:
        actual = {index["name"] for index in inspect(engine).get_indexes(table.name)}
        assert {index.name for index in table.indexes} <= actual, table.name


def test_sample_shipment_can_be_saved_and_read_back(session: Session) -> None:
    shipment = repository.add_shipment(session, "SYN-0001")
    document = make_document(session, shipment)
    field = make_field(session, document, confidence=Decimal("0.950"))
    finding = repository.add_finding(session, new_finding(shipment), [field.id])
    session.add(
        AuditEvent(shipment_id=shipment.id, event_type="created", actor="demo-user")
    )
    session.flush()
    session.expire_all()

    loaded = repository.get_shipment(session, "SYN-0001")
    assert loaded is not None
    assert (loaded.status, loaded.created_at.tzinfo is not None) == ("open", True)
    assert finding.review_status == "pending"
    assert session.scalar(select(FindingSource.extraction_record_id)) == field.id
    assert session.scalar(select(AuditEvent.details)) == {}


def test_a_source_from_another_shipment_is_refused(session: Session) -> None:
    first = repository.add_shipment(session, "SYN-0001")
    second = repository.add_shipment(session, "SYN-0002")
    other_field = make_field(session, make_document(session, second))
    with pytest.raises(ValueError, match="belong"):
        repository.add_finding(session, new_finding(first), [other_field.id])


def violates(session: Session, constraint: str, action) -> None:
    """Assert that the database itself rejects the action, for the named rule."""
    with pytest.raises(IntegrityError) as caught, session.begin_nested():
        action()
        session.flush()
    assert caught.value.orig.diag.constraint_name == constraint


def test_shipment_constraints(session: Session) -> None:
    repository.add_shipment(session, "SYN-0001")
    violates(
        session,
        "uq_shipments_reference",
        lambda: session.add(Shipment(reference="SYN-0001")),
    )
    violates(
        session,
        "ck_shipments_reference_not_blank",
        lambda: session.add(Shipment(reference="  ")),
    )
    violates(
        session,
        "ck_shipments_status_allowed",
        lambda: session.add(Shipment(reference="SYN-0002", status="fraud")),
    )


def test_document_constraints(session: Session) -> None:
    shipment = repository.add_shipment(session, "SYN-0001")
    make_document(session, shipment)
    violates(
        session,
        "uq_documents_shipment_id_document_type",
        lambda: make_document(session, shipment),
    )
    violates(
        session,
        "ck_documents_sha256_format",
        lambda: make_document(
            session, shipment, document_type="packing_list", sha256="short"
        ),
    )
    missing = Shipment(id="00000000-0000-0000-0000-000000000000")
    violates(
        session,
        "fk_documents_shipment_id",
        lambda: make_document(session, missing),
    )


def test_extraction_constraints(session: Session) -> None:
    document = make_document(session, repository.add_shipment(session, "SYN-0001"))
    make_field(session, document)
    violates(
        session,
        "uq_extraction_records_field",
        lambda: make_field(session, document),
    )
    violates(
        session,
        "ck_extraction_records_value_matches_status",
        lambda: make_field(session, document, field_name="total", status="missing"),
    )
    violates(
        session,
        "ck_extraction_records_confidence_range",
        lambda: make_field(
            session, document, field_name="total", confidence=Decimal("1.5")
        ),
    )


def test_finding_constraints(session: Session) -> None:
    shipment = repository.add_shipment(session, "SYN-0001")
    violates(
        session,
        "ck_findings_result_allowed",
        lambda: session.add(new_finding(shipment, result="approved")),
    )


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_events SET actor = 'someone-else'",
        "DELETE FROM audit_events",
        "DELETE FROM shipments",
        "DROP TABLE shipments",
        "CREATE TABLE extra (id int)",
    ],
)
def test_the_api_role_is_limited(session: Session, statement: str) -> None:
    with pytest.raises(ProgrammingError, match="permission denied|must be owner"):
        session.execute(text(statement))
