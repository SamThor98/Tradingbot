"""Brief stays quiet unless something actionable is new."""

from __future__ import annotations

from core.filing_intel.brief import build_embed, preview_brief, should_post
from core.filing_intel.store import make_session, seed_watchlist
from webapp.models import FiEvent


def test_quiet_day_does_not_post(tmp_path) -> None:
    session = make_session(f"sqlite:///{tmp_path / 'fi.db'}")
    seed_watchlist(session)
    preview = preview_brief(session, "2026-12-28", {"open": True, "iwm_close": 100, "iwm_sma200": 90, "pct": 11})
    assert preview["would_post"] is False
    assert preview["embed"] is None
    assert should_post({"new_ready": [], "events": [], "dilution": [], "clusters": []}) is False


def test_brief_includes_regime_and_does_not_repeat_preview_ids(tmp_path) -> None:
    session = make_session(f"sqlite:///{tmp_path / 'fi.db'}")
    seed_watchlist(session)
    session.add(
        FiEvent(
            event_key="abc",
            ticker="PLAB",
            cik="0000810136",
            accession="0000810136-26-000013",
            event_date="2026-12-28",
            source="8k",
            change_type="buyback",
            direction="bullish",
            severity=3,
            summary="Buyback authorization",
            tags_json=["buyback"],
        )
    )
    session.commit()
    preview = preview_brief(session, "2026-12-28", {"open": False, "iwm_close": 267, "iwm_sma200": 280, "pct": -4.7})
    assert preview["would_post"] is True
    assert "Regime CLOSED" in preview["embed"]["description"]
    again = preview_brief(session, "2026-12-28", {"open": False, "iwm_close": 267, "iwm_sma200": 280, "pct": -4.7})
    assert again["event_ids"] == preview["event_ids"]
    assert (
        build_embed("2026-12-28", {"new_ready": [], "events": [], "dilution": [], "clusters": [], "regime": {}}) is None
    )
