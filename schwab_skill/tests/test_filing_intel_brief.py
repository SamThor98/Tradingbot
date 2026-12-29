"""Brief stays quiet unless something actionable is new."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from core.filing_intel.brief import brief_watermark, build_embed, preview_brief, record_brief, should_post
from core.filing_intel.jobs import run_brief
from core.filing_intel.store import make_session, seed_watchlist
from webapp.models import FiEvent


def _event(**kwargs) -> FiEvent:
    payload = {
        "event_key": "abc",
        "ticker": "PLAB",
        "cik": "0000810136",
        "accession": "0000810136-26-000013",
        "event_date": "2026-12-28",
        "source": "8k",
        "change_type": "buyback",
        "direction": "bullish",
        "severity": 3,
        "summary": "Buyback authorization",
        "tags_json": ["buyback"],
        "created_at": datetime(2026, 12, 28, 18, 0, tzinfo=timezone.utc),
    }
    payload.update(kwargs)
    return FiEvent(**payload)


def test_quiet_day_does_not_post(tmp_path) -> None:
    session = make_session(f"sqlite:///{tmp_path / 'fi.db'}")
    seed_watchlist(session)
    preview = preview_brief(session, "2026-12-28", {"open": True, "iwm_close": 100, "iwm_sma200": 90, "pct": 11})
    assert preview["would_post"] is False
    assert preview["embed"] is None
    assert should_post({"new_ready": [], "verdict_changes": [], "events": [], "dilution": []}) is False


def test_brief_includes_regime_and_does_not_repeat_preview_ids(tmp_path) -> None:
    session = make_session(f"sqlite:///{tmp_path / 'fi.db'}")
    seed_watchlist(session)
    session.add(_event())
    session.commit()
    now = datetime(2026, 12, 28, 19, 0, tzinfo=timezone.utc)
    preview = preview_brief(
        session,
        "2026-12-28",
        {"open": False, "iwm_close": 267, "iwm_sma200": 280, "pct": -4.7},
        now=now,
    )
    assert preview["would_post"] is True
    assert "Regime CLOSED" in preview["embed"]["description"]
    again = preview_brief(
        session,
        "2026-12-28",
        {"open": False, "iwm_close": 267, "iwm_sma200": 280, "pct": -4.7},
        now=now,
    )
    assert again["event_ids"] == preview["event_ids"]
    assert (
        build_embed(
            "2026-12-28",
            {"new_ready": [], "verdict_changes": [], "events": [], "dilution": [], "regime": {}},
        )
        is None
    )


def test_watermark_skips_old_items_and_first_brief_uses_last_24h(tmp_path) -> None:
    session = make_session(f"sqlite:///{tmp_path / 'fi.db'}")
    seed_watchlist(session)
    now = datetime(2026, 12, 29, 13, 45, tzinfo=timezone.utc)
    session.add(_event(event_key="old", created_at=now - timedelta(days=10), event_date="2026-12-01"))
    session.add(_event(event_key="fresh", created_at=now - timedelta(hours=2), summary="Fresh buyback"))
    session.commit()
    mark = brief_watermark(session, now)
    assert mark == now - timedelta(hours=24)
    preview = preview_brief(session, "2026-12-29", {"open": True, "iwm_close": 1, "iwm_sma200": 1, "pct": 0}, now=now)
    assert preview["event_ids"] == ["fresh"]
    record_brief(session, "2026-12-29", preview, posted=True, reason="posted", watermark=now.isoformat())
    later = preview_brief(
        session,
        "2026-12-30",
        {"open": True, "iwm_close": 1, "iwm_sma200": 1, "pct": 0},
        now=now + timedelta(days=1),
    )
    assert later["would_post"] is False
    assert later["event_ids"] == []


def test_empty_brief_posts_nothing_and_discord_is_mocked(tmp_path, monkeypatch) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(monkeypatch, "FILING_INTEL_ENABLED", "FILING_INTEL_DISCORD_ENABLED")
    monkeypatch.setenv("FILING_INTEL_ENABLED", "true")
    monkeypatch.setenv("FILING_INTEL_DISCORD_ENABLED", "true")
    db_url = f"sqlite:///{tmp_path / 'fi.db'}"
    session = make_session(db_url)
    seed_watchlist(session)
    session.close()
    sent = {"n": 0}

    def sender(embed, env_path=None):
        sent["n"] += 1
        return True

    quiet = run_brief(skill_dir=tmp_path, dry_run=False, send=True, db_url=db_url, as_of="2026-12-29", sender=sender)
    assert quiet["would_post"] is False
    assert quiet["posted"] is False
    assert sent["n"] == 0

    session = make_session(db_url)
    session.add(_event(created_at=datetime.now(timezone.utc)))
    session.commit()
    session.close()
    posted = run_brief(skill_dir=tmp_path, dry_run=False, send=True, db_url=db_url, as_of="2026-12-29", sender=sender)
    assert posted["would_post"] is True
    assert posted["posted"] is True
    assert sent["n"] == 1
