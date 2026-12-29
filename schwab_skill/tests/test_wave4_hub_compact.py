"""Wave IV: compact backtest-hub summary keeps history reachable by run id."""

from __future__ import annotations

from webapp.backtest_hub import compact_hub_payload, compact_leaderboard_for_hub, compact_run_for_hub


def test_compact_run_drops_briefing_but_keeps_identity() -> None:
    run = {
        "id": "abc",
        "status": "success",
        "has_result": True,
        "display_label": "S&P 500 · Stage 2",
        "spec": {
            "universe_preset": "sp500",
            "strategy_ids": ["stage2"],
            "tickers": [f"T{i}" for i in range(40)],
            "overrides": {"hold_days": 40, "notes": "x" * 400},
        },
        "briefing": {"short": {"verdict": "ok"}, "drivers": [{"text": "long"}]},
        "next_steps": [{"id": "requeue", "why": "again"}],
        "result_summary": {
            "total_trades": 80,
            "profit_factor_net": 1.2,
            "execution_clock": "unstamped",
            "entry_fill": "next_open",
            "trade_ranks": {"best": [{"ticker": "AAA"}], "worst": []},
        },
        "horizon_actions": [
            {
                "years": 5,
                "label": "Test last 5 years",
                "available": True,
                "cta": {"kind": "queue_spec", "label": "Test last 5 years", "spec": {"overrides": {"x": "y" * 200}}},
            }
        ],
        "outcome": {"headline": "Done", "tone": "ok", "summary": "Finished"},
    }
    compact = compact_run_for_hub(run)
    assert compact is not None
    assert compact["id"] == "abc"
    assert compact["result_summary"]["total_trades"] == 80
    assert compact["result_summary"]["profit_factor_net"] == 1.2
    assert compact["result_summary"]["execution_clock"] == "unstamped"
    assert compact["result_summary"]["entry_fill"] == "next_open"
    empty = compact_run_for_hub(
        {
            "id": "empty",
            "status": "success",
            "result_summary": {"total_trades": 0, "profit_factor_net": None, "execution_clock": "unstamped"},
        }
    )
    assert empty is not None
    assert empty["result_summary"]["profit_factor_net"] is None
    assert empty["result_summary"]["total_trades"] == 0
    assert "trade_ranks" not in compact["result_summary"]
    assert "briefing" not in compact
    assert "next_steps" not in compact
    assert "overrides" not in compact["spec"]
    assert compact["spec"]["ticker_count"] == 40
    assert "tickers" not in compact["spec"]
    assert "queue_position" not in compact
    assert compact["horizon_actions"][0]["years"] == 5
    assert compact["horizon_actions"][0]["available"] is True
    assert compact["horizon_actions"][0]["cta"] == {"kind": "queue_spec", "label": "Test last 5 years"}
    assert "spec" not in (compact["horizon_actions"][0]["cta"] or {})
    assert "display_subtitle" not in compact


def test_compact_hub_marks_summary_view() -> None:
    hub = {
        "queue": {"busy": False},
        "runs": [{"id": "r1", "status": "queued", "spec": {}, "horizon_actions": []}],
        "latest_run": {"id": "r1", "status": "queued", "spec": {}},
        "latest_success": None,
        "related": [{"kind": "slo", "title": "SLO", "exists": False, "detail": {"failures": ["x"]}}],
        "leaderboard": {"qualified": [], "thin": [], "criteria": {"min_trades": 35}},
    }
    compact = compact_hub_payload(hub)
    assert compact["view"] == "summary"
    assert compact["detail_path"] == "/api/backtest-runs/{id}"
    assert "detail" not in compact["related"][0]
    assert compact["runs"][0]["id"] == "r1"
    assert "latest_run" not in compact


def test_compact_leaderboard_keeps_board_filters_and_drops_unused_fields() -> None:
    board = compact_leaderboard_for_hub(
        {
            "qualified": [
                {
                    "id": "q1",
                    "display_label": "Nasdaq-100 · Stage 2",
                    "profit_factor_net": 1.4,
                    "execution_clock": "next_open_pending",
                    "entry_fill": "next_open",
                    "total_trades": 120,
                    "win_rate_net": 0.51,
                    "total_return_net_pct": 12.0,
                    "max_drawdown_net_pct": 8.0,
                    "window_years": 5,
                    "universe_id": "nasdaq100",
                    "strategy_ids": ["stage2"],
                    "trust_tier": "medium",
                    "trust_label": "Review",
                    "variant_count": 2,
                    "fallback_share": 0.1,
                    "membership_filter_mode": "named_universe_live_constituents",
                    "not_schwab_clean": True,
                    "live_membership": True,
                    "robustness_score": 0.8,
                    "robustness_pf_min": 1.1,
                    "rank": 1,
                    "reason": "ok",
                    "status": "success",
                    "created_at": "2026-12-28T00:00:00Z",
                    "horizon_actions": [
                        {
                            "years": 8,
                            "label": "Test last 8 years",
                            "available": True,
                            "reason": "new window",
                            "cta": {"kind": "queue_spec", "label": "Test last 8 years", "spec": {"x": 1}},
                        }
                    ],
                }
            ],
            "thin": [],
        }
    )
    row = board["qualified"][0]
    assert row["id"] == "q1"
    assert row["universe_id"] == "nasdaq100"
    assert row["window_years"] == 5
    assert row["horizon_actions"][0]["years"] == 8
    assert row["horizon_actions"][0]["available"] is True
    assert "cta" not in row["horizon_actions"][0]
    assert "existing_run_id" not in row["horizon_actions"][0]
    assert row["profit_factor_net"] == 1.4
    assert row["execution_clock"] == "next_open_pending"
    assert row["entry_fill"] == "next_open"
    assert row["total_trades"] == 120
    assert "win_rate_net" not in row
    assert "created_at" not in row
    assert "membership_filter_mode" not in row
    assert "cluster_pf_min" not in row
    assert row["not_schwab_clean"] is True
    assert row["live_membership"] is True
