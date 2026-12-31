"""Read-only doctor and retry preview against actual fixture SQLite schema."""

from __future__ import annotations

from sqlalchemy import text

from core.filing_intel.jobs import doctor_status, run_job
from core.filing_intel.store import make_session
from webapp.models import FiEvent, FiRun, FiWatchlist


def test_doctor_reads_schema_and_does_not_write(tmp_path, monkeypatch):
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(monkeypatch, "OPENAI_API_KEY", "XAI_API_KEY", "MIROFISH_API_KEY", "OPENAI_KEY")
    db = tmp_path / "fi.db"
    db_url = f"sqlite:///{db}"
    session = make_session(db_url)
    session.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"))
    session.execute(text("INSERT INTO alembic_version VALUES ('saas014')"))
    session.add(
        FiEvent(
            event_key="fallback",
            ticker="PLAB",
            cik="1234567890",
            accession="0001234567-26-000001",
            event_date="2026-12-01",
            source="diff",
            change_type="other",
            summary="Raw excerpt",
            llm_used=False,
        )
    )
    session.add(FiRun(job="nightly", reason="synthetic-sensitive-exception", status="failed"))
    session.commit()
    session.close()
    before = db.read_bytes()

    result = doctor_status(skill_dir=tmp_path, db_url=db_url)
    assert result["status"] == "ok", result
    assert result["migration"] == ["saas014"]
    assert result["summary_recovery"]["fallback_count"] == 1
    assert result["summary_recovery"]["ai_event_count"] == 0
    assert result["model_calls_made"] == 0
    assert "reason" not in result["last_runs"]["nightly"]
    assert result["writes"] is False
    assert db.read_bytes() == before

    dry = run_job("retry-summaries", skill_dir=tmp_path, dry_run=True, db_url=db_url, force=True)
    assert dry["status"] == "ok", dry
    assert dry["writes"] is False and dry["dry_run"] is True
    assert db.read_bytes() == before
    session = make_session(db_url)
    assert session.query(FiWatchlist).count() == 0
    assert session.query(FiRun).count() == 1
    session.close()


def test_missing_doctor_database_is_not_created(tmp_path):
    missing = tmp_path / "missing.db"
    result = doctor_status(skill_dir=tmp_path, db_url=f"sqlite:///{missing}")
    assert result["status"] == "failed"
    assert result["model_calls_made"] == 0
    assert not missing.exists()
