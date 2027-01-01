"""Forward ledger tests: tamper detection, idempotency, no lookahead, resolution math."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "research" / "forward_ledger"
sys.path.insert(0, str(PKG))

import calendar_nyse as cal
import ledger as ledger_mod
import nightly_logger
import resolve_outcomes as resolver
from ledger import Ledger, verify_file


def test_chain_tamper_detection(tmp_path: Path) -> None:
    path = tmp_path / "ledger.jsonl"
    led = Ledger(path)
    led.append({"record_type": "signal", "signal_id": "a", "ticker": "AAA"})
    led.append({"record_type": "signal", "signal_id": "b", "ticker": "BBB"})
    ok = verify_file(path)
    assert ok["ok"] is True
    assert ok["rows"] == 2

    lines = path.read_text(encoding="utf-8").splitlines()
    row = json.loads(lines[0])
    row["ticker"] = "ZZZ"
    lines[0] = json.dumps(row, sort_keys=True, separators=(",", ":"))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    bad = verify_file(path)
    assert bad["ok"] is False
    assert "row_hash mismatch" in bad["error"]

    with pytest.raises(ledger_mod.LedgerError):
        Ledger(path).load_verified()


def test_deleted_row_breaks_chain(tmp_path: Path) -> None:
    path = tmp_path / "ledger.jsonl"
    led = Ledger(path)
    led.append({"record_type": "signal", "signal_id": "a"})
    led.append({"record_type": "signal", "signal_id": "b"})
    led.append({"record_type": "signal", "signal_id": "c"})
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text(lines[0] + "\n" + lines[2] + "\n", encoding="utf-8")
    bad = verify_file(path)
    assert bad["ok"] is False


def test_decision_session_is_next_open_after_signal() -> None:
    # Friday 2027-01-01 is a holiday. Next open is Monday 2027-01-04.
    holiday = datetime(2027, 1, 1, 15, 0, tzinfo=timezone.utc)
    assert cal.decision_session_for(holiday).isoformat() == "2027-01-04"

    # Before the open on a session day, that day's open is still ahead.
    before_open = datetime(2027, 1, 4, 14, 0, tzinfo=timezone.utc)  # 08:00 ET
    assert cal.decision_session_for(before_open).isoformat() == "2027-01-04"

    # After the open, the next session's open is the reference.
    after_open = datetime(2027, 1, 4, 15, 0, tzinfo=timezone.utc)  # 10:00 ET
    assert cal.decision_session_for(after_open).isoformat() == "2027-01-05"

    # After Friday close, next session is Monday.
    friday_evening = datetime(2027, 1, 8, 23, 0, tzinfo=timezone.utc)
    assert cal.decision_session_for(friday_evening).isoformat() == "2027-01-11"

    decision = cal.decision_session_for(after_open)
    assert cal.session_open_utc(decision) > after_open


def test_logger_does_not_store_reference_price(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "ledger.jsonl"
    cand = {
        "source": "bench_conviction",
        "ticker": "ETON",
        "signal_type": "bench_conviction_state",
        "generated_at": "2027-01-01T09:00:00Z",
        "data_as_of": "2026-12-30",
        "state": {"ticker": "ETON", "stop": 44.5, "last_close_observed": 62.43},
        "source_key": "bench_conviction:ETON",
    }

    monkeypatch.setattr(nightly_logger, "collect", lambda: ([cand], {"bench_conviction": {"ok": True, "meta": {"count": 1}}}))
    first = nightly_logger.log_once(path)
    assert len(first["appended_signals"]) == 1
    rows = ledger_mod.read_rows(path)
    signals = [r for r in rows if r["record_type"] == "signal"]
    assert signals[0]["reference_price"] is None
    assert signals[0]["reference_price_rule"] == "next_session_open_recorded_after_the_fact"
    assert signals[0]["decision_session"] == "2027-01-04"
    assert signals[0]["places_order"] is False

    second = nightly_logger.log_once(path)
    assert second["appended_signals"] == []
    assert second["skipped_unchanged"] == 1
    rows2 = ledger_mod.read_rows(path)
    assert len([r for r in rows2 if r["record_type"] == "signal"]) == 1
    assert verify_file(path)["ok"] is True

    changed = dict(cand)
    changed["state"] = {"ticker": "ETON", "stop": 40.0, "last_close_observed": 62.43}
    monkeypatch.setattr(nightly_logger, "collect", lambda: ([changed], {"bench_conviction": {"ok": True, "meta": {"count": 1}}}))
    third = nightly_logger.log_once(path)
    assert len(third["appended_signals"]) == 1
    rows3 = ledger_mod.read_rows(path)
    sigs = [r for r in rows3 if r["record_type"] == "signal"]
    assert len(sigs) == 2
    assert sigs[1]["supersedes_signal_id"] == sigs[0]["signal_id"]
    assert sigs[0]["state"]["stop"] == 44.5


def _write_bars(folder: Path, ticker: str, rows: list[tuple[str, float, float]]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows, columns=["date", "open", "close"])
    df["high"] = df["close"]
    df["low"] = df["open"]
    df["volume"] = 1_000_000
    df["adjusted_close"] = df["close"]
    df.to_parquet(folder / f"{ticker}.parquet", index=False)


def test_resolution_math_and_no_lookahead(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    price_dir = tmp_path / "prices"
    # Decision session 2027-01-04 is session 1. Horizon 5 exits at close of 2027-01-08.
    sessions = [
        ("2027-01-04", 100.0, 101.0),
        ("2027-01-05", 101.0, 102.0),
        ("2027-01-06", 102.0, 103.0),
        ("2027-01-07", 103.0, 104.0),
        ("2027-01-08", 104.0, 110.0),
    ]
    _write_bars(price_dir, "AAA", sessions)
    _write_bars(price_dir, "SPY", [(d, 200.0, 202.0 if d != "2027-01-08" else 204.0) for d, _, _ in sessions])
    _write_bars(price_dir, "IWM", [(d, 50.0, 50.0 if d != "2027-01-08" else 51.0) for d, _, _ in sessions])

    monkeypatch.setattr(resolver, "PRICE_DIRS", [price_dir])
    resolver._BAR_CACHE.clear()
    resolver._QUINTILE_CACHE.clear()

    path = tmp_path / "ledger.jsonl"
    led = Ledger(path)
    led.append(
        {
            "record_type": "signal",
            "signal_id": "sig-aaa",
            "source": "scanner",
            "ticker": "AAA",
            "generated_at": "2027-01-01T15:00:00Z",
            "decision_session": "2027-01-04",
            "eligible_prospective": True,
            "reference_price": None,
        }
    )

    # Before the decision-session open, nothing is resolved.
    before = datetime(2027, 1, 4, 14, 0, tzinfo=timezone.utc)
    early = resolver.resolve_once(path, now=before)
    assert early["reference_rows_added"] == 0
    assert early["outcome_rows_added"] == 0

    # After the 5-session exit close (2027-01-08 16:00 ET = 21:00 UTC).
    after = datetime(2027, 1, 8, 22, 0, tzinfo=timezone.utc)
    done = resolver.resolve_once(path, now=after)
    assert done["reference_rows_added"] == 1
    assert done["outcome_rows_added"] == 1

    rows = ledger_mod.read_rows(path)
    original = [r for r in rows if r["record_type"] == "signal"][0]
    assert original["reference_price"] is None
    ref = [r for r in rows if r["record_type"] == "reference_price"][0]
    assert ref["reference_price"] == pytest.approx(100.0)
    assert ref["signal_id"] == "sig-aaa"
    outcome = [r for r in rows if r["record_type"] == "outcome"][0]
    assert outcome["horizon"] == 5
    assert outcome["exit_session"] == "2027-01-08"
    # 110 / 100 - 1 = 0.10
    assert outcome["ret"] == pytest.approx(0.10)
    # SPY: 204 / 200 - 1 = 0.02
    assert outcome["spy_ret"] == pytest.approx(0.02)
    assert outcome["excess_vs_spy"] == pytest.approx(0.08)
    # IWM: 51 / 50 - 1 = 0.02
    assert outcome["iwm_ret"] == pytest.approx(0.02)
    assert outcome["excess_vs_iwm"] == pytest.approx(0.08)

    again = resolver.resolve_once(path, now=after)
    assert again["reference_rows_added"] == 0
    assert again["outcome_rows_added"] == 0
    assert verify_file(path)["ok"] is True

    # A signal generated after the decision-session open must not receive that open.
    led.append(
        {
            "record_type": "signal",
            "signal_id": "sig-late",
            "source": "scanner",
            "ticker": "AAA",
            "generated_at": "2027-01-04T16:00:00Z",
            "decision_session": "2027-01-04",
            "eligible_prospective": True,
            "reference_price": None,
        }
    )
    late = resolver.resolve_once(path, now=after)
    rows = ledger_mod.read_rows(path)
    late_refs = [r for r in rows if r.get("signal_id") == "sig-late" and r["record_type"] != "signal"]
    assert late_refs == []
    assert late["reference_rows_added"] == 0

