"""Scheduler flags, blackout, time windows, and slot behavior."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from core.filing_intel.jobs import brief_due, nightly_due, run_job, tick_filing_intel
from core.filing_intel.settings import in_blackout
from core.ops_automation import claim_slot

CHICAGO = ZoneInfo("America/Chicago")


def test_jobs_disabled_by_default(monkeypatch, tmp_path) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(monkeypatch, "FILING_INTEL_ENABLED", "FILING_INTEL_DISCORD_ENABLED")
    result = tick_filing_intel(tmp_path, datetime(2026, 12, 28, 18, 15, tzinfo=CHICAGO))
    assert result["skipped"] is True
    assert result["reason"] == "filing_intel_disabled"


def test_blackout_blocks_manual_run(tmp_path) -> None:
    assert in_blackout(datetime(2026, 12, 28, 15, 0, tzinfo=CHICAGO)) is True
    assert in_blackout(datetime(2026, 12, 28, 16, 45, tzinfo=CHICAGO)) is False
    assert in_blackout(datetime(2026, 12, 27, 15, 30, tzinfo=CHICAGO)) is False


def test_slot_claimed_once(tmp_path) -> None:
    day = datetime(2026, 12, 28).date()
    assert claim_slot(tmp_path, "filing_intel_nightly", day) is True
    assert claim_slot(tmp_path, "filing_intel_nightly", day) is False


def test_dry_run_has_no_writes(tmp_path) -> None:
    result = run_job("screen", skill_dir=tmp_path, dry_run=True, db_url=f"sqlite:///{tmp_path / 'fi.db'}")
    assert result["dry_run"] is True
    assert result["writes"] is False


def test_schedule_windows_use_configured_times() -> None:
    assert nightly_due(datetime(2026, 12, 28, 18, 14, tzinfo=CHICAGO), "18:15") is False
    assert nightly_due(datetime(2026, 12, 28, 18, 15, tzinfo=CHICAGO), "18:15") is True
    assert brief_due(datetime(2026, 12, 28, 7, 44, tzinfo=CHICAGO), "07:45", "18:15") is False
    assert brief_due(datetime(2026, 12, 28, 7, 45, tzinfo=CHICAGO), "07:45", "18:15") is True
    assert brief_due(datetime(2026, 12, 28, 8, 30, tzinfo=CHICAGO), "07:45", "18:15") is True
    assert brief_due(datetime(2026, 12, 28, 8, 31, tzinfo=CHICAGO), "07:45", "18:15") is False
    assert brief_due(datetime(2026, 12, 28, 18, 15, tzinfo=CHICAGO), "07:45", "18:15") is False


def test_tick_runs_nightly_and_brief_once(monkeypatch, tmp_path) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(monkeypatch, "FILING_INTEL_ENABLED", "FILING_INTEL_DISCORD_ENABLED")
    monkeypatch.setenv("FILING_INTEL_ENABLED", "true")
    monkeypatch.setenv("FILING_INTEL_DISCORD_ENABLED", "true")
    calls = {"nightly": 0, "brief": 0}

    def fake_nightly(**kwargs):
        calls["nightly"] += 1
        return {"status": "ok", "job": "nightly"}

    def fake_brief(**kwargs):
        calls["brief"] += 1
        return {"status": "ok", "job": "brief", "posted": False}

    monkeypatch.setattr("core.filing_intel.jobs.run_nightly", fake_nightly)
    monkeypatch.setattr("core.filing_intel.jobs.run_brief", fake_brief)
    idle = tick_filing_intel(tmp_path, datetime(2026, 12, 28, 7, 0, tzinfo=CHICAGO))
    assert idle["reason"] == "scheduler_idle_until_slot"
    brief = tick_filing_intel(tmp_path, datetime(2026, 12, 28, 7, 45, tzinfo=CHICAGO))
    assert brief["skipped"] is False
    assert calls["brief"] == 1
    again = tick_filing_intel(tmp_path, datetime(2026, 12, 28, 8, 0, tzinfo=CHICAGO))
    assert again["jobs"]["brief"]["reason"] == "slot_claimed"
    assert calls["brief"] == 1
    nightly = tick_filing_intel(tmp_path, datetime(2026, 12, 28, 18, 15, tzinfo=CHICAGO))
    assert nightly["jobs"]["nightly"]["status"] == "ok"
    assert calls["nightly"] == 1
    replay = tick_filing_intel(tmp_path, datetime(2026, 12, 28, 18, 40, tzinfo=CHICAGO))
    assert replay["jobs"]["nightly"]["reason"] == "slot_claimed"
    assert calls["nightly"] == 1
    weekend = tick_filing_intel(tmp_path, datetime(2026, 12, 27, 18, 15, tzinfo=CHICAGO))
    assert weekend["reason"] == "weekend"
    blocked = tick_filing_intel(tmp_path, datetime(2026, 12, 28, 15, 30, tzinfo=CHICAGO))
    assert blocked["reason"] == "blocked_window"


def test_late_start_marks_brief_missed_and_does_not_post(monkeypatch, tmp_path) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(monkeypatch, "FILING_INTEL_ENABLED", "FILING_INTEL_DISCORD_ENABLED")
    monkeypatch.setenv("FILING_INTEL_ENABLED", "true")
    monkeypatch.setenv("FILING_INTEL_DISCORD_ENABLED", "true")
    calls = {"brief": 0}

    def fake_brief(**kwargs):
        calls["brief"] += 1
        return {"status": "ok", "job": "brief", "posted": True}

    monkeypatch.setattr("core.filing_intel.jobs.run_brief", fake_brief)
    missed = tick_filing_intel(tmp_path, datetime(2026, 12, 29, 9, 0, tzinfo=CHICAGO))
    assert missed["jobs"]["brief"]["reason"] == "brief_missed"
    assert missed["jobs"]["brief"]["posted"] is False
    assert calls["brief"] == 0
    again = tick_filing_intel(tmp_path, datetime(2026, 12, 29, 9, 5, tzinfo=CHICAGO))
    assert again["jobs"]["brief"]["reason"] == "slot_claimed"
    assert calls["brief"] == 0


def test_nightly_scheduler_stores_new_and_recovers_old_ai_summaries(monkeypatch, tmp_path) -> None:
    """Exercise the actual scheduler entry point; only external boundaries are mocked."""
    import json
    from datetime import timezone

    from conftest import isolate_repo_dotenv

    from core.filing_intel.changes import process_changes
    from core.filing_intel.store import make_session, upsert_filing
    from webapp.models import FiEvent, FiRun

    isolate_repo_dotenv(
        monkeypatch,
        "FILING_INTEL_ENABLED",
        "FILING_INTEL_DISCORD_ENABLED",
        "FILING_INTEL_LLM_ENABLED",
        "FILING_INTEL_LLM_MAX_CALLS",
        "FILING_INTEL_LLM_NIGHTLY_USD",
        "FILING_INTEL_ALLOW_PRICE_FETCH",
        "FILING_INTEL_NIGHTLY_TIME_CT",
        "FILING_INTEL_BRIEF_TIME_CT",
        "SEC_USER_AGENT",
        "EDGAR_USER_AGENT",
        "LLM_MODEL_NAME",
        "LLM_BASE_URL",
        "OPENAI_API_KEY",
        "OPENAI_KEY",
        "XAI_API_KEY",
        "MIROFISH_API_KEY",
    )
    monkeypatch.setenv("FILING_INTEL_ENABLED", "true")
    monkeypatch.setenv("FILING_INTEL_DISCORD_ENABLED", "false")
    monkeypatch.setenv("FILING_INTEL_LLM_ENABLED", "true")
    monkeypatch.setenv("FILING_INTEL_LLM_NIGHTLY_USD", "1.00")
    monkeypatch.setenv("FILING_INTEL_LLM_MAX_CALLS", "400")
    monkeypatch.setenv("FILING_INTEL_ALLOW_PRICE_FETCH", "false")
    monkeypatch.setenv("FILING_INTEL_NIGHTLY_TIME_CT", "18:15")
    monkeypatch.setenv("FILING_INTEL_BRIEF_TIME_CT", "07:45")
    monkeypatch.setenv("SEC_USER_AGENT", "Synthetic filing test agent desk@examplecorp.com")
    # The key is deliberately synthetic; the provider adapter is replaced below.
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-fixture-key")

    db_url = f"sqlite:///{tmp_path / 'fi.db'}"
    quote = "The company authorized a new material share repurchase program."
    previous = "The company did not authorize a share repurchase program."
    summary = "A new repurchase authorization replaces the prior absence of a program."
    klic_current = "0000000001-26-000002"
    plab_current = "0000000002-26-000002"

    def filing(session, ticker, cik, accession, filed, paragraph):
        text_path = tmp_path / f"{accession}.txt"
        text_path.write_text(
            "Item 7. Management discussion and analysis\n\n" + paragraph + "\n\nItem 8. Financial statements",
            encoding="utf-8",
        )
        upsert_filing(
            session,
            {
                "accession": accession,
                "cik": cik,
                "ticker": ticker,
                "form": "10-K",
                "filing_date": filed,
                "text_path": str(text_path),
                "parse_status": "ok",
            },
        )

    session = make_session(db_url)
    try:
        filing(session, "KLIC", "0000000001", "0000000001-25-000001", "2025-11-20", previous)
        filing(session, "KLIC", "0000000001", klic_current, "2026-11-20", quote)
        filing(session, "PLAB", "0000000002", "0000000002-25-000001", "2025-12-28", previous)
        session.commit()
        process_changes(session, skill_dir=tmp_path, tickers=["KLIC"], as_of="2026-12-28", use_llm=False)
        old = session.query(FiEvent).filter_by(accession=klic_current, source="diff").one()
        assert not old.llm_used
        old_key, old_summary = old.event_key, old.summary
        old.created_at = datetime(2026, 12, 27, 18, 0, tzinfo=timezone.utc)
        session.commit()
    finally:
        session.close()

    def fake_ingest(session, **kwargs):
        filing(session, "PLAB", "0000000002", plab_current, "2026-12-29", quote)
        session.commit()
        return {"status": "ok", "filings_new": 1, "requests": 1}

    prompts = []

    def fake_provider(system, user, max_tokens=700):
        prompts.append(user)
        assert quote in user
        return (
            json.dumps(
                {
                    "changes": [
                        {
                            "change_type": "buyback",
                            "direction": "bullish",
                            "severity": 3,
                            "summary": summary,
                            "evidence": quote,
                        }
                    ],
                    "section_summary": summary,
                }
            ),
            100,
            100,
        )

    def deny_discord(*args, **kwargs):
        raise AssertionError("nightly/retry must not send Discord")

    monkeypatch.setattr("core.filing_intel.jobs.run_live_ingest", fake_ingest)
    monkeypatch.setattr("core.filing_intel.jobs.run_screen", lambda *args, **kwargs: [])
    monkeypatch.setattr("core.filing_intel.llm._call_llm", fake_provider)
    result = tick_filing_intel(
        tmp_path,
        datetime(2026, 12, 29, 18, 15, tzinfo=CHICAGO),
        db_url=db_url,
        sender=deny_discord,
    )
    nightly = result["jobs"]["nightly"]
    assert nightly["status"] == "ok", nightly
    assert nightly["changes"]["processed"] >= 1
    assert nightly["llm_calls"] == len(prompts) == 2
    assert "Ticker PLAB" in prompts[0], "new filings must take precedence over old fallback recovery"
    assert "Ticker KLIC" in prompts[1]
    assert nightly["summary_retry"]["retry_upgraded"] == 1
    assert nightly["fallback_count"] == 0
    assert result["jobs"]["brief"]["reason"] == "brief_missed"

    session = make_session(db_url)
    try:
        events = session.query(FiEvent).filter(FiEvent.source == "diff").all()
        assert len(events) == 2
        old = next(event for event in events if event.accession == klic_current)
        new = next(event for event in events if event.accession == plab_current)
        assert old.event_key == old_key
        assert old.summary != old_summary
        assert old.created_at is not None
        assert old.created_at.replace(tzinfo=timezone.utc) == datetime(2026, 12, 27, 18, 0, tzinfo=timezone.utc)
        assert all(event.llm_used and event.summary == summary for event in [old, new])
        run = session.query(FiRun).filter_by(job="nightly").one()
        assert run.llm_calls == 2
        assert run.details_json is not None
        assert run.details_json["fallback_count"] == 0
        assert run.details_json["summary_retry"]["retry_upgraded"] == 1
    finally:
        session.close()


def test_explicit_clock_still_blocks_filing_job_during_blackout(tmp_path) -> None:
    from core.filing_intel.settings import Clock

    clock = Clock(now_fn=lambda: datetime(2026, 12, 28, 15, 30, tzinfo=CHICAGO))
    result = run_job(
        "screen",
        skill_dir=tmp_path,
        dry_run=True,
        db_url=f"sqlite:///{tmp_path / 'fi.db'}",
        clock=clock,
    )
    assert result == {"status": "skipped", "reason": "blocked_window", "job": "screen"}
