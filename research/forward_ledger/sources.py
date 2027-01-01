"""Read-only candidate sources for the forward ledger. Never writes production state."""

from __future__ import annotations

import csv
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, time, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

CT = ZoneInfo("America/Chicago")
UTC = timezone.utc

REPO = Path(r"D:\TradingBot\schwab_skill")
DB_PATH = REPO / "webapp" / "webapp.db"
JOURNAL_INPUT = Path(r"C:\TB_data\forward_ledger\inputs\catalyst_journal.csv")
JOURNAL_REPO = REPO / "data" / "catalyst_journal.csv"
TE_OUT = Path(r"C:\TB_data\truth_engine\out")

SCANNER_DEF = {
    "source": "scanner",
    "version": "last_scan_v1",
    "rule": "Dashboard last_scan signals from app_state, read-only. A blocked bear-regime scan yields zero candidates.",
}
BENCH_DEF = {
    "source": "bench_conviction",
    "version": "ready_bench_v1+research_briefs_v2",
    "rule": "Ready-bench row plus four pillar scores. State change appends a new signal; unchanged state is not re-logged.",
}
TE_DEF = {
    "source": "truth_engine_candidate",
    "version": "candidates_json_v1",
    "rule": "Rows from C:\\TB_data\\truth_engine\\out\\*\\candidates*.json when those files exist.",
}
JOURNAL_DEF = {
    "source": "catalyst_journal",
    "version": "catalyst_journal_v1",
    "rule": "Mirror of append-only catalyst journal rows. Primary metric remains 20-session excess vs SPY. Theme watches without a ticker are logged but not scored.",
}


def definition_hash(defn: dict[str, Any]) -> str:
    blob = json.dumps(defn, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def state_hash(state: Any) -> str:
    blob = json.dumps(state, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _iso_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_when(value: Any) -> datetime | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if len(text) == 10 and text[4] == "-" and text[7] == "-":
        try:
            d = datetime.strptime(text, "%Y-%m-%d").date()
        except ValueError:
            return None
        # Date-only stamps are treated as end of that Chicago day so the
        # decision session is the next session after the logged date.
        return datetime.combine(d, time(23, 59, 59), CT).astimezone(UTC)
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def read_scanner() -> dict[str, Any]:
    if not DB_PATH.exists():
        return {"ok": False, "error": "dashboard db missing", "candidates": [], "meta": {}}
    uri = f"file:{DB_PATH.as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        row = conn.execute(
            "select value_json, updated_at from app_state where key = 'last_scan'"
        ).fetchone()
    finally:
        conn.close()
    if not row:
        return {"ok": True, "candidates": [], "meta": {"reason": "no last_scan"}}
    raw, updated = row
    data = json.loads(raw) if isinstance(raw, str) else raw
    if not isinstance(data, dict):
        return {"ok": False, "error": "last_scan is not an object", "candidates": [], "meta": {}}
    signals = data.get("signals") or []
    diag = data.get("diagnostics") or {}
    summary = data.get("diagnostics_summary") or {}
    generated = parse_when(data.get("at")) or datetime.now(UTC)
    candidates = []
    for sig in signals:
        if not isinstance(sig, dict):
            continue
        ticker = str(sig.get("ticker") or sig.get("symbol") or "").strip().upper()
        if not ticker:
            continue
        state = {
            "ticker": ticker,
            "signal_score": sig.get("signal_score", sig.get("score")),
            "strategy": sig.get("strategy") or sig.get("strategy_id"),
            "payload": {k: sig.get(k) for k in sorted(sig) if k not in ("chart", "bars")},
        }
        candidates.append(
            {
                "source": "scanner",
                "ticker": ticker,
                "signal_type": "scanner_candidate",
                "generated_at": _iso_utc(generated),
                "data_as_of": str(sig.get("as_of") or data.get("at") or "")[:10] or None,
                "state": state,
                "source_key": f"scanner:{ticker}",
            }
        )
    meta = {
        "scan_at": data.get("at"),
        "job_id": data.get("job_id"),
        "signals_found": data.get("signals_found", len(signals)),
        "scan_blocked": bool(diag.get("scan_blocked") or summary.get("scan_blocked")),
        "scan_blocked_reason": diag.get("scan_blocked_reason") or summary.get("scan_blocked_reason"),
        "db_updated_at": str(updated),
        "candidate_count": len(candidates),
    }
    return {"ok": True, "candidates": candidates, "meta": meta}


def _pillar_scores(brief: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    pillars = brief.get("pillars") or []
    if isinstance(pillars, list):
        for item in pillars:
            if isinstance(item, dict) and item.get("id"):
                out[str(item["id"])] = {
                    "score": item.get("score"),
                    "passed": item.get("passed"),
                    "status": item.get("status"),
                }
    return out


def read_bench() -> dict[str, Any]:
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from core.ready_bench import build_ready_bench
    from core.research_briefs import build_research_brief

    bench = build_ready_bench()
    generated = datetime.now(UTC)
    rows = []
    for row in bench.get("rows") or []:
        ticker = str(row.get("ticker") or "").strip().upper()
        if not ticker:
            continue
        try:
            brief = build_research_brief(ticker)
        except Exception as exc:  # keep the bench row; mark pillars unavailable
            brief = {"pillars_error": type(exc).__name__}
        zone = row.get("zone_status") or {}
        state = {
            "ticker": ticker,
            "pillar_scores": _pillar_scores(brief) if isinstance(brief, dict) else {},
            "verdict": brief.get("verdict") if isinstance(brief, dict) else None,
            "catalyst_tier": row.get("catalyst_tier"),
            "buy_zone": {
                "starter_low": row.get("starter_low"),
                "starter_high": row.get("starter_high"),
                "floor": row.get("floor"),
                "zone_status": zone.get("id") if isinstance(zone, dict) else zone,
                "zone_label": zone.get("label") if isinstance(zone, dict) else None,
            },
            "stop": row.get("stop_used", row.get("stop")),
            "stop_derived": row.get("stop_derived"),
            "hard_stop_pct": row.get("hard_stop_pct"),
            "size_scale_vs_normal": row.get("size_scale_vs_normal"),
            "trim_before": row.get("trim_before"),
            "next_catalyst": row.get("action_label"),
            "earnings_approx": row.get("earnings_approx"),
            "adds": row.get("adds"),
            "last_close_observed": row.get("last_close"),
            "last_date": row.get("last_date"),
        }
        rows.append(
            {
                "source": "bench_conviction",
                "ticker": ticker,
                "signal_type": "bench_conviction_state",
                "generated_at": _iso_utc(generated),
                "data_as_of": row.get("last_date") or bench.get("as_of"),
                "state": state,
                "source_key": f"bench_conviction:{ticker}",
            }
        )
    meta = {
        "as_of": bench.get("as_of"),
        "count": len(rows),
        "iwm_gate": (bench.get("iwm_gate") or {}).get("state"),
        "cash_banner": bench.get("cash_banner"),
    }
    return {"ok": True, "candidates": rows, "meta": meta}


def _candidate_items(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if isinstance(payload, dict):
        for key in ("candidates", "rows", "items", "signals"):
            val = payload.get(key)
            if isinstance(val, list):
                return [x for x in val if isinstance(x, dict)]
    return []


def read_truth_engine() -> dict[str, Any]:
    files = sorted(TE_OUT.glob("*/candidates*.json")) if TE_OUT.exists() else []
    candidates = []
    for path in files:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            candidates.append(
                {
                    "source": "truth_engine_candidate",
                    "ticker": "",
                    "signal_type": "truth_engine_unreadable",
                    "generated_at": _iso_utc(datetime.now(UTC)),
                    "data_as_of": None,
                    "state": {"file": str(path), "error": type(exc).__name__},
                    "source_key": f"truth_engine_candidate:unreadable:{path.name}",
                    "skip": True,
                }
            )
            continue
        generated = None
        if isinstance(payload, dict):
            generated = parse_when(payload.get("generated_at") or payload.get("generated_at_utc") or payload.get("as_of"))
        if generated is None:
            generated = datetime.fromtimestamp(path.stat().st_mtime, UTC)
        for item in _candidate_items(payload):
            ticker = str(item.get("ticker") or item.get("symbol") or "").strip().upper()
            if not ticker:
                continue
            item_time = parse_when(item.get("generated_at") or item.get("decision_at_utc")) or generated
            state = {k: item.get(k) for k in sorted(item) if k not in ("bars", "chart")}
            state["file"] = path.parent.name + "/" + path.name
            candidates.append(
                {
                    "source": "truth_engine_candidate",
                    "ticker": ticker,
                    "signal_type": str(item.get("signal_type") or item.get("strategy") or "truth_engine_candidate"),
                    "generated_at": _iso_utc(item_time),
                    "data_as_of": item.get("data_as_of") or item.get("as_of"),
                    "state": state,
                    "source_key": f"truth_engine_candidate:{path.parent.name}:{ticker}",
                }
            )
    return {
        "ok": True,
        "candidates": [c for c in candidates if not c.get("skip")],
        "meta": {"files": [str(p) for p in files], "candidate_count": len([c for c in candidates if not c.get("skip")])},
    }


def journal_path() -> Path:
    if JOURNAL_INPUT.exists():
        return JOURNAL_INPUT
    return JOURNAL_REPO


def read_journal() -> dict[str, Any]:
    path = journal_path()
    if not path.exists():
        return {"ok": False, "error": f"journal missing: {path}", "candidates": [], "meta": {}}
    rows = []
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for raw in reader:
            entry_id = (raw.get("entry_id") or "").strip()
            if not entry_id:
                continue
            ticker = (raw.get("ticker") or "").strip().upper()
            logged = parse_when(raw.get("date_logged"))
            if logged is None:
                logged = datetime.now(UTC)
            state = {k: (raw.get(k) if raw.get(k) != "" else None) for k in raw}
            rows.append(
                {
                    "source": "catalyst_journal",
                    "ticker": ticker,
                    "signal_type": (raw.get("entry_type") or "call").strip() or "call",
                    "generated_at": _iso_utc(logged),
                    "data_as_of": (raw.get("date_logged") or "")[:10] or None,
                    "state": state,
                    "source_key": f"catalyst_journal:{entry_id}",
                    "entry_id": entry_id,
                }
            )
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return {
        "ok": True,
        "candidates": rows,
        "meta": {"path": str(path), "rows": len(rows), "sha256": digest},
    }

