"""Add filing processing markers for incremental Filing Intelligence runs.

Revision ID: saas014
Revises: saas013
Create Date: 2026-12-29

"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "saas014"
down_revision: Union[str, Sequence[str], None] = "saas013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    if "fi_filings" not in set(insp.get_table_names()):
        return
    cols = {col["name"] for col in insp.get_columns("fi_filings")}
    if "processed_at" not in cols:
        op.add_column("fi_filings", sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True))
        op.create_index("ix_fi_filings_processed_at", "fi_filings", ["processed_at"])
    if "processing_version" not in cols:
        op.add_column("fi_filings", sa.Column("processing_version", sa.String(length=16), nullable=True))


def downgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    if "fi_filings" not in set(insp.get_table_names()):
        return
    cols = {col["name"] for col in insp.get_columns("fi_filings")}
    indexes = {idx["name"] for idx in insp.get_indexes("fi_filings")}
    if "ix_fi_filings_processed_at" in indexes:
        op.drop_index("ix_fi_filings_processed_at", table_name="fi_filings")
    if "processing_version" in cols:
        op.drop_column("fi_filings", "processing_version")
    if "processed_at" in cols:
        op.drop_column("fi_filings", "processed_at")
