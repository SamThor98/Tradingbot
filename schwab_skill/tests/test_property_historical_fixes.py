"""Property tests for bugs that already shipped fixes.

Each test generates inputs the old code mishandled. Network calls are mocked.
"""

from __future__ import annotations

import logging
import math
import re
import statistics
from datetime import date, timedelta
from decimal import ROUND_DOWN, Decimal
from unittest.mock import patch

import pandas as pd
import pytest
import requests

# A blocked DLL raises ImportError, which importorskip re-raises by default since pytest 9.1.
pytest.importorskip("hypothesis", exc_type=ImportError)

from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from backtest import (
    REPLAY_MIN_BAR_INDEX,
    first_replay_session,
    portfolio_admission_key,
    resolve_entry_fill,
)
from core.conviction_paper_facts import _NASDAQ_HEADERS, _http_json, _nasdaq_number, _nasdaq_profile
from core.paper_book_ledger import max_drawdown, score_book, sharpe_from_equity
from core.paper_book_lock import fingerprint_diffs, spec_path, warn_book_drift
from core.paper_display import paper_display_shares, paper_share_line
from logger_setup import RedactionFilter, _coerce_numeric_text
from main import _as_log_count

settings.register_profile(
    "tradingbot_properties",
    max_examples=40,
    deadline=None,
    derandomize=True,
    database=None,
    # too_slow measures wall time, so a loaded machine could fail a passing property.
    suppress_health_check=(HealthCheck.too_slow,),
)
settings.load_profile("tradingbot_properties")

_TICKER = st.from_regex(r"[A-Z]{1,5}", fullmatch=True)
_PRICE = st.floats(min_value=1.0, max_value=500.0, allow_nan=False, allow_infinity=False)
_MONEY = st.floats(min_value=0.01, max_value=5_000.0, allow_nan=False, allow_infinity=False)


def _frame(
    index: pd.DatetimeIndex, *, opens: list[float] | None = None, closes: list[float] | None = None
) -> pd.DataFrame:
    n = len(index)
    open_px = list(opens) if opens is not None else [10.0] * n
    close_px = list(closes) if closes is not None else [11.0] * n
    frame = pd.DataFrame(
        {
            "open": open_px,
            "high": [max(o, c) + 0.5 for o, c in zip(open_px, close_px, strict=True)],
            "low": [min(o, c) - 0.5 for o, c in zip(open_px, close_px, strict=True)],
            "close": close_px,
            "volume": [1_000_000.0] * n,
        },
        index=index,
    )
    frame.index.name = "date"
    return frame


@given(_TICKER)
def test_nasdaq_profile_urls_assetclass_and_browser_headers(ticker: str) -> None:
    """PR #88: a bot user-agent and a missing assetclass dropped the fact sheet."""
    seen: list[tuple[str, dict[str, str]]] = []

    def fake_request(method, url, headers=None, json=None, timeout=None):
        seen.append((url, dict(headers or {})))

        class Response:
            status_code = 200

            def json(self):
                if url.endswith("/info?assetclass=stocks"):
                    return {"data": {"symbol": ticker, "companyName": "Example"}}
                return {"data": {"summaryData": {"MarketCap": "1,234.5", "EarningsDate": "2026-05-01T00:00:00"}}}

        return Response()

    with patch("requests.request", fake_request), patch("time.sleep"):
        profile = _nasdaq_profile(ticker)

    assert profile is not None
    assert [url for url, _headers in seen] == [
        f"https://api.nasdaq.com/api/quote/{ticker}/info?assetclass=stocks",
        f"https://api.nasdaq.com/api/quote/{ticker}/summary?assetclass=stocks",
    ]
    for _url, headers in seen:
        assert headers["User-Agent"] == _NASDAQ_HEADERS["User-Agent"]
        assert "TradingBot" not in headers["User-Agent"]
        assert "python-requests" not in headers["User-Agent"].lower()
        assert headers["Referer"] == "https://www.nasdaq.com/"
        assert headers["Origin"] == "https://www.nasdaq.com"
        assert headers["Connection"] == "close"
    assert profile["market_cap"] == 1234.5
    assert profile["next_earnings_date"] == "2026-05-01"


@given(st.integers(min_value=1, max_value=3))
def test_http_json_retries_connection_errors_then_returns_json(succeed_on: int) -> None:
    """PR #88: the first disconnect used to fail the fetch with no retry."""
    attempts = {"n": 0}

    def fake_request(method, url, headers=None, json=None, timeout=None):
        attempts["n"] += 1
        if attempts["n"] < succeed_on:
            raise requests.exceptions.ConnectionError("remote disconnect")

        class Response:
            status_code = 200

            def json(self):
                return {"ok": True, "attempt": attempts["n"]}

        return Response()

    with patch("requests.request", fake_request), patch("time.sleep") as slept:
        payload = _http_json("https://example.test/quote", {"Accept": "application/json"}, retries=2)

    assert payload == {"ok": True, "attempt": succeed_on}
    assert attempts["n"] == succeed_on
    assert slept.call_count == succeed_on - 1


@given(
    st.one_of(
        st.just(None),
        st.just(""),
        st.just("n/a"),
        st.floats(allow_nan=False, allow_infinity=False, min_value=-1e6, max_value=1e6),
        st.from_regex(r"\$?\d{1,3}(,\d{3})*(\.\d+)?", fullmatch=True),
    )
)
def test_nasdaq_number_parses_money_text_and_rejects_blanks(value: object) -> None:
    parsed = _nasdaq_number({"value": value} if not isinstance(value, float) else value)
    if isinstance(value, float):
        assert parsed == value
        return
    text = str(value or "").replace(",", "").replace("$", "").strip()
    try:
        expect = float(text) if text else None
    except ValueError:
        expect = None
    assert parsed == expect


def test_side_panel_chart_fallback_and_stale_fetch_contract() -> None:
    """PR #89: a blocked CDN left the side panel with a zero-height chart."""
    from pathlib import Path

    static = Path(__file__).resolve().parents[1] / "webapp" / "static"
    html = (static / "index.html").read_text(encoding="utf-8")
    script = (static / "app.js").read_text(encoding="utf-8")
    css = (static / "readability.css").read_text(encoding="utf-8")
    assert "lightweight-charts@4.1.3" in html
    assert "/static/vendor/lightweight-charts-4.1.3.standalone.production.js" in html
    assert "fallbackApplied" in html
    assert "Promise.all([loadScanDetailBrief(row), renderScanDetailChart(ticker)])" in script
    assert "gen !== _scanDetailChartGen" in script
    assert "encodeURIComponent(ticker)" in script
    assert "min-height: clamp(220px, 32vh, 320px)" in css


@given(st.text(alphabet="abcdefghijklmnopqrstuvwxyz ", min_size=1, max_size=12))
def test_chart_payload_uppercases_the_ticker(raw: str) -> None:
    from webapp.routes.research import _chart_payload

    payload = _chart_payload(raw, None, {}, [])
    assert payload["ticker"] == raw.upper().strip()
    assert payload["candles"] == []
    assert payload["used_fallback"] is False


@given(
    st.lists(
        st.fixed_dictionaries(
            {
                "ticker": _TICKER,
                "signal_score": st.floats(min_value=0.0, max_value=100.0, allow_nan=False, allow_infinity=False),
                "exit_in": st.integers(min_value=1, max_value=40),
                "net_return": st.floats(min_value=-0.5, max_value=0.8, allow_nan=False, allow_infinity=False),
            }
        ),
        min_size=2,
        max_size=5,
        unique_by=lambda row: row["ticker"],
    )
)
def test_same_day_admission_ignores_exit_date_and_return(rows: list[dict]) -> None:
    """PR #69: sorting on the later exit picked the winner with future information."""
    entry = "2024-06-03"
    trades = []
    for row in rows:
        exit_day = date(2024, 6, 3) + timedelta(days=int(row["exit_in"]))
        trades.append(
            {
                "ticker": row["ticker"],
                "entry_date": entry,
                "exit_date": exit_day.isoformat(),
                "net_return": row["net_return"],
                "signal_score": row["signal_score"],
                "stop_pct": 0.07,
            }
        )
    keys = [portfolio_admission_key(trade) for trade in trades]
    for trade, key in zip(trades, keys, strict=True):
        swapped = dict(trade)
        swapped["exit_date"] = "2024-12-31"
        swapped["net_return"] = -0.99 if trade["net_return"] >= 0 else 0.99
        assert portfolio_admission_key(swapped) == key
        assert "exit" not in repr(key[1:])
    ordered = sorted(trades, key=portfolio_admission_key)
    scores = [(-float(trade["signal_score"]), trade["ticker"]) for trade in ordered]
    assert scores == sorted(scores)


@given(
    n=st.integers(min_value=2, max_value=8),
    signal_idx=st.integers(min_value=0, max_value=6),
    next_open=st.floats(min_value=1.0, max_value=80.0, allow_nan=False, allow_infinity=False),
    signal_close=st.floats(min_value=1.0, max_value=80.0, allow_nan=False, allow_infinity=False),
)
def test_next_open_fill_uses_the_following_bar(n: int, signal_idx: int, next_open: float, signal_close: float) -> None:
    """PR #69: the fill used to be the signal bar's close."""
    if signal_idx >= n - 1 or abs(next_open - signal_close) < 0.05:
        return
    index = pd.bdate_range("2024-01-02", periods=n)
    opens = [10.0] * n
    closes = [10.0] * n
    opens[signal_idx + 1] = next_open
    closes[signal_idx] = signal_close
    frame = _frame(index, opens=opens, closes=closes)
    filled = resolve_entry_fill(frame, signal_idx, "next_open")
    assert filled is not None
    assert filled["entry_fill"] == "next_open"
    assert filled["fill_idx"] == signal_idx + 1
    assert filled["entry_price"] == next_open
    assert filled["entry_price"] != signal_close
    assert resolve_entry_fill(frame, n - 1, "next_open") is None
    same = resolve_entry_fill(frame, signal_idx, "same_close")
    assert same is not None
    assert same["entry_price"] == signal_close
    assert same["entry_fill"] == "same_close"


@given(warmup=st.integers(min_value=0, max_value=280), era_len=st.integers(min_value=1, max_value=30))
def test_replay_waits_for_warmup_bars(warmup: int, era_len: int) -> None:
    """PR #69: a January-only frame could not trade until the 200th bar of the era."""
    start = pd.Timestamp("2024-01-02")
    era = pd.bdate_range(start, periods=era_len)
    pre = pd.bdate_range(end=start - pd.Timedelta(days=1), periods=warmup) if warmup else pd.DatetimeIndex([])
    index = pre.append(era)
    frame = _frame(index)
    end = era[-1]
    got = first_replay_session(frame, start.date().isoformat(), end.date().isoformat())
    eligible = [
        (idx, pd.Timestamp(ts))
        for idx, ts in enumerate(frame.index)
        if idx >= REPLAY_MIN_BAR_INDEX and start <= pd.Timestamp(ts) <= end
    ]
    if not eligible:
        assert got is None
    else:
        assert got == eligible[0][1]


@given(st.integers(min_value=-1_000_000, max_value=1_000_000))
def test_log_count_coerces_numeric_strings(number: int) -> None:
    """PR #55: ``%d`` crashed the scheduler when the count arrived as text."""
    assert _as_log_count(str(number)) == number
    assert _as_log_count(f"  {number} ") == number
    assert _as_log_count(number) == number
    assert _as_log_count(True) == "True"
    assert _as_log_count(False) == "False"


@given(st.text(max_size=24))
@example("\u00b2")
@example("--5")
def test_log_count_leaves_non_numeric_text_alone(text: str) -> None:
    """``str.isdigit`` accepts superscripts that ``int`` rejects, so the old guard raised."""
    stripped = text.strip()
    got = _as_log_count(text)
    if re.fullmatch(r"-?\d+", stripped):
        assert got == int(stripped)
    else:
        assert got == text


@given(
    count=st.integers(min_value=0, max_value=20_000),
    secret=st.from_regex(r"[0-9a-f]{32}", fullmatch=True),
)
def test_redaction_filter_formats_percent_d_before_masking(count: int, secret: str) -> None:
    """PR #59: redaction stringified args first, so ``%d`` never logged."""
    record = logging.LogRecord(
        "watchlist",
        logging.INFO,
        __file__,
        1,
        "Fetched %d names api_key=%s",
        (str(count), secret),
        None,
    )
    assert RedactionFilter().filter(record) is True
    rendered = record.getMessage()
    assert str(count) in rendered
    assert secret not in rendered
    assert "REDACTED" in rendered
    assert _coerce_numeric_text(str(count)) == count


@given(
    live=st.dictionaries(
        st.from_regex(r"[a-z_]{1,12}", fullmatch=True),
        st.one_of(st.integers(min_value=-5, max_value=5), st.booleans(), st.just("locked")),
        max_size=6,
    )
)
def test_fingerprint_diffs_are_empty_only_when_the_maps_match(live: dict) -> None:
    """PR #87: a drifted ranking constant must be visible and must not rewrite the spec."""
    assert fingerprint_diffs(live, dict(live)) == []
    drifted = dict(live)
    drifted["added_rule"] = "changed"
    diffs = fingerprint_diffs(live, drifted)
    assert diffs
    assert diffs == sorted(diffs)
    assert any(line.startswith("added_rule:") for line in diffs)


def test_rule_drift_warning_does_not_rewrite_the_spec(monkeypatch: pytest.MonkeyPatch) -> None:
    before = spec_path().read_bytes()
    monkeypatch.setattr("core.paper_book_lock.live_fingerprint", lambda book: {"added_rule": "changed"})
    diffs = warn_book_drift("swing")
    assert diffs
    assert spec_path().read_bytes() == before


def _conviction(symbol: str, day: date, *, stop: float = 40.0, closed: date | None = None) -> dict:
    row = {
        "symbol": symbol,
        "entry_date": day.isoformat(),
        "entry_price": 50.0,
        "cut_price": stop,
    }
    if closed is not None:
        row["closed_date"] = closed.isoformat()
        row["exit_price"] = 55.0
    return row


@given(st.lists(st.dates(min_value=date(2024, 1, 1), max_value=date(2027, 6, 1)), min_size=1, max_size=8))
def test_ledger_ignores_entries_before_the_lock(days: list[date]) -> None:
    """PR #87: pre-lock paper trades must not enter the score."""
    lock = date(2026, 11, 30)
    positions = [_conviction(f"S{index}", day) for index, day in enumerate(days)]
    scored = score_book("conviction", positions, {}, date(2027, 6, 2), lock=lock, min_closed=30)
    kept = [day for day in days if day >= lock]
    assert [row["entry_date"] for row in scored["positions"]] == [day.isoformat() for day in kept]
    assert all(row["entry_date"] >= lock.isoformat() for row in scored["positions"])


@given(st.integers(min_value=0, max_value=29))
def test_ledger_withholds_a_verdict_under_thirty_closes(closed_count: int) -> None:
    lock = date(2026, 11, 30)
    positions = [
        _conviction(f"S{index}", lock + timedelta(days=index + 1), closed=lock + timedelta(days=index + 10))
        for index in range(closed_count)
    ]
    scored = score_book("conviction", positions, {}, date(2027, 6, 1), lock=lock, min_closed=30)
    assert scored["status"] == "insufficient sample"
    assert scored["verdict"] is None
    assert scored["metrics"]["closed_trades"] == closed_count


@given(st.integers(min_value=30, max_value=36))
def test_thirty_closes_do_not_promote_or_tune(closed_count: int) -> None:
    lock = date(2026, 11, 30)
    positions = [
        _conviction(f"S{index}", lock + timedelta(days=index + 1), closed=lock + timedelta(days=index + 40))
        for index in range(closed_count)
    ]
    scored = score_book("conviction", positions, {}, date(2028, 1, 1), lock=lock, min_closed=30)
    assert scored["status"] == "sample ready"
    assert scored["verdict"] is not None
    assert scored["verdict"]["promote"] is False
    assert scored["verdict"]["auto_tune"] is False


def _cent_shares(entry: float, stop: float, risk: float) -> int | None:
    entry_c = Decimal(str(float(entry))).quantize(Decimal("0.01"))
    stop_c = Decimal(str(float(stop))).quantize(Decimal("0.01"))
    budget = Decimal(str(float(risk)))
    gap = entry_c - stop_c
    if gap <= 0 or budget <= 0:
        return None
    ratio = budget / gap
    if not ratio.is_finite() or ratio > Decimal("1000000000000"):
        return None
    return int(ratio.to_integral_value(rounding=ROUND_DOWN))


@given(_PRICE, _MONEY, _MONEY)
def test_display_shares_match_the_floor_formula(entry: float, gap: float, risk: float) -> None:
    """PR #87: the printed share count is floor(risk / cent gap) and is not an order."""
    stop = entry - gap
    shares = paper_display_shares(entry, stop, risk)
    assert shares == _cent_shares(entry, stop, risk)
    if shares is None:
        assert "Not an order" in paper_share_line(entry, stop, risk)
        return
    assert shares >= 0
    assert "Not an order" in paper_share_line(entry, stop, risk)


@given(
    entry=_PRICE,
    stop=st.floats(min_value=1.0, max_value=800.0, allow_nan=False, allow_infinity=False),
    risk=st.floats(min_value=-10.0, max_value=100.0, allow_nan=False, allow_infinity=False),
)
def test_display_shares_are_none_when_the_stop_is_not_a_long_stop(entry: float, stop: float, risk: float) -> None:
    if entry - stop > 0 and risk > 0:
        return
    assert paper_display_shares(entry, stop, risk) is None
    assert "Not an order" in paper_share_line(entry, stop, risk)


@given(
    st.lists(st.floats(min_value=-50.0, max_value=50.0, allow_nan=False, allow_infinity=False), min_size=3, max_size=20)
)
def test_sharpe_and_drawdown_follow_the_locked_convention(curve: list[float]) -> None:
    changes = [curve[index] - curve[index - 1] for index in range(1, len(curve))]
    deviation = statistics.stdev(changes)
    got = sharpe_from_equity(curve)
    if deviation == 0 or not math.isfinite(deviation):
        assert got is None
    else:
        expect = statistics.mean(changes) / deviation * math.sqrt(252)
        assert got == expect
    assert max_drawdown(curve) >= 0
    peak = 0.0
    worst = 0.0
    for value in curve:
        peak = max(peak, value)
        worst = max(worst, peak - value)
    assert max_drawdown(curve) == worst
