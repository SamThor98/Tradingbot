"""Offline watchlist/macro route integration. Direct routes, no HTTPX."""

from __future__ import annotations

import csv
import hashlib
import inspect
import json
import socket
import sys
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from core.research_macro_sources import REVIEWED_EVIDENCE_ROOT

SKILL_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SKILL_DIR.parent
OPERATOR = SKILL_DIR / "webapp" / "routes" / "research_desk.py"
TENANT = SKILL_DIR / "webapp" / "routes" / "tenant_research_desk.py"
COMPACT_DIR = REPO_ROOT / "data" / "eodhd" / "compact"
MACRO_DIR = REVIEWED_EVIDENCE_ROOT
AS_OF = "2026-12-29"
EXISTING_SIX_ROUTES = (
    "/api/research-desk/driver-studies",
    "/api/research-desk/industry-study",
    "/api/research-desk/foundations",
    "/api/research-desk/source-coverage",
    "/api/research-desk/market-terrain",
    "/api/research-desk/valuation-prefill",
)
PRIOR_THREE_ROUTES = (
    "/api/research-desk/industry-total-return-evidence",
    "/api/research-desk/data-repair-readiness",
    "/api/research-desk/prospective-readiness-audit",
)
NEW_ROUTES = (
    "/api/research-desk/watchlist-market-data",
    "/api/research-desk/macro-sources",
)
FRED_EXPECTED = {
    "DGS10": {
        "level": 5.04,
        "observation_date": "2026-12-28",
        "sha256": "015e86dde480d11c47e969556da4707e626f0f81b47e75a96b80008bc17b6531",
    },
    "DGS2": {
        "level": 4.85,
        "observation_date": "2026-12-28",
        "sha256": "821b8e86cb4a40ae6f56c2febf0936bd6d34ff76f518370389c21bf398cba2f7",
    },
    "DCOILWTICO": {
        "level": 86.64,
        "observation_date": "2026-12-22",
        "sha256": "1b4db0c0625f92c0de1962c032c6eb731e10eaf769d8448a936f136dbb9c77ff",
    },
    "DTWEXBGS": {
        "level": 125.3748,
        "observation_date": "2026-12-24",
        "sha256": "ad8ee2432a4d5b1c81def1b571d2d7707114e5469ac6ec082214f98d9067fff1",
    },
}


class _BlockedDotenv:
    def __getattr__(self, name: str) -> Any:
        raise RuntimeError(f"dotenv blocked: {name}")

    def load_dotenv(self, *_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("dotenv blocked")


def _block_network(*_args: Any, **_kwargs: Any) -> Any:
    raise RuntimeError("network blocked in offline watchlist/macro integration test")




def _user() -> Any:
    return SimpleNamespace(id="tenant-a", email="tenant-a@example.test", auth_provider="supabase")


def _assert_envelope(payload: dict[str, Any], *, audience: str, authorized: bool, authorization: str) -> None:
    assert payload["audience"] == audience
    assert payload["authorized"] is authorized
    assert payload["authorization"] == authorization
    assert payload["research_only"] is True
    assert payload["read_only"] is True
    assert payload["promotion"] is False
    assert payload["alpha_claim"] is False
    assert payload["profitability_claim"] is False
    assert payload.get("status") not in (None, "")


def _assert_no_secret_paths(blob: str) -> None:
    assert str(REPO_ROOT) not in blob
    assert str(SKILL_DIR) not in blob
    assert "D:\\TradingBot" not in blob
    assert "D:/TradingBot" not in blob
    assert ".env" not in blob
    assert "FINNHUB_API_KEY" not in blob
    assert "SCHWAB_APP_KEY" not in blob


def _independent_close(ticker: str, cutoff: str) -> tuple[float, str]:
    import pandas as pd

    parquet = COMPACT_DIR / "eod" / f"{ticker}.parquet"
    csv_path = COMPACT_DIR / "eod" / f"{ticker}.csv"
    extra_parquet = COMPACT_DIR / "eod_extra" / f"{ticker}.parquet"
    extra_csv = COMPACT_DIR / "eod_extra" / f"{ticker}.csv"
    path = next(candidate for candidate in (parquet, csv_path, extra_parquet, extra_csv) if candidate.is_file())
    if path.suffix.lower() == ".parquet":
        frame = pd.read_parquet(path)
        if "date" not in frame.columns and "Date" not in frame.columns:
            frame = frame.reset_index()
        date_col = "date" if "date" in frame.columns else "Date" if "Date" in frame.columns else frame.columns[0]
        close_col = "close" if "close" in frame.columns else "Close"
        rows = []
        for stamp_raw, close_raw in zip(frame[date_col].tolist(), frame[close_col].tolist(), strict=False):
            if isinstance(stamp_raw, datetime):
                stamp = stamp_raw.date().isoformat()
            elif isinstance(stamp_raw, date):
                stamp = stamp_raw.isoformat()
            else:
                stamp = str(stamp_raw)[:10]
            if stamp <= cutoff:
                rows.append((stamp, float(close_raw)))
    else:
        rows = []
        with path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                stamp = str(row.get("date") or row.get("Date") or "")[:10]
                close_raw = row.get("close") or row.get("Close")
                if stamp and stamp <= cutoff and close_raw not in (None, ""):
                    rows.append((stamp, float(close_raw)))
    rows.sort()
    last_date, last_close = rows[-1]
    return last_close, last_date


def _independent_fred(series_id: str, cutoff: str) -> tuple[float, str, str]:
    csv_path = MACRO_DIR / "csv" / f"{series_id}.csv"
    digest = hashlib.sha256(csv_path.read_bytes()).hexdigest()
    last: tuple[float, str] | None = None
    with csv_path.open(encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        assert header[0].lower() in {"observation_date", "date"}
        for row in reader:
            stamp = row[0].strip()
            raw = row[1].strip()
            if not stamp or stamp > cutoff or raw in {"", "."}:
                continue
            last = (float(raw), stamp)
    assert last is not None
    return last[0], last[1], digest



@pytest.fixture(autouse=True)
def _isolate_network_and_dotenv(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket.socket, "connect", _block_network)
    monkeypatch.setattr(socket, "create_connection", _block_network)
    monkeypatch.setitem(sys.modules, "dotenv", _BlockedDotenv())


@pytest.fixture
def compact_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Empty compact price cache in a temp repo root that the operator route trusts."""
    from webapp.routes import research_desk as operator

    root = tmp_path / "data" / "eodhd" / "compact"
    (root / "eod").mkdir(parents=True)
    monkeypatch.setattr(operator, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr("core.research_watchlist_market_data.TRUSTED_COMPACT_ROOT", root)
    return root


@pytest.fixture
def macro_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    from webapp.routes import research_desk as operator

    root = tmp_path / "macro"
    root.mkdir()
    monkeypatch.setattr(operator, "_MACRO_EVIDENCE_DIR", root)
    return root


def test_existing_six_and_three_routes_remain_registered() -> None:
    operator = OPERATOR.read_text(encoding="utf-8")
    tenant = TENANT.read_text(encoding="utf-8")
    for route in EXISTING_SIX_ROUTES + PRIOR_THREE_ROUTES + NEW_ROUTES:
        assert f'@router.get("{route}"' in operator
        assert f'@router.get("{route}"' in tenant
    assert "def research_driver_studies(" in operator
    assert "def research_industry_total_return_evidence(" in operator
    assert "def research_watchlist_market_data(" in operator
    assert "def research_macro_sources(" in operator


def test_operator_new_routes_are_authenticated_and_query_bounded() -> None:
    from webapp.routes import research_desk as operator

    source = OPERATOR.read_text(encoding="utf-8")
    assert "dependencies=[Depends(_require_api_key_if_set)]" in source
    watch = inspect.signature(operator.research_watchlist_market_data).parameters
    macro = inspect.signature(operator.research_macro_sources).parameters
    assert set(watch) == {"tickers", "as_of"}
    assert set(macro) == {"as_of"}
    for name in ("path", "dir", "file", "evidence_scope", "notes", "holdings", "body"):
        assert name not in watch
        assert name not in macro
    watch_block = source.split("def research_watchlist_market_data")[1].split("@router.")[0]
    macro_block = source.split("def research_macro_sources")[1].split("@router.")[0]
    assert "notes_view" not in watch_block
    assert "_holding_tickers" not in watch_block
    assert "save_note" not in watch_block
    assert "Query(" in source.split('@router.get("/api/research-desk/watchlist-market-data"')[1][:240]
    assert "Query(" in source.split('@router.get("/api/research-desk/macro-sources"')[1][:240]
    assert "operator_watchlist_compact_scope()" in watch_block
    assert "operator_macro_evidence_scope()" in macro_block
    assert "path:" not in watch_block
    assert "path:" not in macro_block


def test_operator_evidence_roots_match_core_trusted_roots() -> None:
    from core.research_watchlist_market_data import TRUSTED_COMPACT_ROOT
    from webapp.routes import research_desk as operator

    assert (operator._REPO_ROOT / operator._WATCHLIST_COMPACT_RELATIVE).resolve() == TRUSTED_COMPACT_ROOT
    assert TRUSTED_COMPACT_ROOT == COMPACT_DIR.resolve()
    assert operator._MACRO_EVIDENCE_DIR == MACRO_DIR


def test_operator_watchlist_scope_is_verified_compact_root(compact_root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp.routes import research_desk as operator

    assert operator.operator_watchlist_compact_scope() == {"compact_dir": str(compact_root.resolve())}
    monkeypatch.setattr("core.research_watchlist_market_data.TRUSTED_COMPACT_ROOT", compact_root / "eod")
    assert operator.operator_watchlist_compact_scope() == {}


def test_operator_macro_scope_is_fixed_isolated_dir(macro_root: Path) -> None:
    from webapp.routes import research_desk as operator

    assert operator.operator_macro_evidence_scope() == {"evidence_dir": str(macro_root.resolve())}
    macro_root.rmdir()
    assert operator.operator_macro_evidence_scope() == {}


@pytest.mark.skipif(not COMPACT_DIR.is_dir(), reason="operator compact price cache is absent")
def test_operator_watchlist_matches_independent_aapl_nvda_cvx_closes() -> None:
    from core.research_watchlist_market_data import assemble_watchlist_market_data
    from webapp.routes import research_desk as operator

    out = operator.research_watchlist_market_data(tickers="AAPL,NVDA,CVX", as_of=AS_OF)
    assert out.ok is True
    payload = out.data or {}
    dumped = json.dumps(payload)
    scope = operator.operator_watchlist_compact_scope()
    direct = assemble_watchlist_market_data(["AAPL", "NVDA", "CVX"], AS_OF, scope, audience="operator")
    _assert_envelope(payload, audience="operator", authorized=True, authorization="operator")
    assert payload["schema_id"] == "research_watchlist_market_data_v1"
    assert payload["as_of"] == AS_OF
    assert payload["tickers"] == ["AAPL", "NVDA", "CVX"]
    assert [row["ticker"] for row in payload["rows"]] == ["AAPL", "NVDA", "CVX"]
    expected = {
        "AAPL": (343.40, "2026-12-29"),
        "NVDA": (140.11, "2026-12-29"),
        "CVX": (215.13, "2026-12-29"),
    }
    for row in payload["rows"]:
        close, close_date = _independent_close(row["ticker"], AS_OF)
        assert close == expected[row["ticker"]][0]
        assert close_date == expected[row["ticker"]][1]
        assert row["close"] == close
        assert row["close_date"] == close_date
        assert row["missing"] is False
        assert row["stale"] is False
        assert row["price_basis"] == "split_adjusted_close"
        direct_row = next(item for item in direct["rows"] if item["ticker"] == row["ticker"])
        assert row["close"] == direct_row["close"]
        assert row["provenance"]["sha256"] == direct_row["provenance"]["sha256"]
        assert row["provenance"]["relpath"] == f"eod/{row['ticker']}.parquet"
    _assert_no_secret_paths(dumped)
    assert "note" not in dumped.lower() or "notes stay separate" in dumped.lower()


@pytest.mark.usefixtures("compact_root")
def test_operator_watchlist_normalizes_dedupes_and_preserves_order() -> None:
    from webapp.routes import research_desk as operator

    out = operator.research_watchlist_market_data(tickers="nvda, AAPL, NVDA, cvx", as_of=AS_OF)
    payload = out.data or {}
    assert payload["tickers"] == ["NVDA", "AAPL", "CVX"]
    assert [row["ticker"] for row in payload["rows"]] == ["NVDA", "AAPL", "CVX"]
    assert payload["as_of"] == AS_OF


@pytest.mark.usefixtures("compact_root")
def test_operator_watchlist_invalid_cutoff_cap_and_ticker_fail_closed() -> None:
    from webapp.routes import research_desk as operator

    bad_cutoff = operator.research_watchlist_market_data(tickers="AAPL", as_of="2026-12-29T00:00:00")
    assert bad_cutoff.ok is True
    bad_payload = bad_cutoff.data or {}
    assert bad_payload["status"] == "invalid"
    assert bad_payload["reason"] == "invalid_as_of"
    assert bad_payload["rows"] == []
    too_many = ",".join(f"T{idx:02d}" for idx in range(25))
    cap_out = operator.research_watchlist_market_data(tickers=too_many, as_of=AS_OF)
    cap_payload = cap_out.data or {}
    assert cap_payload["status"] == "rejected"
    assert cap_payload["reason"] == "ticker_cap_exceeded"
    assert cap_payload["rows"] == []
    bad_ticker = operator.research_watchlist_market_data(tickers="AAPL,../NVDA", as_of=AS_OF)
    bad_ticker_payload = bad_ticker.data or {}
    assert bad_ticker_payload["status"] == "rejected"
    assert bad_ticker_payload["reason"] == "invalid_ticker"
    missing = operator.research_watchlist_market_data(tickers="ZZZZ,BRK.B", as_of=AS_OF)
    missing_payload = missing.data or {}
    assert missing_payload["as_of"] == AS_OF
    assert missing_payload["tickers"] == ["ZZZZ", "BRK.B"]
    assert all(row["close"] is None and row["missing"] is True for row in missing_payload["rows"])
    assert all(row["reason"] == "price_file_missing" for row in missing_payload["rows"])


def test_operator_watchlist_missing_compact_fail_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp.routes import research_desk as operator

    monkeypatch.setattr(operator, "operator_watchlist_compact_scope", lambda: {})
    out = operator.research_watchlist_market_data(tickers="AAPL,NVDA", as_of=AS_OF)
    assert out.ok is True
    payload = out.data or {}
    _assert_envelope(payload, audience="operator", authorized=False, authorization="not_authorized")
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "compact_dir_unverified"
    assert payload["rows"] == []


def test_tenant_watchlist_fail_closed_before_scope_reads(monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp.routes import tenant_research_desk as tenant

    def _boom() -> dict[str, str]:
        raise AssertionError("tenant must not read operator compact scope")

    monkeypatch.setattr("webapp.routes.research_desk.operator_watchlist_compact_scope", _boom)
    out = tenant.tenant_research_watchlist_market_data(
        tickers="AAPL,NVDA,CVX",
        as_of=AS_OF,
        user=cast(Any, _user()),
    )
    assert out.ok is True
    payload = out.data or {}
    blob = json.dumps(payload)
    _assert_envelope(payload, audience="tenant", authorized=False, authorization="not_authorized")
    assert payload["reason"] == "tenant_local_reads_forbidden"
    assert payload["rows"] == []
    assert payload["tickers"] == []
    _assert_no_secret_paths(blob)
    assert "343.40" not in blob
    tenant_src = TENANT.read_text(encoding="utf-8")
    tenant_block = tenant_src.split("def tenant_research_watchlist_market_data")[1]
    assert "operator_watchlist_compact_scope" not in tenant_block
    helper = tenant_src.split("def _tenant_watchlist_unavailable_payload")[1].split("def _tenant_macro")[0]
    assert "operator_watchlist_compact_scope" not in helper
    assert 'audience="tenant"' in helper
    assert "None" in helper


@pytest.mark.skipif(not MACRO_DIR.is_dir(), reason="isolated FRED evidence directory is not present")
def test_operator_macro_matches_independent_fred_prints_and_receipts() -> None:
    from core.research_macro_sources import REVIEWED_CLOCK, build_research_macro_sources
    from webapp.routes import research_desk as operator

    out = operator.research_macro_sources(as_of=AS_OF)
    assert out.ok is True
    payload = out.data or {}
    dumped = json.dumps(payload)
    scope = operator.operator_macro_evidence_scope()
    direct = build_research_macro_sources(AS_OF, scope, audience="operator")
    _assert_envelope(payload, audience="operator", authorized=True, authorization="operator")
    assert payload["schema_id"] == "research_macro_sources_v1"
    assert payload["as_of"] == AS_OF
    assert payload["vintage"] == "latest_vintage_non_pit"
    assert payload["retrieved_at"] == REVIEWED_CLOCK
    assert payload["fetches"] is False
    caveats = " ".join(payload.get("caveats") or [])
    assert "latest-vintage" in caveats.lower() or "latest vintage" in caveats.lower()
    assert "point-in-time" in caveats.lower()
    series = {row["id"]: row for row in payload["series"]}
    assert set(series) == set(FRED_EXPECTED)
    for series_id, expected in FRED_EXPECTED.items():
        level, observation, digest = _independent_fred(series_id, AS_OF)
        assert level == expected["level"]
        assert observation == expected["observation_date"]
        assert digest == expected["sha256"]
        row = series[series_id]
        assert row["level"] == level
        assert row["observation_date"] == observation
        assert row["sha256"] == digest
        assert row["stale"] is True
        assert row["provenance"]["sha256"] == digest
        assert row["csv_url"].startswith("https://fred.stlouisfed.org/")
        direct_row = next(item for item in direct["series"] if item["id"] == series_id)
        assert row["level"] == direct_row["level"]
        assert row["observation_date"] == direct_row["observation_date"]
    _assert_no_secret_paths(dumped)


@pytest.mark.usefixtures("macro_root")
def test_operator_macro_invalid_cutoff_and_missing_scope_fail_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp.routes import research_desk as operator

    bad = operator.research_macro_sources(as_of="2026-12-29Z")
    assert bad.ok is True
    bad_payload = bad.data or {}
    assert bad_payload["status"] == "invalid"
    assert bad_payload["reason"] == "invalid_as_of"
    assert bad_payload["series"] == []
    monkeypatch.setattr(operator, "operator_macro_evidence_scope", lambda: {})
    missing = operator.research_macro_sources(as_of=AS_OF)
    missing_payload = missing.data or {}
    _assert_envelope(missing_payload, audience="operator", authorized=False, authorization="not_authorized")
    assert missing_payload["status"] == "unavailable"
    assert missing_payload["reason"] == "evidence_dir_unverified"
    assert missing_payload["series"] == []


def test_tenant_macro_fail_closed_before_scope_reads(monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp.routes import tenant_research_desk as tenant

    def _boom() -> dict[str, str]:
        raise AssertionError("tenant must not read operator FRED evidence scope")

    monkeypatch.setattr("webapp.routes.research_desk.operator_macro_evidence_scope", _boom)
    out = tenant.tenant_research_macro_sources(as_of=AS_OF, user=cast(Any, _user()))
    assert out.ok is True
    payload = out.data or {}
    blob = json.dumps(payload)
    _assert_envelope(payload, audience="tenant", authorized=False, authorization="not_authorized")
    assert payload["reason"] == "tenant_local_reads_forbidden"
    assert payload["series"] == []
    _assert_no_secret_paths(blob)
    assert "5.04" not in blob
    tenant_src = TENANT.read_text(encoding="utf-8")
    helper = tenant_src.split("def _tenant_macro_unavailable_payload")[1].split("@router.get")[0]
    assert "operator_macro_evidence_scope" not in helper
    assert 'audience="tenant"' in helper


def test_owned_route_sources_stay_offline_and_do_not_import_live_main() -> None:
    operator = OPERATOR.read_text(encoding="utf-8")
    tenant = TENANT.read_text(encoding="utf-8")
    added_operator = operator.split("def research_watchlist_market_data")[0]
    added_operator = operator.split("def operator_watchlist_compact_scope")[1]
    added_tenant = tenant.split("def _tenant_watchlist_unavailable_payload")[1]
    for blob in (operator, tenant):
        assert "load_dotenv" not in blob
    for blob in (added_operator, added_tenant):
        assert "DualSchwabAuth" not in blob
        assert "requests." not in blob
        assert "webapp.main" not in blob
        assert "from webapp import main" not in blob
        assert "127.0.0.1:8182" not in blob
        assert "127.0.0.1:8183" not in blob
        assert "place_order" not in blob
        assert "urlopen" not in blob
        assert "fredgraph" not in blob
    assert 'audience="operator"' in added_operator
    assert 'audience="tenant"' in added_tenant
    assert "operator_watchlist_compact_scope" not in added_tenant
    assert "operator_macro_evidence_scope" not in added_tenant
