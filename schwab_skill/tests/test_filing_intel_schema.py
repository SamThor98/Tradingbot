"""Schema round-trip for Filing Intelligence tables and saas013."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from webapp.models import Base, FiCompany, FiWatchlist

SKILL = Path(__file__).resolve().parents[1]
FI_TABLES = {
    "fi_companies",
    "fi_filings",
    "fi_sections",
    "fi_section_diffs",
    "fi_events",
    "fi_llm_cache",
    "fi_insider_trades",
    "fi_fundamentals",
    "fi_floor_screen",
    "fi_watchlist",
    "fi_runs",
    "fi_brief_log",
    "fi_qa_log",
}


def test_create_all_makes_filing_intel_tables(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'fresh.db'}")
    Base.metadata.create_all(bind=engine)
    names = set(inspect(engine).get_table_names())
    assert FI_TABLES <= names
    with Session(engine) as session:
        session.add(FiCompany(cik="0000810136", ticker="PLAB", name="Photronics"))
        session.add(FiWatchlist(ticker="PLAB", role="bench", note="ready-bench"))
        session.commit()
        row = session.get(FiCompany, "0000810136")
        assert row is not None
        assert row.ticker == "PLAB"
        watch = session.get(FiWatchlist, "PLAB")
        assert watch is not None
        assert watch.role == "bench"


def test_alembic_upgrade_head_is_idempotent_on_fresh_and_preupgrade(tmp_path: Path, monkeypatch) -> None:
    from alembic.config import Config

    from alembic import command

    db_path = tmp_path / "upgrade.db"
    url = f"sqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", url)
    import webapp.db as webapp_db

    monkeypatch.setattr(webapp_db, "DATABASE_URL", url)
    engine = create_engine(url)
    Base.metadata.create_all(bind=engine)
    # Simulate a pre-upgrade file that already has saas012 tables but not fi_*.
    with engine.begin() as conn:
        for name in sorted(FI_TABLES, reverse=True):
            conn.execute(text(f"DROP TABLE IF EXISTS {name}"))
        conn.execute(text("CREATE TABLE IF NOT EXISTS alembic_version (version_num VARCHAR(32) NOT NULL)"))
        conn.execute(text("DELETE FROM alembic_version"))
        conn.execute(text("INSERT INTO alembic_version (version_num) VALUES ('saas012')"))

    cfg = Config(str(SKILL / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", url)
    cfg.set_main_option("script_location", str(SKILL / "alembic"))
    command.upgrade(cfg, "head")
    names = set(inspect(engine).get_table_names())
    assert FI_TABLES <= names
    command.upgrade(cfg, "head")
    names_again = set(inspect(engine).get_table_names())
    assert FI_TABLES <= names_again
    with engine.connect() as conn:
        heads = [row[0] for row in conn.execute(text("SELECT version_num FROM alembic_version"))]
    assert heads == ["saas013"]


def test_filing_intel_flags_default_off(monkeypatch) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(
        monkeypatch,
        "FILING_INTEL_ENABLED",
        "FILING_INTEL_DISCORD_ENABLED",
        "FILING_INTEL_ALLOW_PRICE_FETCH",
    )
    import config

    assert config.get_filing_intel_enabled() is False
    assert config.get_filing_intel_discord_enabled() is False
    assert config.get_filing_intel_allow_price_fetch() is False
    assert config.get_filing_intel_edgar_rps() == 6.0
    assert config.get_filing_intel_min_mcap_usd() == 50_000_000
    assert config.get_filing_intel_shelf_lookback_days() == 1095
