"""Leadership overlay checks. Direct ASGI only. No live 8182/8183/8000."""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import date
from pathlib import Path

import pandas as pd
from core.research_cached_screener import _load_bars

import test_preview as tp
from screener_leadership import (
    BENCHMARK,
    FIXED_AS_OF,
    METADATA_FILE,
    METRIC_FIELDS,
    REVIEWED_LEADERSHIP_METADATA_BYTES,
    REVIEWED_LEADERSHIP_METADATA_SHA256,
    REVIEWED_LEADERSHIP_SNAPSHOT_BYTES,
    REVIEWED_LEADERSHIP_SNAPSHOT_SHA256,
    SAMPLE_TICKERS,
    SNAPSHOT_FILE,
    TRUSTED_COMPACT_ROOT,
    load_leadership_snapshot,
    parsed_leadership_error,
    read_pinned_leadership_bytes,
)
from test_preview_driver_cache import ROUTES

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_profit_bridge_verified_20261230")
COMPACT = Path(r"D:/TradingBot/data/eodhd/compact")
CUTOFF = date.fromisoformat(FIXED_AS_OF)
OUT = ROOT / "out" / "screener_leadership"
PARENT_SCREEN = PARENT / "out" / "alphabet_mount" / "cached-screener.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _closes(path: Path) -> dict[str, float]:
    frame = pd.read_parquet(path)
    if "date" not in frame.columns and "Date" not in frame.columns:
        frame = frame.reset_index()
    date_col = "date" if "date" in frame.columns else "Date"
    close_col = "close" if "close" in frame.columns else "Close"
    out: dict[str, float] = {}
    for stamp_raw, close_raw in zip(frame[date_col].tolist(), frame[close_col].tolist(), strict=False):
        stamp = pd.Timestamp(stamp_raw).date()
        if stamp > CUTOFF:
            continue
        close = float(close_raw)
        out[stamp.isoformat()] = close
    return out


def _independent(ticker: str, spy_dates: list[str], spy_closes: dict[str, float]) -> dict[str, float | str | None]:
    path = COMPACT / "eod" / f"{ticker}.parquet"
    if not path.is_file():
        path = COMPACT / "eod_extra" / f"{ticker}.parquet"
    closes = _closes(path)
    end = spy_dates[-1]
    start_63 = spy_dates[-64]
    start_126 = spy_dates[-127]
    slots_63 = spy_dates[-64:]
    slots_126 = spy_dates[-127:]
    slots_252 = spy_dates[-252:]

    def complete(slots: list[str]) -> bool:
        return all(stamp in closes and closes[stamp] > 0 for stamp in slots)

    ret_63 = None
    ret_126 = None
    vs_63 = None
    vs_126 = None
    dist = None
    if complete(slots_63):
        ret_63 = (closes[end] / closes[start_63] - 1.0) * 100.0
        spy_ret = (spy_closes[end] / spy_closes[start_63] - 1.0) * 100.0
        vs_63 = ret_63 - spy_ret
    if complete(slots_126):
        ret_126 = (closes[end] / closes[start_126] - 1.0) * 100.0
        spy_ret = (spy_closes[end] / spy_closes[start_126] - 1.0) * 100.0
        vs_126 = ret_126 - spy_ret
    if complete(slots_252):
        peak = max(closes[stamp] for stamp in slots_252)
        dist = (closes[end] / peak - 1.0) * 100.0
    return {
        "close": closes[end],
        "start_date_63": start_63,
        "start_date_126": start_126,
        "ret_63": ret_63,
        "ret_126": ret_126,
        "vs_spy_63": vs_63,
        "vs_spy_126": vs_126,
        "dist_252_close_high_pct": dist,
    }


def test_parent_pins_unchanged() -> None:
    assert _sha(PARENT / "RELEASE_REPORT.md") == "65af6a61df290ad2002f8d0f4c0d0afaa9ac3bc9d1eff1dce45924bdbcd2360c"
    assert _sha(PARENT / "SOURCE_MANIFEST.json") == "a32595d4981f2b8f323fd22e9a912cc9feb04d51ee7f0b4a8417c115cac70da0"
    assert (PARENT / "RELEASE_REPORT.md").stat().st_size == 5952
    assert (PARENT / "SOURCE_MANIFEST.json").stat().st_size == 4067


def test_leadership_payload_and_independent_samples() -> None:
    status, body = tp.asgi_json("GET", "/api/research-desk/cached-screener-leadership?as_of=2026-12-29")
    assert status == 200 and body["ok"] is True
    data = body["data"]
    assert data["schema_id"] == "research_cached_screener_leadership_v1"
    assert data["as_of"] == "2026-12-29"
    assert data["audience"] == "operator"
    assert data["authorized"] is True
    assert data["promotion"] is False
    assert data["price_basis"] == "split_adjusted_close"
    assert data["pit_status"] == "separate_snapshot_not_pit"
    assert data["forward_fill"] is False
    assert len(data["rows"]) == 1469
    assert len(data["rejected"]) == 28
    assert data["counts"]["current_unique_tickers"] == 1497
    assert data["counts"]["metric_denominator"]["ret_63"] == 1469
    assert data["calendar"]["spy_last_date"] == "2026-12-29"
    assert data["calendar"]["start_date_63"] == "2026-09-29"
    assert data["calendar"]["start_date_126"] == "2026-06-30"
    spy_closes = _closes(COMPACT / "eod_extra" / "SPY.parquet")
    spy_dates = sorted(spy_closes)
    by_ticker = {row["ticker"]: row for row in data["rows"]}
    for ticker in SAMPLE_TICKERS:
        expected = _independent(ticker, spy_dates, spy_closes)
        row = by_ticker[ticker]
        for key, value in expected.items():
            if isinstance(value, float):
                assert abs(float(row[key]) - value) < 1e-9, (ticker, key, row[key], value)
            else:
                assert row[key] == value
        assert data["samples"][ticker]["ret_63"] == row["ret_63"]
    unknown_zero = [
        row["ticker"]
        for row in data["rows"]
        if any(row[field] == 0 and field in row["unknown_metrics"] for field in METRIC_FIELDS)
    ]
    assert unknown_zero == []
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "cached-screener-leadership.json").write_text(json.dumps(body) + "\n", encoding="utf-8")


def test_prior_cached_screener_route_unchanged() -> None:
    status, body = tp.asgi_json("GET", "/api/research-desk/cached-screener?as_of=2026-12-29")
    assert status == 200 and body["ok"] is True
    parent = json.loads(PARENT_SCREEN.read_text(encoding="utf-8"))
    assert body["data"]["counts"]["accepted_rows"] == 1469
    assert body["data"]["counts"]["rejected_rows"] == 28
    assert body["data"]["rows"][0]["ticker"] == parent["data"]["rows"][0]["ticker"]
    assert "ret_63" not in body["data"]["rows"][0]
    assert body["data"]["rows"][0]["ret_5"] == parent["data"]["rows"][0]["ret_5"]
    (OUT / "cached-screener.json").write_text(json.dumps(body) + "\n", encoding="utf-8")


PRIOR_API_ROUTES = ROUTES + (
    "/api/research-desk/earnings-calendar?as_of=2026-12-29",
    "/api/research-desk/company-financing?ticker=AAPL&as_of=2026-12-29",
    "/api/research-desk/alphabet-issuer-operating-history?ticker=GOOG&as_of=2026-12-29",
    "/api/research-desk/alphabet-issuer-financing?ticker=GOOG&as_of=2026-12-29",
    "/api/research-desk/rate-driver?as_of=2026-12-29",
    "/api/research-desk/spread-2s10s?as_of=2026-12-29",
    "/api/research-desk/alphabet-profit-bridge?ticker=GOOG&as_of=2026-12-29",
    "/api/research-desk/candidate-company-operating-history?ticker=AMAT&as_of=2026-12-29",
    "/api/research-desk/candidate-company-operating-history?ticker=LRCX&as_of=2026-12-29",
    "/api/research-desk/candidate-company-operating-history?ticker=KLAC&as_of=2026-12-29",
    "/api/research-desk/candidate-company-operating-history?ticker=ACMR&as_of=2026-12-29",
    "/api/research-desk/candidate-company-operating-history?ticker=AEHR&as_of=2026-12-29",
    "/api/research-desk/company-financing?ticker=NVDA&as_of=2026-12-29",
    "/api/research-desk/company-financing?ticker=CVX&as_of=2026-12-29",
    "/api/research-desk/reconciled-net-income-operating-history?ticker=AVGO&as_of=2026-12-29",
)


def test_prior_routes_still_ok() -> None:
    for url in PRIOR_API_ROUTES:
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True, url


def test_fail_closed_query_cutoff_and_tenant() -> None:
    status, body = tp.asgi_json("GET", "/api/research-desk/cached-screener-leadership?as_of=2026-12-28")
    assert status == 200
    assert body["data"]["status"] == "invalid"
    assert body["data"]["rows"] == []
    status, body = tp.asgi_json("GET", "/api/research-desk/cached-screener-leadership?as_of=2026-12-29&extra=1")
    assert body["data"]["reason"] == "unexpected_query_parameter"
    tenant = load_leadership_snapshot(audience="tenant", as_of="2026-12-29")
    assert tenant["authorized"] is False
    assert tenant["reason"] == "tenant_local_reads_forbidden"
    assert tenant["rows"] == []


def test_missing_slot_is_unknown_not_zero() -> None:
    payload = load_leadership_snapshot(audience="operator", as_of="2026-12-29")
    partial = [row for row in payload["rows"] if row["status"] == "partial"]
    assert partial
    for row in partial:
        for field in row["unknown_metrics"]:
            assert row[field] is None
    assert payload["snapshot_sha256"] == REVIEWED_LEADERSHIP_SNAPSHOT_SHA256
    assert payload["metadata_sha256"] == REVIEWED_LEADERSHIP_METADATA_SHA256


def _sealed_parsed() -> tuple[dict, dict, bytes, dict, list[str]]:
    snapshot = json.loads((OUT / SNAPSHOT_FILE).read_text(encoding="utf-8"))
    metadata_bytes = (OUT / METADATA_FILE).read_bytes()
    metadata = json.loads(metadata_bytes.decode("utf-8"))
    spy = _load_bars(TRUSTED_COMPACT_ROOT, BENCHMARK, CUTOFF)
    return snapshot, metadata, metadata_bytes, spy, list(spy.get("dates") or [])


def test_pinned_hashes_are_runtime_constants_and_reject_coherent_sidecar() -> None:
    root = OUT
    snapshot = root / SNAPSHOT_FILE
    metadata = root / METADATA_FILE
    backup_snap = root / "snapshot.guard.bak"
    backup_meta = root / "metadata.guard.bak"
    backup_snap.write_bytes(snapshot.read_bytes())
    backup_meta.write_bytes(metadata.read_bytes())
    try:
        assert REVIEWED_LEADERSHIP_SNAPSHOT_BYTES == 1620019
        assert REVIEWED_LEADERSHIP_METADATA_BYTES == 5031
        assert read_pinned_leadership_bytes(
            snapshot,
            REVIEWED_LEADERSHIP_SNAPSHOT_SHA256,
            REVIEWED_LEADERSHIP_SNAPSHOT_BYTES,
        )
        assert read_pinned_leadership_bytes(
            metadata,
            REVIEWED_LEADERSHIP_METADATA_SHA256,
            REVIEWED_LEADERSHIP_METADATA_BYTES,
        )
        payload = json.loads(snapshot.read_text(encoding="utf-8"))
        aal = next(row for row in payload["rows"] if row["ticker"] == "AAL")
        aal["ret_63"] = 987654
        mutated = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
        snapshot.write_bytes(mutated)
        meta = json.loads(metadata.read_text(encoding="utf-8"))
        meta["snapshot_sha256"] = hashlib.sha256(mutated).hexdigest()
        meta["snapshot_bytes"] = len(mutated)
        metadata.write_bytes(json.dumps(meta, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8"))
        closed = load_leadership_snapshot(audience="operator", as_of="2026-12-29")
        assert closed["status"] == "rejected"
        assert closed["rows"] == []
        assert closed["reason"] == "leadership_snapshot_hash_mismatch"
        snapshot.write_bytes(backup_snap.read_bytes())
        metadata.write_bytes(backup_meta.read_bytes())
        payload = json.loads(snapshot.read_text(encoding="utf-8"))
        non_sample = next(row for row in payload["rows"] if row["ticker"] not in SAMPLE_TICKERS)
        non_sample["ret_126"] = 12.345
        mutated = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
        snapshot.write_bytes(mutated)
        meta = json.loads(metadata.read_text(encoding="utf-8"))
        meta["snapshot_sha256"] = hashlib.sha256(mutated).hexdigest()
        meta["snapshot_bytes"] = len(mutated)
        metadata.write_bytes(json.dumps(meta, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8"))
        closed = load_leadership_snapshot(audience="operator", as_of="2026-12-29")
        assert closed["status"] == "rejected"
        assert closed["rows"] == []
        assert closed["reason"] == "leadership_snapshot_hash_mismatch"
        snapshot.write_bytes(backup_snap.read_bytes())
        metadata.write_bytes(backup_meta.read_bytes())
        meta = json.loads(metadata.read_text(encoding="utf-8"))
        meta["snapshot_sha256"] = "0" * 64
        metadata.write_bytes(json.dumps(meta, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8"))
        closed = load_leadership_snapshot(audience="operator", as_of="2026-12-29")
        assert closed["status"] == "rejected"
        assert closed["reason"] == "leadership_snapshot_hash_mismatch"
    finally:
        snapshot.write_bytes(backup_snap.read_bytes())
        metadata.write_bytes(backup_meta.read_bytes())
        backup_snap.unlink(missing_ok=True)
        backup_meta.unlink(missing_ok=True)
    restored = load_leadership_snapshot(audience="operator", as_of="2026-12-29")
    assert restored["status"] == "partial"
    assert len(restored["rows"]) == 1469
    assert _sha(snapshot) == REVIEWED_LEADERSHIP_SNAPSHOT_SHA256
    assert _sha(metadata) == REVIEWED_LEADERSHIP_METADATA_SHA256


def test_parsed_mutations_fail_closed_including_non_sample() -> None:
    snapshot, metadata, metadata_bytes, spy, spy_dates = _sealed_parsed()
    assert parsed_leadership_error(metadata, snapshot, metadata_bytes, spy, spy_dates, CUTOFF) is None

    mutated_ret = copy.deepcopy(snapshot)
    next(row for row in mutated_ret["rows"] if row["ticker"] == "AAL")["ret_63"] = 987654
    assert parsed_leadership_error(metadata, mutated_ret, metadata_bytes, spy, spy_dates, CUTOFF) == (
        "rejected",
        "leadership_metric_math_mismatch",
    )

    mutated_dist = copy.deepcopy(snapshot)
    next(row for row in mutated_dist["rows"] if row["ticker"] == "AAL")["dist_252_close_high_pct"] = 1000
    dist_error = parsed_leadership_error(metadata, mutated_dist, metadata_bytes, spy, spy_dates, CUTOFF)
    assert dist_error is not None and dist_error[0] == "rejected"

    mutated_counts = copy.deepcopy(snapshot)
    mutated_counts["counts"]["metric_unknown"]["ret_63"] = 9999
    assert parsed_leadership_error(metadata, mutated_counts, metadata_bytes, spy, spy_dates, CUTOFF) == (
        "rejected",
        "leadership_counts_or_calendar_mismatch",
    )

    mutated_rejected = copy.deepcopy(snapshot)
    mutated_rejected["rejected"][0]["ticker"] = mutated_rejected["rows"][0]["ticker"]
    rejected_error = parsed_leadership_error(metadata, mutated_rejected, metadata_bytes, spy, spy_dates, CUTOFF)
    assert rejected_error is not None and rejected_error[0] == "rejected"

    mutated_non_sample = copy.deepcopy(snapshot)
    non_sample = next(row for row in mutated_non_sample["rows"] if row["ticker"] not in SAMPLE_TICKERS)
    non_sample["ret_126"] = 12.345
    assert parsed_leadership_error(metadata, mutated_non_sample, metadata_bytes, spy, spy_dates, CUTOFF) == (
        "rejected",
        "leadership_metric_math_mismatch",
    )
