"""CLI writes, price fallbacks, Q&A LLM path, and status fields."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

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


def _cli_sandbox(tmp_path: Path) -> tuple[Path, Path, dict[str, str]]:
    """Use the production CLI and resolver, but never promote the operator's .env."""
    repo = Path(__file__).resolve().parents[1]
    app = tmp_path / "isolated_app"
    elsewhere = tmp_path / "different_cwd"
    elsewhere.mkdir()
    for relative in ("scripts/filing_intel.py", "config.py", "core/llm_endpoint.py"):
        destination = app / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo / relative, destination)
    jobs_dir = app / "core" / "filing_intel"
    jobs_dir.mkdir()
    (jobs_dir / "jobs.py").write_text(
        """
import os


_BOOTSTRAPPED = bool(os.getenv("XAI_API_KEY"))
_PROCESS_OVERRIDE = os.getenv("XAI_API_KEY") == "fixture-from-process"


def doctor_status(**kwargs):
    return {
        "status": "ok", "bootstrap_before_import": _BOOTSTRAPPED,
        "process_override": _PROCESS_OVERRIDE,
        "app_dir_selected": kwargs["skill_dir"].name == "isolated_app",
    }


def run_job(job, **kwargs):
    return {
        "status": "ok", "job": job, "dry_run": kwargs["dry_run"],
        "bootstrap_before_import": _BOOTSTRAPPED,
        "process_override": _PROCESS_OVERRIDE,
        "app_dir_selected": kwargs["skill_dir"].name == "isolated_app",
        "db_url": kwargs["db_url"],
    }


run_brief = run_job
run_nightly = run_job
set_baseline = run_job
""",
        encoding="utf-8",
    )
    # Inert stubs prove bootstrap at import time without database/model side effects.
    (jobs_dir / "pipeline.py").write_text("def seed_from_fixtures(*args, **kwargs): pass\n", encoding="utf-8")
    (jobs_dir / "store.py").write_text("def make_session(*args, **kwargs): pass\n", encoding="utf-8")
    (app / ".env").write_text("XAI_API_KEY=fixture-from-file\n", encoding="utf-8")
    (elsewhere / ".env").write_text("XAI_API_KEY=fixture-wrong-cwd\n", encoding="utf-8")
    # Keep only OS startup settings; do not inherit API keys or Python path.
    clean_env = {
        name: os.environ[name] for name in ("SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP") if name in os.environ
    }
    return app, elsewhere, clean_env


def test_cli_bootstraps_app_dotenv_from_clean_environment(tmp_path: Path) -> None:
    app, elsewhere, env = _cli_sandbox(tmp_path)
    result = subprocess.run(
        [sys.executable, str(app / "scripts" / "filing_intel.py"), "doctor"],
        cwd=elsewhere,
        env=env,
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    body = json.loads(result.stdout)
    assert body["bootstrap_before_import"] is True
    assert body["process_override"] is False
    assert body["app_dir_selected"] is True
    assert body["llm_config_source"] == "app_dotenv"
    assert body["llm_secret_present"] == "yes"
    assert "fixture-from-file" not in result.stdout
    assert "fixture-wrong-cwd" not in result.stdout


def test_cli_preserves_process_precedence_for_doctor_and_retry(tmp_path: Path) -> None:
    app, elsewhere, env = _cli_sandbox(tmp_path)
    env["XAI_API_KEY"] = "fixture-from-process"
    script = str(app / "scripts" / "filing_intel.py")
    doctor = subprocess.run(
        [sys.executable, script, "doctor"],
        cwd=elsewhere,
        env=env,
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    body = json.loads(doctor.stdout)
    assert body["bootstrap_before_import"] is True
    assert body["process_override"] is True
    assert body["llm_config_source"] == "process_env"
    assert body["llm_secret_present"] == "yes"
    assert "fixture-from-process" not in doctor.stdout
    assert "fixture-from-file" not in doctor.stdout
    retry = subprocess.run(
        [sys.executable, script, "retry-summaries", "--dry-run", "--db", str(tmp_path / "fixture.db")],
        cwd=elsewhere,
        env=env,
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    body = json.loads(retry.stdout)
    assert body["job"] == "retry-summaries"
    assert body["dry_run"] is True
    assert body["bootstrap_before_import"] is True
    assert body["process_override"] is True
    assert body["db_url"] == f"sqlite:///{tmp_path / 'fixture.db'}"
    assert not (tmp_path / "fixture.db").exists()


def test_cli_doctor_reports_missing_credential_without_values(tmp_path: Path) -> None:
    app, elsewhere, env = _cli_sandbox(tmp_path)
    (app / ".env").write_text("# no credentials\n", encoding="utf-8")
    doctor = subprocess.run(
        [sys.executable, str(app / "scripts" / "filing_intel.py"), "doctor"],
        cwd=elsewhere,
        env=env,
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    body = json.loads(doctor.stdout)
    assert body["bootstrap_before_import"] is False
    assert body["llm_config_source"] == "unavailable"
    assert body["llm_secret_present"] == "no"
    assert "fixture-wrong-cwd" not in doctor.stdout
