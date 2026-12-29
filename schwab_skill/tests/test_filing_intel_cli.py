"""CLI writes, price fallbacks, Q&A LLM path, and status fields."""

from __future__ import annotations

import json

import pandas as pd

from core.filing_intel.jobs import run_job
from core.filing_intel.prices import load_daily_bars_with_source
from core.filing_intel.qa import ask
from core.filing_intel.store import make_session, seed_watchlist
from webapp.models import FiCompany, FiFiling, FiRun


def test_cli_backfill_writes_by_default(tmp_path, monkeypatch) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(
        monkeypatch,
        "FILING_INTEL_ENABLED",
        "SEC_USER_AGENT",
        "EDGAR_USER_AGENT",
    )
    monkeypatch.setenv("FILING_INTEL_ENABLED", "true")
    monkeypatch.setenv("SEC_USER_AGENT", "Desk research bot desk@examplecorp.com")
    db_url = f"sqlite:///{tmp_path / 'fi.db'}"

    def fake_ingest(session, **kwargs):
        seed_watchlist(session)
        session.merge(FiCompany(cik="0000810136", ticker="PLAB", name="Photronics"))
        session.merge(
            FiFiling(
                accession="0000810136-26-000013",
                cik="0000810136",
                ticker="PLAB",
                form="8-K",
                filing_date="2026-12-28",
                parse_status="ok",
            )
        )
        session.commit()
        return {"status": "ok", "filings_new": 1, "requests": 1}

    monkeypatch.setattr("core.filing_intel.jobs.run_live_ingest", fake_ingest)
    result = run_job("backfill", skill_dir=tmp_path, dry_run=False, db_url=db_url, tickers=["PLAB"], days=30)
    assert result["dry_run"] is False
    assert result["filings_new"] == 1
    session = make_session(db_url)
    assert session.get(FiFiling, "0000810136-26-000013") is not None
    assert session.query(FiRun).filter(FiRun.job == "backfill").count() == 1
    session.close()


def test_price_loader_reads_eodhd_compact(tmp_path) -> None:
    folder = tmp_path / "data" / "eodhd" / "compact" / "eod"
    folder.mkdir(parents=True)
    frame = pd.DataFrame(
        {
            "date": pd.date_range("2026-01-02", periods=5, freq="B"),
            "open": [1, 1, 1, 1, 1],
            "high": [2, 2, 2, 2, 2],
            "low": [1, 1, 1, 1, 1],
            "close": [1.5, 1.6, 1.7, 1.8, 1.9],
            "volume": [100, 100, 100, 100, 100],
        }
    )
    frame.to_csv(folder / "PLAB.csv", index=False)
    bars, source = load_daily_bars_with_source("PLAB", skill_dir=tmp_path, allow_fetch=False)
    assert source == "eodhd_compact"
    assert len(bars) == 5
    missing, missing_source = load_daily_bars_with_source("ZZZZ", skill_dir=tmp_path, allow_fetch=False)
    assert missing.empty
    assert missing_source is None


def test_ask_uses_llm_when_caller_present(tmp_path) -> None:
    session = make_session(f"sqlite:///{tmp_path / 'fi.db'}")
    seed_watchlist(session)
    text_path = tmp_path / "plab.txt"
    text_path.write_text("The board authorized a repurchase of up to $50 million.\n\nOther text.", encoding="utf-8")
    session.merge(FiCompany(cik="0000810136", ticker="PLAB", name="Photronics"))
    session.merge(
        FiFiling(
            accession="0000810136-26-000013",
            cik="0000810136",
            ticker="PLAB",
            form="8-K",
            filing_date="2026-12-28",
            text_path=str(text_path),
            parse_status="ok",
        )
    )
    session.commit()

    def caller(system, user, max_tokens=700):
        quote = "The board authorized a repurchase of up to $50 million."
        return (
            json.dumps(
                {
                    "answer": "PLAB authorized a $50 million buyback.",
                    "citations": [{"accession": "0000810136-26-000013", "quote": quote}],
                }
            ),
            20,
            10,
        )

    result = ask(session, "what did PLAB say about buybacks?", tickers=["PLAB"], skill_dir=tmp_path, llm_caller=caller)
    assert result["status"] == "ok"
    assert "buyback" in (result["answer"] or "").lower()
    session.close()


def test_cli_set_baseline_records_watermark_without_sending(tmp_path) -> None:
    from core.filing_intel.brief import brief_watermark, last_posted_brief
    from core.filing_intel.jobs import set_baseline

    db_url = f"sqlite:///{tmp_path / 'fi.db'}"
    result = set_baseline(skill_dir=tmp_path, db_url=db_url)
    assert result["baseline"] is True
    assert result["sent"] is False
    session = make_session(db_url)
    posted = last_posted_brief(session)
    assert posted is not None
    assert posted.reason == "baseline"
    assert posted.posted is True
    assert brief_watermark(session) is not None
    session.close()


def test_status_reads_enabled_flag(monkeypatch) -> None:
    from fastapi.testclient import TestClient

    from webapp.main import app

    monkeypatch.setenv("FILING_INTEL_ENABLED", "true")
    client = TestClient(app)
    body = client.get("/api/filing-intel/status").json()
    assert body["ok"] is True
    assert body["data"]["enabled"] is True
    assert body["data"]["nightly_time_ct"]
    assert body["data"]["brief_time_ct"]
