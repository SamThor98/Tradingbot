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
