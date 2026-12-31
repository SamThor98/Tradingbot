"""Report 94: cached S&P 1500 screener snapshot, reader, and fail-closed paths."""

from __future__ import annotations

import csv
import json
from datetime import date, timedelta
from pathlib import Path

from core.research_cached_screener import (
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    FIXED_AS_OF,
    MAX_MEMBERSHIP_TICKERS,
    SCHEMA_ID,
    _sma_30w_distance,
    build_cached_screener_snapshot,
    load_cached_screener_snapshot,
    parse_iso_as_of,
    research_cached_screener_contract,
    resolve_ticker_path,
    spot_check_rows,
)

AS_OF = FIXED_AS_OF


def _sessions(end: str, count: int) -> list[date]:
    cursor = date.fromisoformat(end)
    stamps: list[date] = []
    while len(stamps) < count:
        if cursor.weekday() < 5:
            stamps.append(cursor)
        cursor -= timedelta(days=1)
    stamps.reverse()
    return stamps


def _write_csv(path: Path, stamps: list[date], closes: list[float], *, highs: list[float] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["date,open,high,low,close,volume"]
    for idx, stamp in enumerate(stamps):
        close = closes[idx]
        high = highs[idx] if highs is not None else close
        lines.append(f"{stamp.isoformat()},{close},{high},{close},{close},1000")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_membership(path: Path, rows: list[tuple[str, str, str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["ticker", "start_date", "end_date", "index"])
        writer.writerows(rows)


def _write_cik(path: Path, rows: list[tuple[str, str, str, str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["code", "cik", "how", "delisted", "active_now"])
        writer.writerows(rows)


def _fixture(tmp_path: Path) -> tuple[Path, Path]:
    compact = tmp_path / "compact"
    snapshot = tmp_path / "snapshot"
    stamps = _sessions(AS_OF, 280)
    spy_closes = [100.0 + idx * 0.1 for idx in range(len(stamps))]
    aaa_closes = [50.0 + idx * 0.2 for idx in range(len(stamps))]
    bbb_closes = [20.0 + idx * 0.05 for idx in range(len(stamps))]
    stale_stamps = stamps[:-5]
    _write_csv(compact / "eod_extra" / "SPY.csv", stamps, spy_closes)
    _write_csv(compact / "eod" / "AAA.csv", stamps, aaa_closes)
    _write_csv(compact / "eod" / "BBB.csv", stamps, bbb_closes)
    _write_csv(compact / "eod" / "CCC.csv", stale_stamps, aaa_closes[: len(stale_stamps)])
    _write_csv(compact / "eod" / "DDD.csv", stamps, aaa_closes)
    _write_csv(compact / "eod" / "EEE.csv", stamps, aaa_closes)
    (compact / "eod" / "EEE.parquet").write_bytes(b"not-a-real-parquet")
    _write_membership(
        compact / "membership_sp1500.csv",
        [
            ("AAA", "2020-01-02", "", "sp500"),
            ("BBB", "", "", "sp600"),
            ("CCC", "2018-01-02", "", "sp400"),
            ("DDD", "2019-01-02", "", "sp500"),
            ("EEE", "2019-01-02", "", "sp500"),
            ("FFF", "2019-01-02", "2020-01-02", "sp500"),
            ("GGG", "2019-01-02", "", "sp400"),
        ],
    )
    (compact / "price_jump_flagged.txt").write_text("DDD\nSFD_old\n", encoding="utf-8")
    _write_cik(
        compact / "cik_map.csv",
        [
            ("AAA", "0000000001", "symbol+name", "False", "True"),
            ("BBB", "0000000002", "symbol+name", "False", "True"),
            ("CCC", "0000000003", "symbol+name", "False", "True"),
            ("DDD", "0000000004", "symbol+name", "False", "True"),
            ("EEE", "0000000005", "symbol+name", "False", "True"),
            ("GGG", "", "ambiguous", "False", "True"),
        ],
    )
    return compact, snapshot


def _scope(compact: Path, snapshot: Path) -> dict[str, str]:
    return {"compact_dir": str(compact), "snapshot_dir": str(snapshot)}


def test_contract_is_price_only_and_tenant_default() -> None:
    contract = research_cached_screener_contract()
    assert contract["schema_id"] == SCHEMA_ID
    assert contract["audience_default"] == AUDIENCE_TENANT
    assert contract["tenant_reads_disk"] is False
    assert contract["fixed_as_of"] == AS_OF
    assert contract["max_membership_tickers"] == MAX_MEMBERSHIP_TICKERS
    assert contract["forward_fill"] is False
    assert contract["promotion"] is False
    assert contract["historical_qualification"] is False
    assert contract["alias_guessing"] is False


def test_parse_iso_as_of_requires_exact_calendar_date() -> None:
    parsed = parse_iso_as_of(AS_OF)
    assert parsed is not None
    assert parsed.isoformat() == AS_OF
    assert parse_iso_as_of("2026-12-29T00:00:00Z") is None
    assert parse_iso_as_of("2026-12-29junk") is None


def test_tenant_and_wrong_cutoff_fail_closed(tmp_path: Path) -> None:
    compact, snapshot = _fixture(tmp_path)
    tenant = build_cached_screener_snapshot(AS_OF, _scope(compact, snapshot), audience=AUDIENCE_TENANT)
    assert tenant["reason"] == "tenant_local_reads_forbidden"
    assert tenant["rows"] == []
    wrong = build_cached_screener_snapshot("2026-12-28", _scope(compact, snapshot), audience=AUDIENCE_OPERATOR)
    assert wrong["reason"] == "as_of_must_be_fixed_cutoff"
    extra = build_cached_screener_snapshot(
        AS_OF,
        {**_scope(compact, snapshot), "holdings": "nope"},
        audience=AUDIENCE_OPERATOR,
    )
    assert extra["reason"] == "invalid_scope"


def test_build_reports_rejections_unknown_starts_and_metrics(tmp_path: Path) -> None:
    compact, snapshot = _fixture(tmp_path)
    built = build_cached_screener_snapshot(AS_OF, _scope(compact, snapshot), audience=AUDIENCE_OPERATOR)
    assert built["authorized"] is True
    assert built["row_count"] == 2
    counts = built["counts"]
    assert counts["current_unique_tickers"] == 6
    assert counts["unknown_start_tickers"] == 1
    assert counts["accepted_rows"] == 2
    assert counts["rejected_rows"] == 4
    assert counts["rejection_counts"]["flagged_price_jump"] == 1
    assert counts["rejection_counts"]["stale_versus_cached_spy"] == 1
    assert counts["rejection_counts"]["price_file_ambiguous"] == 1
    assert counts["rejection_counts"]["identity_ambiguous"] == 1
    assert counts["flagged_historical_alias_count"] == 1
    assert counts["flagged_historical_aliases"] == ["SFD_old"]
    loaded = load_cached_screener_snapshot(_scope(compact, snapshot), audience=AUDIENCE_OPERATOR)
    assert loaded["rescanned"] is False
    assert loaded["snapshot_sha256"] == built["snapshot_sha256"]
    assert loaded["present_certified_membership"] is False
    tickers = [row["ticker"] for row in loaded["rows"]]
    assert tickers == ["AAA", "BBB"]
    aaa = loaded["rows"][0]
    assert aaa["unknown_start"] is False
    assert aaa["ret_5"] is not None
    assert aaa["ret_20"] is not None
    assert aaa["ret_60"] is not None
    assert aaa["ret_252"] is not None
    assert aaa["vs_spy_20"] is not None
    assert aaa["dist_52w_high_pct"] is not None
    assert aaa["dist_sma_30w_pct"] is not None
    assert aaa["median_dollar_vol_20"] is not None
    assert aaa["realized_vol_20_pct"] is not None
    assert "stage2" not in aaa
    assert "pead_shadow" not in aaa
    assert "signal_score" not in aaa
    bbb = loaded["rows"][1]
    assert bbb["unknown_start"] is True
    rejected = {row["ticker"]: row["reason"] for row in loaded["rejected"]}
    assert rejected == {
        "CCC": "stale_versus_cached_spy",
        "DDD": "flagged_price_jump",
        "EEE": "price_file_ambiguous",
        "GGG": "identity_ambiguous",
    }
    spots = spot_check_rows(loaded, ["AAA", "CCC", "FFF"])
    assert spots["AAA"]["accepted"] is True
    assert spots["CCC"]["reason"] == "stale_versus_cached_spy"
    assert spots["FFF"]["reason"] == "not_in_current_membership"


def test_reader_fail_closed_on_hash_mismatch_and_does_not_rescan(tmp_path: Path) -> None:
    compact, snapshot = _fixture(tmp_path)
    build_cached_screener_snapshot(AS_OF, _scope(compact, snapshot), audience=AUDIENCE_OPERATOR)
    snapshot_path = snapshot / "snapshot.json"
    payload = json.loads(snapshot_path.read_text(encoding="utf-8"))
    payload["rows"][0]["ret_5"] = 999
    snapshot_path.write_text(json.dumps(payload), encoding="utf-8")
    loaded = load_cached_screener_snapshot({"snapshot_dir": str(snapshot)}, audience=AUDIENCE_OPERATOR)
    assert loaded["reason"] == "snapshot_hash_mismatch"
    assert loaded["rows"] == []
    tenant = load_cached_screener_snapshot({"snapshot_dir": str(snapshot)}, audience=AUDIENCE_TENANT)
    assert tenant["reason"] == "tenant_local_reads_forbidden"


def test_alias_guessing_is_rejected(tmp_path: Path) -> None:
    compact, _snapshot = _fixture(tmp_path)
    path, reason = resolve_ticker_path(compact, "BRK.B")
    assert path is None
    assert reason == "price_file_missing"
    aaa, aaa_reason = resolve_ticker_path(compact, "AAA")
    assert aaa_reason is None
    assert aaa is not None
    assert aaa.name == "AAA.csv"


def test_weak_identity_and_stale_master_are_quarantined(tmp_path: Path) -> None:
    compact, snapshot = _fixture(tmp_path)
    _write_cik(
        compact / "cik_map.csv",
        [
            ("AAA", "0000000001", "name_exact_best_of_2", "False", "True"),
            ("BBB", "0000000002", "symbol+name", "False", "False"),
            ("CCC", "0000000003", "symbol+name", "False", "True"),
            ("DDD", "0000000004", "symbol+name", "False", "True"),
            ("EEE", "0000000005", "symbol+name", "False", "True"),
            ("GGG", "", "ambiguous", "False", "True"),
        ],
    )
    built = build_cached_screener_snapshot(AS_OF, _scope(compact, snapshot), audience=AUDIENCE_OPERATOR)
    rejected = {
        row["ticker"]: row["reason"]
        for row in load_cached_screener_snapshot(_scope(compact, snapshot), audience=AUDIENCE_OPERATOR)["rejected"]
    }
    assert built["counts"]["rejection_counts"]["identity_weak_mapping"] == 1
    assert rejected["AAA"] == "identity_weak_mapping"
    assert rejected["BBB"] == "identity_master_inactive"


def test_loader_preserves_partial_metrics_and_rejects_bad_rows(tmp_path: Path) -> None:
    compact, snapshot = _fixture(tmp_path)
    build_cached_screener_snapshot(AS_OF, _scope(compact, snapshot), audience=AUDIENCE_OPERATOR)
    loaded = load_cached_screener_snapshot(_scope(compact, snapshot), audience=AUDIENCE_OPERATOR)
    assert loaded["status"] in {"partial", "ok"}
    snapshot_path = snapshot / "snapshot.json"
    payload = json.loads(snapshot_path.read_text(encoding="utf-8"))
    payload["rows"].append(dict(payload["rows"][0]))
    snapshot_path.write_text(json.dumps(payload), encoding="utf-8")
    broken = load_cached_screener_snapshot({"snapshot_dir": str(snapshot)}, audience=AUDIENCE_OPERATOR)
    assert broken["reason"] == "snapshot_hash_mismatch"


def test_weekly_close_requires_exact_spy_session() -> None:
    spy_dates: list[str] = []
    cursor = date.fromisoformat("2026-06-05")
    while len(spy_dates) < 30:
        if cursor.weekday() == 4:
            spy_dates.append(cursor.isoformat())
        cursor += timedelta(days=7)
    closes = {stamp: 100.0 + idx for idx, stamp in enumerate(spy_dates)}
    series = {"closes": dict(closes)}
    assert _sma_30w_distance(series, spy_dates) is not None
    missing_friday = dict(closes)
    missing_friday.pop(spy_dates[-1])
    thursday = date.fromisoformat(spy_dates[-1]) - timedelta(days=1)
    missing_friday[thursday.isoformat()] = 999.0
    assert _sma_30w_distance({"closes": missing_friday}, spy_dates) is None
