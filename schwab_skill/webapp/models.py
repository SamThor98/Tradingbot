from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


JSON_VARIANT = JSON().with_variant(JSONB, "postgresql")


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    # One-time stamp: set the first time we observe a valid Supabase session for
    # this user (a session proves the email was confirmed via OTP/magic link).
    # Once set it never reverts, so the UI can stop re-prompting "Verify email".
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    auth_provider: Mapped[str] = mapped_column(String(32), nullable=False, default="supabase")
    stripe_customer_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    stripe_subscription_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    subscription_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    subscription_current_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    live_execution_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    trading_halted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class StripeWebhookEvent(Base):
    __tablename__ = "stripe_webhook_events"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class UserCredential(Base):
    __tablename__ = "user_credentials"

    user_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    access_token_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    refresh_token_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    scopes: Mapped[str | None] = mapped_column(Text, nullable=True)
    market_token_payload_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    account_token_payload_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    detail_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[str] = mapped_column(String(40), primary_key=True, index=True)
    user_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ticker: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    side: Mapped[str] = mapped_column(String(8), nullable=False, default="BUY")
    order_type: Mapped[str] = mapped_column(String(16), nullable=False, default="MARKET")
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, index=True, default="pending")
    broker_order_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    result_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class Position(Base):
    __tablename__ = "positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    symbol: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    qty: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    avg_cost: Mapped[float | None] = mapped_column(Float, nullable=True)
    market_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)


class PortfolioEquitySnapshot(Base):
    __tablename__ = "portfolio_equity_snapshots"
    __table_args__ = (
        UniqueConstraint("user_id", "snapshot_date", name="uq_portfolio_equity_snapshot_user_date"),
        Index("ix_portfolio_equity_snapshots_user_date", "user_id", "snapshot_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(128), nullable=False, default="local")
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False)
    equity: Mapped[float] = mapped_column(Float, nullable=False)
    cash: Mapped[float | None] = mapped_column(Float, nullable=True)
    positions_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="schwab")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class BookTaxPrefs(Base):
    """Local Book tax-rate preferences (schema ready for tenant_id / user_id)."""

    __tablename__ = "book_tax_prefs"

    user_id: Mapped[str] = mapped_column(String(128), primary_key=True, default="local")
    federal_st_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    federal_lt_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    state_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    tax_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rates_configured: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class BookJournalTicker(Base):
    """Per-symbol journal header (thesis / plan)."""

    __tablename__ = "book_journal_tickers"
    __table_args__ = (
        UniqueConstraint("user_id", "symbol", name="uq_book_journal_ticker_user_symbol"),
        Index("ix_book_journal_tickers_user", "user_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(128), nullable=False, default="local")
    symbol: Mapped[str] = mapped_column(String(16), nullable=False)
    thesis_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class BookJournalNote(Base):
    """Dated journal entry (quick note or full review template)."""

    __tablename__ = "book_journal_notes"
    __table_args__ = (
        Index("ix_book_journal_notes_user_symbol", "user_id", "symbol"),
        Index("ix_book_journal_notes_user_date", "user_id", "note_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(128), nullable=False, default="local")
    symbol: Mapped[str] = mapped_column(String(16), nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False, default="quick")
    note_type: Mapped[str] = mapped_column(String(32), nullable=False, default="other")
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    note_date: Mapped[date] = mapped_column(Date, nullable=False)
    fill_activity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    template_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ScanResult(Base):
    __tablename__ = "scan_results"
    __table_args__ = (Index("ix_scan_results_user_created", "user_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    job_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    ticker: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    # Rank key for dashboard sorts. Local scans store composite_score here when
    # the scan produced one. The operator-desk checklist number stays on the
    # payload as signal_score and scanner_signal_score.
    signal_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AppState(Base):
    __tablename__ = "app_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    value_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class BacktestRun(Base):
    __tablename__ = "backtest_runs"
    __table_args__ = (Index("ix_backtest_runs_user_created", "user_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    celery_task_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="queued", index=True)
    spec_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    result_json: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class EventProbabilityEvent(Base):
    """Current normalized state of a prediction-market event.

    Global (not user-scoped): an event probability is a market-wide fact. Only
    the latest state lives here; every observation is appended to
    ``event_probability_history`` so historical values are never overwritten.
    """

    __tablename__ = "event_probability_events"
    __table_args__ = (Index("ix_event_probability_events_source_market", "source", "source_market_id"),)

    event_id: Mapped[str] = mapped_column(String(160), primary_key=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    source_market_id: Mapped[str] = mapped_column(String(128), nullable=False)
    event_name: Mapped[str] = mapped_column(Text, nullable=False, default="")
    event_category: Mapped[str] = mapped_column(String(48), nullable=False, default="other", index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    resolution_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    current_probability: Mapped[float] = mapped_column(Float, nullable=False)
    adjusted_probability: Mapped[float] = mapped_column(Float, nullable=False)
    previous_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    probability_change_1d: Mapped[float | None] = mapped_column(Float, nullable=True)
    probability_change_7d: Mapped[float | None] = mapped_column(Float, nullable=True)
    probability_change_30d: Mapped[float | None] = mapped_column(Float, nullable=True)
    volume: Mapped[float | None] = mapped_column(Float, nullable=True)
    liquidity: Mapped[float | None] = mapped_column(Float, nullable=True)
    spread: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    resolution_status: Mapped[str] = mapped_column(String(24), nullable=False, default="open", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class EventProbabilityHistory(Base):
    """Append-only observation log backing point-in-time reconstruction.

    Rows are never updated or deleted by the ingest path. The unique constraint
    makes a repeated ingest at the same timestamp a no-op rather than a
    duplicate observation that would distort probability-change lookbacks.
    """

    __tablename__ = "event_probability_history"
    __table_args__ = (
        UniqueConstraint("event_id", "timestamp", name="uq_event_probability_history_event_ts"),
        Index("ix_event_probability_history_event_ts", "event_id", "timestamp"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(
        String(160),
        ForeignKey("event_probability_events.event_id", ondelete="CASCADE"),
        nullable=False,
    )
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    raw_probability: Mapped[float] = mapped_column(Float, nullable=False)
    adjusted_probability: Mapped[float] = mapped_column(Float, nullable=False)
    volume: Mapped[float | None] = mapped_column(Float, nullable=True)
    liquidity: Mapped[float | None] = mapped_column(Float, nullable=True)
    spread: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class OsStrategyRun(Base):
    """Catalog row for one TradingBot OS backtest. Folders on disk are the artifact copy."""

    __tablename__ = "os_strategy_runs"
    __table_args__ = (
        Index("ix_os_strategy_runs_strategy_date", "strategy", "run_date"),
        Index("ix_os_strategy_runs_passed", "passed_bar"),
    )

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    strategy: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    run_date: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    folder: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="kept", index=True)
    passed_bar: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    provenance_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    summary_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    equity_json: Mapped[list[Any]] = mapped_column(JSON_VARIANT, nullable=False, default=list)
    source: Mapped[str] = mapped_column(String(40), nullable=False, default="os")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    purge_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class OsResearchJob(Base):
    """One queued hypothesis or strategy variant for the autonomous loop."""

    __tablename__ = "os_research_jobs"
    __table_args__ = (UniqueConstraint("fingerprint", name="uq_os_research_jobs_fingerprint"),)

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    strategy: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    spec_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="queued", index=True)
    run_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class OsLoopState(Base):
    """Single-row heartbeat for the research loop so a crash can resume."""

    __tablename__ = "os_loop_state"

    id: Mapped[str] = mapped_column(String(16), primary_key=True, default="local")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="stopped")
    current_job_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    last_heartbeat: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_report_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    stats_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class OsCatalystJournal(Base):
    """Operator Took/Passed catalyst decisions. Outcomes stay null until local bars exist."""

    __tablename__ = "os_catalyst_journal"
    __table_args__ = (
        Index("ix_os_catalyst_journal_ticker_date", "ticker", "decision_date"),
        UniqueConstraint("import_key", name="uq_os_catalyst_journal_import_key"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    ticker: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    decision: Mapped[str] = mapped_column(String(12), nullable=False, index=True)
    catalyst_type: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    entry_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    decision_date: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    ret_10d: Mapped[float | None] = mapped_column(Float, nullable=True)
    ret_30d: Mapped[float | None] = mapped_column(Float, nullable=True)
    below_10w_sma_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    scored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source: Mapped[str] = mapped_column(String(24), nullable=False, default="dashboard")
    import_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class OsAlertState(Base):
    """Deduped Discord outage / drift alert state. One row per alert key."""

    __tablename__ = "os_alert_state"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    fingerprint: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="clear")
    last_alert_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class PendingTrade(Base):
    """Compatibility table kept for legacy UI flows."""

    __tablename__ = "pending_trades"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, index=True)
    user_id: Mapped[str | None] = mapped_column(
        String(128),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    ticker: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, index=True, default="pending")
    signal_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class FiCompany(Base):
    """Filing Intelligence issuer identity and universe membership."""

    __tablename__ = "fi_companies"

    cik: Mapped[str] = mapped_column(String(10), primary_key=True)
    ticker: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    sic: Mapped[str | None] = mapped_column(String(8), nullable=True)
    in_universe: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    universe_reason: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    bench_role: Mapped[str] = mapped_column(String(16), nullable=False, default="none")
    last_seen_accession: Mapped[str | None] = mapped_column(String(25), nullable=True)
    last_seen_accepted_at: Mapped[str | None] = mapped_column(String(25), nullable=True)
    facts_refreshed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class FiFiling(Base):
    """One EDGAR filing stored for Filing Intelligence."""

    __tablename__ = "fi_filings"
    __table_args__ = (
        Index("ix_fi_filings_cik_form_date", "cik", "form", "filing_date"),
        Index("ix_fi_filings_date_form", "filing_date", "form"),
    )

    accession: Mapped[str] = mapped_column(String(25), primary_key=True)
    cik: Mapped[str] = mapped_column(String(10), ForeignKey("fi_companies.cik"), nullable=False, index=True)
    ticker: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    form: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    items: Mapped[str | None] = mapped_column(String(64), nullable=True)
    filing_date: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    accepted_at: Mapped[str | None] = mapped_column(String(25), nullable=True)
    report_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    primary_document: Mapped[str | None] = mapped_column(String(200), nullable=True)
    filing_url: Mapped[str | None] = mapped_column(String(400), nullable=True)
    text_path: Mapped[str | None] = mapped_column(String(300), nullable=True)
    text_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    parse_status: Mapped[str] = mapped_column(String(16), nullable=False, default="ok")
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    processing_version: Mapped[str | None] = mapped_column(String(16), nullable=True)


class FiSection(Base):
    """Extracted filing section offsets and hashes."""

    __tablename__ = "fi_sections"
    __table_args__ = (UniqueConstraint("accession", "section_key", name="uq_fi_sections_accession_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    accession: Mapped[str] = mapped_column(String(25), ForeignKey("fi_filings.accession"), nullable=False, index=True)
    section_key: Mapped[str] = mapped_column(String(32), nullable=False)
    start_char: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_char: Mapped[int | None] = mapped_column(Integer, nullable=True)
    char_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    section_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    extractor: Mapped[str] = mapped_column(String(24), nullable=False, default="missing")
    text_path: Mapped[str | None] = mapped_column(String(300), nullable=True)


class FiSectionDiff(Base):
    """Paragraph diff between a filing section and its comparable prior."""

    __tablename__ = "fi_section_diffs"
    __table_args__ = (UniqueConstraint("accession", "prior_accession", "section_key", name="uq_fi_section_diffs_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    accession: Mapped[str] = mapped_column(String(25), nullable=False, index=True)
    prior_accession: Mapped[str] = mapped_column(String(25), nullable=False)
    section_key: Mapped[str] = mapped_column(String(32), nullable=False)
    added_json: Mapped[list[Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    removed_json: Mapped[list[Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    change_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    diff_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)


class FiEvent(Base):
    """Detected filing change or classified event. Identity is event_key."""

    __tablename__ = "fi_events"
    __table_args__ = (
        UniqueConstraint("event_key", name="uq_fi_events_event_key"),
        Index("ix_fi_events_ticker_date", "ticker", "event_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_key: Mapped[str] = mapped_column(String(64), nullable=False)
    ticker: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    cik: Mapped[str] = mapped_column(String(10), nullable=False)
    accession: Mapped[str] = mapped_column(String(25), nullable=False, index=True)
    event_date: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    section_key: Mapped[str | None] = mapped_column(String(32), nullable=True)
    change_type: Mapped[str] = mapped_column(String(32), nullable=False)
    direction: Mapped[str] = mapped_column(String(8), nullable=False, default="neutral")
    severity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    summary: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    amount_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    tags_json: Mapped[list[Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    llm_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=_utcnow)


class FiLlmCache(Base):
    """Cached LLM responses keyed by prompt, model, accession, and diff hash."""

    __tablename__ = "fi_llm_cache"

    cache_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(24), nullable=False, default="")
    response_json: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=_utcnow)


class FiInsiderTrade(Base):
    """Parsed Form 4 non-derivative transaction."""

    __tablename__ = "fi_insider_trades"
    __table_args__ = (
        UniqueConstraint(
            "accession",
            "owner_cik",
            "transaction_date",
            "code",
            "shares",
            "price",
            name="uq_fi_insider_trades_ident",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    accession: Mapped[str] = mapped_column(String(25), nullable=False, index=True)
    ticker: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    owner_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    owner_cik: Mapped[str | None] = mapped_column(String(10), nullable=True)
    is_director: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_officer: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    officer_title: Mapped[str | None] = mapped_column(String(120), nullable=True)
    transaction_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    code: Mapped[str | None] = mapped_column(String(2), nullable=True)
    shares: Mapped[float | None] = mapped_column(Float, nullable=True)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    value_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    shares_after: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_10b5_1: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class FiFundamentals(Base):
    """Latest Filing Intelligence fundamentals snapshot per ticker and as-of date."""

    __tablename__ = "fi_fundamentals"

    ticker: Mapped[str] = mapped_column(String(16), primary_key=True)
    as_of: Mapped[str] = mapped_column(String(10), primary_key=True)
    period_end: Mapped[str | None] = mapped_column(String(10), nullable=True)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    shares_basic: Mapped[float | None] = mapped_column(Float, nullable=True)
    shares_diluted: Mapped[float | None] = mapped_column(Float, nullable=True)
    shares_yoy_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    market_cap: Mapped[float | None] = mapped_column(Float, nullable=True)
    adv50_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    cash_sti: Mapped[float | None] = mapped_column(Float, nullable=True)
    sti_included: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    attributable_net_cash: Mapped[float | None] = mapped_column(Float, nullable=True)
    debt_total: Mapped[float | None] = mapped_column(Float, nullable=True)
    debt_components_json: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    net_cash: Mapped[float | None] = mapped_column(Float, nullable=True)
    net_cash_pct_mcap: Mapped[float | None] = mapped_column(Float, nullable=True)
    cash_per_share: Mapped[float | None] = mapped_column(Float, nullable=True)
    equity: Mapped[float | None] = mapped_column(Float, nullable=True)
    equity_attributable: Mapped[float | None] = mapped_column(Float, nullable=True)
    minority_interest: Mapped[float | None] = mapped_column(Float, nullable=True)
    goodwill: Mapped[float | None] = mapped_column(Float, nullable=True)
    intangibles: Mapped[float | None] = mapped_column(Float, nullable=True)
    tbv_per_share: Mapped[float | None] = mapped_column(Float, nullable=True)
    book_per_share: Mapped[float | None] = mapped_column(Float, nullable=True)
    ttm_revenue: Mapped[float | None] = mapped_column(Float, nullable=True)
    revenue_yoy_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    ttm_gross_profit: Mapped[float | None] = mapped_column(Float, nullable=True)
    gross_margin_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    ttm_operating_income: Mapped[float | None] = mapped_column(Float, nullable=True)
    operating_margin_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    ttm_net_income: Mapped[float | None] = mapped_column(Float, nullable=True)
    ttm_eps_diluted: Mapped[float | None] = mapped_column(Float, nullable=True)
    ttm_ocf: Mapped[float | None] = mapped_column(Float, nullable=True)
    ttm_capex: Mapped[float | None] = mapped_column(Float, nullable=True)
    ttm_fcf: Mapped[float | None] = mapped_column(Float, nullable=True)
    fcf_yield_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    buyback_remaining_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    buyback_source: Mapped[str | None] = mapped_column(String(24), nullable=True)
    buyback_pct_mcap: Mapped[float | None] = mapped_column(Float, nullable=True)
    shelf_hits_json: Mapped[list[Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    concepts_used_json: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    facts_filed_through: Mapped[str | None] = mapped_column(String(10), nullable=True)


class FiFloorScreen(Base):
    """One floor-screen verdict per ticker per screen date."""

    __tablename__ = "fi_floor_screen"

    screen_date: Mapped[str] = mapped_column(String(10), primary_key=True)
    ticker: Mapped[str] = mapped_column(String(16), primary_key=True)
    tier: Mapped[str] = mapped_column(String(24), nullable=False, default="insufficient_data")
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    rules_json: Mapped[list[Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    fundamental_floor: Mapped[float | None] = mapped_column(Float, nullable=True)
    fundamental_floor_basis: Mapped[str | None] = mapped_column(String(200), nullable=True)
    chart_floor_low: Mapped[float | None] = mapped_column(Float, nullable=True)
    chart_floor_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    chart_floor_weeks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    chart_floor_proved: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    hard_floor: Mapped[float | None] = mapped_column(Float, nullable=True)
    hard_floor_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    pct_above_floor: Mapped[float | None] = mapped_column(Float, nullable=True)
    drawdown_52w_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    starter_low: Mapped[float | None] = mapped_column(Float, nullable=True)
    starter_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    stop_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    add_trigger: Mapped[float | None] = mapped_column(Float, nullable=True)
    add_basis: Mapped[str | None] = mapped_column(String(64), nullable=True)
    position_cap_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    next_earnings_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    next_earnings_estimated: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    earnings_gap_avg_abs_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    earnings_gap_worst_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    pre_earnings_trim: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    pre_earnings_trim_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    why_beaten_down: Mapped[str | None] = mapped_column(String(300), nullable=True)
    temporary_vs_structural: Mapped[str | None] = mapped_column(String(16), nullable=True)
    regime_open: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    action: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_new_entrant: Mapped[bool | None] = mapped_column(Boolean, nullable=True)


class FiWatchlist(Base):
    """Operator bench and watch membership. Visibility only."""

    __tablename__ = "fi_watchlist"

    ticker: Mapped[str] = mapped_column(String(16), primary_key=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="watch")
    added_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=_utcnow)
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)


class FiRun(Base):
    """Filing Intelligence job run ledger."""

    __tablename__ = "fi_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job: Mapped[str] = mapped_column(String(16), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ok")
    reason: Mapped[str | None] = mapped_column(String(120), nullable=True)
    requests: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    filings_new: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    llm_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    llm_cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    details_json: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT, nullable=True)


class FiBriefLog(Base):
    """Daily brief payload and posted-event identity set."""

    __tablename__ = "fi_brief_log"

    brief_date: Mapped[str] = mapped_column(String(10), primary_key=True)
    posted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reason: Mapped[str | None] = mapped_column(String(120), nullable=True)
    payload_json: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    event_ids_json: Mapped[list[Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=_utcnow)


class FiQaLog(Base):
    """Ask-filings question log."""

    __tablename__ = "fi_qa_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    asked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=_utcnow)
    question: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tickers_json: Mapped[list[Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    citations_json: Mapped[list[Any] | None] = mapped_column(JSON_VARIANT, nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str | None] = mapped_column(String(24), nullable=True)
