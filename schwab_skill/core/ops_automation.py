"""Unattended local ops jobs. Advisory only. Does not place orders or flip plugin modes."""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

LOG = logging.getLogger(__name__)
CHICAGO = ZoneInfo("America/Chicago")
STATE_DIRNAME = Path("artifacts") / "ops_automation"
_JOB_THREADS: dict[str, Any] = {}
BACKUP_KEEP_DAYS = 7
WEEKLY_SCAN_BODY = {
    "universe_preset": "sp1500",
    "scan_timeframe": "weekly",
    "strategy_ids": ["trend_breakout", "weekly_swing"],
}


def state_dir(skill_dir: Path) -> Path:
    path = Path(skill_dir) / STATE_DIRNAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def chicago_now(now: datetime | None = None) -> datetime:
    current = now or datetime.now(CHICAGO)
    if current.tzinfo is None:
        current = current.replace(tzinfo=CHICAGO)
    return current.astimezone(CHICAGO)


def slot_path(skill_dir: Path, name: str, day: date) -> Path:
    folder = state_dir(skill_dir) / "slots"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{name}_{day.isoformat()}.txt"


def claim_slot(skill_dir: Path, name: str, day: date) -> bool:
    path = slot_path(skill_dir, name, day)
    try:
        if path.is_file():
            return False
        path.write_text(datetime.now(timezone.utc).isoformat() + "\n", encoding="utf-8")
        return True
    except OSError as exc:
        LOG.warning("Ops slot claim failed for %s: %s", name, exc)
        return False


def slot_claimed(skill_dir: Path, name: str, day: date) -> bool:
    return slot_path(skill_dir, name, day).is_file()


def weekly_scan_body() -> dict[str, Any]:
    return dict(WEEKLY_SCAN_BODY)


def active_scan_path(skill_dir: Path) -> Path:
    return state_dir(skill_dir) / "active_scan.json"


def interrupted_scan_path(skill_dir: Path) -> Path:
    return state_dir(skill_dir) / "interrupted_scan.json"


def write_active_scan(skill_dir: Path, payload: dict[str, Any]) -> None:
    path = active_scan_path(skill_dir)
    path.write_text(json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8")


def clear_active_scan(skill_dir: Path) -> None:
    path = active_scan_path(skill_dir)
    try:
        if path.is_file():
            path.unlink()
    except OSError:
        return


def recover_interrupted_scan(skill_dir: Path) -> dict[str, Any] | None:
    """Mark a scan that died with the dashboard. Does not start a new scan."""
    path = active_scan_path(skill_dir)
    if not path.is_file():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raw = {}
    record = raw if isinstance(raw, dict) else {}
    record["interrupted_at"] = datetime.now(timezone.utc).isoformat()
    record["reason"] = "dashboard_restarted_before_scan_finished"
    interrupted_scan_path(skill_dir).write_text(json.dumps(record, indent=2, default=str) + "\n", encoding="utf-8")
    clear_active_scan(skill_dir)
    LOG.warning("Interrupted scan marked: job_id=%s", record.get("job_id"))
    return record


def load_interrupted_scan(skill_dir: Path) -> dict[str, Any] | None:
    path = interrupted_scan_path(skill_dir)
    if not path.is_file():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return raw if isinstance(raw, dict) else None


def clear_interrupted_scan(skill_dir: Path) -> None:
    path = interrupted_scan_path(skill_dir)
    try:
        if path.is_file():
            path.unlink()
    except OSError:
        return


def _notify(skill_dir: Path, message: str, *, kind: str = "heartbeat") -> None:
    try:
        from notifier import send_alert

        send_alert(message, kind=kind, env_path=Path(skill_dir) / ".env")
    except Exception as exc:
        LOG.warning("Ops Discord notify failed: %s", exc)


def token_health_snapshot(skill_dir: Path) -> dict[str, Any]:
    from schwab_auth import DualSchwabAuth

    auth = DualSchwabAuth(skill_dir=skill_dir)
    health = auth.get_token_health()
    return health if isinstance(health, dict) else {"status": "unknown"}


def token_alert_needed(health: dict[str, Any] | None) -> bool:
    status = str((health or {}).get("status") or "").strip().lower()
    return status in {"warn", "critical", "expired", "unknown"}


def _hours_until(payload: dict[str, Any] | None) -> float | None:
    if not isinstance(payload, dict):
        return None
    raw = payload.get("hours_until_expiry")
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def format_token_health_line(health: dict[str, Any] | None) -> str:
    payload = health or {}
    status = str(payload.get("status") or "unknown")
    market = payload.get("market") if isinstance(payload.get("market"), dict) else {}
    account = payload.get("account") if isinstance(payload.get("account"), dict) else {}
    hours = _hours_until(payload)
    nested = [h for h in (_hours_until(market), _hours_until(account)) if h is not None]
    if hours is None and nested:
        hours = min(nested)
    parts = [f"token health {status}"]
    if hours is not None:
        parts.append(f"{hours:.1f}h until refresh expiry")
    if market:
        parts.append(f"market {market.get('status')}")
    if account:
        parts.append(f"account {account.get('status')}")
    return "; ".join(parts)


def run_token_expiry_alert(skill_dir: Path, *, now: datetime | None = None, notify: bool = True) -> dict[str, Any]:
    from config import get_token_expiry_alerts_enabled

    if not get_token_expiry_alerts_enabled(skill_dir):
        return {"skipped": True, "reason": "TOKEN_EXPIRY_ALERTS_ENABLED=false"}
    day = chicago_now(now).date()
    health = token_health_snapshot(skill_dir)
    needed = token_alert_needed(health)
    result = {"skipped": False, "needed": needed, "health": health, "line": format_token_health_line(health)}
    if needed and notify and claim_slot(skill_dir, "token_expiry", day):
        _notify(skill_dir, "Schwab token expiry: " + result["line"], kind="guardrail")
        result["posted"] = True
    return result


def probe_session_data_quality(skill_dir: Path) -> dict[str, Any]:
    from data_health import assess_scan_session_data_health
    from schwab_auth import DualSchwabAuth

    auth = DualSchwabAuth(skill_dir=skill_dir)
    payload = assess_scan_session_data_health(auth, skill_dir=skill_dir)
    return payload if isinstance(payload, dict) else {"data_quality": "unknown", "reasons": ["probe_failed"]}


def refresh_sec_cache_job(skill_dir: Path) -> dict[str, Any]:
    from config import get_edgar_user_agent
    from data_health import assess_scan_session_data_health
    from schwab_auth import DualSchwabAuth
    from sec_enrichment import fetch_sec_snapshot

    tickers = [
        "SPY",
        "QQQ",
        "IWM",
        "AAPL",
        "MSFT",
        "NVDA",
        "AMZN",
        "META",
        "GOOGL",
        "JPM",
        "XOM",
        "UNH",
        "JNJ",
        "V",
        "PG",
    ]
    ua = get_edgar_user_agent(skill_dir)
    ok = fail = 0
    failures: list[str] = []
    for ticker in tickers:
        snap = fetch_sec_snapshot(
            ticker,
            skill_dir=skill_dir,
            user_agent=ua,
            cache_hours=0.0,
            enabled=True,
        )
        if snap.get("ok"):
            ok += 1
        else:
            fail += 1
            failures.append(f"{ticker}: {snap.get('error')}")
        time.sleep(0.25)
    auth = DualSchwabAuth(skill_dir=skill_dir)
    dq = assess_scan_session_data_health(auth, skill_dir=skill_dir)
    reasons = list(dq.get("reasons") or [])
    stale = any(str(r).startswith("sec_cache_stale") or r == "sec_cache_empty_or_missing" for r in reasons)
    return {
        "ok": ok,
        "fail": fail,
        "failures": failures,
        "data_quality": dq.get("data_quality"),
        "reasons": reasons,
        "sec_cache_ok": not stale,
    }


def backup_local_state(
    skill_dir: Path, *, now: datetime | None = None, keep_days: int = BACKUP_KEEP_DAYS
) -> dict[str, Any]:
    root = Path(skill_dir)
    day = chicago_now(now).date()
    dest = state_dir(root) / "backups" / day.isoformat()
    dest.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    missing: list[str] = []
    sources = [
        root / "webapp" / "webapp.db",
        root / "tokens_market.enc",
        root / "tokens_account.enc",
    ]
    for src in sources:
        if not src.is_file():
            missing.append(src.name)
            continue
        target = dest / src.name
        shutil.copy2(src, target)
        copied.append(src.name)
    cutoff = day - timedelta(days=max(1, keep_days))
    backup_root = state_dir(root) / "backups"
    removed: list[str] = []
    if backup_root.is_dir():
        for child in backup_root.iterdir():
            if not child.is_dir():
                continue
            try:
                child_day = date.fromisoformat(child.name)
            except ValueError:
                continue
            if child_day < cutoff:
                shutil.rmtree(child, ignore_errors=True)
                removed.append(child.name)
    return {"day": day.isoformat(), "copied": copied, "missing": missing, "removed": removed, "path": str(dest)}


def _dashboard_tools(skill_dir: Path):
    from config import get_operator_desk_base_url
    from core.dashboard_auth import dashboard_operator_key
    from operator_desk import DashboardTools

    base_url = get_operator_desk_base_url(skill_dir)
    return DashboardTools(
        base_url,
        api_key=dashboard_operator_key(base_url, skill_dir),
    )


def dashboard_health(skill_dir: Path) -> dict[str, Any]:
    tools = _dashboard_tools(skill_dir)
    return tools.get("/api/health", timeout=15)


def wait_for_scan(
    tools: Any,
    *,
    timeout_s: float,
    job_id: str | None = None,
    poll_s: float = 5.0,
    sleeper: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    deadline = clock() + timeout_s
    last: dict[str, Any] = {"ok": False, "data": {}, "error": "scan was not polled"}
    wanted = str(job_id or "").strip()
    while True:
        last = tools.get("/api/scan/status", timeout=30)
        data = last.get("data") if isinstance(last.get("data"), dict) else {}
        status = str(data.get("status") or "")
        current_job = str(data.get("job_id") or "").strip()
        if (
            last.get("ok")
            and status in {"completed", "failed"}
            and (not wanted or not current_job or current_job == wanted)
        ):
            return {"ok": status == "completed", "data": data, "status": status, "error": data.get("error")}
        if last.get("ok") and status == "idle":
            weekly = data.get("last_scan_weekly") if isinstance(data.get("last_scan_weekly"), dict) else None
            if isinstance(weekly, dict):
                weekly_job = str(weekly.get("job_id") or "").strip()
                if wanted and weekly_job and weekly_job == wanted:
                    return {"ok": True, "data": weekly, "status": "completed"}
        if clock() >= deadline:
            return {
                "ok": False,
                "data": data,
                "status": status or "timeout",
                "error": "weekly scan still running when the wait ended",
            }
        sleeper(poll_s)


def _history_fn(skill_dir: Path) -> Callable[[str], Any]:
    from market_data import get_daily_history
    from schwab_auth import DualSchwabAuth

    auth = DualSchwabAuth(skill_dir=skill_dir)

    def _load(ticker: str) -> Any:
        return get_daily_history(ticker, days=420, auth=auth, skill_dir=skill_dir)

    return _load


def run_weekly_scan_desk(
    skill_dir: Path,
    *,
    now: datetime | None = None,
    notify: bool = True,
    tools: Any | None = None,
    history_fn: Callable[[str], Any] | None = None,
    data_quality: dict[str, Any] | None = None,
    timeout_s: float | None = None,
) -> dict[str, Any]:
    """Post the operator weekly scan, write a scan-quality artifact, Discord the brief."""
    from config import (
        get_scan_quality_artifact_enabled,
        get_weekly_scan_desk_enabled,
        get_weekly_scan_desk_timeout_sec,
    )
    from core.scan_quality import build_scan_quality_artifact, write_scan_quality_artifact

    if not get_weekly_scan_desk_enabled(skill_dir):
        return {"skipped": True, "reason": "WEEKLY_SCAN_DESK_ENABLED=false"}
    current = chicago_now(now)
    health = dashboard_health(skill_dir) if tools is None else tools.get("/api/health", timeout=15)
    if not health.get("ok"):
        result = {"skipped": True, "reason": "dashboard_unhealthy", "error": health.get("error")}
        if notify:
            _notify(
                skill_dir,
                f"Weekly scan desk skipped: dashboard health failed ({health.get('error')})",
                kind="guardrail",
            )
        return result
    dq = data_quality if data_quality is not None else probe_session_data_quality(skill_dir)
    quality = str(dq.get("data_quality") or "unknown")
    reasons = list(dq.get("reasons") or [])
    client = tools or _dashboard_tools(skill_dir)
    posted = client.post("/api/scan", weekly_scan_body(), params={"async_mode": "true"}, timeout=60)
    if not posted.get("ok"):
        result = {"skipped": False, "ok": False, "error": posted.get("error"), "data_quality": quality}
        if notify:
            _notify(skill_dir, f"Weekly scan desk failed to start: {posted.get('error')}", kind="guardrail")
        return result
    started = posted.get("data") if isinstance(posted.get("data"), dict) else {}
    wait_s = float(timeout_s if timeout_s is not None else get_weekly_scan_desk_timeout_sec(skill_dir))
    finished = wait_for_scan(client, timeout_s=wait_s, job_id=str(started.get("job_id") or "") or None)
    scan_data = finished.get("data") if isinstance(finished.get("data"), dict) else {}
    if not scan_data.get("job_id"):
        scan_data["job_id"] = started.get("job_id")
    artifact = None
    if get_scan_quality_artifact_enabled(skill_dir):
        loader = history_fn or _history_fn(skill_dir)
        artifact = build_scan_quality_artifact(
            skill_dir=skill_dir,
            scan_payload=scan_data,
            data_quality=dq,
            history_fn=loader,
            now=current,
        )
        write_scan_quality_artifact(skill_dir, artifact)
    brief = format_weekly_scan_brief(scan_data, dq, artifact)
    if notify:
        _notify(skill_dir, brief, kind="signal" if quality == "ok" else "guardrail")
    clear_interrupted_scan(skill_dir)
    return {
        "skipped": False,
        "ok": bool(finished.get("ok")),
        "job_id": scan_data.get("job_id") or started.get("job_id"),
        "data_quality": quality,
        "data_quality_reasons": reasons,
        "artifact": artifact,
        "brief": brief,
        "error": finished.get("error"),
    }


def format_weekly_scan_brief(
    scan_data: dict[str, Any],
    data_quality: dict[str, Any],
    artifact: dict[str, Any] | None,
) -> str:
    diagnostics = scan_data.get("diagnostics") if isinstance(scan_data.get("diagnostics"), dict) else {}
    quality = str(data_quality.get("data_quality") or diagnostics.get("data_quality") or "unknown")
    reasons = list(data_quality.get("reasons") or diagnostics.get("data_quality_reasons") or [])
    lines = [
        "Weekly scan desk",
        f"job {scan_data.get('job_id') or '—'}",
        f"data_quality {quality}",
    ]
    if reasons:
        lines.append("data_quality_reasons: " + "; ".join(str(r) for r in reasons))
    if diagnostics.get("scan_blocked") or (artifact or {}).get("scan_blocked"):
        reason = diagnostics.get("scan_blocked_reason") or (artifact or {}).get("scan_blocked_reason")
        lines.append(f"scan blocked: {reason}")
        lines.append("No candidates. Regime gate was not bypassed.")
        return "\n".join(lines)
    if quality != "ok":
        lines.append("Confirmed list withheld because data_quality is not ok.")
        return "\n".join(lines)
    confirmed = (artifact or {}).get("confirmed") or []
    provisional = (artifact or {}).get("provisional") or []
    lines.append(f"signals_found {scan_data.get('signals_found')}")
    lines.append("confirmed: " + (", ".join(row.get("ticker", "") for row in confirmed) or "none"))
    lines.append("provisional: " + (", ".join(row.get("ticker", "") for row in provisional) or "none"))
    lines.append("No orders placed.")
    return "\n".join(lines)


def weekly_scan_due(
    skill_dir: Path,
    now: datetime | None = None,
    *,
    catch_up: bool = False,
) -> bool:
    from config import (
        get_weekly_scan_desk_enabled,
        get_weekly_scan_desk_hour,
        get_weekly_scan_desk_minute,
    )
    from core.scan_quality import load_scan_quality_artifact

    if not get_weekly_scan_desk_enabled(skill_dir):
        return False
    current = chicago_now(now)
    if current.weekday() >= 5:
        return False
    day = current.date()
    if load_scan_quality_artifact(skill_dir, day) is not None:
        return False
    hour = get_weekly_scan_desk_hour(skill_dir)
    minute = get_weekly_scan_desk_minute(skill_dir)
    slot_minutes = hour * 60 + minute
    now_minutes = current.hour * 60 + current.minute
    interrupted = load_interrupted_scan(skill_dir)
    if interrupted and not slot_claimed(skill_dir, "weekly_scan_recovery", day):
        return True
    if catch_up:
        return now_minutes >= slot_minutes and now_minutes < 15 * 60
    return current.hour == hour and current.minute == minute


def _spawn_job(name: str, target: Callable[[], Any]) -> dict[str, Any]:
    existing = _JOB_THREADS.get(name)
    if existing is not None and getattr(existing, "is_alive", lambda: False)():
        return {"skipped": True, "reason": "already_running", "job": name}

    def _go() -> None:
        try:
            target()
        except Exception as exc:
            LOG.warning("Ops job %s failed: %s", name, exc)

    import threading

    thread = threading.Thread(target=_go, daemon=True, name=f"ops-{name}")
    _JOB_THREADS[name] = thread
    thread.start()
    return {"skipped": False, "started": True, "job": name}


def tick_weekly_scan_desk(
    skill_dir: Path,
    now: datetime | None = None,
    *,
    catch_up: bool = False,
    background: bool = True,
) -> dict[str, Any]:
    current = chicago_now(now)
    if not weekly_scan_due(skill_dir, current, catch_up=catch_up):
        return {"skipped": True, "reason": "not_due"}
    day = current.date()
    interrupted = load_interrupted_scan(skill_dir)
    slot = "weekly_scan_recovery" if interrupted else "weekly_scan"
    if not claim_slot(skill_dir, slot, day):
        return {"skipped": True, "reason": "slot_claimed"}
    if interrupted:
        claim_slot(skill_dir, "weekly_scan", day)
    if background:
        return _spawn_job("weekly_scan", lambda: run_weekly_scan_desk(skill_dir, now=current, notify=True))
    return run_weekly_scan_desk(skill_dir, now=current, notify=True)


def run_cohort_tracker(skill_dir: Path, *, now: datetime | None = None, notify: bool = True) -> dict[str, Any]:
    from config import get_cohort_tracker_enabled
    from core.scan_quality import mark_cohorts_to_close, recent_confirmed_cohorts, write_cohort_artifact

    if not get_cohort_tracker_enabled(skill_dir):
        return {"skipped": True, "reason": "COHORT_TRACKER_ENABLED=false"}
    current = chicago_now(now)
    cohorts = recent_confirmed_cohorts(skill_dir)
    if not cohorts:
        return {"skipped": True, "reason": "no_confirmed_cohorts"}
    loader = _history_fn(skill_dir)
    spy = loader("SPY")
    payload = mark_cohorts_to_close(cohorts, history_fn=loader, spy_history=spy, now=current)
    path = write_cohort_artifact(skill_dir, payload, current.date())
    if notify:
        lines = ["Past-pick cohorts vs SPY (descriptive)"]
        for row in payload.get("cohorts") or []:
            lines.append(
                f"{row.get('day')}: n={row.get('n')} mean excess {row.get('mean_excess_pct')} SPY {row.get('spy_return_pct')}"
            )
        _notify(skill_dir, "\n".join(lines), kind="heartbeat")
    return {"skipped": False, "path": str(path), "cohorts": len(payload.get("cohorts") or [])}


def run_reject_rate_brief(skill_dir: Path, *, notify: bool = True) -> dict[str, Any]:
    from core.hypothesis_card import NETWORK_STATUS_NAME, RESULTS_DIRNAME

    path = Path(skill_dir) / RESULTS_DIRNAME / NETWORK_STATUS_NAME
    if not path.is_file():
        return {"skipped": True, "reason": "network_status_missing"}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"skipped": True, "reason": f"network_status_unreadable:{exc}"}
    if not isinstance(raw, dict):
        return {"skipped": True, "reason": "network_status_invalid"}
    filed = raw.get("filed") if isinstance(raw.get("filed"), dict) else {}
    line = (
        "Hypothesis card reject rate: "
        f"filed={filed} scored={raw.get('scored_with_artifact')} "
        f"cleared={raw.get('floors_cleared')} missed={raw.get('floors_missed')} "
        f"waiting={raw.get('queue_waiting')} promote_not_false={raw.get('promote_not_false')}"
    )
    if notify:
        _notify(skill_dir, line, kind="heartbeat")
    return {"skipped": False, "line": line, "status": raw}


def run_nightly_validate(skill_dir: Path, *, timeout_s: int = 7200) -> dict[str, Any]:
    cmd = [
        sys.executable,
        str(Path(skill_dir) / "scripts" / "validate_all.py"),
        "--profile",
        "local",
        "--strict",
        "--skip-backtest",
    ]
    started = datetime.now(timezone.utc).isoformat()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(skill_dir),
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
        rc = int(proc.returncode)
        stdout = proc.stdout[-4000:] if proc.stdout else ""
        stderr = proc.stderr[-2000:] if proc.stderr else ""
    except subprocess.TimeoutExpired as exc:
        rc = 124
        stdout = (exc.stdout or "")[-4000:] if isinstance(exc.stdout, str) else ""
        stderr = "validate_all timed out"
    payload = {
        "started_at": started,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "returncode": rc,
        "stdout_tail": stdout,
        "stderr_tail": stderr,
    }
    out = state_dir(skill_dir) / f"validate_{chicago_now().date().isoformat()}.json"
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    _notify(
        skill_dir,
        f"Nightly validate_all --skip-backtest {'PASS' if rc == 0 else 'FAIL'} (exit {rc})",
        kind="heartbeat" if rc == 0 else "guardrail",
    )
    return payload


def _campaign_lock_pid(skill_dir: Path) -> int:
    lock = Path(skill_dir) / "artifacts" / "weekend_backtest_campaign" / "supervisor.lock"
    if not lock.is_file():
        return 0
    try:
        return int((lock.read_text(encoding="utf-8") or "0").strip() or "0")
    except ValueError:
        return 0


def start_weekend_campaign(skill_dir: Path) -> dict[str, Any]:
    from config import get_weekend_campaign_auto_enabled

    if not get_weekend_campaign_auto_enabled(skill_dir):
        return {"skipped": True, "reason": "WEEKEND_CAMPAIGN_AUTO_ENABLED=false"}
    health = dashboard_health(skill_dir)
    if not health.get("ok"):
        return {"skipped": True, "reason": "dashboard_unhealthy", "error": health.get("error")}
    pid = _campaign_lock_pid(skill_dir)
    if pid:
        return {"skipped": True, "reason": "already_running", "pid": pid}
    script = Path(skill_dir) / "scripts" / "run_weekend_backtest_campaign.py"
    proc = subprocess.Popen(
        [sys.executable, str(script)],
        cwd=str(skill_dir),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    _notify(skill_dir, f"Weekend backtest campaign started pid={proc.pid}. No orders placed.", kind="heartbeat")
    return {"skipped": False, "pid": proc.pid}


def stop_weekend_campaign(skill_dir: Path) -> dict[str, Any]:
    pid = _campaign_lock_pid(skill_dir)
    if not pid:
        return {"skipped": True, "reason": "not_running"}
    if os.name == "nt":
        subprocess.call(["taskkill", "/PID", str(pid), "/F"], timeout=15)
    else:
        try:
            os.kill(pid, 15)
        except OSError:
            pass
    _notify(skill_dir, f"Weekend backtest campaign stop requested pid={pid}.", kind="heartbeat")
    return {"skipped": False, "pid": pid}


def tick_named_job(skill_dir: Path, name: str, now: datetime | None = None) -> dict[str, Any]:
    """Run one ops job if its Chicago slot is due and unclaimed."""
    from config import (
        get_cohort_tracker_enabled,
        get_nightly_validate_enabled,
        get_sec_cache_refresh_enabled,
        get_sqlite_backup_enabled,
        get_token_expiry_alerts_enabled,
        get_weekend_campaign_auto_enabled,
    )

    current = chicago_now(now)
    day = current.date()
    weekday = current.weekday()
    hour, minute = current.hour, current.minute

    def _due(h: int, m: int) -> bool:
        return hour == h and minute == m

    if name == "sec_cache" and weekday < 5 and _due(7, 40) and get_sec_cache_refresh_enabled(skill_dir):
        if not claim_slot(skill_dir, name, day):
            return {"skipped": True, "reason": "slot_claimed"}
        # This refresh downloads SEC snapshots one ticker at a time and can take
        # over an hour. Running it inline blocks the scheduler loop, which only
        # fires the 09:30 ET morning scan during that exact minute.
        def _refresh_sec_cache_in_background() -> None:
            result = refresh_sec_cache_job(skill_dir)
            if not result.get("sec_cache_ok"):
                _notify(
                    skill_dir,
                    "SEC cache refresh: data_quality "
                    + str(result.get("data_quality"))
                    + " reasons="
                    + "; ".join(str(r) for r in (result.get("reasons") or [])),
                    kind="guardrail",
                )

        return _spawn_job("sec_cache", _refresh_sec_cache_in_background)
    if name == "token_expiry" and weekday < 5 and _due(7, 45) and get_token_expiry_alerts_enabled(skill_dir):
        return run_token_expiry_alert(skill_dir, now=current, notify=True)
    if name == "cohorts" and weekday < 5 and _due(15, 20) and get_cohort_tracker_enabled(skill_dir):
        if not claim_slot(skill_dir, name, day):
            return {"skipped": True, "reason": "slot_claimed"}
        return run_cohort_tracker(skill_dir, now=current, notify=True)
    if name == "backup" and _due(18, 25) and get_sqlite_backup_enabled(skill_dir):
        if not claim_slot(skill_dir, name, day):
            return {"skipped": True, "reason": "slot_claimed"}
        result = backup_local_state(skill_dir, now=current)
        _notify(
            skill_dir,
            f"Local backup {result.get('day')}: copied {', '.join(result.get('copied') or [])}",
            kind="heartbeat",
        )
        return result
    if name == "validate" and weekday < 5 and _due(18, 40) and get_nightly_validate_enabled(skill_dir):
        if not claim_slot(skill_dir, name, day):
            return {"skipped": True, "reason": "slot_claimed"}
        return _spawn_job("validate", lambda: run_nightly_validate(skill_dir))
    if name == "campaign_start" and weekday == 4 and _due(18, 50) and get_weekend_campaign_auto_enabled(skill_dir):
        if not claim_slot(skill_dir, name, day):
            return {"skipped": True, "reason": "slot_claimed"}
        return start_weekend_campaign(skill_dir)
    if name == "campaign_stop" and weekday == 0 and _due(7, 20) and get_weekend_campaign_auto_enabled(skill_dir):
        if not claim_slot(skill_dir, name, day):
            return {"skipped": True, "reason": "slot_claimed"}
        return stop_weekend_campaign(skill_dir)
    return {"skipped": True, "reason": "not_due"}
