"""Hermetic four-pillar screener: ranking, Pillar 3 tiers, Discord silence, API."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.capital_flow_scanner import in_close_blackout
from core.four_pillar_screener import (
    build_bench_feed,
    build_discord_candidates_payload,
    discord_hook_enabled,
    filter_four_pillar_snapshot,
    load_latest_four_pillar_snapshot,
    load_ready_bench_tickers,
    maybe_send_discord_candidates,
    persist_four_pillar_snapshot,
    rank_candidates,
    run_four_pillar_screen,
    score_candidate,
)
from core.four_pillars_config import clear_four_pillars_config_cache, pillar_4_label
from webapp.routes.four_pillar_screener import router
from webapp.routes.ready_bench import router as ready_bench_router

CHICAGO = ZoneInfo("America/Chicago")


def _pillar(pillar_id: str, score: int | None) -> dict[str, Any]:
    passed = bool(score is not None and score >= 4)
    return {
        "id": pillar_id,
        "label": pillar_id,
        "score": score,
        "passed": passed,
        "status": "measured" if score is not None else "unmeasured",
        "evidence": {"note": f"{pillar_id} fixture"},
    }


def _brief(
    ticker: str,
    *,
    scores: tuple[int | None, int | None, int | None, int | None] = (4, 4, 4, 4),
    instant: list[str] | None = None,
    event_summary: str = "Phase 3 readout",
    change_type: str = "phase_3",
) -> dict[str, Any]:
    reasons = list(instant or [])
    return {
        "ticker": ticker,
        "as_of": "2026-12-30",
        "verdict": "INSTANT_PASS" if reasons else "NOT_ALL_FOUR_HIGH",
        "instant_pass_reasons": reasons,
        "instant_pass_rules": [{"id": item, "triggered": True} for item in reasons],
        "pillars": [
            _pillar("capital_flows", scores[0]),
            _pillar("price_action_confirms", scores[1]),
            {
                **_pillar("catalyst_significance", scores[2]),
                "evidence": {
                    "note": "fixture catalyst",
                    "events": [{"summary": event_summary, "change_type": change_type, "direction": "bullish"}],
                },
            },
            _pillar("quality_growth_business", scores[3]),
        ],
    }


def _flow_row(ticker: str, score: float) -> dict[str, Any]:
    return {
        "ticker": ticker,
        "flow_score": score,
        "composite_score": score,
        "up_down_vol_ratio_20d": 1.5,
        "accum_days_20d": 8,
        "absorbed_levels_count": 2,
        "as_of": "2026-12-30",
    }


def _filing_for(summary: str, change_type: str) -> dict[str, Any]:
    return {
        "events": [{"summary": summary, "change_type": change_type, "direction": "bullish"}],
        "filings": [{"form": "8-K", "items": ""}],
    }


@pytest.fixture(autouse=True)
def _silence_discord_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.delenv("FOUR_PILLAR_DISCORD_ENABLED", raising=False)
    monkeypatch.delenv("FOUR_PILLARS_CONFIG_PATH", raising=False)
    monkeypatch.delenv("CATALYST_TIERS_CONFIG_PATH", raising=False)
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://example.invalid/hooks/never-send")
    clear_four_pillars_config_cache()
    yield
    clear_four_pillars_config_cache()


def test_ranking_order_instant_pass_pillars_tier_flow_ticker() -> None:
    rows = [
        {
            "ticker": "ZZZ",
            "instant_pass_failed": False,
            "pillars_passed": 4,
            "all_four_pass": True,
            "catalyst_tier": 1,
            "catalyst_tier_rank": 1,
            "flow_composite_score": 50.0,
        },
        {
            "ticker": "AAA",
            "instant_pass_failed": True,
            "pillars_passed": 4,
            "all_four_pass": True,
            "catalyst_tier": 1,
            "catalyst_tier_rank": 1,
            "flow_composite_score": 99.0,
        },
        {
            "ticker": "BBB",
            "instant_pass_failed": False,
            "pillars_passed": 3,
            "all_four_pass": False,
            "catalyst_tier": 1,
            "catalyst_tier_rank": 1,
            "flow_composite_score": 90.0,
        },
        {
            "ticker": "CCC",
            "instant_pass_failed": False,
            "pillars_passed": 4,
            "all_four_pass": True,
            "catalyst_tier": 2,
            "catalyst_tier_rank": 2,
            "flow_composite_score": 80.0,
        },
        {
            "ticker": "DDD",
            "instant_pass_failed": False,
            "pillars_passed": 4,
            "all_four_pass": True,
            "catalyst_tier": 1,
            "catalyst_tier_rank": 1,
            "flow_composite_score": 70.0,
        },
        {
            "ticker": "EEE",
            "instant_pass_failed": False,
            "pillars_passed": 4,
            "all_four_pass": True,
            "catalyst_tier": 1,
            "catalyst_tier_rank": 1,
            "flow_composite_score": 70.0,
        },
    ]
    ranked = rank_candidates(rows)
    assert [row["ticker"] for row in ranked] == ["DDD", "EEE", "ZZZ", "CCC", "BBB", "AAA"]
    assert [row["rank"] for row in ranked] == [1, 2, 3, 4, 5, 6]


def test_tier_3_and_4_cannot_pass_pillar_3() -> None:
    briefs = {
        "TIER1": _brief("TIER1", event_summary="Phase 3 readout", change_type="phase_3"),
        "TIER2": _brief("TIER2", event_summary="Company reports earnings", change_type="earnings"),
        "TIER3": _brief("TIER3", event_summary="Investor day next week", change_type="investor_day"),
        "TIER4": _brief("TIER4", event_summary="Analyst upgrade and price target", change_type="upgrade"),
    }
    filings = {
        "TIER1": _filing_for("Phase 3 readout", "phase_3"),
        "TIER2": _filing_for("Company reports earnings", "earnings"),
        "TIER3": _filing_for("Investor day next week", "investor_day"),
        "TIER4": _filing_for("Analyst upgrade and price target", "upgrade"),
    }
    scored = {
        ticker: score_candidate(
            ticker,
            brief=briefs[ticker],
            filing=filings[ticker],
            bench_members=set(),
        )
        for ticker in briefs
    }
    assert scored["TIER1"]["catalyst_tier"] == 1
    assert scored["TIER1"]["pillar_states"]["p3_catalyst"]["state"] == "pass"
    assert scored["TIER2"]["catalyst_tier"] == 2
    assert scored["TIER2"]["pillar_states"]["p3_catalyst"]["state"] == "pass"
    assert scored["TIER3"]["catalyst_tier"] == 3
    assert scored["TIER3"]["pillar_states"]["p3_catalyst"]["state"] == "fail"
    assert scored["TIER3"]["all_four_pass"] is False
    assert scored["TIER4"]["catalyst_tier"] == 4
    assert scored["TIER4"]["pillar_states"]["p3_catalyst"]["state"] == "fail"
    assert scored["TIER4"]["pillars_passed"] == 3


def test_instant_pass_is_demoted_in_rank(tmp_path: Path) -> None:
    briefs = {
        "LEAD": _brief("LEAD", instant=["heavy_dilution"]),
        "NEXT": _brief("NEXT"),
    }

    def builder(ticker: str) -> dict[str, Any]:
        return briefs[ticker]

    snapshot = run_four_pillar_screen(
        persist=True,
        output_path=tmp_path / "four.json",
        flow_snapshot={"as_of": "2026-12-30", "rows": [_flow_row("LEAD", 99.0), _flow_row("NEXT", 10.0)]},
        brief_builder=builder,
        filing_loader=lambda ticker: _filing_for("Phase 3 readout", "phase_3"),
        bench_tickers=[],
        extra_tickers=["LEAD", "NEXT"],
        flow_top=40,
    )
    assert [row["ticker"] for row in snapshot["rows"]] == ["NEXT", "LEAD"]
    assert snapshot["rows"][0]["instant_pass_failed"] is False
    assert snapshot["rows"][1]["instant_pass_failed"] is True
    assert snapshot["rows"][1]["instant_pass_reasons"] == ["heavy_dilution"]


def test_bench_feed_structure(tmp_path: Path) -> None:
    briefs = {
        "NTCT": _brief("NTCT", scores=(4, 4, 4, 3)),
        "WEAK": _brief("WEAK", scores=(3, 3, 2, 2), event_summary="Investor day", change_type="investor_day"),
        "FULL": _brief("FULL"),
    }

    snapshot = run_four_pillar_screen(
        persist=True,
        output_path=tmp_path / "bench.json",
        flow_snapshot={"rows": [_flow_row("FULL", 88.0), _flow_row("WEAK", 12.0)]},
        brief_builder=lambda ticker: briefs[ticker],
        filing_loader=lambda ticker: (
            _filing_for("Investor day", "investor_day")
            if ticker == "WEAK"
            else _filing_for("Phase 3 readout", "phase_3")
        ),
        bench_tickers=["NTCT"],
        extra_tickers=[],
    )
    feed = snapshot["bench_feed"]
    tickers = [row["ticker"] for row in feed]
    assert "NTCT" in tickers
    assert "FULL" in tickers
    assert "WEAK" not in tickers
    required = {"ticker", "rank", "pillars_passed", "catalyst_tier", "flow_score", "brief_url", "bench_member", "summary"}
    for row in feed:
        assert required <= set(row)
        assert str(row["brief_url"]).startswith("/api/research-briefs/")
    rebuilt = build_bench_feed(snapshot["rows"])
    assert rebuilt == feed


def test_discord_disabled_by_default_even_with_webhook(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, dict[str, Any]]] = []

    def poster(url: str, payload: dict[str, Any]) -> None:
        calls.append((url, payload))

    def boom(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("HTTP must not be called while Discord is disabled")

    monkeypatch.setattr("requests.post", boom)
    snapshot = {"rows": [{"rank": 1, "ticker": "NTCT", "pillars_passed": 4, "flow_score": 70.0}]}
    result = maybe_send_discord_candidates(snapshot, poster=poster)
    assert result == {"sent": False, "enabled": False, "reason": "disabled_by_default_silence_rule"}
    assert calls == []
    forced = maybe_send_discord_candidates(snapshot, enabled=True, poster=poster)
    assert forced["sent"] is False
    assert forced["reason"] == "disabled_by_default_silence_rule"
    assert calls == []
    assert discord_hook_enabled() is False


def test_discord_payload_and_mocked_poster_when_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOUR_PILLAR_DISCORD_ENABLED", "1")
    calls: list[tuple[str, dict[str, Any]]] = []

    def poster(url: str, payload: dict[str, Any]) -> dict[str, str]:
        calls.append((url, payload))
        return {"ok": "true"}

    snapshot = {
        "as_of": "2026-12-30",
        "rows": [
            {
                "rank": 1,
                "ticker": "NTCT",
                "pillars_passed": 4,
                "catalyst_tier_label": "T1 Binary",
                "flow_score": 81.2,
                "bench_member": True,
            }
        ],
    }
    payload = build_discord_candidates_payload(snapshot, max_items=10)
    assert payload["embeds"][0]["title"] == "Four-Pillar Candidates"
    assert "NTCT" in payload["embeds"][0]["fields"][0]["name"]
    result = maybe_send_discord_candidates(
        snapshot,
        webhook_url="https://example.invalid/hooks/mock",
        poster=poster,
    )
    assert result["sent"] is True
    assert result["enabled"] is True
    assert len(calls) == 1
    assert calls[0][0] == "https://example.invalid/hooks/mock"
    assert "hooks/mock" not in json.dumps(result)


def test_close_blackout_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    blackout = datetime(2026, 12, 31, 15, 30, tzinfo=CHICAGO)
    open_hour = datetime(2026, 12, 31, 10, 0, tzinfo=CHICAGO)
    assert in_close_blackout(blackout) is True
    assert in_close_blackout(open_hour) is False
    skipped = run_four_pillar_screen(persist=False, refuse_blackout=True, now=blackout, bench_tickers=[], extra_tickers=[])
    assert skipped["status"] == "skipped"
    assert skipped["reason"] == "close_blackout"

    import importlib.util
    import sys

    script = Path(__file__).resolve().parents[1] / "scripts" / "run_four_pillar_screen.py"
    spec = importlib.util.spec_from_file_location("run_four_pillar_screen", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(
        "core.capital_flow_scanner.chicago_now",
        lambda now=None: datetime(2026, 12, 31, 16, 45, 30, tzinfo=CHICAGO),
    )
    monkeypatch.setattr(sys, "argv", ["run_four_pillar_screen.py"])
    assert module.main() == 2


def test_load_persist_and_filters(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "latest.json"
    monkeypatch.setenv("FOUR_PILLAR_SCREENER_OUTPUT", str(path))
    missing = load_latest_four_pillar_snapshot()
    assert missing["status"] == "unrun"
    payload = {
        "schema_id": "four_pillar_screener_v1",
        "status": "ok",
        "rows": [
            {
                "ticker": "NTCT",
                "rank": 1,
                "pillars_passed": 4,
                "catalyst_tier": 1,
                "bench_member": True,
                "instant_pass_failed": False,
                "flow_score": 80.0,
                "brief_url": "/api/research-briefs/NTCT",
                "summary": "4/4",
            },
            {
                "ticker": "WEAK",
                "rank": 2,
                "pillars_passed": 1,
                "catalyst_tier": 3,
                "bench_member": False,
                "instant_pass_failed": True,
                "flow_score": 10.0,
                "brief_url": "/api/research-briefs/WEAK",
                "summary": "1/4",
            },
        ],
        "bench_feed": [],
    }
    persist_four_pillar_snapshot(payload, path)
    loaded = load_latest_four_pillar_snapshot()
    assert loaded["rows"][0]["ticker"] == "NTCT"
    filtered = filter_four_pillar_snapshot(loaded, min_pillars=3, hide_instant_pass=True, bench_only=True, tier=1)
    assert [row["ticker"] for row in filtered["rows"]] == ["NTCT"]


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_api_get_filters_and_post_never_sends_discord(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "api.json"
    monkeypatch.setenv("FOUR_PILLAR_SCREENER_OUTPUT", str(path))
    persist_four_pillar_snapshot(
        {
            "schema_id": "four_pillar_screener_v1",
            "status": "ok",
            "as_of": "2026-12-30",
            "rows": [
                {
                    "ticker": "NTCT",
                    "rank": 1,
                    "pillars_passed": 4,
                    "catalyst_tier": 1,
                    "bench_member": True,
                    "instant_pass_failed": False,
                    "flow_score": 80.0,
                    "brief_url": "/api/research-briefs/NTCT",
                    "summary": "4/4",
                    "pillar_states": {
                        "p1_flow": {"state": "pass", "summary": "ok"},
                        "p2_price": {"state": "pass", "summary": "ok"},
                        "p3_catalyst": {"state": "pass", "summary": "ok"},
                        "p4_quality": {"state": "pass", "summary": "ok"},
                    },
                },
                {
                    "ticker": "NOISE",
                    "rank": 2,
                    "pillars_passed": 2,
                    "catalyst_tier": 4,
                    "bench_member": False,
                    "instant_pass_failed": True,
                    "flow_score": 11.0,
                    "brief_url": "/api/research-briefs/NOISE",
                    "summary": "2/4",
                },
            ],
            "bench_feed": [
                {
                    "ticker": "NTCT",
                    "rank": 1,
                    "pillars_passed": 4,
                    "catalyst_tier": 1,
                    "flow_score": 80.0,
                    "brief_url": "/api/research-briefs/NTCT",
                    "bench_member": True,
                    "summary": "4/4",
                }
            ],
        },
        path,
    )
    client = _client()
    got = client.get("/api/four-pillar-screener")
    assert got.status_code == 200
    body = got.json()
    assert body["ok"] is True
    assert body["data"]["discord_hook_enabled"] is False
    assert body["data"]["bench_feed"][0]["ticker"] == "NTCT"
    assert body["data"]["pillar_4_label"]
    assert body["data"]["pillar_labels"]["pillar_4"] == body["data"]["pillar_4_label"]
    assert "Quality" not in str(body["data"]["pillar_4_label"])
    filtered = client.get(
        "/api/four-pillar-screener",
        params={"min_pillars": 3, "tier": 1, "bench_only": True, "hide_instant_pass": True},
    )
    assert [row["ticker"] for row in filtered.json()["data"]["rows"]] == ["NTCT"]

    sent: list[str] = []

    def boom(*_args: Any, **_kwargs: Any) -> Any:
        sent.append("http")
        raise AssertionError("POST run must never send Discord")

    monkeypatch.setattr("requests.post", boom)
    monkeypatch.setattr("webapp.routes.four_pillar_screener.in_close_blackout", lambda: False)

    def fake_run(**_kwargs: Any) -> dict[str, Any]:
        return {
            "schema_id": "four_pillar_screener_v1",
            "status": "ok",
            "rows": [],
            "candidates": [],
            "bench_feed": [],
            "discord_hook_enabled": False,
        }

    monkeypatch.setattr("webapp.routes.four_pillar_screener.run_four_pillar_screen", fake_run)
    ran = client.post("/api/four-pillar-screener/run")
    assert ran.status_code == 200
    assert ran.json()["ok"] is True
    assert ran.json()["data"]["discord_send"]["sent"] is False
    assert sent == []


def test_api_post_blackout_is_409(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webapp.routes.four_pillar_screener.in_close_blackout", lambda: True)
    client = _client()
    ran = client.post("/api/four-pillar-screener/run")
    assert ran.status_code == 409
    assert ran.json()["detail"] == "close_blackout"


@pytest.mark.raw_auth
def test_routes_require_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEB_API_KEY", "four-pillar-operator-key")
    client = _client()
    denied_get = client.get("/api/four-pillar-screener")
    denied_post = client.post("/api/four-pillar-screener/run")
    assert denied_get.status_code in {401, 503}
    assert denied_post.status_code in {401, 503}
    headers = {"X-API-Key": "four-pillar-operator-key"}
    allowed = client.get("/api/four-pillar-screener", headers=headers)
    assert allowed.status_code == 200
    assert allowed.json()["ok"] is True


def test_config_driven_pillar4_label_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = Path(__file__).resolve().parents[1] / "config" / "catalyst_tiers.json"
    custom = tmp_path / "catalyst_tiers.json"
    payload = json.loads(source.read_text(encoding="utf-8"))
    payload["pillar4_inflection"]["name"] = "Custom inflection"
    custom.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setenv("CATALYST_TIERS_CONFIG_PATH", str(custom))
    clear_four_pillars_config_cache()
    assert pillar_4_label() == "Custom inflection"
    snapshot = run_four_pillar_screen(
        persist=True,
        output_path=tmp_path / "labeled.json",
        flow_snapshot={"rows": [_flow_row("NTCT", 70.0)]},
        brief_builder=lambda ticker: _brief(ticker),
        filing_loader=lambda ticker: _filing_for("Phase 3 readout", "phase_3"),
        bench_tickers=[],
        extra_tickers=["NTCT"],
    )
    assert snapshot["pillar_4_label"] == "Custom inflection"
    assert snapshot["pillar_labels"]["pillar_4"] == "Custom inflection"
    loaded = load_latest_four_pillar_snapshot(tmp_path / "labeled.json")
    assert loaded["pillar_4_label"] == "Custom inflection"
    monkeypatch.setenv("FOUR_PILLAR_SCREENER_OUTPUT", str(tmp_path / "labeled.json"))
    client = _client()
    api = client.get("/api/four-pillar-screener")
    assert api.status_code == 200
    assert api.json()["data"]["pillar_4_label"] == "Custom inflection"


def test_ready_bench_feed_reads_wave5_config_without_rewriting_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bench_path = Path(__file__).resolve().parents[1] / "config" / "ready_bench.json"
    before = bench_path.read_text(encoding="utf-8")
    tickers = load_ready_bench_tickers()
    assert "NTCT" in tickers
    assert "ETON" in tickers
    snapshot = run_four_pillar_screen(
        persist=True,
        output_path=tmp_path / "screen.json",
        flow_snapshot={"rows": [_flow_row("NTCT", 70.0)]},
        brief_builder=lambda ticker: _brief(ticker),
        filing_loader=lambda ticker: _filing_for("Phase 3 readout", "phase_3"),
        extra_tickers=[],
    )
    assert "NTCT" in snapshot["bench"]
    assert bench_path.read_text(encoding="utf-8") == before
    monkeypatch.setenv("FOUR_PILLAR_SCREENER_OUTPUT", str(tmp_path / "screen.json"))
    monkeypatch.setenv("READY_BENCH_COMPACT_DIR", str(tmp_path / "compact"))
    monkeypatch.setenv("READY_BENCH_PRICE_CACHE_DIR", str(tmp_path / "price_cache"))
    monkeypatch.setenv("READY_BENCH_FILING_DB", str(tmp_path / "missing-filing.db"))
    (tmp_path / "compact").mkdir()
    (tmp_path / "price_cache").mkdir()
    app = FastAPI()
    app.include_router(ready_bench_router)
    client = TestClient(app)
    desk = client.get("/api/ready-bench")
    assert desk.status_code == 200
    data = desk.json()["data"]
    assert data["places_order"] is False
    assert any(row.get("ticker") == "NTCT" for row in data.get("four_pillar_candidates") or [])
    assert bench_path.read_text(encoding="utf-8") == before


def test_screener_allows_shrinking_revenue_only_with_tier1() -> None:
    briefs = {
        "SHRINK2": _brief("SHRINK2", instant=["shrinking_revenue"], event_summary="Company reports earnings", change_type="earnings"),
        "SHRINK1": _brief("SHRINK1", instant=["shrinking_revenue"], event_summary="Phase 3 readout", change_type="phase_3"),
        "DILUTE": _brief("DILUTE", instant=["heavy_dilution"], event_summary="Phase 3 readout", change_type="phase_3"),
    }
    filings = {
        "SHRINK2": _filing_for("Company reports earnings", "earnings"),
        "SHRINK1": _filing_for("Phase 3 readout", "phase_3"),
        "DILUTE": _filing_for("Phase 3 readout", "phase_3"),
    }
    scored = {
        ticker: score_candidate(ticker, brief=briefs[ticker], filing=filings[ticker], bench_members=set())
        for ticker in briefs
    }
    assert scored["SHRINK2"]["catalyst_tier"] == 2
    assert scored["SHRINK2"]["instant_pass_failed"] is True
    assert "shrinking_revenue" in scored["SHRINK2"]["instant_pass_reasons"]
    assert scored["SHRINK1"]["catalyst_tier"] == 1
    assert scored["SHRINK1"]["instant_pass_failed"] is False
    assert "shrinking_revenue" not in scored["SHRINK1"]["instant_pass_reasons"]
    assert scored["DILUTE"]["instant_pass_failed"] is True
    assert "heavy_dilution" in scored["DILUTE"]["instant_pass_reasons"]
    assert scored["SHRINK1"]["pillar_4_label"]
    assert scored["SHRINK1"]["pillar_labels"]["pillar_4"] == scored["SHRINK1"]["pillar_4_label"]
