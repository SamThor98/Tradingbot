"""Deduped Discord alerts for OS operator tools. Never logs the webhook."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Callable

from sqlalchemy.orm import Session

from webapp.models import OsAlertState

LOG = logging.getLogger(__name__)

SendFn = Callable[[dict[str, Any]], bool]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _send_embed(embed: dict[str, Any]) -> bool:
    try:
        from notifier import send_embed_alert
    except Exception as exc:
        LOG.warning("OS operator Discord helper unavailable: %s", exc)
        return False
    try:
        return bool(send_embed_alert(embed))
    except Exception as exc:
        LOG.warning("OS operator Discord send failed: %s", exc)
        return False


def maybe_alert(
    db: Session,
    *,
    alert_id: str,
    kind: str,
    fingerprint: str,
    active: bool,
    embed: dict[str, Any],
    send: SendFn | None = None,
) -> dict[str, Any]:
    """Fire once per outage fingerprint. Clearing ``active`` rearms the next outage."""
    sender = send or _send_embed
    row = db.get(OsAlertState, alert_id)
    now = _utcnow()
    if row is None:
        row = OsAlertState(
            id=alert_id,
            kind=kind,
            fingerprint="",
            status="clear",
            payload_json={},
        )
        db.add(row)

    sent = False
    if not active:
        row.status = "clear"
        row.fingerprint = ""
        row.kind = kind
        row.updated_at = now
        db.commit()
        return {"alerted": False, "status": "clear", "deduped": False}

    already = row.status == "open" and row.fingerprint == fingerprint
    if already:
        row.updated_at = now
        db.commit()
        return {"alerted": False, "status": "open", "deduped": True}

    try:
        sent = bool(sender(embed))
    except Exception as exc:
        LOG.warning("OS operator alert send failed: %s", exc)
        sent = False

    row.kind = kind
    row.updated_at = now
    row.payload_json = {"fingerprint": fingerprint, "sent": sent}
    if sent:
        row.fingerprint = fingerprint
        row.status = "open"
        row.last_alert_at = now
    db.commit()
    return {"alerted": sent, "status": row.status, "deduped": False}
