"""Regression: scheduled SEC refreshes must store per-ticker summaries.

dataops passes as_of=now to the refresh adapters, which turn it into today's
date string. The builders used to store only when as_of was empty, so every
scheduled or manual dataops refresh downloaded raw SEC files but never wrote
secdata/{insiders,fundamentals,institutions,profile}/TICKER.json.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from core.platform_refresh_adapters import _as_of_text
from core.secdata.cache import envelope_path
from core.secdata.clocks import stores_current_summary
from core.secdata.fundamentals import build_fundamentals
from core.secdata.insiders import build_insiders
from core.secdata.profile import build_profile
from core.secdata.settings import cache_dir
from tests.test_secdata_streams import skill_dir as skill_dir  # fixture

NY = ZoneInfo("America/New_York")


def _today() -> str:
    return datetime.now(NY).date().isoformat()


def _stored(skill_dir: Path, stream: str, ticker: str = "ACME") -> bool:
    return envelope_path(cache_dir(skill_dir), stream, ticker).is_file()


def test_stores_current_summary_rule() -> None:
    today = date(2026, 12, 31)
    assert stores_current_summary(None, today=today)
    assert stores_current_summary("", today=today)
    assert stores_current_summary("2026-12-31", today=today)
    assert stores_current_summary("2027-01-02", today=today)
    assert not stores_current_summary("2026-12-30", today=today)
    assert not stores_current_summary("2026-03-15", today=today)
    assert not stores_current_summary("yesterday", today=today)


def test_scheduled_refresh_with_todays_as_of_stores_summaries(skill_dir: Path) -> None:
    # dataops passes as_of=now; the adapters hand the builders this date text.
    scheduled_as_of = _as_of_text(datetime.now(NY))
    assert scheduled_as_of == _today()
    # Same call the adapters make, minus force=True (which refetches and the
    # offline fixture cannot serve). The adapter turns "now" into today's date.
    for builder in (build_profile, build_insiders, build_fundamentals):
        payload = builder("ACME", skill_dir=skill_dir, as_of=scheduled_as_of, allow_fetch=True, force=False)
        assert payload["status"] == "ok", (builder.__name__, payload.get("status"))
    for stream in ("profile", "insiders", "fundamentals"):
        assert _stored(skill_dir, stream), stream


def test_builders_store_when_as_of_is_today(skill_dir: Path) -> None:
    today = _today()
    build_profile("ACME", skill_dir=skill_dir, as_of=today, allow_fetch=False)
    build_insiders("ACME", skill_dir=skill_dir, as_of=today, allow_fetch=False)
    build_fundamentals("ACME", skill_dir=skill_dir, as_of=today, allow_fetch=False)
    for stream in ("profile", "insiders", "fundamentals"):
        assert _stored(skill_dir, stream), stream


def test_historical_as_of_does_not_store_or_clobber(skill_dir: Path) -> None:
    past = (datetime.now(NY).date() - timedelta(days=400)).isoformat()
    build_profile("ACME", skill_dir=skill_dir, as_of="2026-03-15", allow_fetch=False)
    build_insiders("ACME", skill_dir=skill_dir, as_of="2026-03-15", allow_fetch=False)
    build_fundamentals("ACME", skill_dir=skill_dir, as_of="2026-03-01", allow_fetch=False)
    for stream in ("profile", "insiders", "fundamentals"):
        assert not _stored(skill_dir, stream), stream
    build_profile("ACME", skill_dir=skill_dir, allow_fetch=False)
    before = envelope_path(cache_dir(skill_dir), "profile", "ACME").read_text(encoding="utf-8")
    build_profile("ACME", skill_dir=skill_dir, as_of=past, allow_fetch=False)
    after = envelope_path(cache_dir(skill_dir), "profile", "ACME").read_text(encoding="utf-8")
    assert before == after


def test_13f_sec_dataset_dates_parse_to_iso() -> None:
    from core.secdata.clocks import parse_accepted_at
    from core.secdata.institutions import _iso_period

    assert _iso_period("30-SEP-2026") == "2026-09-30"
    assert _iso_period("14-NOV-2026") == "2026-11-14"
    assert _iso_period("2025-12-31") == "2025-12-31"
    assert parse_accepted_at(_iso_period("14-NOV-2026")) is not None
