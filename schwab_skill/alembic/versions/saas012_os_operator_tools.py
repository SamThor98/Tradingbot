"""Add OS catalyst journal and operator alert-state tables.

Revision ID: saas012
Revises: saas011
Create Date: 2026-12-26

"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "saas012"
down_revision: Union[str, Sequence[str], None] = "saas011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    tables = set(insp.get_table_names())
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    if "os_catalyst_journal" not in tables:
        op.create_table(
            "os_catalyst_journal",
            sa.Column("id", sa.String(length=40), primary_key=True),
            sa.Column("ticker", sa.String(length=16), nullable=False),
            sa.Column("decision", sa.String(length=12), nullable=False),
            sa.Column("catalyst_type", sa.String(length=80), nullable=False, server_default=""),
            sa.Column("reason", sa.Text(), nullable=False, server_default=""),
            sa.Column("entry_price", sa.Float(), nullable=True),
            sa.Column("decision_date", sa.String(length=10), nullable=False),
            sa.Column("ret_10d", sa.Float(), nullable=True),
            sa.Column("ret_30d", sa.Float(), nullable=True),
            sa.Column("below_10w_sma_date", sa.String(length=10), nullable=True),
            sa.Column("scored_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("source", sa.String(length=24), nullable=False, server_default="dashboard"),
            sa.Column("import_key", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("import_key", name="uq_os_catalyst_journal_import_key"),
        )
        op.create_index("ix_os_catalyst_journal_ticker", "os_catalyst_journal", ["ticker"])
        op.create_index("ix_os_catalyst_journal_decision", "os_catalyst_journal", ["decision"])
        op.create_index("ix_os_catalyst_journal_decision_date", "os_catalyst_journal", ["decision_date"])
        op.create_index("ix_os_catalyst_journal_ticker_date", "os_catalyst_journal", ["ticker", "decision_date"])

    if "os_alert_state" not in tables:
        op.create_table(
            "os_alert_state",
            sa.Column("id", sa.String(length=64), primary_key=True),
            sa.Column("kind", sa.String(length=32), nullable=False, server_default=""),
            sa.Column("fingerprint", sa.String(length=80), nullable=False, server_default=""),
            sa.Column("status", sa.String(length=16), nullable=False, server_default="clear"),
            sa.Column("last_alert_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("payload_json", json_type, nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )


def downgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    tables = set(insp.get_table_names())
    if "os_alert_state" in tables:
        op.drop_table("os_alert_state")
    if "os_catalyst_journal" in tables:
        op.drop_table("os_catalyst_journal")
