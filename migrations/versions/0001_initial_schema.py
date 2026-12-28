"""Initial schema.

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

APP_ROLE = "tradeguard_app"


def uuid_pk() -> sa.Column:
    return sa.Column(
        "id", sa.Uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")
    )


def timestamp(name: str) -> sa.Column:
    return sa.Column(
        name,
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    )


def text_column(name: str, **options) -> sa.Column:
    options.setdefault("nullable", False)
    return sa.Column(name, sa.Text, **options)


def parent(column: str, table: str, **options) -> sa.Column:
    options.setdefault("nullable", False)
    return sa.Column(
        column,
        sa.Uuid,
        sa.ForeignKey(f"{table}.id", ondelete="RESTRICT"),
        **options,
    )


def check(table: str, name: str, rule: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(rule, name=op.f(f"ck_{table}_{name}"))


def upgrade() -> None:
    op.create_table(
        "shipments",
        uuid_pk(),
        text_column("reference"),
        text_column("status", server_default="open"),
        timestamp("created_at"),
        timestamp("updated_at"),
        sa.UniqueConstraint("reference", name="uq_shipments_reference"),
        check(
            "shipments", "status_allowed", "status IN ('open', 'in_review', 'closed')"
        ),
        check("shipments", "reference_not_blank", "btrim(reference) <> ''"),
    )
    op.create_table(
        "documents",
        uuid_pk(),
        parent("shipment_id", "shipments"),
        text_column("document_type"),
        text_column("original_filename"),
        text_column("sha256"),
        text_column("parser_status", server_default="pending"),
        timestamp("created_at"),
        timestamp("updated_at"),
        sa.UniqueConstraint(
            "shipment_id",
            "document_type",
            name="uq_documents_shipment_id_document_type",
        ),
        check(
            "documents",
            "document_type_allowed",
            "document_type IN ('purchase_order', 'commercial_invoice', "
            "'packing_list', 'bill_of_lading')",
        ),
        check(
            "documents",
            "parser_status_allowed",
            "parser_status IN ('pending', 'parsed', 'failed')",
        ),
        check("documents", "sha256_format", "sha256 ~ '^[0-9a-f]{64}$'"),
    )
    op.create_table(
        "extraction_records",
        uuid_pk(),
        parent("document_id", "documents"),
        text_column("field_name"),
        sa.Column("line_number", sa.Integer),
        text_column("raw_value", nullable=True),
        text_column("status"),
        sa.Column("confidence", sa.Numeric(4, 3)),
        text_column("extractor_version"),
        timestamp("created_at"),
        sa.UniqueConstraint(
            "document_id",
            "field_name",
            "line_number",
            "extractor_version",
            name="uq_extraction_records_field",
            postgresql_nulls_not_distinct=True,
        ),
        check(
            "extraction_records",
            "status_allowed",
            "status IN ('extracted', 'missing', 'needs_review')",
        ),
        check("extraction_records", "line_number_positive", "line_number >= 1"),
        check("extraction_records", "confidence_range", "confidence BETWEEN 0 AND 1"),
        check(
            "extraction_records",
            "value_matches_status",
            "(status <> 'missing' OR raw_value IS NULL) AND "
            "(status <> 'extracted' OR raw_value IS NOT NULL)",
        ),
    )
    op.create_table(
        "findings",
        uuid_pk(),
        parent("shipment_id", "shipments"),
        text_column("category"),
        text_column("result"),
        text_column("review_status", server_default="pending"),
        sa.Column("line_number", sa.Integer),
        text_column("detail"),
        text_column("rule_version"),
        timestamp("created_at"),
        timestamp("updated_at"),
        check(
            "findings",
            "category_allowed",
            "category IN ('quantity', 'unit_price', 'currency', 'total_value', "
            "'date', 'missing_required_fields', 'product_identifier', "
            "'weight_package_count')",
        ),
        check(
            "findings",
            "result_allowed",
            "result IN ('match', 'mismatch', 'needs_review', 'not_checked')",
        ),
        check(
            "findings",
            "review_status_allowed",
            "review_status IN ('pending', 'confirmed', 'dismissed')",
        ),
        check("findings", "line_number_positive", "line_number >= 1"),
    )
    op.create_index("ix_findings_shipment_id", "findings", ["shipment_id"])
    op.create_table(
        "finding_sources",
        parent("finding_id", "findings", primary_key=True),
        parent("extraction_record_id", "extraction_records", primary_key=True),
    )
    op.create_index(
        "ix_finding_sources_extraction_record_id",
        "finding_sources",
        ["extraction_record_id"],
    )
    op.create_table(
        "audit_events",
        uuid_pk(),
        parent("shipment_id", "shipments"),
        text_column("event_type"),
        text_column("actor"),
        sa.Column(
            "details",
            postgresql.JSONB,
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        timestamp("occurred_at"),
    )
    op.create_index(
        "ix_audit_events_shipment_id_occurred_at",
        "audit_events",
        ["shipment_id", "occurred_at"],
    )

    # Least privilege: the API role gets no DELETE anywhere, and cannot
    # change audit events or finding sources once written.
    op.execute(
        "GRANT SELECT, INSERT, UPDATE ON "
        f"shipments, documents, extraction_records, findings TO {APP_ROLE}"
    )
    op.execute(f"GRANT SELECT, INSERT ON finding_sources, audit_events TO {APP_ROLE}")
    op.execute(f"GRANT SELECT ON alembic_version TO {APP_ROLE}")


def downgrade() -> None:
    for table in (
        "audit_events",
        "finding_sources",
        "findings",
        "extraction_records",
        "documents",
        "shipments",
    ):
        op.drop_table(table)
