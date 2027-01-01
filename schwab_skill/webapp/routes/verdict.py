r"""Read-only single-verdict endpoint for the Ticker page top slot.

Reads from the parallel datalayer DuckDB (C:\TB_data\datalayer\tb.duckdb or
TB_DATALAYER_DUCKDB) when available, and cleanly falls back to the existing
Ready-Bench / 4-pillar conviction state otherwise. Display only; no orders.
"""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends

from core.ready_bench import build_ready_bench

from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)
router = APIRouter(tags=["verdict"], dependencies=[Depends(_require_api_key_if_set)])

_DEFAULT_DUCKDB = Path(r"C:\TB_data\datalayer\tb.duckdb")
_SYM_RE = re.compile(r"^[A-Z0-9.\-]{1,12}$")
_VALID_VERDICTS = frozenset({"BUY-ELIGIBLE", "WATCH", "NO-TRADE"})


def _normalize_verdict(raw: Any) -> str:
    text = str(raw or "").strip().upper().replace("_", "-").replace(" ", "-")
    if text in _VALID_VERDICTS:
        return text
    if "BUY" in text and "NO" not in text:
        return "BUY-ELIGIBLE"
    if "NO" in text or "VETO" in text or "PASS" in text or "AVOID" in text:
        return "NO-TRADE"
    return "WATCH"


def _read_datalayer_verdict(symbol: str) -> dict[str, Any] | None:
    db_path = Path(os.getenv("TB_DATALAYER_DUCKDB", str(_DEFAULT_DUCKDB)))
    if not db_path.is_file():
        return None
    try:
        import duckdb  # type: ignore[import-not-found]
    except Exception:
        return None
    con = None
    try:
        con = duckdb.connect(str(db_path), read_only=True)
        tables = {row[0] for row in con.execute("SHOW TABLES").fetchall()}
        for tbl in ("ticker_verdicts", "verdicts", "daily_verdicts"):
            if tbl not in tables:
                continue
            cols = [row[0].lower() for row in con.execute(f"DESCRIBE {tbl}").fetchall()]
            sym_col = next((c for c in ("symbol", "ticker") if c in cols), None)
            verd_col = next((c for c in ("verdict", "decision", "status") if c in cols), None)
            reason_col = next((c for c in ("reason", "one_line_reason", "summary") if c in cols), None)
            if not (sym_col and verd_col):
                continue
            order_col = next((c for c in ("as_of", "updated_at", "date") if c in cols), None)
            order_sql = f" ORDER BY {order_col} DESC" if order_col else ""
            reason_sql = f", {reason_col}" if reason_col else ", ''"
            as_of_sql = f", {order_col}" if order_col else ", NULL"
            row = con.execute(
                f"SELECT {verd_col}{reason_sql}{as_of_sql} FROM {tbl} WHERE UPPER({sym_col}) = ?{order_sql} LIMIT 1",
                [symbol],
            ).fetchone()
            if row:
                return {
                    "symbol": symbol,
                    "verdict": _normalize_verdict(row[0]),
                    "reason": str(row[1] or "").strip() or "Datalayer verdict ready.",
                    "as_of": str(row[2]) if row[2] is not None else None,
                    "source": "datalayer",
                }
    except Exception as exc:
        LOG.debug("datalayer verdict probe skipped for %s: %s", symbol, exc)
    finally:
        if con is not None:
            try:
                con.close()
            except Exception:
                pass
    return None


def _fallback_conviction_verdict(symbol: str) -> dict[str, Any]:
    try:
        bench = build_ready_bench()
    except Exception as exc:
        LOG.warning("ready_bench fallback failed for %s: %s", symbol, exc)
        return {
            "symbol": symbol,
            "verdict": "WATCH",
            "reason": "Conviction data unavailable; monitor price and catalyst setup.",
            "as_of": None,
            "source": "conviction_fallback",
        }

    items = list(bench.get("items") or bench.get("bench") or bench.get("rows") or [])
    row = next((r for r in items if str(r.get("ticker") or r.get("symbol") or "").upper() == symbol), None)
    as_of = bench.get("as_of")
    if row is None:
        return {
            "symbol": symbol,
            "verdict": "WATCH",
            "reason": "Not currently on the Ready Bench; review 4-pillar conviction before acting.",
            "as_of": as_of,
            "source": "conviction_fallback",
        }

    zone = str(row.get("zone_state") or row.get("zone") or "").lower()
    veto = row.get("instant_pass") or row.get("veto") or row.get("dilution_veto")
    buy_lo = row.get("buy_low") or row.get("starter_low")
    buy_hi = row.get("buy_high") or row.get("starter_high")
    buy_range = f"${buy_lo:.2f}–${buy_hi:.2f}" if isinstance(buy_lo, (int, float)) and isinstance(buy_hi, (int, float)) else "buy zone"

    if veto:
        return {
            "symbol": symbol,
            "verdict": "NO-TRADE",
            "reason": "Instant-pass veto active (heavy dilution); hold off on new entry.",
            "as_of": as_of,
            "source": "conviction_fallback",
        }
    if "in_buy" in zone or zone == "in buy zone":
        return {
            "symbol": symbol,
            "verdict": "BUY-ELIGIBLE",
            "reason": f"Trading inside starter buy zone ({buy_range}) with catalyst setup active.",
            "as_of": as_of,
            "source": "conviction_fallback",
        }
    if "trim" in zone:
        return {
            "symbol": symbol,
            "verdict": "NO-TRADE",
            "reason": "Extended at trim level; wait for reset rather than chasing.",
            "as_of": as_of,
            "source": "conviction_fallback",
        }
    return {
        "symbol": symbol,
        "verdict": "WATCH",
        "reason": f"Above starter buy zone; wait for pullback into {buy_range}.",
        "as_of": as_of,
        "source": "conviction_fallback",
    }


@router.get("/api/verdict/{symbol}", response_model=ApiResponse)
def get_ticker_verdict(symbol: str) -> ApiResponse:
    sym = str(symbol or "").strip().upper()
    if not _SYM_RE.match(sym):
        return ApiResponse(ok=False, error="Invalid ticker symbol.")
    data = _read_datalayer_verdict(sym) or _fallback_conviction_verdict(sym)
    data["places_order"] = False
    return ApiResponse(ok=True, data=data)
