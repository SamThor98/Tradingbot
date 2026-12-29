"""Tenant research desk must not read unscoped local filing or watchlist stores."""

from __future__ import annotations

from pathlib import Path

TENANT = Path(__file__).resolve().parent.parent / "webapp" / "routes" / "tenant_research_desk.py"


def test_tenant_research_desk_does_not_import_local_filing_loaders() -> None:
    source = TENANT.read_text(encoding="utf-8")
    assert "_events" not in source
    assert "_floor_rows" not in source
    assert "_watchlist" not in source
    assert "seed_watchlist" not in source
    assert "filing_scope" in source
    assert "decision-inbox" in source
