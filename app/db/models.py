"""Table definitions.

The migration in `migrations/versions` creates the tables. A test checks that
these classes and the migration still agree.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    MetaData,
    Numeric,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

SHIPMENT_STATUSES = ("open", "in_review", "closed")
DOCUMENT_TYPES = (
    "purchase_order",
    "commercial_invoice",
    "packing_list",
    "bill_of_lading",
)
PARSER_STATUSES = ("pending", "parsed", "failed")
PARSER_ERRORS = (
    "encrypted_pdf",
    "corrupt_pdf",
    "too_many_pages",
    "no_text",
    "incomplete",
    "parser_error",
    "storage_error",
)
EXTRACTION_STATUSES = ("extracted", "missing", "needs_review")
FINDING_CATEGORIES = (
    "quantity",
    "unit_price",
    "currency",
    "total_value",
    "date",
    "missing_required_fields",
    "product_identifier",
    "weight_package_count",
)
FINDING_RESULTS = ("match", "mismatch", "needs_review", "not_checked")
REVIEW_STATUSES = ("pending", "confirmed", "dismissed")


def one_of(column: str, allowed: tuple[str, ...]) -> CheckConstraint:
    """A database rule that limits a text column to a fixed set of values."""
    values = ", ".join(f"'{value}'" for value in allowed)
    return CheckConstraint(f"{column} IN ({values})", name=f"{column}_allowed")


class Base(DeclarativeBase):
    # Predictable constraint names make errors readable and migrations stable.
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
        }
    )
    type_annotation_map = {str: Text, datetime: DateTime(timezone=True)}


def primary_key() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))


def created_now() -> Mapped[datetime]:
    return mapped_column(server_default=func.now())


def updated_now() -> Mapped[datetime]:
    return mapped_column(server_default=func.now(), onupdate=func.now())


class Shipment(Base):
    """One shipment, which is also one review case."""

    __tablename__ = "shipments"
    __table_args__ = (
        one_of("status", SHIPMENT_STATUSES),
        CheckConstraint("btrim(reference) <> ''", name="reference_not_blank"),
        UniqueConstraint("reference"),
    )

    id: Mapped[uuid.UUID] = primary_key()
    reference: Mapped[str]
    status: Mapped[str] = mapped_column(server_default="open")
    created_at: Mapped[datetime] = created_now()
    updated_at: Mapped[datetime] = updated_now()


class Document(Base):
    """Details of one file belonging to a shipment. The file itself is on disk."""

    __tablename__ = "documents"
    __table_args__ = (
        one_of("document_type", DOCUMENT_TYPES),
        one_of("parser_status", PARSER_STATUSES),
        CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name="sha256_format"),
        one_of("parser_error", PARSER_ERRORS),
        CheckConstraint(
            "parser_error IS NULL OR parser_status = 'failed'",
            name="error_only_when_failed",
        ),
        CheckConstraint("size_bytes > 0", name="size_bytes_positive"),
        CheckConstraint("page_count >= 0", name="page_count_positive"),
        # Assumption A3 in the problem brief: one document of each type.
        UniqueConstraint("shipment_id", "document_type"),
    )

    id: Mapped[uuid.UUID] = primary_key()
    shipment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("shipments.id", ondelete="RESTRICT")
    )
    document_type: Mapped[str]
    original_filename: Mapped[str]
    sha256: Mapped[str]
    parser_status: Mapped[str] = mapped_column(server_default="pending")
    size_bytes: Mapped[int | None]
    page_count: Mapped[int | None]
    parser_error: Mapped[str | None]
    parser_version: Mapped[str | None]
    created_at: Mapped[datetime] = created_now()
    updated_at: Mapped[datetime] = updated_now()


class ExtractionRecord(Base):
    """One field read from one document by one version of the extractor."""

    __tablename__ = "extraction_records"
    __table_args__ = (
        one_of("status", EXTRACTION_STATUSES),
        CheckConstraint("line_number >= 1", name="line_number_positive"),
        CheckConstraint("confidence BETWEEN 0 AND 1", name="confidence_range"),
        CheckConstraint(
            "(status <> 'missing' OR raw_value IS NULL) AND "
            "(status <> 'extracted' OR raw_value IS NOT NULL)",
            name="value_matches_status",
        ),
        # NULLS NOT DISTINCT: two header fields (no line number) still clash.
        UniqueConstraint(
            "document_id",
            "field_name",
            "line_number",
            "extractor_version",
            postgresql_nulls_not_distinct=True,
            # Explicit: the generated name would exceed PostgreSQL's 63 characters.
            name="uq_extraction_records_field",
        ),
    )

    id: Mapped[uuid.UUID] = primary_key()
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="RESTRICT")
    )
    field_name: Mapped[str]
    line_number: Mapped[int | None]
    # Text exactly as read. Typed conversion arrives with extraction on Day 6.
    raw_value: Mapped[str | None]
    status: Mapped[str]
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(4, 3))
    extractor_version: Mapped[str]
    created_at: Mapped[datetime] = created_now()


class Finding(Base):
    """The outcome of one deterministic check on a shipment."""

    __tablename__ = "findings"
    __table_args__ = (
        one_of("category", FINDING_CATEGORIES),
        one_of("result", FINDING_RESULTS),
        one_of("review_status", REVIEW_STATUSES),
        CheckConstraint("line_number >= 1", name="line_number_positive"),
        Index(None, "shipment_id"),
    )

    id: Mapped[uuid.UUID] = primary_key()
    shipment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("shipments.id", ondelete="RESTRICT")
    )
    category: Mapped[str]
    result: Mapped[str]
    review_status: Mapped[str] = mapped_column(server_default="pending")
    line_number: Mapped[int | None]
    detail: Mapped[str]
    rule_version: Mapped[str]
    created_at: Mapped[datetime] = created_now()
    updated_at: Mapped[datetime] = updated_now()


class FindingSource(Base):
    """Links a finding to each extracted field it was based on."""

    __tablename__ = "finding_sources"
    __table_args__ = (Index(None, "extraction_record_id"),)

    finding_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("findings.id", ondelete="RESTRICT"), primary_key=True
    )
    extraction_record_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("extraction_records.id", ondelete="RESTRICT"), primary_key=True
    )


class AuditEvent(Base):
    """Something that happened to a shipment. The API may add rows, not change them."""

    __tablename__ = "audit_events"
    __table_args__ = (Index(None, "shipment_id", "occurred_at"),)

    id: Mapped[uuid.UUID] = primary_key()
    shipment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("shipments.id", ondelete="RESTRICT")
    )
    event_type: Mapped[str]
    actor: Mapped[str]
    details: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )
    occurred_at: Mapped[datetime] = created_now()
