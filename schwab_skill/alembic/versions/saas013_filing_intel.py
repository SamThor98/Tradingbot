"""Add Filing Intelligence research tables.

Revision ID: saas013
Revises: saas012
Create Date: 2026-12-29

"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "saas013"
down_revision: Union[str, Sequence[str], None] = "saas012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

FI_TABLES = (
    "fi_qa_log",
    "fi_brief_log",
    "fi_runs",
    "fi_watchlist",
    "fi_floor_screen",
    "fi_fundamentals",
    "fi_insider_trades",
    "fi_llm_cache",
    "fi_events",
    "fi_section_diffs",
    "fi_sections",
    "fi_filings",
    "fi_companies",
)


def upgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    tables = set(insp.get_table_names())

    if "fi_companies" not in tables:
        op.create_table(
            "fi_companies",
            sa.Column("cik", sa.String(length=10), primary_key=True),
            sa.Column("ticker", sa.String(length=16), nullable=False),
            sa.Column("name", sa.String(length=200), nullable=False, server_default=""),
            sa.Column("sic", sa.String(length=8), nullable=True),
            sa.Column("in_universe", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("universe_reason", sa.String(length=64), nullable=False, server_default=""),
            sa.Column("bench_role", sa.String(length=16), nullable=False, server_default="none"),
            sa.Column("last_seen_accession", sa.String(length=25), nullable=True),
            sa.Column("last_seen_accepted_at", sa.String(length=25), nullable=True),
            sa.Column("facts_refreshed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_fi_companies_ticker", "fi_companies", ["ticker"])
        op.create_index("ix_fi_companies_in_universe", "fi_companies", ["in_universe"])

    if "fi_filings" not in tables:
        op.create_table(
            "fi_filings",
            sa.Column("accession", sa.String(length=25), primary_key=True),
            sa.Column("cik", sa.String(length=10), sa.ForeignKey("fi_companies.cik"), nullable=False),
            sa.Column("ticker", sa.String(length=16), nullable=False),
            sa.Column("form", sa.String(length=16), nullable=False),
            sa.Column("items", sa.String(length=64), nullable=True),
            sa.Column("filing_date", sa.String(length=10), nullable=False),
            sa.Column("accepted_at", sa.String(length=25), nullable=True),
            sa.Column("report_date", sa.String(length=10), nullable=True),
            sa.Column("primary_document", sa.String(length=200), nullable=True),
            sa.Column("filing_url", sa.String(length=400), nullable=True),
            sa.Column("text_path", sa.String(length=300), nullable=True),
            sa.Column("text_sha256", sa.String(length=64), nullable=True),
            sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("parse_status", sa.String(length=16), nullable=False, server_default="ok"),
        )
        op.create_index("ix_fi_filings_cik", "fi_filings", ["cik"])
        op.create_index("ix_fi_filings_ticker", "fi_filings", ["ticker"])
        op.create_index("ix_fi_filings_form", "fi_filings", ["form"])
        op.create_index("ix_fi_filings_filing_date", "fi_filings", ["filing_date"])
        op.create_index("ix_fi_filings_cik_form_date", "fi_filings", ["cik", "form", "filing_date"])
        op.create_index("ix_fi_filings_date_form", "fi_filings", ["filing_date", "form"])

    if "fi_sections" not in tables:
        op.create_table(
            "fi_sections",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("accession", sa.String(length=25), sa.ForeignKey("fi_filings.accession"), nullable=False),
            sa.Column("section_key", sa.String(length=32), nullable=False),
            sa.Column("start_char", sa.Integer(), nullable=True),
            sa.Column("end_char", sa.Integer(), nullable=True),
            sa.Column("char_count", sa.Integer(), nullable=True),
            sa.Column("section_sha256", sa.String(length=64), nullable=True),
            sa.Column("extractor", sa.String(length=24), nullable=False, server_default="missing"),
            sa.Column("text_path", sa.String(length=300), nullable=True),
            sa.UniqueConstraint("accession", "section_key", name="uq_fi_sections_accession_key"),
        )
        op.create_index("ix_fi_sections_accession", "fi_sections", ["accession"])
        op.create_index("ix_fi_sections_section_sha256", "fi_sections", ["section_sha256"])

    if "fi_section_diffs" not in tables:
        op.create_table(
            "fi_section_diffs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("accession", sa.String(length=25), nullable=False),
            sa.Column("prior_accession", sa.String(length=25), nullable=False),
            sa.Column("section_key", sa.String(length=32), nullable=False),
            sa.Column("added_json", JSON_TYPE, nullable=True),
            sa.Column("removed_json", JSON_TYPE, nullable=True),
            sa.Column("change_ratio", sa.Float(), nullable=True),
            sa.Column("diff_sha256", sa.String(length=64), nullable=True),
            sa.UniqueConstraint("accession", "prior_accession", "section_key", name="uq_fi_section_diffs_key"),
        )
        op.create_index("ix_fi_section_diffs_accession", "fi_section_diffs", ["accession"])

    if "fi_events" not in tables:
        op.create_table(
            "fi_events",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("event_key", sa.String(length=64), nullable=False),
            sa.Column("ticker", sa.String(length=16), nullable=False),
            sa.Column("cik", sa.String(length=10), nullable=False),
            sa.Column("accession", sa.String(length=25), nullable=False),
            sa.Column("event_date", sa.String(length=10), nullable=False),
            sa.Column("source", sa.String(length=16), nullable=False),
            sa.Column("section_key", sa.String(length=32), nullable=True),
            sa.Column("change_type", sa.String(length=32), nullable=False),
            sa.Column("direction", sa.String(length=8), nullable=False, server_default="neutral"),
            sa.Column("severity", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("summary", sa.String(length=300), nullable=False, server_default=""),
            sa.Column("evidence", sa.Text(), nullable=True),
            sa.Column("amount_usd", sa.Float(), nullable=True),
            sa.Column("tags_json", JSON_TYPE, nullable=True),
            sa.Column("llm_used", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("event_key", name="uq_fi_events_event_key"),
        )
        op.create_index("ix_fi_events_ticker", "fi_events", ["ticker"])
        op.create_index("ix_fi_events_accession", "fi_events", ["accession"])
        op.create_index("ix_fi_events_event_date", "fi_events", ["event_date"])
        op.create_index("ix_fi_events_ticker_date", "fi_events", ["ticker", "event_date"])

    if "fi_llm_cache" not in tables:
        op.create_table(
            "fi_llm_cache",
            sa.Column("cache_key", sa.String(length=64), primary_key=True),
            sa.Column("kind", sa.String(length=24), nullable=False, server_default=""),
            sa.Column("response_json", JSON_TYPE, nullable=True),
            sa.Column("prompt_tokens", sa.Integer(), nullable=True),
            sa.Column("completion_tokens", sa.Integer(), nullable=True),
            sa.Column("cost_usd", sa.Float(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )

    if "fi_insider_trades" not in tables:
        op.create_table(
            "fi_insider_trades",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("accession", sa.String(length=25), nullable=False),
            sa.Column("ticker", sa.String(length=16), nullable=False),
            sa.Column("owner_name", sa.String(length=200), nullable=True),
            sa.Column("owner_cik", sa.String(length=10), nullable=True),
            sa.Column("is_director", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("is_officer", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("officer_title", sa.String(length=120), nullable=True),
            sa.Column("transaction_date", sa.String(length=10), nullable=True),
            sa.Column("code", sa.String(length=2), nullable=True),
            sa.Column("shares", sa.Float(), nullable=True),
            sa.Column("price", sa.Float(), nullable=True),
            sa.Column("value_usd", sa.Float(), nullable=True),
            sa.Column("shares_after", sa.Float(), nullable=True),
            sa.Column("is_10b5_1", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.UniqueConstraint(
                "accession",
                "owner_cik",
                "transaction_date",
                "code",
                "shares",
                "price",
                name="uq_fi_insider_trades_ident",
            ),
        )
        op.create_index("ix_fi_insider_trades_accession", "fi_insider_trades", ["accession"])
        op.create_index("ix_fi_insider_trades_ticker", "fi_insider_trades", ["ticker"])

    if "fi_fundamentals" not in tables:
        op.create_table(
            "fi_fundamentals",
            sa.Column("ticker", sa.String(length=16), primary_key=True),
            sa.Column("as_of", sa.String(length=10), primary_key=True),
            sa.Column("period_end", sa.String(length=10), nullable=True),
            sa.Column("price", sa.Float(), nullable=True),
            sa.Column("price_date", sa.String(length=10), nullable=True),
            sa.Column("shares_basic", sa.Float(), nullable=True),
            sa.Column("shares_diluted", sa.Float(), nullable=True),
            sa.Column("shares_yoy_pct", sa.Float(), nullable=True),
            sa.Column("market_cap", sa.Float(), nullable=True),
            sa.Column("adv50_usd", sa.Float(), nullable=True),
            sa.Column("cash_sti", sa.Float(), nullable=True),
            sa.Column("sti_included", sa.Boolean(), nullable=True),
            sa.Column("attributable_net_cash", sa.Float(), nullable=True),
            sa.Column("debt_total", sa.Float(), nullable=True),
            sa.Column("debt_components_json", JSON_TYPE, nullable=True),
            sa.Column("net_cash", sa.Float(), nullable=True),
            sa.Column("net_cash_pct_mcap", sa.Float(), nullable=True),
            sa.Column("cash_per_share", sa.Float(), nullable=True),
            sa.Column("equity", sa.Float(), nullable=True),
            sa.Column("equity_attributable", sa.Float(), nullable=True),
            sa.Column("minority_interest", sa.Float(), nullable=True),
            sa.Column("goodwill", sa.Float(), nullable=True),
            sa.Column("intangibles", sa.Float(), nullable=True),
            sa.Column("tbv_per_share", sa.Float(), nullable=True),
            sa.Column("book_per_share", sa.Float(), nullable=True),
            sa.Column("ttm_revenue", sa.Float(), nullable=True),
            sa.Column("revenue_yoy_pct", sa.Float(), nullable=True),
            sa.Column("ttm_gross_profit", sa.Float(), nullable=True),
            sa.Column("gross_margin_pct", sa.Float(), nullable=True),
            sa.Column("ttm_operating_income", sa.Float(), nullable=True),
            sa.Column("operating_margin_pct", sa.Float(), nullable=True),
            sa.Column("ttm_net_income", sa.Float(), nullable=True),
            sa.Column("ttm_eps_diluted", sa.Float(), nullable=True),
            sa.Column("ttm_ocf", sa.Float(), nullable=True),
            sa.Column("ttm_capex", sa.Float(), nullable=True),
            sa.Column("ttm_fcf", sa.Float(), nullable=True),
            sa.Column("fcf_yield_pct", sa.Float(), nullable=True),
            sa.Column("buyback_remaining_usd", sa.Float(), nullable=True),
            sa.Column("buyback_source", sa.String(length=24), nullable=True),
            sa.Column("buyback_pct_mcap", sa.Float(), nullable=True),
            sa.Column("shelf_hits_json", JSON_TYPE, nullable=True),
            sa.Column("concepts_used_json", JSON_TYPE, nullable=True),
            sa.Column("facts_filed_through", sa.String(length=10), nullable=True),
        )

    if "fi_floor_screen" not in tables:
        op.create_table(
            "fi_floor_screen",
            sa.Column("screen_date", sa.String(length=10), primary_key=True),
            sa.Column("ticker", sa.String(length=16), primary_key=True),
            sa.Column("tier", sa.String(length=24), nullable=False, server_default="insufficient_data"),
            sa.Column("score", sa.Float(), nullable=True),
            sa.Column("rules_json", JSON_TYPE, nullable=True),
            sa.Column("fundamental_floor", sa.Float(), nullable=True),
            sa.Column("fundamental_floor_basis", sa.String(length=200), nullable=True),
            sa.Column("chart_floor_low", sa.Float(), nullable=True),
            sa.Column("chart_floor_high", sa.Float(), nullable=True),
            sa.Column("chart_floor_weeks", sa.Integer(), nullable=True),
            sa.Column("chart_floor_proved", sa.Boolean(), nullable=True),
            sa.Column("hard_floor", sa.Float(), nullable=True),
            sa.Column("hard_floor_type", sa.String(length=24), nullable=True),
            sa.Column("pct_above_floor", sa.Float(), nullable=True),
            sa.Column("drawdown_52w_pct", sa.Float(), nullable=True),
            sa.Column("starter_low", sa.Float(), nullable=True),
            sa.Column("starter_high", sa.Float(), nullable=True),
            sa.Column("stop_price", sa.Float(), nullable=True),
            sa.Column("add_trigger", sa.Float(), nullable=True),
            sa.Column("add_basis", sa.String(length=64), nullable=True),
            sa.Column("position_cap_pct", sa.Float(), nullable=True),
            sa.Column("next_earnings_date", sa.String(length=10), nullable=True),
            sa.Column("next_earnings_estimated", sa.Boolean(), nullable=True),
            sa.Column("earnings_gap_avg_abs_pct", sa.Float(), nullable=True),
            sa.Column("earnings_gap_worst_pct", sa.Float(), nullable=True),
            sa.Column("pre_earnings_trim", sa.Boolean(), nullable=True),
            sa.Column("pre_earnings_trim_date", sa.String(length=10), nullable=True),
            sa.Column("why_beaten_down", sa.String(length=300), nullable=True),
            sa.Column("temporary_vs_structural", sa.String(length=16), nullable=True),
            sa.Column("regime_open", sa.Boolean(), nullable=True),
            sa.Column("action", sa.String(length=32), nullable=True),
            sa.Column("is_new_entrant", sa.Boolean(), nullable=True),
        )

    if "fi_watchlist" not in tables:
        op.create_table(
            "fi_watchlist",
            sa.Column("ticker", sa.String(length=16), primary_key=True),
            sa.Column("role", sa.String(length=16), nullable=False, server_default="watch"),
            sa.Column("added_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("note", sa.String(length=300), nullable=True),
        )

    if "fi_runs" not in tables:
        op.create_table(
            "fi_runs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("job", sa.String(length=16), nullable=False),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("status", sa.String(length=16), nullable=False, server_default="ok"),
            sa.Column("reason", sa.String(length=120), nullable=True),
            sa.Column("requests", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("filings_new", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("llm_calls", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("llm_cost_usd", sa.Float(), nullable=False, server_default="0"),
            sa.Column("details_json", JSON_TYPE, nullable=True),
        )

    if "fi_brief_log" not in tables:
        op.create_table(
            "fi_brief_log",
            sa.Column("brief_date", sa.String(length=10), primary_key=True),
            sa.Column("posted", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("reason", sa.String(length=120), nullable=True),
            sa.Column("payload_json", JSON_TYPE, nullable=True),
            sa.Column("event_ids_json", JSON_TYPE, nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )

    if "fi_qa_log" not in tables:
        op.create_table(
            "fi_qa_log",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("asked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("question", sa.Text(), nullable=False, server_default=""),
            sa.Column("tickers_json", JSON_TYPE, nullable=True),
            sa.Column("answer", sa.Text(), nullable=True),
            sa.Column("citations_json", JSON_TYPE, nullable=True),
            sa.Column("prompt_tokens", sa.Integer(), nullable=True),
            sa.Column("completion_tokens", sa.Integer(), nullable=True),
            sa.Column("cost_usd", sa.Float(), nullable=True),
            sa.Column("status", sa.String(length=24), nullable=True),
        )


def downgrade() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)
    tables = set(insp.get_table_names())
    for name in FI_TABLES:
        if name in tables:
            op.drop_table(name)
