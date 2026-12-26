"""Add TradingBot OS catalog, research jobs, and loop heartbeat.

Revision ID: saas011
Revises: saas010
Create Date: 2026-12-26

"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "saas011"
down_revision: Union[str, Sequence[str], None] = "saas010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    tables = set(insp.get_table_names())
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    if "os_strategy_runs" not in tables:
        op.create_table(
            "os_strategy_runs",
            sa.Column("id", sa.String(length=80), primary_key=True),
            sa.Column("strategy", sa.String(length=80), nullable=False),
            sa.Column("run_date", sa.String(length=10), nullable=False),
            sa.Column("folder", sa.Text(), nullable=False, server_default=""),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="kept"),
            sa.Column("passed_bar", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("metrics_json", json_type, nullable=False),
            sa.Column("config_json", json_type, nullable=False),
            sa.Column("provenance_json", json_type, nullable=False),
            sa.Column("summary_json", json_type, nullable=False),
            sa.Column("equity_json", json_type, nullable=False),
            sa.Column("source", sa.String(length=40), nullable=False, server_default="os"),
            sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("purge_after", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_os_strategy_runs_strategy", "os_strategy_runs", ["strategy"])
        op.create_index("ix_os_strategy_runs_run_date", "os_strategy_runs", ["run_date"])
        op.create_index("ix_os_strategy_runs_status", "os_strategy_runs", ["status"])
        op.create_index("ix_os_strategy_runs_strategy_date", "os_strategy_runs", ["strategy", "run_date"])
        op.create_index("ix_os_strategy_runs_passed", "os_strategy_runs", ["passed_bar"])

    if "os_research_jobs" not in tables:
        op.create_table(
            "os_research_jobs",
            sa.Column("id", sa.String(length=40), primary_key=True),
            sa.Column("fingerprint", sa.String(length=64), nullable=False),
            sa.Column("strategy", sa.String(length=80), nullable=False),
            sa.Column("spec_json", json_type, nullable=False),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="queued"),
            sa.Column("run_id", sa.String(length=80), nullable=True),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("fingerprint", name="uq_os_research_jobs_fingerprint"),
        )
        op.create_index("ix_os_research_jobs_fingerprint", "os_research_jobs", ["fingerprint"])
        op.create_index("ix_os_research_jobs_strategy", "os_research_jobs", ["strategy"])
        op.create_index("ix_os_research_jobs_status", "os_research_jobs", ["status"])

    if "os_loop_state" not in tables:
        op.create_table(
            "os_loop_state",
            sa.Column("id", sa.String(length=16), primary_key=True),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="stopped"),
            sa.Column("current_job_id", sa.String(length=40), nullable=True),
            sa.Column("last_heartbeat", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_report_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("stats_json", json_type, nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )


def downgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    tables = set(insp.get_table_names())
    if "os_loop_state" in tables:
        op.drop_table("os_loop_state")
    if "os_research_jobs" in tables:
        op.drop_table("os_research_jobs")
    if "os_strategy_runs" in tables:
        op.drop_table("os_strategy_runs")
