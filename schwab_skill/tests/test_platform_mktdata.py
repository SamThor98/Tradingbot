"""Free platform market-data streams. Fixtures only; no network."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from core.platform_earnings import earnings_for_symbol, upcoming_earnings
from core.platform_macro_supplement import build_macro_supplement, parse_fred_csv
from core.platform_sector_strength import build_sector_strength
from core.platform_short_interest import (
    ingest_file_text,
    parse_finra_file,
    short_interest_for_symbol,
    short_interest_movers,
)

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "platform_mktdata"


@pytest.fixture
def cache_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "platform_data"
    monkeypatch.setenv("TRADINGBOT_PLATFORM_DATA_DIR", str(root))
    monkeypatch.setenv("PLATFORM_DATA_ALLOW_FETCH", "0")
    return root


def _write_bars(folder: Path, ticker: str, start: str, closes: list[float]) -> None:
    dest = folder / ticker
    dest.mkdir(parents=True, exist_ok=True)
    idx = pd.bdate_range(start, periods=len(closes))
    frame = pd.DataFrame(
        {
            "date": idx.strftime("%Y-%m-%d"),
            "open": closes,
            "high": closes,
            "low": closes,
            "close": closes,
            "volume": [1_000_000] * len(closes),
        }
    )
    frame.to_csv(dest / "bars.csv", index=False)


def test_parse_finra_recorded_file_has_short_interest_dtc_and_change() -> None:
    text = (FIXTURE / "shrt20261215.csv").read_text(encoding="utf-8")
    rows = parse_finra_file(text)
    aapl = next(row for row in rows if row["symbol"] == "AAPL")
    assert aapl["short_interest"] == 149531875
    assert aapl["previous_short_interest"] == 164838306
    assert aapl["days_to_cover"] == 4.10
    assert aapl["average_daily_volume"] == 36441469
    assert aapl["change_shares"] == -15306431
    assert aapl["settlement_date"] == "2026-12-15"


def test_short_interest_symbol_and_movers_from_cache(cache_dir: Path) -> None:
    ingest_file_text((FIXTURE / "shrt20261130.csv").read_text(encoding="utf-8"))
    ingest_file_text((FIXTURE / "shrt20261215.csv").read_text(encoding="utf-8"))
    payload = short_interest_for_symbol("AAPL", as_of="2026-12-31")
    assert payload["status"] == "ok"
    assert payload["row"]["short_interest"] == 149531875
    assert payload["row"]["days_to_cover"] == 4.10
    assert payload["row"]["change_shares"] == -15306431
    assert payload["settlement_date"] == "2026-12-15"
    assert payload["source"].startswith("FINRA")
    movers = short_interest_movers(as_of="2026-12-31", limit=3)
    assert movers["status"] == "ok"
    assert movers["declines"][0]["symbol"] == "AAPL"
    assert movers["increases"][0]["symbol"] == "NVDA"
    missing = short_interest_for_symbol("ZZZZ", as_of="2026-12-31")
    assert missing["status"] == "no_data_yet"
    assert missing["message"] == "no data yet"


def test_short_interest_as_of_hides_later_settlement(cache_dir: Path) -> None:
    ingest_file_text((FIXTURE / "shrt20261130.csv").read_text(encoding="utf-8"))
    ingest_file_text((FIXTURE / "shrt20261215.csv").read_text(encoding="utf-8"))
    payload = short_interest_for_symbol("AAPL", as_of="2026-12-01")
    assert payload["status"] == "ok"
    assert payload["settlement_date"] == "2026-11-30"
    assert payload["row"]["short_interest"] == 164838306


def test_short_interest_fail_closed_without_cache(cache_dir: Path) -> None:
    payload = short_interest_for_symbol("AAPL", as_of="2026-12-31")
    assert payload["status"] == "no_data_yet"
    assert payload["message"] == "no data yet"


def test_earnings_history_estimates_next_and_labels_est() -> None:
    payload = earnings_for_symbol("AAPL", as_of="2026-12-31", fixture_dir=FIXTURE)
    assert payload["status"] == "ok"
    assert payload["confirmed_dates"][-1] == "2026-10-30"
    assert payload["next_earnings_estimated"] is True
    assert payload["next_earnings_label"].endswith("est.")
    assert payload["next_earnings_date"] > "2026-12-31"
    upcoming = upcoming_earnings(as_of="2026-12-31", fixture_dir=FIXTURE)
    assert upcoming["status"] == "ok"
    assert upcoming["rows"][0]["symbol"] == "AAPL"
    same_day = earnings_for_symbol("AAPL", as_of="2026-10-30", fixture_dir=FIXTURE)
    assert same_day["next_earnings_status"] == "confirmed"
    assert same_day["next_earnings_label"] == "2026-10-30"


def test_earnings_reads_cached_submissions_without_ticker_map(cache_dir: Path) -> None:
    submissions = cache_dir / "earnings" / "submissions"
    submissions.mkdir(parents=True, exist_ok=True)
    (submissions / "CIK0000320193.json").write_text(
        (FIXTURE / "AAPL_submissions.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    payload = earnings_for_symbol("AAPL", as_of="2026-12-31")
    assert payload["status"] == "ok"
    assert payload["confirmed_dates"][-1] == "2026-10-30"
    upcoming = upcoming_earnings(as_of="2026-12-31")
    assert upcoming["status"] == "ok"
    assert any(row["symbol"] == "AAPL" for row in upcoming["rows"])


def test_earnings_hides_future_filings() -> None:
    payload = earnings_for_symbol("AAPL", as_of="2026-02-01", fixture_dir=FIXTURE)
    assert "2026-04-30" not in payload["confirmed_dates"]
    assert payload["confirmed_dates"][-1] == "2026-01-29"


def test_macro_supplement_uses_recorded_fred_and_respects_as_of() -> None:
    payload = build_macro_supplement(as_of="2026-12-29", fixture_dir=FIXTURE)
    assert payload["status"] in {"ok", "partial"}
    by_id = {row["id"]: row for row in payload["series"]}
    assert by_id["T10Y2Y"]["observation_date"] <= "2026-12-29"
    assert by_id["T10Y2Y"]["level"] == 0.22
    assert by_id["ICSA"]["level"] == 188000 or by_id["ICSA"]["observation_date"] <= "2026-12-29"
    later = build_macro_supplement(as_of="2026-12-20", fixture_dir=FIXTURE)
    curve = next(row for row in later["series"] if row["id"] == "T10Y2Y")
    assert curve["observation_date"] <= "2026-12-20"
    empty = parse_fred_csv("observation_date,T10Y2Y\n2026-12-25,\n", "T10Y2Y")
    assert empty[0]["value"] is None


def test_sector_strength_ranks_sic_groups_vs_spy(tmp_path: Path, cache_dir: Path) -> None:
    bars = tmp_path / "bars"
    n = 140
    spy = [100 + i * 0.05 for i in range(n)]
    aapl = [100 + i * 0.20 for i in range(n)]
    msft = [100 + i * 0.18 for i in range(n)]
    xom = [100 + i * 0.01 for i in range(n)]
    _write_bars(bars, "SPY", "2026-05-01", spy)
    _write_bars(bars, "AAPL", "2026-05-01", aapl)
    _write_bars(bars, "MSFT", "2026-05-01", msft)
    _write_bars(bars, "XOM", "2026-05-01", xom)
    (bars / "sic_fallback.json").write_text(
        (FIXTURE / "sic_fallback.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    payload = build_sector_strength(
        as_of="2026-12-31",
        fixture_dir=bars,
        symbols=["AAPL", "MSFT", "XOM"],
    )
    assert payload["status"] == "ok"
    labels = {row["sic2"]: row for row in payload["groups"]}
    assert "35" in labels  # AAPL computers
    assert "73" in labels  # MSFT software
    assert "29" in labels  # XOM refining
    assert labels["35"]["rs_1m"] > labels["29"]["rs_1m"]
    assert payload["groups"][0]["rank_1m"] == 1


def test_sector_strength_fail_closed_without_spy(tmp_path: Path, cache_dir: Path) -> None:
    bars = tmp_path / "bars"
    _write_bars(bars, "AAPL", "2026-05-01", [100 + i for i in range(140)])
    payload = build_sector_strength(as_of="2026-12-31", fixture_dir=bars, symbols=["AAPL"])
    assert payload["status"] == "no_data_yet"
    assert payload["message"] == "no data yet"


def test_dashboard_reads_do_not_fetch_even_when_fetch_allowed(
    cache_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PLATFORM_DATA_ALLOW_FETCH", "1")
    calls: list[str] = []

    def _blocked(url: str, **_kwargs: object) -> bytes:
        calls.append(url)
        raise RuntimeError("network_blocked")

    monkeypatch.setattr("core.platform_short_interest.http_get", _blocked)
    monkeypatch.setattr("core.platform_macro_supplement.http_get", _blocked)
    monkeypatch.setattr("core.platform_earnings.http_get", _blocked)
    monkeypatch.setattr("core.platform_data.http_get", _blocked)
    assert short_interest_for_symbol("AAPL", as_of="2026-12-31")["status"] == "no_data_yet"
    assert build_macro_supplement(as_of="2026-12-31")["status"] == "no_data_yet"
    assert earnings_for_symbol("AAPL", as_of="2026-12-31")["status"] == "no_data_yet"
    ingest_file_text((FIXTURE / "shrt20261215.csv").read_text(encoding="utf-8"))
    warmed = short_interest_for_symbol("AAPL", as_of="2026-12-31")
    assert warmed["status"] == "ok"
    assert calls == []


def test_sector_strength_read_does_not_write_cache(tmp_path: Path, cache_dir: Path) -> None:
    bars = tmp_path / "bars"
    n = 140
    spy = [100 + i * 0.05 for i in range(n)]
    aapl = [100 + i * 0.20 for i in range(n)]
    _write_bars(bars, "SPY", "2026-05-01", spy)
    _write_bars(bars, "AAPL", "2026-05-01", aapl)
    payload = build_sector_strength(as_of="2026-12-31", fixture_dir=bars, symbols=["AAPL"])
    assert payload["status"] == "ok"
    sector_dir = cache_dir / "sector"
    written = list(sector_dir.glob("rank_*.json")) if sector_dir.exists() else []
    assert written == []


def test_platform_routes_fail_closed_and_read_cache(cache_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ingest_file_text((FIXTURE / "shrt20261215.csv").read_text(encoding="utf-8"))
    from fastapi.testclient import TestClient

    from webapp.main import app

    client = TestClient(app)
    si = client.get("/api/data/short-interest/AAPL", params={"as_of": "2026-12-31"})
    assert si.status_code == 200
    body = si.json()
    assert body["ok"] is True
    assert body["data"]["row"]["short_interest"] == 149531875
    movers = client.get("/api/data/short-interest-movers", params={"as_of": "2026-12-31"})
    assert movers.json()["data"]["status"] == "ok"
    missing = client.get("/api/data/earnings/AAPL", params={"as_of": "2026-12-31"})
    assert missing.json()["data"]["status"] == "no_data_yet"
    bad = client.get("/api/data/short-interest/BAD_TICKER")
    assert bad.json()["data"]["reason"] == "invalid_symbol"
