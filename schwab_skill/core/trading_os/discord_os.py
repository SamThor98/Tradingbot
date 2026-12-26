"""Mobile-friendly Discord cards for TradingBot OS. Never logs the webhook."""

from __future__ import annotations

import logging
from typing import Any

LOG = logging.getLogger(__name__)


def _fmt(value: Any, suffix: str = "") -> str:
    if value is None or value == "":
        return "—"
    if isinstance(value, float):
        return f"{value:.2f}{suffix}"
    return f"{value}{suffix}"


def build_os_embed(kind: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Phone-readable recommendation: the numbers, why it matters, and the next step."""
    titles = {
        "pass": ("Ready for small live size", 0x2ECC71),
        "fail": ("Run missed the bar", 0x95A5A6),
        "crash": ("Research loop crashed", 0xE74C3C),
        "decision": ("Needs your decision", 0xF39C12),
        "progress": ("Research loop update", 0x3498DB),
    }
    title, color = titles.get(kind, ("TradingBot OS", 0x3498DB))
    strategy = str(payload.get("strategy") or "—")
    run_id = str(payload.get("run_id") or "—")
    fields = [
        {"name": "Strategy", "value": strategy[:80], "inline": True},
        {"name": "Win rate", "value": _fmt(payload.get("win_rate_pct"), "%"), "inline": True},
        {"name": "Expectancy", "value": _fmt(payload.get("expectancy_pct"), "%"), "inline": True},
        {
            "name": "Drawdown",
            "value": f"{_fmt(payload.get('max_drawdown_pct'), '%')} / {_fmt(payload.get('drawdown_limit_pct'), '%')} limit",
            "inline": True,
        },
        {"name": "Trades / years", "value": f"{payload.get('n_trades') or '—'} / {_fmt(payload.get('data_years'))}", "inline": True},
        {
            "name": "Live size",
            "value": (
                f"{_fmt(payload.get('small_live_size_pct'), '%')} of equity"
                if payload.get("ready_for_small_live")
                else "Not ready"
            ),
            "inline": True,
        },
        {"name": "Why it matters", "value": str(payload.get("why") or "—")[:300], "inline": False},
        {"name": "Next", "value": str(payload.get("next_step") or payload.get("detail") or "—")[:300], "inline": False},
    ]
    if kind == "progress":
        fields = [
            {"name": "Done", "value": str(payload.get("completed") or 0), "inline": True},
            {"name": "Passed", "value": str(payload.get("passed") or 0), "inline": True},
            {"name": "Waiting", "value": str(payload.get("queued") or 0), "inline": True},
            {"name": "Best", "value": str(payload.get("best") or "—")[:80], "inline": False},
            {"name": "Why it matters", "value": str(payload.get("why") or "The loop is still searching for a trustworthy idea.")[:300], "inline": False},
            {"name": "Next", "value": str(payload.get("next_step") or "Leave it running.")[:300], "inline": False},
        ]
    if kind == "crash":
        fields = [
            {"name": "Where", "value": str(payload.get("where") or "research loop")[:80], "inline": True},
            {"name": "Error", "value": str(payload.get("error") or "unknown")[:180], "inline": False},
            {"name": "Why it matters", "value": "A crash stops new research until the loop resumes.", "inline": False},
            {"name": "What to do", "value": "The loop will resume from the last finished job. Check the PC if this repeats.", "inline": False},
        ]
    return {
        "title": title,
        "description": f"{strategy} · {run_id}" if kind in {"pass", "fail", "decision"} else str(payload.get("detail") or "")[:180],
        "color": color,
        "fields": fields,
    }


def should_alert(kind: str) -> bool:
    return kind in {"pass", "crash", "decision", "progress"}


def send_os_alert(kind: str, payload: dict[str, Any]) -> bool:
    """Send only when the event matters. Failures that miss the bar stay quiet."""
    if not should_alert(kind):
        return False
    try:
        from notifier import send_embed_alert
    except Exception as exc:
        LOG.warning("OS Discord helper unavailable: %s", exc)
        return False
    embed = build_os_embed(kind, payload)
    try:
        return bool(send_embed_alert(embed))
    except Exception as exc:
        LOG.warning("OS Discord send failed: %s", exc)
        return False
