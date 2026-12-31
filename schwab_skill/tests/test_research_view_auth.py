"""Every macro, company-evidence, stage, and digest route rejects callers without credentials.

Uses the real dependencies, not overrides, and walks the routers so a new route
cannot be added without a check.
"""

from __future__ import annotations

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from webapp.routes import research_company_evidence, research_macro_canonical, research_stage_digest

QUERY = "as_of=2026-12-29&ticker=MSFT"
OPERATOR_ROUTERS = {
    "company": (research_company_evidence.operator_router, 5),
    "macro": (research_macro_canonical.operator_router, 2),
    "stage_digest": (research_stage_digest.router, 2),
}
TENANT_ROUTERS = {
    "company": (research_company_evidence.tenant_router, 5),
    "macro": (research_macro_canonical.tenant_router, 2),
}


def _client(router: APIRouter) -> tuple[TestClient, list[str]]:
    app = FastAPI()
    app.include_router(router)
    routes = [route for route in router.routes if isinstance(route, APIRoute)]
    assert all(route.methods == {"GET"} for route in routes)
    return TestClient(app), [route.path for route in routes]


@pytest.mark.raw_auth
@pytest.mark.parametrize("name", sorted(OPERATOR_ROUTERS))
@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "wrong-key"}])
def test_operator_routes_need_the_real_key(name: str, headers: dict[str, str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.setenv("WEB_API_KEY", "test-only-key")
    router, count = OPERATOR_ROUTERS[name]
    client, paths = _client(router)
    assert len(paths) == count
    for path in paths:
        assert client.get(f"{path}?{QUERY}", headers=headers).status_code in {401, 403}, path


@pytest.mark.raw_auth
@pytest.mark.parametrize("name", sorted(TENANT_ROUTERS))
def test_tenant_routes_need_a_signed_in_user(name: str) -> None:
    router, count = TENANT_ROUTERS[name]
    client, paths = _client(router)
    assert len(paths) == count
    for path in paths:
        assert client.get(f"{path}?{QUERY}").status_code in {401, 403}, path
