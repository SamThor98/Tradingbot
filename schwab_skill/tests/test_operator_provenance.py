"""Operator provenance badges stay tied to the fields the API actually sends."""

from __future__ import annotations

from pathlib import Path

from data_provenance import infer_operator_kind, operator_provenance
from sector_strength import get_sector_heatmap


def test_infer_kind_does_not_call_a_schwab_quote_live_when_it_is_stale() -> None:
    assert infer_operator_kind(source="schwab", is_stale=False) == "live"
    assert infer_operator_kind(source="schwab", is_stale=True) == "delayed"
    assert infer_operator_kind(source="yfinance") == "vendor"
    assert infer_operator_kind(source="unknown") == "missing"


def test_operator_provenance_leaves_as_of_empty() -> None:
    payload = operator_provenance(kind="live", source="schwab account positions", as_of=None)
    assert payload["as_of"] is None
    assert payload["kind"] == "live"
    assert payload["fetched_at"]


def test_heatmap_does_not_treat_missing_spy_as_zero(monkeypatch) -> None:
    import sector_strength

    monkeypatch.setattr(sector_strength, "_get_sector_performance", lambda _auth, _skill: {"XLK": 0.05})
    monkeypatch.setattr(sector_strength, "_fetch_perf_yfinance", lambda _sym, _days: None)
    out = get_sector_heatmap(object(), Path("."))
    assert out["spy_available"] is False
    assert out["spy_return"] is None
    assert out["winning_count"] is None
    assert out["rows"]
    assert all(row["winning"] is None for row in out["rows"])
    assert all(row["vs_spy"] is None for row in out["rows"])
    assert out["provenance"]["kind"] == "missing"
    assert "omitted" in str(out["provenance"]["note"])
