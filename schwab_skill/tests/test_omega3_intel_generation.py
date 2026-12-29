"""Older Position Intel generations cannot overwrite newer research."""

from __future__ import annotations

import time

from webapp.position_intel_service import IntelCacheKey, IntelContext, PayloadEntry, PayloadStore


def test_older_generation_cannot_overwrite_newer_payload() -> None:
    store = PayloadStore()
    ctx = IntelContext("op-a", "acct-a", "read", "cfg-1", "model-1")
    newer = PayloadEntry(
        key=IntelCacheKey(ctx, "AAPL", "2026-12-28T20:00:00Z"),
        payload={"meta": {"tag": "newer"}},
        stored_at=time.time(),
        generation=2,
        job_id="job-new",
    )
    older = PayloadEntry(
        key=IntelCacheKey(ctx, "AAPL", "2026-12-28T19:00:00Z"),
        payload={"meta": {"tag": "older"}},
        stored_at=time.time(),
        generation=1,
        job_id="job-old",
    )
    assert store.put(newer) is True
    assert store.put(older) is False
    latest = store.latest(ctx, "AAPL")
    assert latest is not None
    assert latest.generation == 2
    assert latest.payload["meta"]["tag"] == "newer"
