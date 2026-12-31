"""Cross-stream synapse engine: six named rules, fail-closed coverage, and API filters."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.filing_intel.store import make_session, seed_watchlist
from research.synapse_engine import (
    HONESTY_NOTICE,
    StreamEvidence,
    evaluate_rules,
    parse_as_of,
    scan_symbol,
    scan_universe,
)
from webapp.models import FiCompany, FiEvent, FiFiling, FiFloorScreen, FiFundamentals, FiInsiderTrade
from webapp.routes.synapses import router

AS_OF = "2026-12-29"
SKILL = Path(__file__).resolve().parents[1]


def _ok(stream: str, values: dict[str, Any], as_of: str = AS_OF, source: str = "fixture") -> StreamEvidence:
    return StreamEvidence(stream=stream, status="ok", as_of=as_of, source=source, values=values)


def _missing(stream: str) -> StreamEvidence:
    return StreamEvidence(
        stream=stream,
        status="missing",
        as_of=None,
        source=None,
        values={},
        coverage_note=f"no data yet: {stream}",
    )


def _base_streams(**overrides: StreamEvidence) -> dict[str, StreamEvidence]:
    streams = {
        "price": _ok(
            "price",
            {
                "close": 50.0,
                "sma50": 48.0,
                "pct_above_sma50": 4.17,
                "holds_above_sma50": True,
                "breakout_20d": False,
                "prior_high_20": 51.0,
                "return_20d_pct": 2.0,
                "volume_ratio_10_50": 1.05,
            },
        ),
        "xbrl": _ok(
            "xbrl",
            {
                "inflection": False,
                "revenue_yoy_pct": 2.0,
                "prior_revenue_yoy_pct": 3.0,
                "operating_margin_pct": 10.0,
                "prior_operating_margin_pct": 11.0,
                "shares_yoy_pct": 1.0,
                "period_end": "2026-09-30",
            },
        ),
        "capital_flow": _ok(
            "capital_flow",
            {
                "up_down_volume_ratio_20": 1.05,
                "volume_ratio_10_50": 1.05,
                "heavy_up_accumulation": False,
                "rising_up_down_ratio": False,
                "up_down_volume_ratio_10": 1.02,
                "prior_up_down_volume_ratio_10": 1.01,
            },
        ),
        "catalysts": StreamEvidence(
            stream="catalysts",
            status="partial",
            as_of=AS_OF,
            source="fixture",
            values={"upcoming": [], "upcoming_tier12": [], "has_upcoming_tier12": False},
            coverage_note="no upcoming Tier 1/2 catalyst inside the 45-day window",
        ),
        "filing_intel": _ok("filing_intel", {"has_material_change": False, "material_events": []}),
        "insiders": _ok(
            "insiders",
            {
                "cluster_buy": False,
                "cluster_buy_count": 0,
                "cluster_buy_insiders": [],
                "window_start": "2026-11-29",
                "heavy_selling": False,
                "sell_value_usd": 0.0,
                "open_market_sells": 0,
            },
        ),
        "short_interest": _ok(
            "short_interest",
            {
                "change_pct": -2.0,
                "drop_pct": 2.0,
                "short_interest_shares": 1000,
                "prior_short_interest_shares": 1020,
                "settlement_date": "2026-12-15",
                "prior_settlement_date": "2026-11-30",
            },
        ),
        "dilution": _ok("dilution", {"shares_yoy_pct": 1.0, "period_end": "2026-09-30"}),
    }
    streams.update(overrides)
    return streams


def test_rule_multi_stream_inflection_convergence() -> None:
    streams = _base_streams(
        xbrl=_ok(
            "xbrl",
            {
                "inflection": True,
                "revenue_yoy_pct": 18.4,
                "prior_revenue_yoy_pct": 9.1,
                "operating_margin_pct": 12.1,
                "prior_operating_margin_pct": 9.8,
            },
            as_of="2026-11-04",
        ),
        capital_flow=_ok(
            "capital_flow",
            {
                "heavy_up_accumulation": True,
                "up_down_volume_ratio_20": 1.42,
                "volume_ratio_10_50": 1.33,
            },
        ),
        catalysts=_ok(
            "catalysts",
            {
                "has_upcoming_tier12": True,
                "upcoming_tier12": [{"date": "2027-02-24", "tier": 2, "label": "earnings"}],
            },
        ),
    )
    findings = evaluate_rules("PLAB", streams, as_of=AS_OF)
    hit = [row for row in findings if row.rule_id == "multi_stream_inflection_convergence"]
    assert len(hit) == 1
    assert hit[0].kind == "convergence"
    assert "18.40" in hit[0].summary
    assert "2027-02-24" in hit[0].summary
    assert hit[0].score_components["revenue_yoy_pct"] == 18.4
    assert hit[0].ticker_hub_url == "/?screen=ticker&symbol=PLAB"
    assert HONESTY_NOTICE in hit[0].caveat


def test_rule_insider_and_flow_alignment() -> None:
    streams = _base_streams(
        insiders=_ok(
            "insiders",
            {
                "cluster_buy": True,
                "cluster_buy_count": 2,
                "cluster_buy_insiders": ["0001", "0002"],
                "window_start": "2026-11-29",
            },
        ),
        capital_flow=_ok("capital_flow", {"volume_ratio_10_50": 1.21, "heavy_up_accumulation": False}),
    )
    findings = evaluate_rules("KLIC", streams, as_of=AS_OF)
    hit = [row for row in findings if row.rule_id == "insider_and_flow_alignment"]
    assert len(hit) == 1
    assert hit[0].kind == "convergence"
    assert "0001" in hit[0].summary
    assert hit[0].score_components["cluster_buy_count"] == 2


def test_rule_short_covering_momentum() -> None:
    streams = _base_streams(
        short_interest=_ok(
            "short_interest",
            {
                "change_pct": -18.5,
                "drop_pct": 18.5,
                "short_interest_shares": 815000,
                "prior_short_interest_shares": 1000000,
                "settlement_date": "2026-12-15",
                "prior_settlement_date": "2026-11-30",
            },
        ),
        price=_ok(
            "price",
            {
                "close": 22.5,
                "sma50": 20.0,
                "holds_above_sma50": True,
                "breakout_20d": True,
                "prior_high_20": 21.8,
                "pct_above_sma50": 12.5,
                "return_20d_pct": 6.0,
                "volume_ratio_10_50": 1.4,
            },
        ),
    )
    findings = evaluate_rules("STAA", streams, as_of=AS_OF)
    hit = [row for row in findings if row.rule_id == "short_covering_momentum"]
    assert len(hit) == 1
    assert hit[0].kind == "convergence"
    assert "18.50" in hit[0].summary
    assert hit[0].score_components["drop_pct"] == 18.5


def test_rule_dilution_vs_price_conflict() -> None:
    streams = _base_streams(
        dilution=_ok("dilution", {"shares_yoy_pct": 12.4, "period_end": "2026-09-30"}),
        price=_ok(
            "price",
            {
                "close": 40.0,
                "sma50": 36.0,
                "holds_above_sma50": True,
                "breakout_20d": True,
                "prior_high_20": 39.2,
                "pct_above_sma50": 11.1,
                "return_20d_pct": 9.0,
            },
        ),
    )
    findings = evaluate_rules("PEGA", streams, as_of=AS_OF)
    hit = [row for row in findings if row.rule_id == "dilution_vs_price_conflict"]
    assert len(hit) == 1
    assert hit[0].kind == "divergence"
    assert "12.40" in hit[0].summary
    assert hit[0].score_components["shares_yoy_pct"] == 12.4


def test_rule_insider_selling_into_strength() -> None:
    streams = _base_streams(
        insiders=_ok(
            "insiders",
            {
                "cluster_buy": False,
                "heavy_selling": True,
                "sell_value_usd": 410000.0,
                "open_market_sells": 3,
            },
        ),
        price=_ok(
            "price",
            {
                "close": 72.0,
                "sma50": 55.0,
                "holds_above_sma50": True,
                "breakout_20d": False,
                "prior_high_20": 73.0,
                "pct_above_sma50": 30.91,
                "return_20d_pct": 14.0,
            },
        ),
    )
    findings = evaluate_rules("USLM", streams, as_of=AS_OF)
    hit = [row for row in findings if row.rule_id == "insider_selling_into_strength"]
    assert len(hit) == 1
    assert hit[0].kind == "divergence"
    assert "30.91" in hit[0].summary
    assert hit[0].score_components["pct_above_sma50"] == 30.91


def test_rule_filing_catalyst_quiet_accumulation() -> None:
    streams = _base_streams(
        filing_intel=_ok(
            "filing_intel",
            {
                "has_material_change": True,
                "material_events": [
                    {
                        "event_date": "2026-12-18",
                        "severity": 3,
                        "change_type": "guidance_raise",
                        "summary": "Raised FY revenue guidance",
                    }
                ],
            },
        ),
        capital_flow=_ok(
            "capital_flow",
            {
                "rising_up_down_ratio": True,
                "up_down_volume_ratio_10": 1.35,
                "prior_up_down_volume_ratio_10": 1.08,
                "heavy_up_accumulation": False,
                "volume_ratio_10_50": 1.1,
            },
        ),
        price=_ok(
            "price",
            {
                "close": 31.0,
                "sma50": 30.0,
                "holds_above_sma50": True,
                "breakout_20d": False,
                "prior_high_20": 31.4,
                "pct_above_sma50": 3.3,
                "return_20d_pct": 3.2,
            },
        ),
    )
    findings = evaluate_rules("NTCT", streams, as_of=AS_OF)
    hit = [row for row in findings if row.rule_id == "filing_catalyst_quiet_accumulation"]
    assert len(hit) == 1
    assert hit[0].kind == "convergence"
    assert "2026-12-18" in hit[0].summary
    assert hit[0].score_components["return_20d_pct"] == 3.2


def test_missing_streams_fail_closed_and_do_not_fire() -> None:
    streams = _base_streams(
        xbrl=_missing("xbrl"),
        short_interest=_missing("short_interest"),
        insiders=_missing("insiders"),
        dilution=_missing("dilution"),
        filing_intel=_missing("filing_intel"),
    )
    findings = evaluate_rules("PLAB", streams, as_of=AS_OF)
    assert findings == []
    payload = scan_symbol("PLAB", as_of=AS_OF, overrides=streams)
    assert payload["ok"] is True
    assert payload["findings"] == []
    assert "no data yet" in payload["coverage_note"]
    assert payload["honesty_notice"] == HONESTY_NOTICE
    assert payload["places_order"] is False
    assert payload["llm_spend_usd"] == 0.0


def _write_bars(
    folder: Path, symbol: str, *, breakout: bool = False, extended: bool = False, quiet: bool = True
) -> None:
    rows: list[dict[str, Any]] = []
    start = date(2026, 9, 1)
    price = 20.0
    for i in range(80):
        day = start + timedelta(days=i)
        if day.weekday() >= 5:
            continue
        up = i % 3 != 0
        if extended:
            price += 0.45
        elif breakout and i > 70:
            price += 0.8
        elif up:
            price += 0.12
        else:
            price -= 0.05
        volume = 2_000_000 if up else 700_000
        if quiet and i > 60:
            price += 0.02
        rows.append(
            {
                "date": day.isoformat(),
                "open": price - 0.1,
                "high": price + 0.2,
                "low": price - 0.2,
                "close": price,
                "volume": volume,
            }
        )
    if breakout:
        prior_high = max(float(row["high"]) for row in rows[:-1])
        rows[-1]["close"] = prior_high + 1.0
        rows[-1]["high"] = float(rows[-1]["close"]) + 0.1
    path = folder / symbol
    path.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(path / "bars.csv", index=False)


def _seed_db(db_path: Path) -> str:
    url = f"sqlite:///{db_path.as_posix()}"
    session = make_session(url)
    seed_watchlist(session)
    session.add(FiCompany(cik="0000810136", ticker="PLAB", name="Photronics", sic="3674"))
    session.add(
        FiFiling(
            accession="0001-26-000001",
            cik="0000810136",
            ticker="PLAB",
            form="8-K",
            items="2.02",
            filing_date="2026-12-18",
            accepted_at="2026-12-18T16:05:00-05:00",
        )
    )
    session.add(
        FiFiling(
            accession="0001-26-000099",
            cik="0000810136",
            ticker="PLAB",
            form="4",
            filing_date="2026-12-20",
            accepted_at="2026-12-20T18:00:00-05:00",
        )
    )
    session.add(
        FiFiling(
            accession="0001-27-FUTURE",
            cik="0000810136",
            ticker="PLAB",
            form="4",
            filing_date="2027-01-05",
            accepted_at="2027-01-05T18:00:00-05:00",
        )
    )
    session.add(
        FiEvent(
            event_key="plab-guidance",
            ticker="PLAB",
            cik="0000810136",
            accession="0001-26-000001",
            event_date="2026-12-18",
            source="diff",
            change_type="guidance_raise",
            direction="bullish",
            severity=4,
            summary="Raised FY revenue guidance",
        )
    )
    session.add(
        FiEvent(
            event_key="plab-future",
            ticker="PLAB",
            cik="0000810136",
            accession="0001-27-FUTURE",
            event_date="2027-01-05",
            source="form4",
            change_type="insider_buy",
            direction="bullish",
            severity=3,
            summary="Future buy",
        )
    )
    session.add(
        FiInsiderTrade(
            accession="0001-26-000099",
            ticker="PLAB",
            owner_name="A",
            owner_cik="0000000001",
            transaction_date="2026-12-12",
            code="P",
            shares=1000,
            price=20.0,
            value_usd=20000,
        )
    )
    session.add(
        FiInsiderTrade(
            accession="0001-26-000099",
            ticker="PLAB",
            owner_name="B",
            owner_cik="0000000002",
            transaction_date="2026-12-15",
            code="P",
            shares=1500,
            price=20.5,
            value_usd=30750,
        )
    )
    session.add(
        FiInsiderTrade(
            accession="0001-27-FUTURE",
            ticker="PLAB",
            owner_name="C",
            owner_cik="0000000003",
            transaction_date="2027-01-04",
            code="P",
            shares=9000,
            price=21.0,
            value_usd=189000,
        )
    )
    session.add(
        FiFundamentals(
            ticker="PLAB",
            as_of="2025-12-20",
            period_end="2025-10-31",
            ttm_revenue=800_000_000,
            operating_margin_pct=9.8,
            shares_yoy_pct=1.5,
            facts_filed_through="2025-12-20",
        )
    )
    session.add(
        FiFundamentals(
            ticker="PLAB",
            as_of="2026-12-10",
            period_end="2026-10-31",
            ttm_revenue=947_200_000,
            operating_margin_pct=12.1,
            shares_yoy_pct=12.4,
            facts_filed_through="2026-12-10",
        )
    )
    session.add(
        FiFloorScreen(
            screen_date="2026-12-22",
            ticker="PLAB",
            tier="ready",
            next_earnings_date="2027-02-24",
            next_earnings_estimated=True,
        )
    )
    session.commit()
    session.close()
    return url


def test_scan_symbol_reads_cached_streams_and_respects_as_of(tmp_path: Path) -> None:
    fixture_dir = tmp_path / "fixtures"
    _write_bars(fixture_dir, "PLAB", breakout=True, quiet=False)
    db_url = _seed_db(tmp_path / "fi.db")
    si_dir = tmp_path / "data" / "platform_cache" / "short_interest"
    si_dir.mkdir(parents=True)
    (si_dir / "PLAB.json").write_text(
        json.dumps(
            {
                "settlement_date": "2026-12-15",
                "short_interest_shares": 800000,
                "prior_short_interest_shares": 1000000,
                "prior_settlement_date": "2026-11-30",
            }
        ),
        encoding="utf-8",
    )
    payload = scan_symbol(
        "PLAB",
        as_of=AS_OF,
        skill_dir=tmp_path,
        db_url=db_url,
        fixture_dir=fixture_dir,
    )
    assert payload["ok"] is True
    assert payload["honesty_notice"] == HONESTY_NOTICE
    streams = payload["streams"]
    assert streams["price"]["status"] == "ok"
    assert streams["insiders"]["status"] == "ok"
    assert streams["insiders"]["values"]["cluster_buy"] is True
    assert "0000000003" not in (streams["insiders"]["values"]["cluster_buy_insiders"] or [])
    assert streams["xbrl"]["status"] == "ok"
    assert streams["dilution"]["values"]["shares_yoy_pct"] == 12.4
    future_hidden = scan_symbol(
        "PLAB",
        as_of="2026-12-01",
        skill_dir=tmp_path,
        db_url=db_url,
        fixture_dir=fixture_dir,
    )
    assert future_hidden["streams"]["filing_intel"]["status"] == "missing" or (
        future_hidden["streams"]["filing_intel"]["values"].get("has_material_change") is not True
    )


def test_short_interest_cache_and_future_snapshot_fail_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    si_dir = tmp_path / "si"
    si_dir.mkdir()
    (si_dir / "PLAB.json").write_text(
        json.dumps({"settlement_date": "2027-01-15", "short_interest_shares": 1, "prior_short_interest_shares": 2}),
        encoding="utf-8",
    )
    monkeypatch.setenv("SYNAPSE_SHORT_INTEREST_DIR", str(si_dir))
    payload = scan_symbol("PLAB", as_of=AS_OF, skill_dir=tmp_path, overrides=None)
    assert payload["streams"]["short_interest"]["status"] == "missing"
    assert "newer than as_of" in (payload["streams"]["short_interest"]["coverage_note"] or "")


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    fixture_dir = tmp_path / "fixtures"
    _write_bars(fixture_dir, "PLAB", breakout=True, quiet=False)
    db_url = _seed_db(tmp_path / "fi.db")
    si_dir = tmp_path / "si"
    si_dir.mkdir()
    (si_dir / "PLAB.json").write_text(
        json.dumps(
            {
                "settlement_date": "2026-12-15",
                "short_interest_shares": 800000,
                "prior_short_interest_shares": 1000000,
                "prior_settlement_date": "2026-11-30",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("SYNAPSE_SKILL_DIR", str(tmp_path))
    monkeypatch.setenv("SYNAPSE_DB_URL", db_url)
    monkeypatch.setenv("SYNAPSE_FIXTURE_DIR", str(fixture_dir))
    monkeypatch.setenv("SYNAPSE_SHORT_INTEREST_DIR", str(si_dir))
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_api_universe_filter_and_symbol_route(client: TestClient) -> None:
    universe = client.get("/api/platform/synapses?kind=divergence&limit=50&as_of=2026-12-29")
    assert universe.status_code == 200
    body = universe.json()
    assert body["ok"] is True
    data = body["data"]
    assert data["honesty_notice"] == HONESTY_NOTICE
    assert data["kind"] == "divergence"
    assert all(row["kind"] == "divergence" for row in data["findings"])
    one = client.get("/api/platform/synapses/PLAB?as_of=2026-12-29")
    assert one.status_code == 200
    payload = one.json()["data"]
    assert payload["symbol"] == "PLAB"
    assert payload["read_only"] is True
    assert payload["places_order"] is False
    assert "honesty_notice" in payload
    assert payload["streams"]["price"]["status"] == "ok"


def test_api_rejects_bad_symbol_kind_and_as_of(client: TestClient) -> None:
    bad_symbol = client.get("/api/platform/synapses/not_a_ticker")
    assert bad_symbol.json()["ok"] is False
    bad_kind = client.get("/api/platform/synapses?kind=alpha")
    assert bad_kind.json()["ok"] is False
    bad_as_of = client.get("/api/platform/synapses?as_of=12-29-2026")
    assert bad_as_of.json()["ok"] is False


@pytest.mark.raw_auth
def test_api_requires_operator_key(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEB_API_KEY", "synthetic-key")
    assert client.get("/api/platform/synapses/PLAB").status_code == 401
    assert client.get("/api/platform/synapses/PLAB", headers={"X-API-Key": "synthetic-key"}).status_code == 200


def test_parse_as_of_and_invalid_symbol() -> None:
    assert parse_as_of("2026-12-29") == "2026-12-29"
    assert parse_as_of("2026-13-01") is None
    bad = scan_symbol("$$$$", as_of=AS_OF, overrides=_base_streams())
    assert bad["ok"] is False
    assert bad["error"] == "invalid_symbol"


def test_universe_scan_limit(tmp_path: Path) -> None:
    fixture_dir = tmp_path / "fixtures"
    _write_bars(fixture_dir, "PLAB", breakout=True)
    db_url = _seed_db(tmp_path / "fi.db")
    payload = scan_universe(
        as_of=AS_OF,
        kind="convergence",
        limit=1,
        skill_dir=tmp_path,
        db_url=db_url,
        fixture_dir=fixture_dir,
        symbols=["PLAB"],
    )
    assert payload["ok"] is True
    assert payload["limit"] == 1
    assert len(payload["findings"]) <= 1
    assert payload["honesty_notice"] == HONESTY_NOTICE


def test_does_not_read_repo_dotenv() -> None:
    text = (SKILL / "research" / "synapse_engine.py").read_text(encoding="utf-8")
    assert ".env" not in text
    route = (SKILL / "webapp" / "routes" / "synapses.py").read_text(encoding="utf-8")
    assert ".env" not in route
