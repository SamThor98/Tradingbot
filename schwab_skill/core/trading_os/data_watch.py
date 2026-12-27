"""Data-freshness and Schwab market-auth watchdog. Local reads only."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from core.trading_os.alerts import maybe_alert
from core.trading_os.bars import cache_dirs, compact_dirs
from core.trading_os.local_bars import freshest_bar_stamp
from core.trading_os.paths import SKILL_DIR

_ET = ZoneInfo("America/New_York")
REAUTH_URL = "https://127.0.0.1:8182/api/oauth/schwab/market/start"
WATCH_TICKERS = ("SPY", "QQQ", "IWM")
# Cash-session holidays that fall on weekdays. Weekend observance is already
# handled by the weekday walk. Keep the 1-session slack in assess_data_health.
US_MARKET_HOLIDAYS = frozenset(
    {
        date(2025, 1, 1),
        date(2025, 1, 9),
        date(2025, 1, 20),
        date(2025, 2, 17),
        date(2025, 4, 18),
        date(2025, 5, 26),
        date(2025, 6, 19),
        date(2025, 7, 4),
        date(2025, 9, 1),
        date(2025, 11, 27),
        date(2025, 12, 25),
        date(2026, 1, 1),
        date(2026, 1, 19),
        date(2026, 2, 16),
        date(2026, 4, 3),
        date(2026, 5, 25),
        date(2026, 6, 19),
        date(2026, 7, 3),
        date(2026, 9, 7),
        date(2026, 11, 26),
        date(2026, 12, 25),
        date(2027, 1, 1),
        date(2027, 1, 18),
        date(2027, 2, 15),
        date(2027, 3, 26),
        date(2027, 5, 31),
        date(2027, 6, 18),
        date(2027, 7, 5),
        date(2027, 9, 6),
        date(2027, 11, 25),
        date(2027, 12, 24),
    }
)

AuthProbe = Callable[[], dict[str, Any]]


def _as_et(now: datetime | None) -> datetime:
    stamp = now or datetime.now(_ET)
    if stamp.tzinfo is None:
        return stamp.replace(tzinfo=_ET)
    return stamp.astimezone(_ET)


def is_trading_day(day: date) -> bool:
    return day.weekday() < 5 and day not in US_MARKET_HOLIDAYS


def last_completed_trading_day(now: datetime | None = None) -> date:
    stamp = _as_et(now)
    day = stamp.date()
    # Before the cash close, yesterday's session is the last completed day.
    if is_trading_day(day) and stamp.hour < 16:
        day -= timedelta(days=1)
    while not is_trading_day(day):
        day -= timedelta(days=1)
    return day


def trading_days_after(start: date, end: date) -> int:
    if end <= start:
        return 0
    days = 0
    cursor = start
    while cursor < end:
        cursor += timedelta(days=1)
        if is_trading_day(cursor):
            days += 1
    return days


def _latest_cache_mtime(skill_dir: Path) -> str | None:
    latest = 0.0
    for folder in [*cache_dirs(skill_dir), *compact_dirs(skill_dir)]:
        if not folder.is_dir():
            continue
        for path in folder.iterdir():
            if path.suffix.lower() not in {".csv", ".parquet"}:
                continue
            try:
                latest = max(latest, path.stat().st_mtime)
            except OSError:
                continue
    if latest <= 0:
        return None
    return datetime.fromtimestamp(latest, tz=timezone.utc).isoformat()


def default_auth_probe() -> dict[str, Any]:
    """Read local token files. Never refreshes or places orders."""
    try:
        from schwab_auth import DualSchwabAuth

        auth = DualSchwabAuth(skill_dir=SKILL_DIR)
        health = auth.get_token_health()
        market = health.get("market") if isinstance(health, dict) else {}
        status = str((market or {}).get("status") or "unknown")
        has_tokens = bool((market or {}).get("has_tokens"))
        usable = has_tokens and status not in {"expired"}
        return {
            "status": status,
            "has_tokens": has_tokens,
            "usable": usable,
            "last_refresh_at": (market or {}).get("last_refresh_at"),
            "hours_until_expiry": (market or {}).get("hours_until_expiry"),
        }
    except Exception as exc:
        return {
            "status": "unknown",
            "has_tokens": False,
            "usable": False,
            "last_refresh_at": None,
            "hours_until_expiry": None,
            "error": str(exc)[:180],
        }


def assess_data_health(
    db: Session,
    *,
    skill_dir: Path | None = None,
    now: datetime | None = None,
    auth_probe: AuthProbe | None = None,
    send_alerts: bool = True,
    send: Callable[[dict[str, Any]], bool] | None = None,
) -> dict[str, Any]:
    root = skill_dir or SKILL_DIR
    probe = auth_probe or default_auth_probe
    auth = probe()
    last_bar = None
    bar_ticker = None
    bar_source = None
    for ticker in WATCH_TICKERS:
        stamp, source = freshest_bar_stamp(ticker, root)
        if stamp is None:
            continue
        if last_bar is None or stamp > last_bar:
            last_bar = stamp
            bar_ticker = ticker
            bar_source = source

    expected = last_completed_trading_day(now)
    stale_days = None if last_bar is None else trading_days_after(last_bar, expected)
    if last_bar is None:
        bar_level = "red"
        bar_label = "No local daily bars"
    elif stale_days is not None and stale_days > 1:
        bar_level = "red" if stale_days > 2 else "amber"
        bar_label = f"Bars stale by {stale_days} trading day(s)"
    else:
        bar_level = "green"
        bar_label = "Bars current"

    auth_ok = bool(auth.get("usable"))
    auth_level = "green" if auth_ok else "red"
    if not auth_ok:
        level = "red"
    else:
        level = bar_level

    last_refresh = _latest_cache_mtime(root)
    outage = (not auth_ok) or (stale_days is not None and stale_days > 1) or last_bar is None
    fingerprint = f"auth:{auth.get('status')}|bars:{last_bar}|stale:{stale_days}"
    alert = {"alerted": False, "status": "clear", "deduped": False}
    if send_alerts:
        embed = {
            "title": "Schwab market data watchdog",
            "description": "Market auth failed or daily bars are stale.",
            "color": 0xE74C3C if level == "red" else 0xF39C12,
            "fields": [
                {"name": "Auth", "value": str(auth.get("status") or "unknown"), "inline": True},
                {"name": "Last bar", "value": last_bar.isoformat() if last_bar else "none", "inline": True},
                {
                    "name": "Why it matters",
                    "value": "Stale bars or a dead market token make scans and journal scores untrustworthy.",
                    "inline": False,
                },
                {
                    "name": "Next",
                    "value": f"Reconnect Schwab market data: {REAUTH_URL}",
                    "inline": False,
                },
            ],
        }
        alert = maybe_alert(
            db,
            alert_id="watchdog",
            kind="watchdog",
            fingerprint=fingerprint,
            active=outage,
            embed=embed,
            send=send,
        )

    return {
        "level": level,
        "auth": {
            "status": auth.get("status"),
            "usable": auth_ok,
            "level": auth_level,
            "last_token_refresh_at": auth.get("last_refresh_at"),
            "hours_until_expiry": auth.get("hours_until_expiry"),
        },
        "bars": {
            "ticker": bar_ticker,
            "source": bar_source,
            "last_bar_date": last_bar.isoformat() if last_bar else None,
            "expected_session": expected.isoformat(),
            "stale_trading_days": stale_days,
            "level": bar_level,
            "label": bar_label,
        },
        "last_successful_market_refresh_at": last_refresh,
        "reauth_url": REAUTH_URL,
        "alert": alert,
        "places_orders": False,
    }
