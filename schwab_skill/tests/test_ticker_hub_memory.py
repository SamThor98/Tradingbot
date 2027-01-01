"""13F dashboard reads and ticker-hub caching use bounded memory."""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from core.secdata import institutions
from core.secdata.settings import cache_dir
from webapp import ticker_hub_service as hub

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "secdata"


@pytest.fixture
def loaded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    cache = tmp_path / "secdata"
    cache.mkdir()
    monkeypatch.setenv("SECDATA_CACHE_DIR", str(cache))
    monkeypatch.setenv("SECDATA_OFFLINE", "1")
    for dataset_id, folder in (("prior", "13f_prior"), ("latest", "13f_latest")):
        tables = {
            name: (FIXTURES / folder / name).read_text(encoding="utf-8")
            for name in ("SUBMISSION.tsv", "COVERPAGE.tsv", "INFOTABLE.tsv")
        }
        institutions.ingest_13f_tables(dataset_id, tables, tmp_path)
    return tmp_path


@pytest.mark.parametrize(
    "mapping",
    [
        {"cusip": "000000001", "title": "ACME CORP"},
        {"cusip": "", "title": "ACME CORP"},
        {"cusip": "999999999", "title": ""},
    ],
)
def test_indexed_holdings_match_streaming_fallback(loaded: Path, monkeypatch: pytest.MonkeyPatch, mapping):
    expected = {
        period: institutions.holders_for_symbol("ACME", mapping, period, loaded, None)
        for period in ("2025-12-31", "2025-09-30")
    }
    monkeypatch.setattr(
        institutions, "_iter_tsv", lambda path: (_ for _ in ()).throw(AssertionError("index should be reused"))
    )
    for period, rows in expected.items():
        assert institutions.holders_for_symbol("ACME", mapping, period, loaded, None) == rows


def test_index_refreshes_when_table_changes_and_falls_back(loaded: Path, monkeypatch: pytest.MonkeyPatch):
    path = cache_dir(loaded) / "13f" / "latest" / "INFOTABLE.tsv"
    assert len(list(institutions._lookup_info_rows(path, cusip="000000001"))) == 3
    with path.open("a", encoding="utf-8") as handle:
        handle.write("0000000009-26-000900\t9\tACME CORP\tCOM\t000000001\t10\t100\tSH\t\n")
    assert len(list(institutions._lookup_info_rows(path, cusip="000000001"))) == 4

    def unavailable(_path):
        raise OSError("read-only")

    monkeypatch.setattr(institutions, "_ensure_info_index", unavailable)
    assert len(list(institutions._lookup_info_rows(path, cusip="000000001"))) == 4


def test_ticker_hub_cache_evicts_expired_and_oldest(monkeypatch: pytest.MonkeyPatch):
    hub.clear_ticker_hub_cache()
    try:
        now = time.monotonic()
        hub._store_ticker_hub("expired", now - hub.CACHE_TTL_SEC - 1, {})
        for i in range(hub.CACHE_MAX_ENTRIES + 5):
            hub._store_ticker_hub(f"T{i}", now, {"i": i})
        assert "expired" not in hub._CACHE
        assert len(hub._CACHE) == hub.CACHE_MAX_ENTRIES
        assert "T0" not in hub._CACHE
    finally:
        hub.clear_ticker_hub_cache()


def test_concurrent_ticker_hub_requests_share_cache(monkeypatch: pytest.MonkeyPatch):
    hub.clear_ticker_hub_cache()
    calls = []
    lock = threading.Lock()

    def fake(symbol, *, as_of=None, fixture_dir=None, use_cache=True):
        key = f"{symbol}|{hub.normalize_as_of(as_of)}|"
        cached = hub._CACHE.get(key)
        if cached:
            return cached[1]
        with lock:
            calls.append(symbol)
        time.sleep(0.05)
        payload = {"ticker": symbol}
        hub._store_ticker_hub(key, time.monotonic(), payload)
        return payload

    monkeypatch.setattr(hub, "_build_ticker_hub", fake)
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: hub.build_ticker_hub("ETON"), range(4)))
        assert results == [{"ticker": "ETON"}] * 4
        assert calls == ["ETON"]
        assert hub._BUILD_LOCKS == {}
    finally:
        hub.clear_ticker_hub_cache()
