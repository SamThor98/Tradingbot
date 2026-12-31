"""Market terrain: matched sessions, fail-closed tenant scope, unknown vs zero."""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

from core.driver_study_sources import SECTOR_ETF_TICKERS, THEME_PROXY_TICKERS
from core.market_terrain import (
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    DISPLAY_SCALE_PP,
    MACRO_UNAVAILABLE_TICKERS,
    SCHEMA_ID,
    apply_market_terrain_scenario,
    build_market_terrain_payload,
    market_terrain_contract,
)

SRC = Path(__file__).resolve().parents[1] / "core" / "market_terrain.py"


def _write_bars(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(rows)
    if path.suffix.lower() == ".parquet":
        frame.to_parquet(path, index=False)
    else:
        frame.to_csv(path, index=False)


def _scope(compact_dir: Path) -> dict[str, str]:
    return {"compact_dir": str(compact_dir)}


def _weekdays(start: date, count: int) -> list[date]:
    out: list[date] = []
    cursor = start
    while len(out) < count:
        if cursor.weekday() < 5:
            out.append(cursor)
        cursor += timedelta(days=1)
    return out


def _bar(day: date, close: float, *, adjusted: float | None = None) -> dict[str, object]:
    return {
        "date": day.isoformat(),
        "open": close,
        "high": close,
        "low": close,
        "close": close,
        "volume": 10,
        "adjusted_close": close if adjusted is None else adjusted,
    }


def _seed_compact(
    root: Path,
    *,
    sessions: int = 25,
    skip_xle_date: date | None = None,
    short_xlc: bool = False,
    flat_xlp: bool = False,
    omit_xlre: bool = False,
    include_vix: bool = True,
    vix_skip: date | None = None,
) -> tuple[Path, list[date]]:
    compact = root / "compact"
    days = _weekdays(date(2026, 1, 2), sessions)
    spy_rows = [_bar(day, 100.0 + index) for index, day in enumerate(days)]
    _write_bars(compact / "eod_extra" / "SPY.parquet", spy_rows)
    if include_vix:
        vix_rows = []
        for index, day in enumerate(days):
            if vix_skip is not None and day == vix_skip:
                continue
            vix_rows.append(_bar(day, 15.0 + (index * 0.1)))
        _write_bars(compact / "eod_extra" / "VIX.parquet", vix_rows)
    for offset, ticker in enumerate(SECTOR_ETF_TICKERS):
        if ticker == "XLRE" and omit_xlre:
            continue
        rows = []
        use_days = days[-3:] if ticker == "XLC" and short_xlc else days
        for index, day in enumerate(use_days):
            if ticker == "XLE" and skip_xle_date is not None and day == skip_xle_date:
                continue
            if ticker == "XLP" and flat_xlp:
                close = 50.0
            else:
                close = 40.0 + offset + (index * (0.5 + offset * 0.05))
            rows.append(_bar(day, close))
        _write_bars(compact / "eod_extra" / f"{ticker}.parquet", rows)
    for ticker in THEME_PROXY_TICKERS:
        _write_bars(
            compact / "eod_extra" / f"{ticker}.parquet",
            [_bar(day, 30.0 + index * 0.2) for index, day in enumerate(days)],
        )
    return compact, days


def test_contract_documents_pure_json_signature() -> None:
    contract = market_terrain_contract()
    assert contract["schema_id"] == SCHEMA_ID
    assert contract["audience_default"] == AUDIENCE_TENANT
    assert contract["fail_closed_without_scope"] is True
    assert contract["horizons"] == [1, 5, 20]
    assert contract["complete_universe"] is False
    assert contract["causal_importance"] is False
    assert contract["forecast"] is False
    assert "XLE" in contract["sector_etfs"]
    assert "USO" in contract["macro_unavailable"]


def test_tenant_default_fail_closed_and_does_not_read_files(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("tenant default must not read cached bars")

    monkeypatch.setattr(pd, "read_parquet", _boom)
    monkeypatch.setattr(pd, "read_csv", _boom)
    payload = build_market_terrain_payload("2026-12-29")
    assert payload["status"] == "unavailable"
    assert payload["authorized"] is False
    assert payload["authorization"] == "not_authorized"
    assert payload["reason"] == "tenant_scope_required"
    assert payload["sectors"] == []
    assert payload["counts"] is None
    blob = json.dumps(payload)
    assert "TradingBot" not in blob
    assert "eodhd" not in blob
    operator = build_market_terrain_payload("2026-12-29", audience=AUDIENCE_OPERATOR)
    assert operator["reason"] == "data_scope_required"
    assert operator["authorized"] is False


def test_strict_as_of_rejects_trailing_junk(tmp_path: Path) -> None:
    compact, days = _seed_compact(tmp_path)
    payload = build_market_terrain_payload(
        "2026-02-06 extra",
        _scope(compact),
        audience=AUDIENCE_OPERATOR,
        horizon=1,
    )
    assert payload["status"] == "invalid"
    assert payload["reason"] == "invalid_as_of"
    ok = build_market_terrain_payload(
        days[-1].isoformat() + "T21:00:00Z",
        _scope(compact),
        audience=AUDIENCE_TENANT,
        horizon=1,
    )
    assert ok["as_of"] == days[-1].isoformat()
    assert ok["status"] in {"ok", "partial"}


def test_invalid_horizon_and_audience(tmp_path: Path) -> None:
    compact, days = _seed_compact(tmp_path)
    bad_horizon = build_market_terrain_payload(
        days[-1].isoformat(),
        _scope(compact),
        audience=AUDIENCE_OPERATOR,
        horizon=10,
    )
    assert bad_horizon["status"] == "invalid"
    assert bad_horizon["reason"] == "invalid_horizon"
    bad_audience = build_market_terrain_payload(
        days[-1].isoformat(),
        _scope(compact),
        audience="public",
        horizon=1,
    )
    assert bad_audience["status"] == "invalid"
    assert bad_audience["reason"] == "invalid_audience"


def test_matched_session_returns_and_relative_pp(tmp_path: Path) -> None:
    compact, days = _seed_compact(tmp_path, sessions=25)
    as_of = days[-1].isoformat()
    payload = build_market_terrain_payload(
        as_of,
        _scope(compact),
        audience=AUDIENCE_OPERATOR,
        horizon=5,
        selected="XLE",
    )
    assert payload["schema_id"] == SCHEMA_ID
    assert payload["kind"] == "measured"
    assert payload["hypothetical"] is False
    assert payload["forecast"] is False
    assert payload["alpha_claim"] is False
    assert payload["trade_recommendation"] is False
    assert payload["complete_universe"] is False
    assert payload["etf_proxy"] is True
    assert payload["subsector_coverage"] is False
    assert payload["causal_importance"] is False
    assert payload["price_only"] is True
    assert payload["price_basis"] == "split_adjusted_close"
    assert payload["view"] == "long_view"
    assert payload["window"]["n_dates"] == 6
    assert payload["window"]["dates"] == [day.isoformat() for day in days[-6:]]
    spy_start = 100.0 + (len(days) - 6)
    spy_end = 100.0 + (len(days) - 1)
    spy_ret = ((spy_end / spy_start) - 1.0) * 100.0
    assert payload["market"]["return_pct"] == pytest.approx(spy_ret)
    xle = next(row for row in payload["sectors"] if row["ticker"] == "XLE")
    assert xle["n_matched_dates"] == 6
    assert xle["return_pct"] is not None
    assert xle["spy_return_pct"] == pytest.approx(spy_ret)
    assert xle["vs_spy_pp"] == pytest.approx(xle["return_pct"] - spy_ret)
    assert xle["not_entire_sector"] is True
    assert "ETF" in xle["label"]
    assert payload["display"]["scale_pp"] == DISPLAY_SCALE_PP[5]
    assert payload["display"]["fitted_to_sample"] is False
    assert payload["display"]["altitude_is_importance"] is False
    assert payload["selected"]["ticker"] == "XLE"
    assert payload["selected"]["window_start"] == days[-6].isoformat()
    blob = json.dumps(payload)
    assert str(compact) not in blob
    assert payload["abspath_omitted"] is True
    assert payload["market"]["provenance"]["abspath_omitted"] is True
    assert payload["scenario"] is None


def test_missing_session_is_not_spliced(tmp_path: Path) -> None:
    days = _weekdays(date(2026, 1, 2), 25)
    skip = days[-3]
    compact, days = _seed_compact(tmp_path, sessions=25, skip_xle_date=skip)
    payload = build_market_terrain_payload(
        days[-1].isoformat(),
        _scope(compact),
        audience=AUDIENCE_OPERATOR,
        horizon=5,
    )
    xle = next(row for row in payload["sectors"] if row["ticker"] == "XLE")
    assert xle["return_pct"] is None
    assert xle["vs_spy_pp"] is None
    assert xle["reason"] == "missing_matched_session"
    assert xle["spliced"] is False
    assert xle["forward_fill"] is False
    assert skip.isoformat() in xle["gaps"]["missing_window_dates"]
    xlf = next(row for row in payload["sectors"] if row["ticker"] == "XLF")
    assert xlf["return_pct"] is not None
    assert payload["status"] == "partial"


def test_incomplete_history_stays_unknown(tmp_path: Path) -> None:
    compact, days = _seed_compact(tmp_path, sessions=25, short_xlc=True)
    payload = build_market_terrain_payload(
        days[-1].isoformat(),
        _scope(compact),
        audience=AUDIENCE_OPERATOR,
        horizon=20,
    )
    xlc = next(row for row in payload["sectors"] if row["ticker"] == "XLC")
    assert xlc["return_pct"] is None
    assert xlc["vs_spy_pp"] is None
    assert xlc["reason"] == "missing_matched_session"
    assert payload["counts"]["sector_unknown"] >= 1
    one = build_market_terrain_payload(
        days[-1].isoformat(),
        _scope(compact),
        audience=AUDIENCE_OPERATOR,
        horizon=1,
    )
    xlc_one = next(row for row in one["sectors"] if row["ticker"] == "XLC")
    assert xlc_one["return_pct"] is not None


def test_zero_return_is_flat_not_unknown(tmp_path: Path) -> None:
    compact, days = _seed_compact(tmp_path, sessions=25, flat_xlp=True, omit_xlre=True)
    payload = build_market_terrain_payload(
        days[-1].isoformat(),
        _scope(compact),
        audience=AUDIENCE_OPERATOR,
        horizon=1,
    )
    xlp = next(row for row in payload["sectors"] if row["ticker"] == "XLP")
    xlre = next(row for row in payload["sectors"] if row["ticker"] == "XLRE")
    assert xlp["return_pct"] == 0.0
    assert xlp["return_pct"] is not None
    assert xlre["return_pct"] is None
    assert payload["breadth"]["flat"] >= 1
    assert payload["breadth"]["unknown"] >= 1
    assert payload["breadth"]["measured"] == payload["breadth"]["universe"] - payload["breadth"]["unknown"]
    assert payload["dispersion"]["unknown"] >= 1
    measured = [row["vs_spy_pp"] for row in payload["sectors"] if row["vs_spy_pp"] is not None]
    assert payload["dispersion"]["n"] == len(measured)
    assert payload["leaders"]
    assert payload["laggards"]
    assert all(item["vs_spy_pp"] is not None for item in payload["leaders"])


def test_source_basis_is_close_price_only(tmp_path: Path) -> None:
    compact, days = _seed_compact(tmp_path, sessions=8)
    payload = build_market_terrain_payload(
        days[-1].isoformat(),
        _scope(compact),
        audience=AUDIENCE_OPERATOR,
        horizon=1,
    )
    assert payload["price_field"] == "close"
    assert payload["price_only"] is True
    for row in payload["sectors"]:
        if row["status"] == "ok":
            assert row["price_field"] == "close"
            assert row["price_only"] is True
            assert row["price_basis"] == "split_adjusted_close"


def test_macro_vix_and_explicit_unavailable_without_substitution(tmp_path: Path) -> None:
    compact, days = _seed_compact(tmp_path, sessions=8, include_vix=True)
    payload = build_market_terrain_payload(
        days[-1].isoformat(),
        _scope(compact),
        audience=AUDIENCE_OPERATOR,
        horizon=1,
    )
    macro = payload["macro"]
    assert macro["causal_claim"] is False
    assert macro["spy"]["return_pct"] is not None
    assert macro["vix"]["status"] == "ok"
    assert macro["vix"]["level"] is not None
    assert macro["vix"]["level_change"] is not None
    missing = {row["ticker"]: row for row in macro["unavailable"]}
    for ticker in MACRO_UNAVAILABLE_TICKERS:
        assert ticker in missing
        assert missing[ticker]["status"] == "unavailable"
        assert missing[ticker]["substituted"] is False
        assert missing[ticker]["proxy_used"] is None
        assert missing[ticker]["fetched"] is False
        assert missing[ticker]["return_pct"] is None
    assert "USO" in macro["missing_macro_data"]
    assert "XLE is not used as an oil substitute" in missing["USO"]["note"]
    blob = json.dumps(payload)
    assert "wti_physical_spot" not in blob or "not" in missing["USO"]["note"].lower()


def test_vix_gap_is_unknown_not_filled(tmp_path: Path) -> None:
    days = _weekdays(date(2026, 1, 2), 8)
    compact, days = _seed_compact(tmp_path, sessions=8, include_vix=True, vix_skip=days[-1])
    payload = build_market_terrain_payload(
        days[-1].isoformat(),
        _scope(compact),
        audience=AUDIENCE_OPERATOR,
        horizon=1,
    )
    assert payload["macro"]["vix"]["level"] is None
    assert payload["macro"]["vix"]["level_change"] is None
    assert payload["macro"]["vix"]["reason"] == "missing_matched_session"


def test_theme_rows_are_optional_and_labeled(tmp_path: Path) -> None:
    compact, days = _seed_compact(tmp_path, sessions=8)
    with_themes = build_market_terrain_payload(
        days[-1].isoformat(),
        _scope(compact),
        audience=AUDIENCE_OPERATOR,
        horizon=1,
        include_themes=True,
    )
    without = build_market_terrain_payload(
        days[-1].isoformat(),
        _scope(compact),
        audience=AUDIENCE_OPERATOR,
        horizon=1,
        include_themes=False,
    )
    assert len(with_themes["themes"]) == len(THEME_PROXY_TICKERS)
    assert without["themes"] == []
    smh = next(row for row in with_themes["themes"] if row["ticker"] == "SMH")
    assert smh["role"] == "theme_etf"
    assert smh["not_entire_sector"] is True
    assert smh["subsector"] is False


def test_scenario_is_hypothetical_and_keeps_unspecified_unknown() -> None:
    scenario = apply_market_terrain_scenario(
        market_shock_pct=1.0,
        residual_shocks={"XLE": 0.5, "XLF": 0.0},
        tickers=["XLE", "XLF", "XLK", "WTI"],
    )
    assert scenario["kind"] == "hypothetical"
    assert scenario["measured"] is False
    assert scenario["forecast"] is False
    assert scenario["probability"] is None
    assert scenario["alpha_claim"] is False
    assert scenario["trade_recommendation"] is False
    by_ticker = {row["ticker"]: row for row in scenario["rows"]}
    assert by_ticker["XLE"]["hypothetical_return_pct"] == pytest.approx(1.5)
    assert by_ticker["XLF"]["residual_pp"] == 0.0
    assert by_ticker["XLF"]["hypothetical_return_pct"] == pytest.approx(1.0)
    assert by_ticker["XLK"]["hypothetical_return_pct"] is None
    assert by_ticker["XLK"]["reason"] == "residual_unspecified"
    assert by_ticker["WTI"]["status"] == "rejected"
    bad = apply_market_terrain_scenario(market_shock_pct="nope")
    assert bad["status"] == "invalid"
    assert bad["reason"] == "invalid_market_shock"


def test_module_does_not_import_network_config_or_secrets() -> None:
    text = SRC.read_text(encoding="utf-8")
    forbidden = (
        "import requests",
        "import urllib",
        "import socket",
        "import config",
        "from config",
        "load_dotenv",
        "schwab-py",
        "schwab.client",
        "http://",
        "https://",
    )
    lowered = text.lower()
    for token in forbidden:
        assert token not in lowered
    assert "Never fetches" in text


def test_bars_after_as_of_do_not_change_terrain(tmp_path: Path) -> None:
    clean, days = _seed_compact(tmp_path / "clean")
    planted, _ = _seed_compact(tmp_path / "planted")
    for path in (planted / "eod_extra").glob("*.parquet"):
        later = pd.DataFrame([_bar(days[-1] + timedelta(days=offset), 9999.0) for offset in (1, 2, 3)])
        pd.concat([pd.read_parquet(path), later], ignore_index=True).to_parquet(path, index=False)

    def _view(compact: Path) -> str:
        payload = build_market_terrain_payload(
            days[-1].isoformat(), _scope(compact), audience=AUDIENCE_OPERATOR, horizon=5, selected="XLE"
        )
        assert payload["market"]["return_pct"] is not None
        # The provenance hash identifies the whole file, so it is the one field allowed to differ.
        return re.sub(r'"sha256": "[0-9a-f]{64}"', '"sha256": ""', json.dumps(payload, sort_keys=True))

    assert _view(planted) == _view(clean)
