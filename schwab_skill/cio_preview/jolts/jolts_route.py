"""Unmounted read-only JOLTS GET handler. Query and operator checks precede disk I/O."""

from __future__ import annotations

import logging
from typing import Any

from jolts_static import CUTOFF, assemble, closed

LOG = logging.getLogger(__name__)

ROUTE = "/api/research-desk/jolts"


def query_ok(params: Any) -> bool:
    keys = list(params.keys())
    if not keys:
        return True
    unique = set(keys)
    if unique != {"as_of"}:
        return False
    if len(keys) != 1 or len(params.getlist("as_of")) != 1:
        return False
    return params.get("as_of") == CUTOFF


def research_jolts(request: Any, authorized: object = None, audience: object = None) -> dict[str, Any]:
    try:
        if authorized is not True:
            return {"ok": True, "data": closed("invalid", "operator_authorization_required"), "error": None}
        if audience != "operator":
            reason = "tenant_forbidden" if audience == "tenant" else "audience_forbidden"
            return {"ok": True, "data": closed("invalid", reason), "error": None}
        if not query_ok(request.query_params):
            return {"ok": True, "data": closed("invalid", "unexpected_query_parameter"), "error": None}
        keys = list(request.query_params.keys())
        as_of = CUTOFF if not keys else request.query_params.get("as_of")
        if as_of != CUTOFF:
            return {"ok": True, "data": closed("invalid", "cutoff_mismatch"), "error": None}
        return {"ok": True, "data": assemble(as_of, authorized, audience), "error": None}
    except Exception as exc:  # noqa: BLE001
        LOG.warning("%s failed: %s", ROUTE, type(exc).__name__)
        return {"ok": True, "data": closed("unavailable", "unavailable"), "error": None}
