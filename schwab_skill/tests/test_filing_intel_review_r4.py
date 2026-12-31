"""Regression tests from the adversarial review of summary recovery and the scheduler tick."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from core.filing_intel.brief import _latest_screen_date, collect_brief_items
from core.filing_intel.changes import _events_from_summary, retry_summaries
from core.filing_intel.dilution import detect_dilution, shelf_hits
from core.filing_intel.earnings import estimate_next_earnings
from core.filing_intel.fundamentals import _available
from core.filing_intel.jobs import run_job, tick_filing_intel
from core.filing_intel.llm import deterministic_change_summary, persistent_budget_state, reset_budget
from core.filing_intel.pipeline import run_screen
from core.filing_intel.settings import sha256_text
from core.filing_intel.store import make_session, upsert_filing
from webapp.models import FiEvent, FiFiling, FiFloorScreen, FiLlmCache, FiSectionDiff

CHICAGO = ZoneInfo("America/Chicago")
ADDED = ["Board authorized a repurchase of $50 million.", "Cash increased to $120 million."]
STAMP = datetime(2026, 12, 29, 15, 0, tzinfo=timezone.utc)
LLM_KEYS = ("LLM_MODEL_NAME", "LLM_BASE_URL", "XAI_API_KEY", "MIROFISH_API_KEY", "OPENAI_API_KEY", "OPENAI_KEY")


@pytest.fixture
def session(tmp_path, monkeypatch):
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(monkeypatch, "FILING_INTEL_LLM_NIGHTLY_USD", "FILING_INTEL_LLM_MAX_CALLS", *LLM_KEYS)
    monkeypatch.setenv("FILING_INTEL_LLM_ENABLED", "true")
    reset_budget()
    db = make_session(f"sqlite:///{tmp_path / 'fi-r4.db'}")
    yield db
    db.close()


def _fallback(session, n: int, *, filing_date: str = "2026-12-29", accepted_at: str | None = None) -> str:
    accession = f"0000123456-26-{n:06d}"
    filing = FiFiling(
        accession=accession,
        ticker="PLAB",
        cik="0000123456",
        form="10-K",
        filing_date=filing_date,
        accepted_at=accepted_at,
        processed_at=STAMP,
        processing_version="2",
    )
    diff = FiSectionDiff(
        accession=accession,
        prior_accession="0000123456-25-000001",
        section_key="mda",
        added_json=ADDED,
        removed_json=[],
        diff_sha256=sha256_text("\n".join(ADDED)),
        change_ratio=0.3,
    )
    summary = deterministic_change_summary(ADDED, [], change_ratio=0.3)
    payload = _events_from_summary(filing, "mda", ADDED, [], summary)[0]
    session.add_all([filing, diff, FiEvent(**payload, created_at=STAMP)])
    session.commit()
    return accession


def _reply(amount) -> tuple[str, int, int]:
    change = {
        "change_type": "buyback",
        "direction": "bullish",
        "severity": 3,
        "summary": "New capital-return capacity.",
        "evidence": ADDED[0],
        "amount_usd": amount,
    }
    return json.dumps({"changes": [change], "section_summary": "Capital return."}), 100, 30


def _forbidden(*_args):
    raise AssertionError("model must not be called")


@pytest.mark.parametrize("as_of", ["not-a-date", "2026-13-45", "9999", "2026-12-29T18:00:00"])
def test_retry_with_malformed_as_of_fails_closed(session, tmp_path: Path, as_of: str) -> None:
    _fallback(session, 1)
    result = retry_summaries(session, skill_dir=tmp_path, as_of=as_of, llm_caller=_forbidden)
    assert result["as_of_valid"] is False and result["reason"] == "malformed_as_of"
    assert result["retry_candidates"] == 0 and result["retry_attempted"] == 0
    assert not session.scalars(select(FiLlmCache)).all()


@pytest.mark.parametrize("dry_run", [True, False])
def test_retry_job_with_malformed_as_of_is_not_reported_ok(session, tmp_path: Path, monkeypatch, dry_run) -> None:
    monkeypatch.setenv("FILING_INTEL_ENABLED", "true")
    result = run_job(
        "retry-summaries",
        skill_dir=tmp_path,
        dry_run=dry_run,
        as_of="tomorrow",
        db_url=str(session.get_bind().url),
        force=True,
    )
    assert result["status"] == "failed" and result["reason"] == "malformed_as_of"


def test_retry_aware_as_of_excludes_filing_accepted_later_that_day(session, tmp_path: Path) -> None:
    early = _fallback(session, 1, accepted_at="2026-12-29T15:00:00Z")
    _fallback(session, 2, accepted_at="2026-12-29T22:30:00Z")
    result = retry_summaries(
        session, skill_dir=tmp_path, as_of="2026-12-29T18:00:00Z", llm_caller=lambda *_: _reply(None)
    )
    assert result["retry_candidates"] == 1
    upgraded = session.scalars(select(FiEvent.accession).where(FiEvent.llm_used.is_(True))).all()
    assert upgraded == [early]


def test_retry_date_as_of_still_excludes_future_filings(session, tmp_path: Path) -> None:
    _fallback(session, 1, filing_date="2026-12-29")
    _fallback(session, 2, filing_date="2026-12-30")
    result = retry_summaries(session, skill_dir=tmp_path, as_of="2026-12-29", dry_run=True)
    assert result["retry_candidates"] == 1


@pytest.mark.parametrize(
    ("raw", "stored"),
    [("$50 million", None), ("nan", None), ([50], None), (True, None), ("50000000", 50_000_000.0), (5e7, 5e7)],
)
def test_model_amount_is_a_finite_number_or_unknown(session, tmp_path: Path, raw, stored) -> None:
    _fallback(session, 1)
    result = retry_summaries(session, skill_dir=tmp_path, llm_caller=lambda *_: _reply(raw))
    assert result["retry_upgraded"] == 1 and result["retry_failed"] == 0
    session.expire_all()
    assert session.scalars(select(FiEvent.amount_usd)).all() == [stored]


def test_provider_outage_stops_the_batch_before_burning_every_retry(session, tmp_path: Path) -> None:
    for n in range(1, 9):
        _fallback(session, n)
    calls = []

    def down(*_args):
        calls.append(1)
        raise TimeoutError("provider down")

    result = retry_summaries(session, skill_dir=tmp_path, llm_caller=down)
    assert len(calls) == 3
    assert result["retry_attempted"] == 3 and result["retry_stopped"] == "llm_unreachable"
    assert persistent_budget_state(session)["calls"] == 3
    markers = session.scalars(select(FiLlmCache).where(FiLlmCache.kind == "summary_retry")).all()
    assert len(markers) == 3, "untouched candidates keep all their lifetime attempts"


def test_isolated_failures_do_not_stop_the_batch(session, tmp_path: Path) -> None:
    for n in range(1, 7):
        _fallback(session, n)
    state = {"n": 0}

    def flaky(*_args):
        state["n"] += 1
        if state["n"] % 2:
            raise TimeoutError("blip")
        return _reply(None)

    result = retry_summaries(session, skill_dir=tmp_path, llm_caller=flaky)
    assert result["retry_attempted"] == 6 and result["retry_upgraded"] == 3
    assert result["retry_stopped"] is None


def _write_env(path: Path, enabled: str, mtime: int) -> None:
    path.write_text(
        f"FILING_INTEL_ENABLED={enabled}\nOPENAI_API_KEY=synthetic-file-key\nUNRELATED_R4_SETTING=1\n",
        encoding="utf-8",
    )
    os.utime(path, (mtime, mtime))


def test_tick_sees_env_edits_and_exposes_only_llm_keys_during_the_nightly(monkeypatch, tmp_path: Path) -> None:
    names = ("FILING_INTEL_ENABLED", "FILING_INTEL_NIGHTLY_TIME_CT", "FILING_INTEL_BRIEF_TIME_CT")
    for name in (*names, "UNRELATED_R4_SETTING", *LLM_KEYS):
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name)
    env_file = tmp_path / ".env"
    seen = {}

    def fake_nightly(**_kwargs):
        seen["key"] = os.environ.get("OPENAI_API_KEY")
        seen["unrelated"] = os.environ.get("UNRELATED_R4_SETTING")
        return {"status": "ok"}

    monkeypatch.setattr("core.filing_intel.jobs.run_nightly", fake_nightly)
    _write_env(env_file, "true", 1_000_000)
    first = tick_filing_intel(tmp_path, datetime(2026, 12, 29, 18, 15, tzinfo=CHICAGO))
    assert first["jobs"]["nightly"]["status"] == "ok"
    assert seen == {"key": "synthetic-file-key", "unrelated": None}
    assert "OPENAI_API_KEY" not in os.environ and "FILING_INTEL_ENABLED" not in os.environ
    _write_env(env_file, "false", 2_000_000)
    second = tick_filing_intel(tmp_path, datetime(2026, 12, 30, 18, 15, tzinfo=CHICAGO))
    assert second["reason"] == "filing_intel_disabled"


def test_future_shelf_and_earnings_filings_stay_out_of_an_earlier_as_of() -> None:
    future_shelf = [
        {"form": "S-3", "filing_date": "2026-12-30", "accession": "0001-26-000001", "items": "", "text": ""}
    ]
    past_shelf = [{"form": "S-3", "filing_date": "2026-12-20", "accession": "0001-26-000000", "items": "", "text": ""}]
    assert detect_dilution(future_shelf, ticker="PLAB", cik="1", as_of="2026-12-28") == []
    assert shelf_hits(future_shelf, "2026-12-28", 1095) == []
    assert shelf_hits(past_shelf, "2026-12-28", 1095)[0]["accession"] == "0001-26-000000"
    future_earn = estimate_next_earnings(
        [{"form": "8-K", "items": "2.02", "filing_date": "2026-12-30"}],
        "2026-12-28",
    )
    past_earn = estimate_next_earnings(
        [{"form": "8-K", "items": "2.02", "filing_date": "2026-06-01"}],
        "2026-12-28",
    )
    assert future_earn["next_earnings_date"] is None
    assert past_earn["next_earnings_date"] == "2027-05-31"


def test_malformed_fundamentals_cutoff_does_not_admit_later_filings() -> None:
    later = {"filed": "2027-06-01", "form": "10-K"}
    assert _available(later, "2026-12-28") is False
    assert _available(later, "tomorrow") is False
    assert _available({"filed": "2026-12-01", "form": "10-K"}, "2026-12-28") is True


@pytest.mark.parametrize("job", ["nightly", "screen", "changes", "brief"])
def test_dry_run_jobs_fail_closed_on_malformed_as_of(tmp_path: Path, job: str) -> None:
    result = run_job(
        job,
        skill_dir=tmp_path,
        dry_run=True,
        as_of="tomorrow",
        db_url=f"sqlite:///{(tmp_path / 'jobs.db').as_posix()}",
        force=True,
    )
    assert result["status"] == "failed"
    assert result["reason"] == "malformed_as_of"
    assert result["as_of_valid"] is False


def test_brief_does_not_cite_a_screen_dated_after_brief_date(tmp_path: Path) -> None:
    session = make_session(f"sqlite:///{tmp_path / 'brief.db'}")
    session.add(FiFloorScreen(screen_date="2026-12-30", ticker="PLAB", tier="ready", is_new_entrant=True))
    session.commit()
    assert _latest_screen_date(session, "2026-12-28") is None
    items = collect_brief_items(session, "2026-12-28", {"label": "unknown"})
    session.close()
    assert items["screen_date"] is None


def test_screen_as_of_ignores_a_later_shelf_filing(tmp_path: Path) -> None:
    from filing_intel_support import FIXTURES

    from core.filing_intel.pipeline import seed_from_fixtures

    session = make_session(f"sqlite:///{tmp_path / 'screen.db'}")
    seed_from_fixtures(session, FIXTURES, skill_dir=tmp_path, as_of="2026-12-28", tickers=["PLAB"])
    before = session.get(FiFloorScreen, {"screen_date": "2026-12-28", "ticker": "PLAB"})
    assert before is not None
    upsert_filing(
        session,
        {
            "accession": "0001140361-26-999999",
            "cik": "0000810136",
            "ticker": "PLAB",
            "form": "S-3",
            "filing_date": "2026-12-30",
            "items": None,
        },
    )
    session.commit()
    run_screen(session, fixture_dir=FIXTURES, skill_dir=tmp_path, as_of="2026-12-28", tickers=["PLAB"])
    after = session.get(FiFloorScreen, {"screen_date": "2026-12-28", "ticker": "PLAB"})
    session.close()
    assert after is not None
    shelf_rule = next(item for item in (after.rules_json or []) if item.get("rule") == "no_shelf")
    assert shelf_rule["status"] == "pass"
