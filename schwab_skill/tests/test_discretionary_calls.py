"""Discretionary call sidecar: hash chain, seeding, resolution, gated scorecard."""

from __future__ import annotations

import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.catalyst_journal_entry import list_recent_entries
from core.catalyst_scorecard import load_scorecard
from core.discretionary_call_ledger import CallLedger, CallLedgerError, verify_file
from core.discretionary_call_prices import adjusted_explicit_price, begin_bar_cache, load_bars
from core.discretionary_call_resolve import (
    first_open_strictly_after,
    horizon_exit_session,
    r_multiple,
    resolve_once,
    walk_stop,
)
from core.discretionary_call_scorecard import FIRST_READ_RESOLVED, build_scorecard
from core.discretionary_calls import (
    DiscretionaryCallError,
    append_call,
    chicago_today,
    list_calls,
    merged_journal_rows,
    seed_from_journal,
)
from core.providers.market_provider import is_session
from webapp.routes.catalyst_journal_entry import router
from webapp.routes.catalyst_scorecard import router as scorecard_router

SKILL_DIR = Path(__file__).resolve().parents[1]
JOURNAL_FIXTURE = SKILL_DIR / "tests" / "fixtures" / "catalyst_journal_sample.csv"


def _sessions_after(start: date, count: int) -> list[date]:
    out: list[date] = []
    cursor = start
    while len(out) < count:
        cursor += timedelta(days=1)
        if is_session(cursor):
            out.append(cursor)
    return out


def _sessions_from(start: date, count: int) -> list[date]:
    out: list[date] = []
    cursor = start
    while len(out) < count:
        if is_session(cursor):
            out.append(cursor)
        cursor += timedelta(days=1)
    return out


def _write_bars(folder: Path, ticker: str, sessions: list[date], *, open_px: float = 100.0, drift: float = 0.0) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    price = open_px
    for session in sessions:
        close = price * (1.0 + drift)
        rows.append(
            {
                "date": session.isoformat(),
                "open": price,
                "high": max(price, close) * 1.01,
                "low": min(price, close) * 0.99,
                "close": close,
                "adjusted_close": close,
                "volume": 1_000_000,
            }
        )
        price = close
    pd.DataFrame(rows).to_parquet(folder / f"{ticker}.parquet", index=False)


def _payload(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "ticker": "ETON",
        "date": "2026-12-15",
        "entry": 50.0,
        "stop_tier": 2,
        "catalyst_type": "PDUFA",
        "questions": [
            {"id": "capital_flows", "score": 4, "confidence": "high"},
            {"id": "price_action", "score": 4, "confidence": "medium"},
            {"id": "catalyst_significance", "score": 5, "confidence": "high"},
            {"id": "business_inflection", "score": 3, "confidence": "low"},
        ],
        "note": "watch the open",
        "client_token": "tok-1",
    }
    body.update(overrides)
    return body


def _ledger_call(path: Path, **overrides: Any) -> dict[str, Any]:
    payload = {
        "record_type": "call",
        "entry_id": overrides.pop("entry_id", "hist-1"),
        "logged_at": overrides.pop("logged_at", "2026-12-01T14:00:00Z"),
        "call_date": overrides.pop("call_date", "2026-12-01"),
        "ticker": overrides.pop("ticker", "ETON"),
        "entry_price": overrides.pop("entry_price", None),
        "entry_rule": overrides.pop("entry_rule", "next_session_open"),
        "stop_tier": overrides.pop("stop_tier", 2),
        "stop_pct": overrides.pop("stop_pct", 0.12),
        "catalyst_type": overrides.pop("catalyst_type", "PDUFA"),
        "questions": overrides.pop(
            "questions",
            [
                {"id": "capital_flows", "score": 4, "confidence": "high"},
                {"id": "price_action", "score": 4, "confidence": "medium"},
                {"id": "catalyst_significance", "score": 5, "confidence": "high"},
                {"id": "business_inflection", "score": 3, "confidence": "low"},
            ],
        ),
        "note": "",
        "seeded": overrides.pop("seeded", False),
        "prospective": overrides.pop("prospective", True),
        "places_order": False,
    }
    payload.update(overrides)
    ledger = CallLedger(path)
    rows: list[dict[str, Any]] = ledger.load_verified() if path.is_file() else []
    return ledger.append(payload, rows)


@pytest.fixture
def call_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    calls = tmp_path / "discretionary_calls.jsonl"
    csv_path = tmp_path / "catalyst_journal.csv"
    csv_path.write_text(JOURNAL_FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv("DISCRETIONARY_CALLS_PATH", str(calls))
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(csv_path))
    monkeypatch.setenv("TB_DATALAYER_DUCKDB", str(tmp_path / "missing.duckdb"))
    monkeypatch.setenv("DISCRETIONARY_DISABLE_SCHWAB", "1")
    monkeypatch.setenv("DISCRETIONARY_BARS_DIR", str(tmp_path / "bars"))
    return calls


def test_append_is_hash_chained_and_idempotent(call_env: Path) -> None:
    first = append_call(_payload())
    again = append_call(_payload())
    assert first["entry_id"] == again["entry_id"]
    second = append_call(_payload(client_token="tok-2", ticker="RSKD", catalyst_type="thesis_hold"))
    assert second["entry_id"] != first["entry_id"]
    check = verify_file(call_env)
    assert check["ok"] is True
    assert check["rows"] == 2
    listed = list_calls()
    assert [row["ticker"] for row in listed] == ["RSKD", "ETON"]
    assert listed[1]["questions"][0]["score"] == 4
    assert listed[1]["places_order"] is False


def test_concurrent_double_submit_writes_once(call_env: Path) -> None:
    results: list[dict[str, Any]] = []
    errors: list[BaseException] = []

    def worker() -> None:
        try:
            results.append(append_call(_payload(client_token="tok-concurrent")))
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert len({row["entry_id"] for row in results}) == 1
    check = verify_file(call_env)
    assert check["ok"] is True
    assert check["rows"] == 1


def test_tamper_fails_closed(call_env: Path) -> None:
    append_call(_payload())
    text = call_env.read_text(encoding="utf-8")
    call_env.write_text(text.replace("ETON", "HACK"), encoding="utf-8")
    with pytest.raises((DiscretionaryCallError, CallLedgerError)):
        append_call(_payload(client_token="tok-9"))
    check = verify_file(call_env)
    assert check["ok"] is False


def test_validation_rejects_bad_scores(call_env: Path) -> None:
    with pytest.raises(DiscretionaryCallError, match="capital_flows_score_must_be_1_to_5"):
        append_call(_payload(questions=[{"id": "capital_flows", "score": 9, "confidence": "high"}]))
    with pytest.raises(DiscretionaryCallError, match="capital_flows_score_must_be_1_to_5"):
        append_call(
            _payload(
                client_token="tok-frac",
                questions=[
                    {"id": "capital_flows", "score": 2.9, "confidence": "high"},
                    {"id": "price_action", "score": 4, "confidence": "medium"},
                    {"id": "catalyst_significance", "score": 5, "confidence": "high"},
                    {"id": "business_inflection", "score": 3, "confidence": "low"},
                ],
            )
        )
    with pytest.raises(DiscretionaryCallError, match="stop_tier_must_be_1_to_4"):
        append_call(_payload(stop_tier=9, client_token="tok-x"))
    with pytest.raises(DiscretionaryCallError, match="invalid_ticker"):
        append_call(_payload(ticker="bad ticker", client_token="tok-y"))
    with pytest.raises(DiscretionaryCallError, match="date_cannot_be_future"):
        append_call(_payload(date="2099-01-01", client_token="tok-future"))


def test_blank_entry_means_next_open(call_env: Path) -> None:
    saved = append_call(_payload(entry=None, client_token="tok-blank"))
    assert saved["entry_price"] is None
    assert saved["entry_rule"] == "next_session_open"


def test_backdated_call_is_not_prospective(call_env: Path) -> None:
    saved = append_call(_payload(date="2026-12-15", client_token="tok-back"))
    assert saved["prospective"] is False
    today = append_call(_payload(date=chicago_today().isoformat(), client_token="tok-today", ticker="RSKD"))
    assert today["prospective"] is True


def test_seed_is_idempotent_and_does_not_invent_scores(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    csv_path = tmp_path / "catalyst_journal.csv"
    csv_path.write_text(
        "\n".join(
            [
                "entry_id,entry_type,date_logged,ticker,catalyst_type,catalyst_detail,notes",
                "2026-12-15-01,theme_watch,2026-12-15,,robotics,Robotics watch,theme",
                "2026-12-15-05,call,2026-12-15,RSKD,thesis_hold,Held into 2027,Wrong if losses do not show up",
                "2027-01-01-01,call,2027-01-01,ETON,pdufa,ET-105 FDA decision,Sam conviction 4/5 (bullish)",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    calls = tmp_path / "discretionary_calls.jsonl"
    monkeypatch.setenv("DISCRETIONARY_CALLS_PATH", str(calls))
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(csv_path))
    first = seed_from_journal(csv_path=csv_path, calls_path=calls)
    second = seed_from_journal(csv_path=csv_path, calls_path=calls)
    assert first["added"] == 2
    assert first["skipped_theme_watch"] == 1
    assert second["added"] == 0
    assert second["skipped_existing"] == 2
    rows = list_calls(path=calls)
    by_ticker = {row["ticker"]: row for row in rows}
    assert set(by_ticker) == {"RSKD", "ETON"}
    assert by_ticker["RSKD"]["seeded"] is True
    assert by_ticker["RSKD"]["prospective"] is False
    assert by_ticker["ETON"]["prospective"] is True
    assert by_ticker["ETON"]["overall_conviction"] == "4/5"
    for row in rows:
        assert row["entry_price"] is None
        assert row["stop_tier"] is None
        for question in row["questions"]:
            assert question["score"] is None
            assert question["confidence"] is None
    original = csv_path.read_bytes()
    seed_from_journal(csv_path=csv_path, calls_path=calls)
    assert csv_path.read_bytes() == original


def test_merge_does_not_duplicate_seeded_csv_rows(call_env: Path, tmp_path: Path) -> None:
    csv_path = tmp_path / "catalyst_journal.csv"
    seed_from_journal(csv_path=csv_path, calls_path=call_env)
    append_call(_payload(client_token="tok-new"))
    merged = merged_journal_rows(csv_path=csv_path, calls_path=call_env)
    ids = [row.get("entry_id") for row in merged]
    assert len(ids) == len(set(ids))
    tickers = [row.get("ticker") for row in merged if row.get("entry_type") == "call"]
    assert tickers.count("AAA") == 1


def test_r_multiple_uses_tier_stop_and_costs() -> None:
    # 12% stop, +12% move = +1R before costs.
    grossish = r_multiple(100.0, 112.0, 0.12)
    assert grossish < 1.0
    assert grossish > 0.9
    stopped = r_multiple(100.0, 88.0, 0.12)
    assert stopped < -1.0


def test_stop_gap_exits_at_open_and_intraday_low_at_stop() -> None:
    sessions = _sessions_after(date(2026, 12, 15), 3)
    frame = pd.DataFrame(
        {
            "open": [100.0, 80.0, 90.0],
            "high": [101.0, 82.0, 91.0],
            "low": [99.0, 79.0, 89.0],
            "close": [100.5, 81.0, 90.0],
        },
        index=pd.to_datetime(sessions),
    )
    gap = walk_stop(frame, sessions, 100.0, 88.0)
    assert gap is not None
    assert gap["stop_hit"] is True
    assert gap["exit_reason"] == "gap_open"
    assert gap["exit_price"] == 80.0
    frame2 = frame.copy()
    frame2.iloc[1, frame2.columns.get_loc("open")] = 95.0
    frame2.iloc[1, frame2.columns.get_loc("low")] = 87.0
    intra = walk_stop(frame2, sessions, 100.0, 88.0)
    assert intra is not None
    assert intra["exit_reason"] == "intraday_low"
    assert intra["exit_price"] == 88.0


def test_missing_bar_does_not_finalize(call_env: Path, tmp_path: Path) -> None:
    _ledger_call(call_env, entry_id="miss-1", entry_price=50.0, entry_rule="explicit_price")
    sessions = _sessions_from(date(2026, 12, 1), 25)
    bars = tmp_path / "bars"
    _write_bars(bars, "ETON", sessions, open_px=50.0, drift=0.001)
    for bench in ("SPY", "IWM", "RSP"):
        _write_bars(bars, bench, sessions, open_px=100.0, drift=0.0005)
    # Drop one interior session so the resolver cannot skip ahead.
    eton = pd.read_parquet(bars / "ETON.parquet")
    eton = eton[eton["date"] != sessions[5].isoformat()]
    eton.to_parquet(bars / "ETON.parquet", index=False)
    now = datetime(2027, 1, 15, 22, 0, tzinfo=timezone.utc)
    result = resolve_once(call_env, now=now)
    assert result["outcomes_added"] == 0
    listed = list_calls(path=call_env)
    assert listed[0]["resolved"] is False


def test_resolve_is_idempotent_and_records_excess(call_env: Path, tmp_path: Path) -> None:
    _ledger_call(call_env, entry_id="res-1", entry_price=50.0, entry_rule="explicit_price")
    sessions = _sessions_from(date(2026, 12, 1), 25)
    bars = tmp_path / "bars"
    _write_bars(bars, "ETON", sessions, open_px=50.0, drift=0.002)
    _write_bars(bars, "SPY", sessions, open_px=100.0, drift=0.0005)
    _write_bars(bars, "IWM", sessions, open_px=80.0, drift=0.0004)
    _write_bars(bars, "RSP", sessions, open_px=90.0, drift=0.0003)
    now = datetime(2027, 1, 20, 22, 0, tzinfo=timezone.utc)
    first = resolve_once(call_env, now=now)
    second = resolve_once(call_env, now=now)
    assert first["outcomes_added"] >= 1
    assert second["outcomes_added"] == 0
    listed = list_calls(path=call_env)
    assert listed[0]["resolved"] is True
    assert listed[0]["r_multiple"] is not None
    assert listed[0]["excess_20d_vs_spy"] is not None
    assert listed[0]["excess_20d_vs_iwm"] is not None
    assert listed[0]["excess_20d_vs_rsp"] is not None
    check = verify_file(call_env)
    assert check["ok"] is True


def test_scorecard_hidden_until_24(call_env: Path) -> None:
    hidden = build_scorecard(call_env)
    assert hidden["ready"] is False
    assert hidden["scorecard"] is None
    ledger = CallLedger(call_env)
    rows: list[dict[str, Any]] = []
    for i in range(FIRST_READ_RESOLVED):
        call = ledger.append(
            {
                "record_type": "call",
                "entry_id": f"syn-{i:03d}",
                "logged_at": "2027-01-02T15:00:00Z",
                "call_date": "2027-01-02",
                "ticker": f"T{i:02d}",
                "entry_price": 10.0,
                "entry_rule": "explicit_price",
                "stop_tier": 2,
                "stop_pct": 0.12,
                "catalyst_type": "Earnings",
                "questions": [
                    {"id": "capital_flows", "score": 5 if i < 12 else 2, "confidence": "high" if i < 12 else "low"},
                    {"id": "price_action", "score": 4, "confidence": "medium"},
                    {"id": "catalyst_significance", "score": 3, "confidence": "medium"},
                    {"id": "business_inflection", "score": None, "confidence": None},
                ],
                "note": "",
                "seeded": False,
                "prospective": True,
                "places_order": False,
            },
            rows,
        )
        ledger.append(
            {
                "record_type": "outcome",
                "entry_id": call["entry_id"],
                "horizon": 20,
                "resolved_20d": True,
                "entry_session": "2027-01-05",
                "r_multiple": 0.4 if i < 12 else -0.2,
                "excess_vs_spy": 0.03 if i < 12 else -0.01,
                "excess_vs_iwm": 0.02 if i < 12 else -0.02,
                "excess_vs_rsp": 0.01 if i < 12 else -0.015,
                "places_order": False,
            },
            rows,
        )
    ready = build_scorecard(call_env)
    assert ready["ready"] is True
    card = ready["scorecard"]
    assert card["resolved_prospective"] == 24
    assert card["early"] is True
    assert card["label"] == "Early"
    assert card["edge_claim_allowed"] is False
    assert card["beat"]["spy"]["n"] == 24
    flows = next(row for row in card["questions"] if row["id"] == "capital_flows")
    assert flows["n"] == 24
    assert flows["rank_correlation"] is not None
    inflection = next(row for row in card["questions"] if row["id"] == "business_inflection")
    assert inflection["n"] == 0
    assert inflection["enough"] is False
    assert card["beat_all"] in {True, False}


def test_api_auth_and_no_edit_endpoints(call_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    app = FastAPI()
    app.include_router(router)
    app.include_router(scorecard_router)
    client = TestClient(app)
    created = client.post("/api/catalyst-journal/calls", json=_payload())
    assert created.status_code == 201
    assert created.json()["data"]["places_order"] is False
    listed = client.get("/api/catalyst-journal/calls")
    assert listed.status_code == 200
    assert listed.json()["data"]["count"] == 1
    hidden = client.get("/api/catalyst-journal/discretionary-scorecard")
    assert hidden.status_code == 200
    assert hidden.json()["data"]["ready"] is False
    assert hidden.json()["data"]["scorecard"] is None
    assert client.put("/api/catalyst-journal/calls", json=_payload()).status_code == 405
    assert client.delete("/api/catalyst-journal/calls").status_code == 405
    defaults = client.get("/api/catalyst-journal/call-defaults", params={"ticker": "ETON"})
    assert defaults.status_code == 200
    body = defaults.json()["data"]
    assert body["ticker"] == "ETON"
    assert body["model_scores_prefilled"] is False
    assert body["stop_tier"] is None
    assert body["catalyst_type"] == ""
    assert all(row["score"] is None for row in body["questions"])
    bad = client.post("/api/catalyst-journal/calls", json=_payload(stop_tier=None, client_token="tok-bad"))
    assert bad.status_code == 400
    assert bad.json()["detail"] == "Stop"


@pytest.mark.raw_auth
def test_write_requires_api_key(call_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEB_API_KEY", "journal-operator-key")
    monkeypatch.delenv("RENDER", raising=False)
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    assert client.post("/api/catalyst-journal/calls", json=_payload()).status_code in {401, 403, 503}
    headers = {"X-API-Key": "journal-operator-key"}
    created = client.post("/api/catalyst-journal/calls", json=_payload(), headers=headers)
    assert created.status_code == 201


def test_horizon_counts_entry_session_as_day_one() -> None:
    entry = date(2026, 12, 16)
    assert is_session(entry)
    exit_session = horizon_exit_session(entry, 20)
    sessions = [entry]
    cursor = entry
    while cursor < exit_session:
        cursor += timedelta(days=1)
        if is_session(cursor):
            sessions.append(cursor)
    assert len(sessions) == 20
    assert sessions[-1] == exit_session


def test_premarket_and_after_open_entry_sessions() -> None:
    premarket = datetime(2026, 12, 1, 14, 0, tzinfo=timezone.utc)  # 09:00 ET
    after_open = datetime(2026, 12, 1, 15, 0, tzinfo=timezone.utc)  # 10:00 ET
    assert first_open_strictly_after(premarket) == date(2026, 12, 1)
    assert first_open_strictly_after(after_open) == date(2026, 12, 2)


def test_seeded_call_without_stop_still_resolves_returns(call_env: Path, tmp_path: Path) -> None:
    _ledger_call(
        call_env,
        entry_id="seed-rskd",
        ticker="RSKD",
        call_date="2026-12-15",
        logged_at="2026-12-15T21:00:00Z",
        seeded=True,
        prospective=False,
        stop_tier=None,
        stop_pct=None,
        entry_price=None,
        entry_rule=None,
    )
    sessions = _sessions_from(date(2026, 12, 16), 25)
    bars = tmp_path / "bars"
    _write_bars(bars, "RSKD", sessions, open_px=20.0, drift=0.002)
    for bench in ("SPY", "IWM", "RSP"):
        _write_bars(bars, bench, sessions, open_px=100.0, drift=0.0005)
    now = datetime(2027, 1, 20, 22, 0, tzinfo=timezone.utc)
    result = resolve_once(call_env, now=now)
    assert result["outcomes_added"] >= 1
    listed = list_calls(path=call_env)
    assert listed[0]["resolved"] is True
    assert listed[0]["ret_20d"] is not None
    assert listed[0]["excess_20d_vs_spy"] is not None
    assert listed[0]["excess_20d_vs_iwm"] is not None
    assert listed[0]["excess_20d_vs_rsp"] is not None
    assert listed[0]["r_multiple"] is None
    assert listed[0]["stop_hit"] is None


def test_explicit_entry_is_adjusted_to_bar_basis(call_env: Path, tmp_path: Path) -> None:
    _ledger_call(call_env, entry_id="adj-1", entry_price=100.0, entry_rule="explicit_price")
    sessions = _sessions_from(date(2026, 12, 1), 25)
    bars = tmp_path / "bars"
    bars.mkdir(parents=True, exist_ok=True)
    rows = []
    price = 100.0
    for session in sessions:
        rows.append(
            {
                "date": session.isoformat(),
                "open": price,
                "high": price * 1.01,
                "low": price * 0.99,
                "close": price,
                "adjusted_close": price * 0.5,
                "volume": 1_000_000,
            }
        )
    pd.DataFrame(rows).to_parquet(bars / "ETON.parquet", index=False)
    for bench in ("SPY", "IWM", "RSP"):
        _write_bars(bars, bench, sessions, open_px=100.0, drift=0.0)
    begin_bar_cache()
    frame = load_bars("ETON")
    bar = {
        "close": float(frame.iloc[0]["close"]),
        "raw_close": float(frame.iloc[0]["raw_close"]),
    }
    assert adjusted_explicit_price(100.0, bar) == pytest.approx(50.0)
    now = datetime(2027, 1, 20, 22, 0, tzinfo=timezone.utc)
    result = resolve_once(call_env, now=now)
    assert result["outcomes_added"] >= 1
    listed = list_calls(path=call_env)
    assert listed[0]["resolved"] is True
    # Flat adjusted path: hold return stays near zero after converting the raw fill.
    assert listed[0]["ret_20d"] == pytest.approx(0.0, abs=1e-9)


def test_stale_primary_source_falls_back(call_env: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _ledger_call(call_env, entry_id="fb-1", entry_price=None, entry_rule="next_session_open")
    sessions = _sessions_from(date(2026, 12, 1), 25)
    stale = tmp_path / "stale"
    fresh = tmp_path / "bars"
    _write_bars(stale, "ETON", sessions[:3], open_px=50.0)
    _write_bars(fresh, "ETON", sessions, open_px=50.0, drift=0.001)
    for bench in ("SPY", "IWM", "RSP"):
        _write_bars(stale, bench, sessions[:3], open_px=100.0)
        _write_bars(fresh, bench, sessions, open_px=100.0, drift=0.0005)

    def fake_duck(ticker: str, *, benchmark: bool) -> pd.DataFrame | None:
        path = stale / f"{ticker}.parquet"
        if not path.is_file():
            return None
        from core.discretionary_call_prices import normalize_ohlc

        return normalize_ohlc(pd.read_parquet(path))

    monkeypatch.setattr("core.discretionary_call_prices._duckdb_bars", fake_duck)
    begin_bar_cache()
    now = datetime(2027, 1, 20, 22, 0, tzinfo=timezone.utc)
    result = resolve_once(call_env, now=now)
    assert result["outcomes_added"] >= 1
    listed = list_calls(path=call_env)
    assert listed[0]["resolved"] is True


def test_overlapping_same_ticker_does_not_unlock_scorecard(call_env: Path) -> None:
    ledger = CallLedger(call_env)
    rows: list[dict[str, Any]] = []
    for i in range(FIRST_READ_RESOLVED):
        call = ledger.append(
            {
                "record_type": "call",
                "entry_id": f"dup-{i:03d}",
                "logged_at": "2027-01-02T15:00:00Z",
                "call_date": "2027-01-02",
                "ticker": "ETON",
                "entry_price": 10.0,
                "entry_rule": "explicit_price",
                "stop_tier": 2,
                "stop_pct": 0.12,
                "catalyst_type": "Earnings",
                "questions": [
                    {"id": "capital_flows", "score": 5, "confidence": "high"},
                    {"id": "price_action", "score": 4, "confidence": "medium"},
                    {"id": "catalyst_significance", "score": 3, "confidence": "medium"},
                    {"id": "business_inflection", "score": 3, "confidence": "low"},
                ],
                "note": "",
                "seeded": False,
                "prospective": True,
                "places_order": False,
            },
            rows,
        )
        ledger.append(
            {
                "record_type": "outcome",
                "entry_id": call["entry_id"],
                "horizon": 20,
                "resolved_20d": True,
                "entry_session": "2027-01-05",
                "r_multiple": 0.4,
                "excess_vs_spy": 0.03,
                "excess_vs_iwm": 0.02,
                "excess_vs_rsp": 0.01,
                "places_order": False,
            },
            rows,
        )
    hidden = build_scorecard(call_env)
    assert hidden["ready"] is False
    assert hidden["scorecard"] is None


def test_journal_lists_sidecar_call_and_scorecard_hides_aggregate(call_env: Path, tmp_path: Path) -> None:
    append_call(_payload(date=chicago_today().isoformat(), client_token="tok-journal"))
    recent = list_recent_entries(limit=50)
    assert any(row.get("ticker") == "ETON" and row.get("sidecar_only") for row in recent)
    csv_path = tmp_path / "catalyst_journal.csv"
    csv_path.write_text(
        "entry_id,entry_type,date_logged,ticker,catalyst_type,catalyst_detail,ret_20d_pct,spy_ret_20d_pct,excess_20d_vs_spy_pct\n",
        encoding="utf-8",
    )
    ledger = CallLedger(call_env)
    rows = ledger.load_verified()
    for i in range(FIRST_READ_RESOLVED):
        call = ledger.append(
            {
                "record_type": "call",
                "entry_id": f"side-{i:03d}",
                "logged_at": "2027-01-02T15:00:00Z",
                "call_date": "2027-01-02",
                "ticker": f"S{i:02d}",
                "stop_tier": 2,
                "stop_pct": 0.12,
                "catalyst_type": "PDUFA",
                "questions": [],
                "note": "",
                "seeded": False,
                "prospective": True,
                "places_order": False,
            },
            rows,
        )
        ledger.append(
            {
                "record_type": "outcome",
                "entry_id": call["entry_id"],
                "horizon": 20,
                "resolved_20d": True,
                "ret": 0.04,
                "excess_vs_spy": 0.03,
                "places_order": False,
            },
            rows,
        )
    card = load_scorecard()
    assert card["first_read_ready"] is False
    assert card["mean_excess_return_20d"] is None
    assert card["resolved_count"] < FIRST_READ_RESOLVED
