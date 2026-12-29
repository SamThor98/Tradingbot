"""Research desk builders stay honest when feeds are missing."""

from __future__ import annotations

from pathlib import Path

from core.research_desk import (
    build_brief,
    build_company,
    build_earnings,
    build_financing,
    build_following,
    build_market_map,
    build_screener,
    build_sector_board,
    load_edge_dossier,
    pick_reported_pead,
    save_library_file,
    save_note,
    session_return,
    short_event_summary,
)


def test_session_return_blank_when_window_short() -> None:
    assert session_return([10.0, 11.0], 5) is None
    assert session_return([10.0, 11.0], 1) == 10.0


def test_brief_does_not_invent_spy_or_holdings() -> None:
    payload = build_brief(heatmap={}, last_scan={}, portfolio={}, events=[])
    spy = next(item for item in payload["kpis"] if item["id"] == "spy")
    holdings = next(item for item in payload["kpis"] if item["id"] == "holdings")
    assert spy["value"] is None
    assert holdings["value"] is None
    assert payload["standouts"] == []
    assert any(gap["id"] == "sectors" for gap in payload["source_gaps"])
    assert "not loaded" in payload["headline"].lower() or "no measured" in payload["headline"].lower()


def test_brief_uses_measured_sector_rows() -> None:
    payload = build_brief(
        heatmap={
            "spy_return": 1.25,
            "rows": [
                {"etf": "XLK", "name": "Technology", "return_pct": 3.0, "vs_spy": 1.75, "winning": True},
                {"etf": "XLE", "name": "Energy", "return_pct": -1.0, "vs_spy": -2.25, "winning": False},
            ],
        },
        last_scan={"signals": [{"ticker": "AAPL"}]},
        portfolio={"positions": [{"ticker": "MSFT"}]},
        events=[],
    )
    assert payload["kpis"][0]["value"] == 1.25
    assert payload["standouts"][0]["etf"] == "XLK"
    assert "Technology leads SPY" in payload["headline"]


def test_brief_for_you_holding_headline_includes_flags_and_return() -> None:
    payload = build_brief(
        heatmap={},
        last_scan={"signals": [{"ticker": "MSFT"}]},
        portfolio={"positions": [{"ticker": "MSFT"}]},
        events=[],
        bars_for={"MSFT": [100.0, 101.0]},
    )
    row = next(item for item in payload["for_you"] if item["ticker"] == "MSFT")
    assert row["kind"] == "holding"
    assert row["flags"] == ["holding", "scan"]
    assert row["ret_1s"] == 1.0
    assert "holding" in row["headline"].lower()
    assert "scan" in row["headline"].lower()
    assert "1-session +1.00%" in row["headline"]
    assert row["headline"] != "On the current book. 1-session +1.00%."


def test_brief_for_you_holding_does_not_invent_return() -> None:
    payload = build_brief(
        heatmap={},
        last_scan={},
        portfolio={"positions": [{"ticker": "MSFT"}]},
        events=[],
        bars_for={},
    )
    row = next(item for item in payload["for_you"] if item["ticker"] == "MSFT")
    assert row["kind"] == "holding"
    assert row["flags"] == ["holding"]
    assert row["ret_1s"] is None
    assert "holding" in row["headline"].lower()
    assert "1-session" not in row["headline"]


def test_bars_map_skips_option_symbols(monkeypatch) -> None:
    from webapp.routes import research_desk as desk

    seen: list[str] = []

    def fake_bars(symbol: str, *, fetch: bool = False):
        seen.append(symbol)
        return []

    monkeypatch.setattr(desk, "_bars", fake_bars)
    desk._bars_map(["JAKK", "SECZ  270319C00015000", "GRPN"], fetch=False)
    assert seen == ["JAKK", "GRPN"]


def test_equity_ticker_keeps_class_shares_and_drops_options() -> None:
    from webapp.routes import research_desk as desk

    assert desk._equity_ticker("BRK.B") == "BRK.B"
    assert desk._equity_ticker("BF.B") == "BF.B"
    assert desk._equity_ticker("GOOGL") == "GOOGL"
    assert desk._equity_ticker("JAKK") == "JAKK"
    assert desk._equity_ticker("SECZ  270319C00015000") == ""
    assert desk._equity_ticker("GRPN  270115C00035000") == ""


def test_holding_tickers_skip_option_symbols() -> None:
    from webapp.routes import research_desk as desk

    tickers = desk._holding_tickers(
        {
            "positions": [
                {"ticker": "JAKK"},
                {"ticker": "SECZ  270319C00015000"},
                {"ticker": "GRPN  270115C00035000", "underlying": "GRPN"},
            ]
        }
    )
    assert tickers == ["JAKK", "GRPN"]


def test_heatmap_returns_stale_cache_without_blocking(monkeypatch) -> None:
    from webapp.routes import research_desk as desk

    desk._FEED_CACHE.clear()
    desk._cache_put(desk._FEED_CACHE, "heatmap", {"rows": [{"etf": "XLK"}], "spy_return": 1.0})
    stored_at, payload = desk._FEED_CACHE["heatmap"]
    desk._FEED_CACHE["heatmap"] = (stored_at - 120.0, payload)
    kicked = {"n": 0}

    def fake_refresh() -> None:
        kicked["n"] += 1

    def boom() -> dict:
        raise AssertionError("stale heatmap must not block on a fresh fetch")

    monkeypatch.setattr(desk, "_refresh_heatmap_async", fake_refresh)
    monkeypatch.setattr(desk, "_fetch_heatmap", boom)
    cached, meta = desk._heatmap()
    assert meta["stale"] is True
    assert meta["age_sec"] is not None and meta["age_sec"] >= 100
    assert meta["refresh_in_progress"] is True
    assert cached["rows"][0]["etf"] == "XLK"
    assert kicked["n"] == 1
    assert meta["last_error"] is None or isinstance(meta["last_error"], str)


def test_heatmap_refresh_failure_keeps_last_success(monkeypatch) -> None:
    from webapp.routes import research_desk as desk

    desk._FEED_CACHE.clear()
    desk._HEATMAP_LAST_ERROR = None
    desk._cache_put(desk._FEED_CACHE, "heatmap", {"rows": [{"etf": "XLE"}], "spy_return": -0.4})
    stored_at, payload = desk._FEED_CACHE["heatmap"]
    desk._FEED_CACHE["heatmap"] = (stored_at - 90.0, payload)

    def fail_refresh() -> None:
        desk._HEATMAP_LAST_ERROR = "schwab timeout"

    monkeypatch.setattr(desk, "_refresh_heatmap_async", fail_refresh)
    cached, meta = desk._heatmap()
    assert cached["rows"][0]["etf"] == "XLE"
    assert meta["stale"] is True
    assert meta["has_last_success"] is True
    desk._HEATMAP_LAST_ERROR = "schwab timeout"
    _cached, failed = desk._heatmap()
    assert failed["last_error"] == "schwab timeout"


def test_theme_stage2_list_path_does_not_fetch(monkeypatch) -> None:
    from webapp.routes import research_desk as desk

    desk._FEED_CACHE.clear()

    def boom() -> dict:
        raise AssertionError("list map must not fetch theme Stage 2 history")

    kicked = {"n": 0}

    def fake_refresh() -> None:
        kicked["n"] += 1

    monkeypatch.setattr(desk, "_fetch_theme_stage2", boom)
    monkeypatch.setattr(desk, "_refresh_theme_async", fake_refresh)
    payload, meta = desk._theme_stage2(fetch=False)
    assert payload == {}
    assert meta["refresh_in_progress"] is True
    assert kicked["n"] == 1


def test_bar_cache_key_includes_skill_dir(tmp_path: Path, monkeypatch) -> None:
    from webapp.routes import research_desk as desk

    desk._BAR_CACHE.clear()

    class _Frame:
        empty = False

        def __init__(self, marker: str) -> None:
            self.marker = marker

    def fake_load(ticker: str, *, skill_dir=None, allow_fetch: bool = False, **_kwargs):
        return _Frame(str(Path(skill_dir).resolve()))

    monkeypatch.setattr("core.filing_intel.prices.load_daily_bars", fake_load)
    left = tmp_path / "left"
    right = tmp_path / "right"
    left.mkdir()
    right.mkdir()
    first = desk._bars("AAPL", fetch=False, skill_dir=left)
    second = desk._bars("AAPL", fetch=False, skill_dir=right)
    assert first.marker == str(left.resolve())
    assert second.marker == str(right.resolve())
    keys = list(desk._BAR_CACHE)
    assert desk._bar_cache_key(left, "AAPL") in keys
    assert desk._bar_cache_key(right, "AAPL") in keys
    assert "AAPL" not in keys


def test_sector_drill_blank_without_tagged_scan_names() -> None:
    payload = build_sector_board(
        heatmap={"rows": [{"etf": "XLK", "name": "Technology", "vs_spy": 1.0, "winning": True}]},
        last_scan={"signals": [{"ticker": "AAPL"}]},
        bars_for={},
        selected="XLK",
    )
    assert payload["selected"]["names"] == []
    assert payload["selected"]["empty_reason"]


def test_screener_unavailable_without_scan() -> None:
    payload = build_screener(last_scan={}, floor_rows=None, bars_for={}, sharadar_enabled=False)
    stage2 = next(item for item in payload["screens"] if item["id"] == "stage2_scan")
    assert stage2["available"] is False
    assert stage2["count"] is None


def test_screener_reads_entry_family_stage2_and_pead() -> None:
    payload = build_screener(
        last_scan={
            "signals": [
                {"ticker": "AAA", "entry_family": "stage2"},
                {"ticker": "BBB", "entry_family": "both"},
                {"ticker": "CCC", "entry_family": "pead_primary"},
                {"ticker": "DDD", "entry_family": "horizon"},
            ]
        },
        floor_rows=[],
        bars_for={},
        sharadar_enabled=False,
    )
    stage2 = next(item for item in payload["screens"] if item["id"] == "stage2_scan")
    pead = next(item for item in payload["screens"] if item["id"] == "pead_shadow")
    assert stage2["tickers"] == ["AAA", "BBB"]
    assert pead["tickers"] == ["BBB", "CCC"]


def test_company_keeps_missing_bars_null() -> None:
    payload = build_company(ticker="AAPL", last_scan={}, filing=None, closes=[])
    assert payload["last_close"] is None
    assert payload["returns"]["ret_1s"] is None
    assert payload["source_gaps"]
    assert payload["found"] is False


def test_company_found_when_sharadar_or_chart_exists() -> None:
    payload = build_company(
        ticker="DRI",
        last_scan={},
        filing=None,
        closes=[100.0, 101.0],
        sharadar={
            "ok": True,
            "status": "ok",
            "profile": {"name": "Darden", "sector": "Consumer Cyclical", "industry": "Restaurants"},
            "daily": {"pe": 23.5, "ps": 2.1, "evebitda": 16.1, "date": "2026-12-28", "marketcap": 1000},
            "fundamentals": {"fcf": 50, "roe": 0.2, "grossmargin": 0.3, "netmargin": 0.1},
            "fundamentals_history": [{"calendardate": "2026-09-30", "revenue": 10, "assets": 20, "fcf": 3}],
        },
        chart_available=True,
        peer_snapshots={},
    )
    assert payload["found"] is True
    assert payload["identity"]["name"] == "Darden"
    assert payload["valuation"]["pe"] == 23.5
    assert payload["financials"]["rows"][0]["revenue"] == 10
    assert payload["sector_comparison"]["available"] is False
    assert any(gap["id"] == "sector_median" for gap in payload["source_gaps"])


def test_company_found_when_only_sharadar_exists() -> None:
    payload = build_company(
        ticker="DRI",
        last_scan={},
        filing=None,
        closes=[],
        sharadar={
            "ok": True,
            "status": "ok",
            "profile": {"name": "Darden", "sector": "Consumer Cyclical", "industry": "Restaurants"},
            "daily": {"pe": 23.5, "date": "2026-12-28"},
        },
        chart_available=False,
    )
    assert payload["found"] is True
    assert payload["identity"]["name"] == "Darden"
    assert payload["last_close"] is None
    assert payload["chart"]["available"] is False


def test_company_found_when_only_bars_exist() -> None:
    payload = build_company(
        ticker="JAKK",
        last_scan={},
        filing=None,
        closes=[10.0, 11.0],
        sharadar=None,
        chart_available=False,
    )
    assert payload["found"] is True
    assert payload["last_close"] == 11.0
    assert payload["returns"]["ret_1s"] == 10.0
    assert payload["sharadar"]["present"] is False
    assert payload["chart"]["available"] is True


def _peer_snapshot(pe: float) -> dict:
    return {
        "ok": True,
        "daily": {"pe": pe, "ps": 2.0, "evebitda": 10.0, "pb": 3.0, "marketcap": 1000, "date": "2026-12-28"},
        "fundamentals": {"fcf": 50, "roe": 0.2, "grossmargin": 0.3, "netmargin": 0.1},
    }


def test_sector_median_unavailable_with_fewer_than_three_peers() -> None:
    payload = build_company(
        ticker="DRI",
        last_scan={},
        filing=None,
        closes=[],
        sharadar=_peer_snapshot(23.5),
        peer_snapshots={"AAA": _peer_snapshot(18.0), "BBB": _peer_snapshot(21.0)},
    )
    comparison = payload["sector_comparison"]
    assert comparison["available"] is False
    assert comparison["peer_count"] == 2
    assert comparison["median"] is None
    assert "at least 3" in (comparison.get("reason") or "")
    assert any(gap["id"] == "sector_median" for gap in payload["source_gaps"])


def test_sector_median_available_with_three_peers() -> None:
    payload = build_company(
        ticker="DRI",
        last_scan={},
        filing=None,
        closes=[],
        sharadar=_peer_snapshot(23.5),
        peer_snapshots={
            "AAA": _peer_snapshot(18.0),
            "BBB": _peer_snapshot(21.0),
            "CCC": _peer_snapshot(24.0),
        },
    )
    comparison = payload["sector_comparison"]
    assert comparison["available"] is True
    assert comparison["peer_count"] == 3
    assert comparison["median"]["pe"] == 21.0
    assert comparison["company"]["pe"] == 23.5


def test_screener_sharadar_quality_uses_cached_snapshots() -> None:
    payload = build_screener(
        last_scan={"signals": [{"ticker": "AAA"}, {"ticker": "BBB"}, {"ticker": "CCC"}]},
        floor_rows=[],
        bars_for={},
        sharadar_enabled=True,
        sharadar_snapshots={
            "AAA": {"fundamentals": {"roe": 0.2, "netmargin": 0.1, "currentratio": 1.5}},
            "BBB": {"fundamentals": {"roe": -0.1, "netmargin": 0.1, "currentratio": 1.5}},
            "CCC": {"fundamentals": {"roe": 0.2, "netmargin": 0.1}},
        },
    )
    quality = next(item for item in payload["screens"] if item["id"] == "sharadar_quality")
    assert quality["available"] is True
    assert quality["tickers"] == ["AAA"]
    assert quality["count"] == 1


def test_screener_sharadar_quality_unavailable_when_disabled() -> None:
    payload = build_screener(
        last_scan={"signals": [{"ticker": "AAA"}]},
        floor_rows=[],
        bars_for={},
        sharadar_enabled=False,
        sharadar_snapshots=None,
    )
    quality = next(item for item in payload["screens"] if item["id"] == "sharadar_quality")
    assert quality["available"] is False
    assert quality["count"] is None
    assert quality["tickers"] == []
    assert "not enabled" in (quality.get("reason") or "").lower()


def test_earnings_estimate_blank_without_pead_pair() -> None:
    payload = build_earnings(
        floor_rows=[{"ticker": "AAPL", "next_earnings_date": "2026-01-15", "next_earnings_estimated": True}],
        bars_by_ticker={},
    )
    assert payload["rows"][0]["estimate"] is None
    assert payload["rows"][0]["actual"] is None
    assert payload["rows"][0]["reaction_1s"] is None


def test_earnings_prefers_latest_reported_pead_date() -> None:
    payload = build_earnings(
        floor_rows=[{"ticker": "PLAB", "next_earnings_date": "2027-02-24", "next_earnings_estimated": True}],
        bars_by_ticker={},
        pead_rows_by_ticker={
            "PLAB": [
                {"date": "2026-12-09", "actual_eps": 1.2, "estimate_eps": 1.1},
                {"date": "2027-02-24", "estimate_eps": 1.3},
            ]
        },
        today="2026-12-29",
    )
    assert payload["rows"][0]["earnings_date"] == "2026-12-09"
    assert payload["rows"][0]["reported"] is True
    assert payload["rows"][0]["actual"] == 1.2
    assert payload["rows"][0]["ticker"] == "PLAB"
    assert payload["upcoming"][0]["earnings_date"] == "2027-02-24"
    assert (
        pick_reported_pead(
            [{"date": "2027-02-24", "estimate_eps": 1.3}, {"date": "2026-12-09", "actual_eps": 1.2}],
            today="2026-12-29",
        )["date"]
        == "2026-12-09"
    )


def test_financing_offer_terms_stay_null() -> None:
    payload = build_financing(
        events=[
            {"ticker": "AAPL", "change_type": "dilution_or_offering", "event_date": "2026-01-02", "summary": "ATM"}
        ],
        bars_by_ticker={},
    )
    assert payload["rows"][0]["offer_price"] is None
    assert payload["rows"][0]["discount"] is None
    assert payload["rows"][0]["reaction_5s"] is None
    assert "evidence" not in payload["rows"][0]


def test_financing_does_not_keep_raw_filing_text() -> None:
    raw = "UNITED STATES SECURITIES AND EXCHANGE COMMISSION FORM 8-K " + ("x" * 400)
    payload = build_financing(
        events=[
            {
                "ticker": "AAPL",
                "change_type": "dilution_or_offering",
                "event_date": "2026-01-02",
                "summary": raw,
                "accession": "0001-26-000001",
                "evidence": raw,
            }
        ],
        bars_by_ticker={},
    )
    assert payload["rows"][0]["summary"] == "dilution or offering · 0001-26-000001"
    assert "evidence" not in payload["rows"][0]
    assert raw not in str(payload["rows"][0])
    assert payload["rows"][0]["source"] == "filing_intel"
    assert payload["rows"][0]["event_date"] == "2026-01-02"
    assert payload["rows"][0]["accession"] == "0001-26-000001"
    assert short_event_summary({"summary": raw, "change_type": "atm", "accession": "ABC"}) == "atm · ABC"


def test_following_includes_last_close_when_bars_exist() -> None:
    payload = build_following(
        watchlist={"bench": [{"ticker": "JAKK"}], "watch": []},
        portfolio={"positions": []},
        last_scan={},
        bars_for={"JAKK": [10.0, 11.0]},
    )
    assert payload["rows"][0]["last_close"] == 11.0
    assert payload["rows"][0]["ret_1s"] == 10.0


def test_market_map_empty_without_heatmap() -> None:
    payload = build_market_map(heatmap={}, last_scan={"signals": [{"ticker": "AAPL", "entry_family": "stage2"}]})
    assert payload["rows"] == []
    assert "empty" in payload["headline"].lower()
    assert any(gap["id"] == "sectors" for gap in payload["source_gaps"])


def test_market_map_ranks_measured_vs_spy() -> None:
    payload = build_market_map(
        heatmap={
            "rows": [
                {"etf": "XLK", "name": "Technology", "return_pct": 3.0, "vs_spy": 1.5, "winning": True},
                {"etf": "XLE", "name": "Energy", "return_pct": -1.0, "vs_spy": -2.0, "winning": False},
            ]
        },
        last_scan={"signals": [{"ticker": "AAPL", "entry_family": "stage2", "sector_etf": "XLK"}]},
    )
    assert payload["rows"][0]["etf"] == "XLK"
    assert payload["rows"][0]["stage2_names"] == ["AAPL"]
    assert "importance" not in payload["rows"][0]


def test_market_map_does_not_copy_synthetic_importance() -> None:
    payload = build_market_map(
        heatmap={
            "rows": [
                {
                    "etf": "XLK",
                    "name": "Technology",
                    "return_pct": 3.0,
                    "vs_spy": 1.5,
                    "winning": True,
                    "importance": 83,
                },
            ]
        },
        last_scan={},
    )
    assert payload["rows"][0]["etf"] == "XLK"
    assert "importance" not in payload["rows"][0]
    assert all("importance" not in row for row in payload["rows"])


def test_notes_and_library_round_trip(tmp_path: Path) -> None:
    stored = save_note(tmp_path, {"column": "inside", "body": "Watch the ATM.", "ticker": "aapl"})
    assert stored["ticker"] == "AAPL"
    saved = save_library_file(tmp_path, "memo.txt", b"filing note")
    assert saved["name"] == "memo.txt"


def test_edge_dossier_missing_stays_honest(tmp_path: Path) -> None:
    payload = load_edge_dossier(tmp_path)
    assert payload["status"] == "missing"
    assert payload["verdict"] is None
    assert payload["strongest_candidate"] is None
    assert payload["book_diagnosis"] is None
    assert payload["floors"] is None
    assert payload["promotion"] is False
    assert "pf" not in payload
    assert "not stored" in payload["headline"].lower()
    assert "not a holdout" in payload["holdout_note"].lower()


def test_edge_dossier_no_survivor_does_not_invent_winner(tmp_path: Path) -> None:
    out = tmp_path / "research" / "out"
    out.mkdir(parents=True)
    (out / "edge_discovery_dossier.json").write_text(
        """
        {
          "study_id": "edge_discovery_v1",
          "verdict": "no_survivor",
          "strongest_candidate": "A1_rs_market",
          "promotion": false,
          "invalidation": ["Sign flip under the preregistered sensitivity change"],
          "blocked": {"B4_consensus_revisions": "no historical consensus vintages"},
          "book_diagnosis": {"n_trades": 12, "all": {"n": 12, "pf": null, "expectancy": null, "win_rate": null}, "note": "Chunk trades are not one portfolio."}
        }
        """,
        encoding="utf-8",
    )
    payload = load_edge_dossier(tmp_path)
    assert payload["status"] == "loaded"
    assert payload["verdict"] == "no_survivor"
    assert payload["strongest_candidate"] is None
    assert payload["candidate_evidence"] is None
    assert payload["book_diagnosis"]["n_trades"] == 12.0
    assert payload["book_diagnosis"]["pf"] is None
    assert payload["blockers"][0]["id"] == "B4_consensus_revisions"
    assert payload["invalidation"] == ["Sign flip under the preregistered sensitivity change"]
    assert payload["universe_classification"] is None
    assert payload["promotion"] is False


def test_company_filing_events_are_newest_first() -> None:
    source = Path(__file__).resolve().parent.parent / "webapp" / "routes" / "research_desk.py"
    text = source.read_text(encoding="utf-8")
    assert "FiEvent.ticker == symbol" in text
    assert "order_by(FiEvent.event_date.desc())" in text


def test_edge_dossier_loaded_candidate_reads_stored_fields(tmp_path: Path) -> None:
    out = tmp_path / "research" / "out"
    out.mkdir(parents=True)
    (out / "edge_discovery_dossier.json").write_text(
        """
        {
          "study_id": "edge_discovery_v1",
          "verdict": "candidate_unconfirmed",
          "strongest_candidate": "C_base",
          "promotion": false,
          "generated_at": "2026-12-29T18:00:00Z",
          "examined_not_holdout": {
            "hypotheses": {
              "C_base": {"n": 240, "mean_excess_spy": 0.012, "week_block_ci95_lo": 0.001}
            }
          },
          "invalidation": ["Mean excess fails to beat the 12-1 momentum control"],
          "blocked": {"single_portfolio": "run only after a discovery survivor"},
          "floors": {"pf_mean": 1.2, "worst_era_pf": 1.0}
        }
        """,
        encoding="utf-8",
    )
    payload = load_edge_dossier(tmp_path)
    assert payload["status"] == "loaded"
    assert payload["verdict"] == "candidate_unconfirmed"
    assert payload["strongest_candidate"] == "C_base"
    assert payload["candidate_evidence"]["n"] == 240.0
    assert payload["candidate_evidence"]["mean_excess_spy"] == 0.012
    assert payload["floors"]["pf_mean"] == 1.2
    assert payload["promotion"] is False
