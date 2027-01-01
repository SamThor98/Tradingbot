"""Ticker hub API: fixture bars, isolated sections, fail-closed empty states."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from webapp.ticker_hub_service import (
    SECTION_ORDER,
    _frame_rows,
    _journal_entry_as_of,
    _like_literal,
    _note_visible_as_of,
    build_ticker_hub,
    classify_catalyst_tier,
    clear_ticker_hub_cache,
    load_price_action,
    normalize_as_of,
    normalize_ticker,
)

SKILL = Path(__file__).resolve().parents[1]
FIXTURE_DIR = SKILL / "tests" / "fixtures" / "filing_intel"
AS_OF = "2026-12-29"


def test_normalize_ticker_accepts_plain_symbols() -> None:
    assert normalize_ticker("plab") == "PLAB"
    assert normalize_ticker("BRK.B") == "BRK.B"
    assert normalize_ticker("123") == ""
    assert normalize_ticker("TOO_LONG_TICKER") == ""


def test_price_action_from_fixture_bars() -> None:
    section = load_price_action("PLAB", AS_OF, fixture_dir=FIXTURE_DIR)
    assert section["id"] == "price_action"
    assert section["status"] in {"ok", "partial"}
    assert section["as_of"]
    assert section["source"] == "fixture"
    assert section["why"]
    data = section["data"]
    assert data["last_close"] is not None
    assert data["sma50"] is not None
    assert data["levels"]["high_20d"] is not None
    assert len(data["bars"]) >= 50


def test_missing_fixture_fails_closed() -> None:
    section = load_price_action("ZZZZ", AS_OF, fixture_dir=FIXTURE_DIR)
    assert section["status"] == "no_data"
    assert section["message"] == "No data yet"
    assert section["data"] is None


def test_hub_payload_has_every_section_and_is_read_only() -> None:
    clear_ticker_hub_cache()
    payload = build_ticker_hub("PLAB", as_of=AS_OF, fixture_dir=FIXTURE_DIR, use_cache=False)
    assert payload["schema_id"] == "ticker_hub_v1"
    assert payload["ticker"] == "PLAB"
    assert payload["read_only"] is True
    assert payload["places_order"] is False
    assert payload["section_order"] == list(SECTION_ORDER)
    assert set(payload["sections"]) == set(SECTION_ORDER)
    for required in (
        "institutions",
        "short_interest",
        "earnings",
        "sic_profile",
        "synapses",
        "insiders",
        "xbrl_inflection",
    ):
        assert required in SECTION_ORDER
    for section_id in SECTION_ORDER:
        section = payload["sections"][section_id]
        assert section["id"] == section_id
        assert section["why"]
        assert section["status"] in {"ok", "partial", "no_data"}
        if section["status"] == "no_data":
            assert section["message"]
            assert section["data"] is None
    price = payload["sections"]["price_action"]
    assert price["status"] in {"ok", "partial"}
    assert price["as_of"]
    pillars = payload["sections"]["four_pillar_brief"]
    assert pillars["status"] in {"ok", "partial", "no_data"}


def test_one_section_failure_does_not_break_the_hub(monkeypatch) -> None:
    from webapp import ticker_hub_service as svc

    def boom(*_args, **_kwargs):
        raise RuntimeError("journal store unavailable")

    monkeypatch.setattr(svc, "load_journal", boom)
    payload = svc.build_ticker_hub("PLAB", as_of=AS_OF, fixture_dir=FIXTURE_DIR, use_cache=False)
    assert payload["sections"]["journal"]["status"] == "no_data"
    assert payload["sections"]["journal"]["message"] == "This stream could not be loaded."
    assert payload["sections"]["price_action"]["status"] in {"ok", "partial"}
    assert payload["completeness"]["total"] == len(SECTION_ORDER)


def test_catalyst_tier_keywords() -> None:
    assert classify_catalyst_tier("PDUFA date set")["tier"] == 1
    assert classify_catalyst_tier("Q4 earnings and guidance")["tier"] == 2
    assert classify_catalyst_tier("Investor day presentation")["tier"] == 3
    assert classify_catalyst_tier("Analyst price target change")["tier"] == 4


def test_catalyst_keyword_boundaries_and_phase_23() -> None:
    assert classify_catalyst_tier("Phase 30 readout")["tier"] is None
    assert classify_catalyst_tier("Phase III start")["tier"] == 1
    assert classify_catalyst_tier("Phase II start")["tier"] == 2
    assert classify_catalyst_tier("Phase 2/3 readout")["tier"] == 1
    assert classify_catalyst_tier("Management conference call scheduled")["tier"] is None
    assert classify_catalyst_tier("product upgrade cycle")["tier"] is None
    assert classify_catalyst_tier("Analyst rating change: upgrade")["tier"] == 4


def test_price_action_chart_series_covers_sma200() -> None:
    section = load_price_action("PLAB", AS_OF, fixture_dir=FIXTURE_DIR)
    data = section["data"]
    assert data["bar_count"] >= 200
    assert data["sma200"] is not None
    assert len(data["bars"]) >= 200


def test_inverted_ohlc_bars_are_dropped() -> None:
    import pandas as pd

    frame = pd.DataFrame(
        {
            "open": [10.0, 10.0],
            "high": [9.0, 11.0],
            "low": [11.0, 9.0],
            "close": [10.0, 10.5],
            "volume": [100.0, 120.0],
        },
        index=pd.to_datetime(["2026-12-28", "2026-12-29"]),
    )
    rows = _frame_rows(frame)
    assert [row["date"] for row in rows] == ["2026-12-29"]


def test_as_of_rejects_impossible_and_future_dates() -> None:
    assert normalize_as_of("2026-12-29") == "2026-12-29"
    for bad in ("2026-13-40", "2026-02-31", "2099-01-01", "abcd-ef-gh", "12-29-2026"):
        try:
            normalize_as_of(bad)
        except ValueError as exc:
            assert str(exc) == "invalid as_of"
        else:
            raise AssertionError(f"expected invalid as_of for {bad}")


def test_notes_and_journal_hide_future_facts() -> None:
    assert _note_visible_as_of({"created_at": "2026-12-20T15:00:00Z"}, "2026-12-29") is True
    assert _note_visible_as_of({"created_at": "2026-12-30T15:00:00Z"}, "2026-12-29") is False
    assert _note_visible_as_of({"body": "undated"}, "2026-12-29") is False
    hidden = _journal_entry_as_of(
        {
            "ticker": "PLAB",
            "decision": "took",
            "decision_date": "2026-12-01",
            "reason": "breakout",
            "ret_10d": 0.12,
            "scored_at": "2026-12-30T00:00:00Z",
        },
        "2026-12-29",
    )
    assert "ret_10d" not in hidden
    shown = _journal_entry_as_of(
        {
            "ticker": "PLAB",
            "decision": "took",
            "decision_date": "2026-12-01",
            "reason": "breakout",
            "ret_10d": 0.12,
            "scored_at": "2026-12-20T00:00:00Z",
        },
        "2026-12-29",
    )
    assert shown["ret_10d"] == 0.12


def test_search_like_literal_escapes_wildcards() -> None:
    assert _like_literal("A%B_C") == "A\\%B\\_C"


def test_api_rejects_invalid_ticker_and_as_of() -> None:
    from webapp.main import app

    client = TestClient(app)
    bad = client.get("/api/ticker-hub/123")
    assert bad.status_code == 200
    assert bad.json()["ok"] is False
    assert bad.json()["error"] == "invalid ticker"
    dated = client.get("/api/ticker-hub/PLAB", params={"as_of": "12-29-2026"})
    assert dated.json()["ok"] is False
    assert dated.json()["error"] == "invalid as_of"
    impossible = client.get("/api/ticker-hub/PLAB", params={"as_of": "2026-02-31"})
    assert impossible.json()["ok"] is False
    assert impossible.json()["error"] == "invalid as_of"
    future = client.get("/api/ticker-hub/PLAB", params={"as_of": "2099-01-01"})
    assert future.json()["ok"] is False
    assert future.json()["error"] == "invalid as_of"


def test_home_serves_terminal_and_classic_stays_available() -> None:
    from webapp.main import app

    client = TestClient(app)
    home = client.get("/")
    assert home.status_code == 200
    assert "/static/terminal/app.js" in home.text
    assert 'class="desk-nav"' in home.text
    card = client.get("/", params={"ticker": "ETON"})
    assert "/static/terminal/app.js" in card.text
    for path in ("/classic", "/?screen=research", "/?screen=ticker&symbol=ETON"):
        classic = client.get(path)
        assert classic.status_code == 200
        assert 'id="tickerHubSection"' in classic.text


def test_api_search_and_hub_shape() -> None:
    from webapp.main import app

    client = TestClient(app)
    search = client.get("/api/ticker-hub/search", params={"q": "PL", "limit": 8})
    assert search.status_code == 200
    body = search.json()
    assert body["ok"] is True
    assert "results" in body["data"]
    hub = client.get("/api/ticker-hub/PLAB", params={"as_of": AS_OF})
    assert hub.status_code == 200
    payload = hub.json()
    assert payload["ok"] is True
    data = payload["data"]
    assert data["ticker"] == "PLAB"
    assert data["read_only"] is True
    assert data["places_order"] is False
    assert set(data["sections"]) == set(SECTION_ORDER)
    html = client.get("/classic")
    assert html.status_code == 200
    text = html.text
    assert 'data-screen-mode="ticker"' in text
    assert 'id="navTickerSearchInput"' in text
    assert 'id="platformTickerInput"' in text
    assert 'id="tickerHubSection"' in text
    assert "/static/tickerHub.css" in text
    assert "/static/platformHelp.css" in text
    assert 'id="platformHelpBtn"' in text
    assert 'data-help-key="four_pillars"' in text
    section = client.get("/api/ticker-hub/PLAB/section/price_action", params={"as_of": AS_OF})
    assert section.status_code == 200
    assert section.json()["ok"] is True
    assert section.json()["data"]["id"] == "price_action"


def test_book_and_dossier_exports_fail_closed_without_500(monkeypatch) -> None:
    from webapp.main import app

    # Never regenerate the live YTD workbook from a test: force the export to
    # report failure so the route's fail-closed JSON path is what gets checked.
    calls: list[dict] = []

    def _failed_export(**kwargs):
        calls.append(kwargs)
        return {"ok": False, "error": "export_unavailable_in_test", "path": None}

    monkeypatch.setattr("core.book_export.export_ytd_workbook", _failed_export)
    client = TestClient(app)
    book = client.get("/api/book/export", params={"tax_year": 2026})
    assert book.status_code == 200
    book_body = book.json()
    assert book_body["ok"] is False
    assert book_body.get("error")
    assert (book_body.get("data") or {}).get("status") == "unavailable"
    assert len(calls) == 1
    dossier = client.get("/api/research/dossier/AAPL/export", params={"format": "json"})
    assert dossier.status_code == 200
    dossier_body = dossier.json()
    assert dossier_body["ok"] is False
    workbook = client.get("/api/research/dossier/AAPL/fundamental-workbook")
    assert workbook.status_code == 200
    assert workbook.json()["ok"] is False


def test_book_export_success_returns_workbook_bytes(monkeypatch) -> None:
    from webapp.main import app

    payload = b"PK\x03\x04mocked-workbook"

    def _ok_export(**kwargs):
        return {
            "ok": True,
            "xlsx_bytes": payload,
            "filename": "book_ytd_2026.xlsx",
            "tax_year": kwargs.get("tax_year"),
        }

    monkeypatch.setattr("core.book_export.export_ytd_workbook", _ok_export)
    client = TestClient(app)
    book = client.get("/api/book/export", params={"tax_year": 2026})
    assert book.status_code == 200
    assert book.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert "book_ytd_2026.xlsx" in book.headers.get("content-disposition", "")
    assert book.content == payload
