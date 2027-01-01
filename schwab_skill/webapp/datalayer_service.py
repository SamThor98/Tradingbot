"""Read-only service for the TradingBot Unified PIT Data Layer (DuckDB).

Enforces strict read-only access:
  - Opens tb.duckdb with read_only=True
  - Validates SQL to allow SELECT / WITH / DESCRIBE / SHOW / EXPLAIN only
  - Never mutates source files, databases, or trading state
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import time
from typing import Any

DEFAULT_DB_PATH = pathlib.Path(os.environ.get("TRADINGBOT_DATALAYER_DB", "C:/TB_data/datalayer/tb.duckdb"))
DEFAULT_SUMMARY_PATH = pathlib.Path(
    os.environ.get("TRADINGBOT_DATALAYER_SUMMARY", "C:/TB_data/datalayer/checks_summary.json")
)

VERDICT_DISCLAIMER = "rules-based, not statistically proven"

_ALLOWED_START = re.compile(r"^\s*(SELECT|WITH|DESCRIBE|SHOW|EXPLAIN)\b", re.IGNORECASE)
_FORBIDDEN_TOKENS = re.compile(
    r"\b("
    r"INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|MERGE|"
    r"COPY|ATTACH|DETACH|EXPORT|IMPORT|PRAGMA|SET|CALL|LOAD|INSTALL|"
    r"CHECKPOINT|VACUUM|GRANT|REVOKE|EXECUTE|PREPARE|DEALLOCATE|"
    r"BEGIN|COMMIT|ROLLBACK"
    r")\b",
    re.IGNORECASE,
)


def _strip_sql_comments(sql: str) -> str:
    no_block = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    no_line = re.sub(r"--[^\n]*", " ", no_block)
    return no_line.strip()


def validate_readonly_sql(sql: str) -> str:
    """Validate that SQL is a single read-only query. Raises ValueError if unsafe."""
    if not isinstance(sql, str) or not sql.strip():
        raise ValueError("SQL query is required.")
    cleaned = _strip_sql_comments(sql)
    if not cleaned:
        raise ValueError("SQL query is empty after removing comments.")
    # Allow optional single trailing semicolon only
    body = cleaned[:-1].strip() if cleaned.endswith(";") else cleaned
    if ";" in body:
        raise ValueError("Multi-statement SQL is not permitted.")
    if not _ALLOWED_START.match(body):
        raise ValueError("Only read-only SELECT, WITH, DESCRIBE, SHOW, or EXPLAIN queries are permitted.")
    m = _FORBIDDEN_TOKENS.search(body)
    if m:
        raise ValueError(f"Forbidden SQL keyword in read-only mode: {m.group(1).upper()}")
    return body


def _json_safe(val: Any) -> Any:
    if val is None or isinstance(val, (bool, int, float, str)):
        return val
    if hasattr(val, "isoformat"):
        return val.isoformat()
    return str(val)


def get_datalayer_health(summary_path: pathlib.Path | None = None) -> dict[str, Any]:
    path = summary_path or DEFAULT_SUMMARY_PATH
    if not path.exists():
        return {
            "available": False,
            "path": str(path),
            "error": "checks_summary.json not found; run C:/TB_data/datalayer/run_checks.py",
            "totals": {"streams": 0, "pass": 0, "warn": 0, "fail": 0, "pit_leaks": None},
            "streams": [],
        }
    data = json.loads(path.read_text(encoding="utf-8"))
    data["available"] = True
    return data


def _connect_readonly(db_path: pathlib.Path | None = None):
    import duckdb

    path = db_path or DEFAULT_DB_PATH
    if not path.exists():
        raise FileNotFoundError(f"DuckDB data layer not found at {path}")
    return duckdb.connect(str(path), read_only=True)


def execute_readonly_query(
    sql: str = "",
    *,
    nl_query: str = "",
    limit: int = 200,
    db_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    # Plain-English -> SQL hook (ready for future NL translator wiring)
    if nl_query and not sql.strip():
        return {
            "mode": "nl_hook",
            "nl_query": nl_query,
            "translated_sql": None,
            "message": (
                "Plain-English to SQL translation hook is ready (not yet wired to an LLM translator). "
                "Pick one of the cross-stream SQL presets or enter a SELECT query directly."
            ),
            "columns": [],
            "rows": [],
            "row_count": 0,
            "truncated": False,
        }

    safe_sql = validate_readonly_sql(sql)
    capped_limit = max(1, min(int(limit or 200), 1000))
    t0 = time.perf_counter()
    con = _connect_readonly(db_path)
    try:
        cur = con.execute(safe_sql)
        cols = [d[0] for d in (cur.description or [])]
        raw_rows = cur.fetchmany(capped_limit + 1)
        truncated = len(raw_rows) > capped_limit
        rows = [[_json_safe(v) for v in r] for r in raw_rows[:capped_limit]]
    finally:
        con.close()
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "mode": "sql",
        "sql": safe_sql,
        "columns": cols,
        "rows": rows,
        "row_count": len(rows),
        "truncated": truncated,
        "limit": capped_limit,
        "elapsed_ms": elapsed_ms,
        "read_only": True,
    }


def get_verdicts(
    *,
    scope: str = "bench",
    limit: int = 50,
    db_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    capped_limit = max(1, min(int(limit or 50), 500))
    con = _connect_readonly(db_path)
    try:
        where = "WHERE is_bench" if scope == "bench" else ""
        sql = f"""
            SELECT
                ticker, CAST(session_date AS VARCHAR) AS session_date, is_bench,
                verdict, pass_count, fail_count, missing_q_count,
                q1_capital_flow, q2_price_action, q3_catalyst, q4_business_inflect,
                iwm_regime, hard_catalyst_override, liquidity_floor_status,
                close, stop, hard_stop_pct, size_scale, zone_status,
                catalyst_tier, next_catalyst, CAST(next_catalyst_date AS VARCHAR) AS next_catalyst_date,
                flow_score, sue_eps, p_hit12_close_20d,
                missing_or_stale_streams, reason_line, verdict_disclaimer
            FROM v_verdicts
            {where}
            ORDER BY is_bench DESC,
                     CASE verdict WHEN 'BUY-ELIGIBLE' THEN 1 WHEN 'WATCH' THEN 2 ELSE 3 END,
                     pass_count DESC, flow_score DESC NULLS LAST, ticker ASC
            LIMIT ?
        """
        cur = con.execute(sql, [capped_limit])
        cols = [d[0] for d in cur.description]
        items = [{c: _json_safe(v) for c, v in zip(cols, r)} for r in cur.fetchall()]
        counts = con.execute(
            f"SELECT verdict, COUNT(*) FROM v_verdicts {where} GROUP BY 1"
        ).fetchall()
    finally:
        con.close()
    by_verdict = {str(k): int(v) for k, v in counts}
    return {
        "scope": scope,
        "disclaimer": VERDICT_DISCLAIMER,
        "counts": {
            "BUY-ELIGIBLE": by_verdict.get("BUY-ELIGIBLE", 0),
            "WATCH": by_verdict.get("WATCH", 0),
            "AVOID/NO-TRADE": by_verdict.get("AVOID/NO-TRADE", 0),
        },
        "items": items,
    }


def get_ticker_verdict(symbol: str, *, db_path: pathlib.Path | None = None) -> dict[str, Any]:
    sym = str(symbol or "").upper().strip()
    if not sym:
        raise ValueError("Ticker symbol is required.")
    con = _connect_readonly(db_path)
    try:
        cur = con.execute(
            """
            SELECT
                ticker, CAST(session_date AS VARCHAR) AS session_date, is_bench,
                verdict, pass_count, fail_count, missing_q_count,
                q1_capital_flow, q2_price_action, q3_catalyst, q4_business_inflect,
                iwm_regime, hard_catalyst_override, liquidity_floor_status,
                close, stop, hard_stop_pct, size_scale, zone_status,
                catalyst_tier, next_catalyst, CAST(next_catalyst_date AS VARCHAR) AS next_catalyst_date,
                flow_score, sue_eps, p_hit12_close_20d,
                missing_or_stale_streams, reason_line, verdict_disclaimer
            FROM v_verdicts
            WHERE ticker = ?
            ORDER BY session_date DESC
            LIMIT 1
            """,
            [sym],
        )
        cols = [d[0] for d in cur.description]
        row = cur.fetchone()
    finally:
        con.close()
    if row is None:
        return {
            "found": False,
            "ticker": sym,
            "verdict": "AVOID/NO-TRADE",
            "pass_count": 0,
            "fail_count": 0,
            "missing_q_count": 4,
            "q1_capital_flow": "MISSING",
            "q2_price_action": "MISSING",
            "q3_catalyst": "MISSING",
            "q4_business_inflect": "MISSING",
            "iwm_regime": "CASH",
            "hard_catalyst_override": False,
            "missing_or_stale_streams": "ticker_not_in_datalayer_universe",
            "reason_line": f"Q1:MISSING Q2:MISSING Q3:MISSING Q4:MISSING | {sym} not in active data layer universe",
            "verdict_disclaimer": VERDICT_DISCLAIMER,
        }
    rec = {c: _json_safe(v) for c, v in zip(cols, row)}
    rec["found"] = True
    return rec
