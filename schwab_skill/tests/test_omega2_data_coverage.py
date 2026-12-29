from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest

from scripts import report_data_coverage as rdc
from scripts import validate_data_integrity as vdi


def _calendar(start: str = "2020-01-01", n: int = 400) -> np.ndarray:
    return (np.datetime64(start, "D") + np.arange(n)).astype("datetime64[D]").astype(np.int32)


def _bars(days: np.ndarray, growth: float = 1.0) -> rdc.Bars:
    return rdc.Bars(days.astype(np.int32), np.linspace(100.0, 100.0 * growth, days.size))


def test_load_spells_skips_inverted_rows(tmp_path) -> None:
    path = tmp_path / "m.csv"
    path.write_text(
        "index,code,name,start_date,end_date,is_delisted_flag\n"
        "sp500,AAA,Alpha,2015-01-01,,False\n"
        "sp600,BBB,Beta,,2016-01-01,True\n"
        "sp400,CCC,Gamma,2018-01-01,2017-01-01,False\n",
        encoding="utf-8",
    )
    spells, invalid = rdc.load_spells(path)
    assert [s.code for s in spells] == ["AAA", "BBB"]
    assert invalid == ["end_before_start:CCC"]
    assert spells[1].start is None and spells[1].delisted is True
    window = rdc.spell_window(spells[1], rdc.day_num("2010-01-01"), rdc.day_num("2020-01-01"))
    assert rdc.day_str(window[0]) == rdc.MIDCAP_HISTORY_START


def test_classify_coverage_separates_presence_from_overlap() -> None:
    assert rdc.classify_coverage(False, 0, 10) == "missing_file"
    assert rdc.classify_coverage(True, 0, 10) == "no_overlap"
    assert rdc.classify_coverage(True, 5, 10) == "partial"
    assert rdc.classify_coverage(True, 10, 10) == "full"


def test_measure_universe_counts_member_sessions() -> None:
    cal = _calendar()
    regimes = np.array(["spy_above_200sma"] * cal.size, dtype=object)
    spells = [rdc.Spell("AAA", int(cal[0]), None), rdc.Spell("BBB", int(cal[0]), int(cal[99]))]
    series = {"AAA": _bars(cal), "BBB": _bars(cal[50:])}

    def source(_i, spell, seg):
        bars = series[spell.code]
        return rdc.covered_mask(seg, bars), bars

    out = rdc.measure_universe(spells, cal, regimes, int(cal[0]), int(cal[-1]), source)
    assert out["member_sessions"] == 500
    assert out["missing_sessions"] == 50
    assert out["coverage_pct"] == 90.0
    assert out["spell_classes"] == {"full": 1, "partial": 1}
    assert out["by_membership_status"]["ended"]["coverage_pct"] == 50.0
    assert out["by_era"]["crash_recovery"]["missing_sessions"] == 50


def test_read_bars_handles_index_and_column_dates(tmp_path) -> None:
    idx = pd.DatetimeIndex(["2020-01-02", "2020-01-03"], name="Date")
    pd.DataFrame({"close": [1.0, 2.0]}, index=idx).to_parquet(tmp_path / "A.parquet")
    pd.DataFrame({"date": idx, "close": [1.0, 0.0]}).to_parquet(tmp_path / "B.parquet", index=False)
    store = rdc.BarStore("t", tmp_path)
    store.preload(["A", "B", "C"])
    assert store.get("A").days.size == 2
    assert store.get("B").days.size == 1
    assert store.get("C") is None


def test_alias_book_does_not_map_old_codes_forward() -> None:
    book = rdc.AliasBook(renames={"AAXN": "AXON"})
    book.old_variants["ANSS"].add("ANSS_OLD")
    assert ("ANSS_OLD", "old_suffix_file") in book.candidates("ANSS")
    assert ("BRK-B", "share_class_normalised") in book.candidates("BRK.B")
    assert ("AXON", "ticker_map_manual_rename") in book.candidates("AAXN")
    assert book.candidates("ANSS_old") == []


def _master() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"ticker": "XYZ", "permaticker": "1", "name": "NEWCO", "category": "Domestic Common Stock", "isdelisted": "N",
             "firstpricedate": "2020-01-01", "lastpricedate": "2026-12-24", "relatedtickers": None},
            {"ticker": "XYZ1", "permaticker": "2", "name": "OLDCO", "category": "Domestic Common Stock", "isdelisted": "Y",
             "firstpricedate": "2000-01-01", "lastpricedate": "2018-06-01", "relatedtickers": "XYZ"},
            {"ticker": "NEW", "permaticker": "3", "name": "RENAMED", "category": "Domestic Common Stock", "isdelisted": "N",
             "firstpricedate": "2010-01-01", "lastpricedate": "2026-12-24", "relatedtickers": None},
        ]
    )  # fmt: skip


def test_sharadar_index_resolves_reuse_and_renames() -> None:
    actions = pd.DataFrame(
        [{"action": "tickerchangefrom", "ticker": "NEW", "contraticker": "OLD", "date": "2017-01-02"}]
    )
    index = rdc.SharadarIndex(_master(), actions)
    lo, hi = rdc.day_num("2015-01-01"), rdc.day_num("2026-12-24")
    old = index.resolve(rdc.Spell("XYZ", rdc.day_num("2015-01-01"), rdc.day_num("2018-05-30")), lo, hi)
    assert old["ticker"] == "XYZ1" and old["isdelisted"] is True
    new = index.resolve(rdc.Spell("XYZ", rdc.day_num("2021-01-01"), None), lo, hi)
    assert new["ticker"] == "XYZ"
    renamed = index.resolve(rdc.Spell("OLD", rdc.day_num("2016-01-01"), rdc.day_num("2017-01-01")), lo, hi)
    assert renamed["ticker"] == "NEW" and renamed["how"] == "ticker_change"
    assert index.resolve(rdc.Spell("NONE", lo, hi), lo, hi)["status"] == "unresolved"


def test_sp500_removal_event_overrides_symbol_match() -> None:
    index = rdc.SharadarIndex(_master())
    events = pd.DataFrame([{"date": "2018-05-30", "action": "removed", "ticker": "NEW", "note": "renamed"}])
    spells = [rdc.Spell("GONE", rdc.day_num("2016-01-01"), rdc.day_num("2018-05-30"))]
    res = rdc.resolve_spells(spells, index, events, rdc.day_num("2015-01-01"), rdc.day_num("2026-12-24"))
    assert res[0]["ticker"] == "NEW" and res[0]["how"] == "sp500_removal_event"


def test_outcome_class_and_trailing_return() -> None:
    acts = {"A": {"delisted", "bankruptcyliquidation"}, "B": {"acquisitionby"}}
    assert rdc.outcome_class("A", True, acts) == "bankruptcy_or_regulatory_delisting"
    assert rdc.outcome_class("B", True, acts) == "acquired_or_merged"
    assert rdc.outcome_class("C", False, acts) == "still_listed"
    cal = _calendar(n=253)
    assert rdc.trailing_return(_bars(cal, 0.5), int(cal[-1])) == pytest.approx(-0.5)
    assert rdc.trailing_return(_bars(cal[:100]), int(cal[99])) is None


def test_pm_snapshots_are_stamped_after_bucket_close() -> None:
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    market = {"id": "7", "question": "Will Alpha (AAA) beat earnings?", "endDate": "2026-01-03T00:00:00Z",
              "closedTime": "2026-01-02 12:00:00+00", "outcomes": '["Yes", "No"]'}  # fmt: skip
    ts = int(start.timestamp())
    history = [
        {"timestamp": ts, "price": 0.4, "resolution_seconds": 43200},
        {"timestamp": ts + 86400, "price": 0.6, "resolution_seconds": 43200},
        {"timestamp": ts + 86400, "price": 1.0, "resolution_seconds": 0},
    ]
    rows = rdc.pm_snapshots("AAA", market, history)
    assert len(rows) == 1
    assert rows[0]["updated_ts"] == (start + timedelta(hours=12)).isoformat()
    assert rows[0]["liquidity"] is None and rows[0]["volume"] is None


def test_pm_event_matching_requires_ticker_and_finance_tag() -> None:
    good = {"title": "Will Visa (V) beat quarterly earnings?", "tags": [{"slug": "earnings"}]}
    assert rdc.pm_event_matches(good, "V")
    assert not rdc.pm_event_matches({"title": "Victory speech", "tags": [{"slug": "finance"}]}, "V")
    assert not rdc.pm_event_matches({"title": "Visa (V)", "tags": [{"slug": "politics"}]}, "V")


def test_ticker_batches_respect_request_limits() -> None:
    tickers = [f"T{i}" for i in range(70)]
    batches = rdc.ticker_batches(tickers)
    assert [t for b in batches for t in b] == tickers
    assert all(len(b) <= 30 and len(",".join(b)) <= 190 for b in batches)


def test_return_agreement_flags_different_securities() -> None:
    cal = _calendar(n=60)
    rng = np.random.default_rng(0)
    a = rdc.Bars(cal, 100 * np.cumprod(1 + rng.normal(0, 0.03, cal.size)))
    b = rdc.Bars(cal, a.close * 2)
    c = rdc.Bars(cal, 100 * np.cumprod(1 + rng.normal(0, 0.03, cal.size)))
    assert rdc.return_agreement(a, b, int(cal[0]), int(cal[-1])) == pytest.approx(1.0)
    assert rdc.return_agreement(a, c, int(cal[0]), int(cal[-1])) < 0.8


def test_select_pm_markets_uses_market_lifetime() -> None:
    def event(i: int, start: str, end: str, closed: str | None = None) -> dict:
        market = {"id": str(i), "startDate": start, "endDate": end, "closedTime": closed, "clobTokenIds": '["1","2"]'}
        return {"id": str(i), "tags": [{"slug": "finance"}], "markets": [market]}

    events = [
        event(1, "2026-01-01T00:00:00Z", "2026-02-01T00:00:00Z", "2026-01-05 00:00:00+00"),
        event(2, "2026-01-01T00:00:00Z", "2026-01-20T00:00:00Z"),
        event(3, "2026-01-02T00:00:00Z", "2026-01-03T00:00:00Z"),
    ]
    start, end = datetime(2026, 1, 1, tzinfo=timezone.utc), datetime(2026, 3, 1, tzinfo=timezone.utc)
    chosen = rdc.select_pm_markets(events, start, end, cap=10)
    assert [m["id"] for m in chosen] == ["2"]


def test_backup_existing_preserves_prior_file(tmp_path) -> None:
    path = tmp_path / "cache.json"
    path.write_text("old", encoding="utf-8")
    backup = rdc.backup_existing(path)
    assert backup is not None
    assert open(backup, encoding="utf-8").read() == "old"
    assert rdc.backup_existing(tmp_path / "missing") is None


def test_freeze_integrity_bundle_keeps_immutable_copy(tmp_path) -> None:
    src = tmp_path / "bundle"
    src.mkdir()
    (src / "manifest.json").write_text('{"end_date":"2026-12-24"}', encoding="utf-8")
    dest = tmp_path / "frozen"
    frozen = rdc.freeze_integrity_bundle(src, dest)
    assert frozen == str(dest)
    (src / "manifest.json").write_text('{"end_date":"2026-12-28"}', encoding="utf-8")
    assert json.loads((dest / "manifest.json").read_text(encoding="utf-8"))["end_date"] == "2026-12-24"
    assert rdc.freeze_integrity_bundle(src, dest) == str(dest)
    assert json.loads((dest / "manifest.json").read_text(encoding="utf-8"))["end_date"] == "2026-12-24"


def test_latest_completed_session_day_uses_market_clock() -> None:
    stamp = datetime(2026, 12, 29, 0, 44, tzinfo=timezone.utc)
    assert rdc.latest_completed_session_day(stamp).isoformat() == "2026-12-28"


def test_history_end_bound_includes_session_close() -> None:
    bound = rdc.history_end_bound(datetime(2026, 12, 28, tzinfo=timezone.utc).date())
    assert bound.isoformat() == "2026-12-28T23:59:59+00:00"


def test_file_sha256_matches_manifest_helper(tmp_path) -> None:
    path = tmp_path / "pm.json"
    path.write_text("[]", encoding="utf-8")
    digest = rdc.file_sha256(path)
    assert digest == __import__("hashlib").sha256(path.read_bytes()).hexdigest()
    assert rdc.frozen_integrity_dir("2026-12-24").name == "data_integrity_inputs_frozen_20261224"


def test_recover_integrity_records_schwab_and_pm_hashes(monkeypatch, tmp_path) -> None:
    universe = {"as_of": "2024-01-01", "tickers": ["AAPL", "JPM"]}
    monkeypatch.setattr(rdc, "FROZEN_UNIVERSE_PATH", tmp_path / "universe_src.json")
    (tmp_path / "universe_src.json").write_text(json.dumps(universe), encoding="utf-8")
    out = tmp_path / "bundle"
    out.mkdir()
    (out / "manifest.json").write_text(json.dumps({"end_date": "2026-12-24"}), encoding="utf-8")
    (out / "universe.json").write_text("{}", encoding="utf-8")
    (out / "pm_historical.json").write_text("[]", encoding="utf-8")
    frozen_root = tmp_path / "frozen_root"
    monkeypatch.setattr(rdc, "OUT_DIR", frozen_root)
    frozen_root.mkdir()

    def fake_pm(_budget, dest, end_day):
        dest.mkdir(parents=True, exist_ok=True)
        universe_path = dest / "universe.json"
        snap_path = dest / "pm_historical.json"
        rdc.write_json(universe_path, universe)
        snap_path.write_text(
            json.dumps([{"ticker": "AAPL", "event_id": "polymarket_1", "provider": "polymarket"}]),
            encoding="utf-8",
        )
        manifest = {
            "end_date": end_day.isoformat(),
            "start_date": (end_day - timedelta(days=420)).isoformat(),
            "pm_rows": 1,
            "pm_sha256": rdc.file_sha256(snap_path),
            "universe_sha256": rdc.file_sha256(universe_path),
        }
        rdc.write_json(dest / "manifest.json", manifest)
        return manifest

    def fake_schwab(tickers, start_day, end_day, dest):
        dest.mkdir(parents=True, exist_ok=True)
        summary = {
            "covered": len(tickers),
            "missing_or_short": [],
            "sha256": "abc",
            "start_date": start_day.isoformat(),
            "end_date": end_day.isoformat(),
        }
        rdc.write_json(dest / "summary.json", summary)
        return summary

    monkeypatch.setattr(rdc, "recover_pm", fake_pm)
    monkeypatch.setattr(rdc, "recover_schwab_history", fake_schwab)
    manifest = rdc.recover_integrity_inputs(120.0, out, datetime(2026, 12, 28, tzinfo=timezone.utc).date())
    assert manifest["end_date"] == "2026-12-28"
    assert manifest["latest_completed_session"] == "2026-12-28"
    assert manifest["pm_sha256"] == rdc.file_sha256(out / "pm_historical.json")
    assert manifest["universe_sha256"] == rdc.file_sha256(out / "universe.json")
    assert manifest["schwab_history_sha256"] == "abc"
    frozen = frozen_root / "data_integrity_inputs_frozen_20261224"
    assert frozen.is_dir()
    assert json.loads((frozen / "manifest.json").read_text(encoding="utf-8"))["end_date"] == "2026-12-24"


def _run_main(monkeypatch, tmp_path, argv: list[str]) -> tuple[int, dict]:
    for key in (
        "DATA_INTEGRITY_UNIVERSE_FILE",
        "DATA_INTEGRITY_PM_HISTORICAL_FILE",
        "DATA_INTEGRITY_START_DATE",
        "DATA_INTEGRITY_END_DATE",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(vdi, "ARTIFACT_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", ["validate_data_integrity.py", *argv])
    code = vdi.main()
    artifact = next(tmp_path.glob("data_integrity_*.json"))
    return code, json.loads(artifact.read_text(encoding="utf-8"))


def test_skipped_integrity_run_is_not_passed(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(vdi, "DEFAULT_INPUT_MANIFEST", tmp_path / "absent.json")
    code, report = _run_main(monkeypatch, tmp_path, ["--allow-skip"])
    assert code == 0
    assert report["skipped"] is True
    assert report["passed"] is False
    assert report["status"] == "skipped"


def test_requested_integrity_dates_default_holds_min_bars() -> None:
    start, end, implicit = vdi.requested_integrity_dates("", "", today=datetime(2026, 12, 29).date(), min_bars=260)
    assert implicit is True
    assert end == "2026-12-29"
    assert start == "2025-11-04"
    assert (datetime.fromisoformat(end) - datetime.fromisoformat(start)).days >= 420
    explicit_start, explicit_end, explicit = vdi.requested_integrity_dates(
        "2025-12-29", "2026-12-29", today=datetime(2026, 12, 29).date(), min_bars=260
    )
    assert explicit is False
    assert (explicit_start, explicit_end) == ("2025-12-29", "2026-12-29")


def test_cli_no_dates_uses_anchored_bundle_window(monkeypatch, tmp_path) -> None:
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "universe.json").write_text(json.dumps({"as_of": "2024-01-01", "tickers": ["AAPL"]}), encoding="utf-8")
    (bundle / "pm.json").write_text("[]", encoding="utf-8")
    manifest = bundle / "manifest.json"
    pm_path = bundle / "pm.json"
    manifest.write_text(
        json.dumps(
            {
                "universe_file": "universe.json",
                "pm_historical_file": "pm.json",
                "start_date": "2025-11-03",
                "end_date": "2026-12-28",
                "pm_sha256": __import__("hashlib").sha256(pm_path.read_bytes()).hexdigest(),
            }
        ),
        encoding="utf-8",
    )
    seen: dict = {}

    def fake_run(**kwargs):
        seen.update(kwargs)
        return {
            "run_at": "x", "start_date": kwargs["start_date"], "end_date": kwargs["end_date"], "passed": True,
            "gate_failures": [],
            "gate_config": dict.fromkeys(["min_history_coverage_pct", "min_history_bars", "min_pm_coverage_pct", "fail_on_silent_fallback", "max_fallback_unknown_count"]),
            "history_coverage": {"covered_symbols": 1, "symbols_total": 1, "coverage_pct": 100.0},
            "pm_coverage": {"matched_points": 1, "points_total": 1, "coverage_pct": 100.0, "exclusion_reasons": {}},
            "fallback_accounting": {"provider_counts": {}, "unknown_provider_count": 0, "missing_fallback_reason_count": 0, "silent_fallback_count": 0},
        }  # fmt: skip

    monkeypatch.setattr(vdi, "DEFAULT_INPUT_MANIFEST", manifest)
    monkeypatch.setattr(vdi, "run_validation", fake_run)
    monkeypatch.setattr(vdi, "latest_completed_session_date", lambda: datetime(2026, 12, 28).date())
    code, report = _run_main(monkeypatch, tmp_path, ["--allow-skip"])
    assert seen["start_date"] == "2025-11-03" and seen["end_date"] == "2026-12-28"
    assert report["input_source"]["kind"] == "recovered_bundle"
    assert report["input_source"]["anchored"] is True
    assert report["input_source"]["window_source"] == "bundle_manifest"
    if code == 0:
        assert report["passed"] is True
    else:
        assert report["status"] == "stale"


def test_integrity_uses_recovered_bundle_window(monkeypatch, tmp_path) -> None:
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "universe.json").write_text(json.dumps({"as_of": "2024-01-01", "tickers": ["AAPL"]}), encoding="utf-8")
    (bundle / "pm.json").write_text("[]", encoding="utf-8")
    manifest = bundle / "manifest.json"
    pm_path = bundle / "pm.json"
    manifest.write_text(
        json.dumps(
            {
                "universe_file": "universe.json",
                "pm_historical_file": "pm.json",
                "start_date": "2025-11-01",
                "end_date": "2026-12-24",
                "pm_sha256": __import__("hashlib").sha256(pm_path.read_bytes()).hexdigest(),
            }
        ),
        encoding="utf-8",
    )
    seen: dict = {}

    def fake_run(**kwargs):
        seen.update(kwargs)
        return {
            "run_at": "x", "start_date": kwargs["start_date"], "end_date": kwargs["end_date"], "passed": True,
            "gate_failures": [],
            "gate_config": dict.fromkeys(["min_history_coverage_pct", "min_history_bars", "min_pm_coverage_pct", "fail_on_silent_fallback", "max_fallback_unknown_count"]),
            "history_coverage": {"covered_symbols": 1, "symbols_total": 1, "coverage_pct": 100.0},
            "pm_coverage": {"matched_points": 1, "points_total": 1, "coverage_pct": 100.0, "exclusion_reasons": {}},
            "fallback_accounting": {"provider_counts": {}, "unknown_provider_count": 0, "missing_fallback_reason_count": 0, "silent_fallback_count": 0},
        }  # fmt: skip

    monkeypatch.setattr(vdi, "DEFAULT_INPUT_MANIFEST", manifest)
    monkeypatch.setattr(vdi, "run_validation", fake_run)
    code, report = _run_main(
        monkeypatch,
        tmp_path,
        ["--implicit-window", "--allow-skip"],
    )
    assert seen["start_date"] == "2025-11-01" and seen["end_date"] == "2026-12-24"
    assert report["input_source"]["kind"] == "recovered_bundle"
    assert report["input_source"]["anchored"] is True
    if code == 0:
        assert report["passed"] is True
    else:
        assert report["status"] == "stale"


def test_synthetic_pm_rows_are_detected(tmp_path) -> None:
    path = tmp_path / "pm.json"
    path.write_text(
        json.dumps([{"event_id": "synth_aapl_1"}, {"event_id": "polymarket_1"}, {"event_id": "x", "provider": "stub"}]),
        encoding="utf-8",
    )
    assert vdi.count_synthetic_pm_rows(path) == 2
