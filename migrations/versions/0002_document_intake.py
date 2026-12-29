"""Document intake: size, page count, parser version and failure reason.

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

CHECKS = {
    "parser_error_allowed": (
        "parser_error IN ('encrypted_pdf', 'corrupt_pdf', 'too_many_pages', "
        "'no_text', 'incomplete', 'parser_error', 'storage_error')"
    ),
    "error_only_when_failed": "parser_error IS NULL OR parser_status = 'failed'",
    "size_bytes_positive": "size_bytes > 0",
    "page_count_positive": "page_count >= 0",
}


def upgrade() -> None:
    # Nullable: rows written before this migration have no values.
    op.add_column("documents", sa.Column("size_bytes", sa.Integer))
    op.add_column("documents", sa.Column("page_count", sa.Integer))
    op.add_column("documents", sa.Column("parser_error", sa.Text))
    op.add_column("documents", sa.Column("parser_version", sa.Text))
    for name, rule in CHECKS.items():
        op.create_check_constraint(op.f(f"ck_documents_{name}"), "documents", rule)


def downgrade() -> None:
    for name in CHECKS:
        op.drop_constraint(op.f(f"ck_documents_{name}"), "documents", type_="check")
    for column in ("parser_version", "parser_error", "page_count", "size_bytes"):
        op.drop_column("documents", column)
