"""Direct isolated route regression: no HTTPX, DB session or provider call."""

from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

from webapp.routes import research_desk as operator
from webapp.routes import tenant_research_desk as tenant
from webapp.security import get_current_user


def test_measured_screener_direct_principal_isolation(monkeypatch, tmp_path: Path) -> None:
    # Verify the actual registered route keeps the JWT dependency. The direct
    # invocation below tests data flow, not HTTP authentication transport.
    route = next(r for r in tenant.router.routes if getattr(r, "path", "") == "/api/research-desk/screener")
    assert any(dep.call is get_current_user for dep in cast(Any, route).dependant.dependencies)
    db = object()
    seen = []

    def tenant_scan(session, user_id):
        assert session is db
        ticker = "AAA" if user_id == "synth-tenant-a" else "BBB"
        return {"signals": [{"ticker": ticker, "stage2": True, "signal_score": 0}], "at": "2026-01-03"}

    def tenant_bars(session, user_id, tickers):
        assert session is db
        seen.append((user_id, tickers))
        return {ticker: [10.0] * 21 for ticker in tickers}

    @contextmanager
    def skill_dir(session, user_id):
        assert session is db
        assert user_id in {"synth-tenant-a", "synth-tenant-b"}
        yield tmp_path / user_id

    def forbidden(*args, **kwargs):
        raise AssertionError("Unscoped operator source or provider must not be called")

    monkeypatch.setattr(tenant, "_tenant_last_scan", tenant_scan)
    monkeypatch.setattr(tenant, "_tenant_bars_map", tenant_bars)
    monkeypatch.setattr(tenant, "tenant_skill_dir", skill_dir)
    monkeypatch.setattr("config.get_sharadar_enabled", lambda *_: False)
    monkeypatch.setattr(operator, "_floor_rows", forbidden)
    monkeypatch.setattr(tenant, "_cached_sharadar", forbidden)

    results = []
    for user_id, ticker in (("synth-tenant-a", "AAA"), ("synth-tenant-b", "BBB")):
        user = SimpleNamespace(id=user_id, email=f"{user_id}@example.test", auth_provider="supabase")
        response = tenant.tenant_research_screener(user=cast(Any, user), db=cast(Any, db))
        assert response.ok is True
        payload = response.data
        assert isinstance(payload, dict)
        assert [row["ticker"] for row in payload["rows"]] == [ticker]
        assert payload["rows"][0]["filing_ready"] is None
        assert payload["rows"][0]["ret_20"] == 0
        assert payload["source_counts"]["filing_ready"] == 0
        assert payload["source_counts"]["signal_score"] == 1
        floor = next(item for item in payload["screens"] if item["id"] == "filing_ready")
        assert floor["available"] is False and floor["count"] is None
        assert floor["unknown_count"] == 1
        assert any(gap["id"] == "filing_scope" for gap in payload["source_gaps"])
        blob = json.dumps(payload)
        assert "D:\\\\TradingBot" not in blob and "D:/TradingBot" not in blob
        results.append(payload)
    assert results[0] != results[1]
    assert seen == [("synth-tenant-a", ["AAA"]), ("synth-tenant-b", ["BBB"])]
