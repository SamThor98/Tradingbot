"""Recorded evaluation set. Values come from fixtures, not ticker hardcodes in production."""

from __future__ import annotations

from pathlib import Path

from filing_intel_support import FIXTURES

from core.filing_intel.pipeline import seed_from_fixtures
from core.filing_intel.store import make_session
from webapp.models import FiEvent, FiFloorScreen, FiFundamentals

SKILL = Path(__file__).resolve().parents[1]


def _seed(tmp_path: Path):
    session = make_session(f"sqlite:///{tmp_path / 'eval.db'}")
    seed_from_fixtures(session, FIXTURES, skill_dir=SKILL, as_of="2026-12-28")
    return session


def test_plab_floor_and_buyback(tmp_path: Path) -> None:
    session = _seed(tmp_path)
    fund = session.get(FiFundamentals, {"ticker": "PLAB", "as_of": "2026-12-28"})
    screen = session.get(FiFloorScreen, {"screen_date": "2026-12-28", "ticker": "PLAB"})
    assert fund is not None and screen is not None
    assert abs(float(screen.fundamental_floor) - 17.85) <= 0.05
    assert fund.book_per_share and fund.price
    # Research notes used $19.51; recorded 2026-12-28 close is the fixture price.
    ratio = float(fund.price) / float(fund.book_per_share)
    assert ratio > 0.80
    events = session.query(FiEvent).filter(FiEvent.ticker == "PLAB").all()
    buyback = [event for event in events if event.change_type == "buyback" or "buyback" in (event.tags_json or [])]
    assert buyback
    assert buyback[0].amount_usd == 50_000_000
    assert buyback[0].event_date == "2026-12-28"
    assert screen.chart_floor_proved is False


def test_staa_cash_and_chart_floor(tmp_path: Path) -> None:
    session = _seed(tmp_path)
    fund = session.get(FiFundamentals, {"ticker": "STAA", "as_of": "2026-12-28"})
    screen = session.get(FiFloorScreen, {"screen_date": "2026-12-28", "ticker": "STAA"})
    assert abs(float(fund.cash_sti) - 206_400_000) <= 500_000
    assert float(fund.debt_total) == 0
    assert screen.chart_floor_proved is True
    assert abs(float(screen.chart_floor_low) - 23.26) <= 0.02
    # Recorded bars include the 2026-11-06 week inside the 8% band, so the trailing count is 8.
    assert screen.chart_floor_weeks in {7, 8}


def test_pega_fcf_and_buyback(tmp_path: Path) -> None:
    session = _seed(tmp_path)
    fund = session.get(FiFundamentals, {"ticker": "PEGA", "as_of": "2026-12-28"})
    screen = session.get(FiFloorScreen, {"screen_date": "2026-12-28", "ticker": "PEGA"})
    assert float(fund.debt_total) == 0
    assert abs(float(fund.ttm_fcf) - 442_200_000) <= 1_000_000
    assert abs(float(fund.buyback_remaining_usd) - 810_100_000) <= 1_000_000
    assert fund.buyback_pct_mcap is not None
    assert screen.chart_floor_proved is True
    assert screen.chart_floor_weeks == 6


def test_uslm_cash_margin(tmp_path: Path) -> None:
    session = _seed(tmp_path)
    fund = session.get(FiFundamentals, {"ticker": "USLM", "as_of": "2026-12-28"})
    screen = session.get(FiFloorScreen, {"screen_date": "2026-12-28", "ticker": "USLM"})
    assert abs(float(fund.cash_sti) - 439_300_000) <= 500_000
    assert float(fund.debt_total) == 0
    assert abs(float(fund.operating_margin_pct) - 41.2) <= 0.4
    # Recorded weekly lows do not reproduce the research 5-week $96.27-$100.34 shelf.
    assert screen.chart_floor_proved is False


def test_base_watch_failures(tmp_path: Path) -> None:
    session = _seed(tmp_path)
    for ticker, needle in (("COLM", "slide"), ("UFPI", "fresh"), ("BOOT", "broken")):
        screen = session.get(FiFloorScreen, {"screen_date": "2026-12-28", "ticker": ticker})
        assert screen.tier == "base_watch"
        chart_rule = next(rule for rule in screen.rules_json if rule["rule"] == "chart_floor")
        assert chart_rule["status"] == "fail"
        assert needle in str(chart_rule["reason"]).lower()


def test_itri_net_debt(tmp_path: Path) -> None:
    session = _seed(tmp_path)
    fund = session.get(FiFundamentals, {"ticker": "ITRI", "as_of": "2026-12-28"})
    screen = session.get(FiFloorScreen, {"screen_date": "2026-12-28", "ticker": "ITRI"})
    assert float(fund.debt_total) >= 1_600_000_000
    assert float(fund.net_cash) < 0
    rule = next(item for item in screen.rules_json if item["rule"] == "net_cash")
    assert rule["status"] == "fail"
    assert "net_debt" in rule["reason"]


def test_regime_watch_only(tmp_path: Path) -> None:
    session = _seed(tmp_path)
    rows = session.query(FiFloorScreen).filter(FiFloorScreen.screen_date == "2026-12-28").all()
    ready = [row for row in rows if row.tier == "ready"]
    for row in ready:
        assert row.action == "watch_only_regime"
    assert rows
    assert all(row.regime_open is False for row in rows)


def test_trim_flags(tmp_path: Path) -> None:
    session = _seed(tmp_path)
    for ticker in ("PEGA", "USLM", "COLM", "PLAB"):
        screen = session.get(FiFloorScreen, {"screen_date": "2026-12-28", "ticker": ticker})
        assert screen.pre_earnings_trim is True
    staa = session.get(FiFloorScreen, {"screen_date": "2026-12-28", "ticker": "STAA"})
    assert staa.pre_earnings_trim is False
