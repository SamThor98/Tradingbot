"""Shared helpers used by both `webapp.main` (local) and `webapp.tenant_dashboard`
(SaaS). Extracted to break duplication identified in the codebase audit. Keep
the surface here narrow: only pure-function helpers that take primitive
arguments. Anything that needs request/session state stays in the caller.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Any

# NOTE: ``PendingTrade`` is intentionally typed as ``Any`` so this module can be
# imported without depending on the ORM models (avoids circular imports).


def _decode_signal_payload(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if raw is None:
        return {}
    if isinstance(raw, str):
        try:
            decoded = json.loads(raw or "{}")
        except json.JSONDecodeError:
            return {}
        return decoded if isinstance(decoded, dict) else {}
    return {}


def trade_to_dict(row: Any) -> dict[str, Any]:
    """Serialise a `PendingTrade` ORM row to a JSON-safe dict.

    Single source of truth previously duplicated as ``_trade_to_dict`` in
    ``webapp/main.py`` and ``webapp/tenant_dashboard.py``.
    """
    return {
        "id": getattr(row, "id", None),
        "ticker": getattr(row, "ticker", None),
        "qty": getattr(row, "qty", None),
        "price": getattr(row, "price", None),
        "status": getattr(row, "status", None),
        "note": getattr(row, "note", None),
        "signal": _decode_signal_payload(getattr(row, "signal_json", None)),
        "created_at": (row.created_at.isoformat() if getattr(row, "created_at", None) is not None else None),
        "updated_at": (row.updated_at.isoformat() if getattr(row, "updated_at", None) is not None else None),
    }


def _finite_or_none(value: Any) -> float | None:
    if value is None:
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if math.isfinite(out) else None


def build_portfolio_summary(account_status: dict[str, Any]) -> dict[str, Any]:
    """Flatten a Schwab account status payload into a UI-friendly summary.

    ``positions`` stays flat (signed quantities, shorts negative) for risk and
    intel consumers. ``position_groups`` is the display view where option legs
    nest under the equity that covers them.
    """
    from core.portfolio_position_groups import (
        group_portfolio_positions,
        normalize_schwab_position,
        summarize_position_groups,
    )

    accounts = account_status.get("accounts", []) if isinstance(account_status, dict) else []
    positions: list[dict[str, Any]] = []
    total_value = 0.0
    for acc in accounts:
        sec = acc.get("securitiesAccount", acc) if isinstance(acc, dict) else {}
        for pos in sec.get("positions", []) if isinstance(sec, dict) else []:
            row = normalize_schwab_position(pos if isinstance(pos, dict) else {})
            if row is None:
                continue
            total_value += float(row.get("market_value") or 0.0)
            positions.append(row)
    positions.sort(key=lambda row: abs(float(row.get("market_value") or 0)), reverse=True)

    groups = group_portfolio_positions(positions)
    counts = summarize_position_groups(groups)
    option_count = sum(1 for row in positions if str(row.get("asset_type") or "").upper() == "OPTION")
    return {
        "account_count": len(accounts),
        "positions_count": len(positions),
        "equity_count": len(positions) - option_count,
        "option_count": option_count,
        "option_leg_count": counts["option_leg_count"],
        "orphan_option_count": counts["orphan_option_count"],
        "standalone_option_count": counts["standalone_option_count"],
        "covered_package_count": counts["covered_package_count"],
        "total_market_value": round(total_value, 2),
        "positions": positions,
        "position_groups": groups,
    }


def build_portfolio_risk_analytics(summary: dict[str, Any], *, skill_dir: str | os.PathLike[str]) -> dict[str, Any]:
    """Compute concentration + sector/day-PnL analytics from portfolio summary."""
    from sector_strength import SECTOR_TO_ETF, get_ticker_sector_etf

    positions = summary.get("positions", []) if isinstance(summary, dict) else []
    total_value = float(summary.get("total_market_value", 0) or 0) if isinstance(summary, dict) else 0.0
    if not positions or total_value <= 0:
        return {
            "total_value": 0,
            "position_count": 0,
            "sector_allocation": [],
            "concentration": {},
            "positions_weighted": [],
            "day_pl_total": 0,
            "day_pl_breakdown": [],
            "recommendation": {
                "headline": "Build a diversified starter allocation",
                "reason": "No open positions are currently available for risk analysis.",
                "suggested_action": "When adding positions, target 3-5 sectors and keep each position below 20% of portfolio value.",
                "priority": "low",
            },
        }

    sector_buckets: dict[str, float] = {}
    etf_reverse: dict[str, str] = {}
    for name, etf in SECTOR_TO_ETF.items():
        etf_reverse.setdefault(etf, name.title())

    weighted_positions: list[dict[str, Any]] = []
    day_pl_total = 0.0
    day_pl_breakdown: list[dict[str, Any]] = []

    for pos in positions:
        sym = str(pos.get("symbol") or "")
        mkt = _finite_or_none(pos.get("market_value"))
        weight = round((mkt / total_value) * 100, 2) if mkt is not None and total_value > 0 else None
        day_pl = _finite_or_none(pos.get("day_pl"))

        sector_etf = get_ticker_sector_etf(sym, skill_dir=Path(skill_dir))
        sector_name = etf_reverse.get(sector_etf, "Unknown") if sector_etf else "Unknown"
        if mkt is not None:
            sector_buckets[sector_name] = sector_buckets.get(sector_name, 0) + mkt

        weighted_positions.append(
            {
                "symbol": sym,
                "weight_pct": weight,
                "market_value": mkt,
                "sector": sector_name,
                "sector_etf": sector_etf,
                "pl_pct": pos.get("pl_pct"),
                "day_pl": day_pl,
            }
        )
        if day_pl is None:
            continue
        day_pl_total += day_pl
        day_pl_breakdown.append(
            {
                "symbol": sym,
                "day_pl": round(day_pl, 2),
                "contribution_pct": round((day_pl / total_value) * 100, 4) if total_value > 0 else 0,
            }
        )

    sector_allocation: list[dict[str, Any]] = sorted(
        [
            {
                "sector": name,
                "value": round(val, 2),
                "weight_pct": round((val / total_value) * 100, 2),
            }
            for name, val in sector_buckets.items()
        ],
        key=lambda x: float(x["weight_pct"]),
        reverse=True,
    )

    valued_weights = []
    for p in weighted_positions:
        raw_weight: Any = p.get("weight_pct")
        if raw_weight is None:
            continue
        valued_weights.append(float(raw_weight))
    unvalued_position_count = len(weighted_positions) - len(valued_weights)
    hhi = round(sum(w**2 for w in valued_weights), 2)
    top1 = max(valued_weights) if valued_weights else 0
    top5_weight = round(sum(sorted(valued_weights, reverse=True)[:5]), 2)
    sector_count = 0
    for s in sector_allocation:
        raw_pct: Any = s.get("weight_pct", 0) or 0
        if float(raw_pct) > 0:
            sector_count += 1

    concentration = {
        "hhi": hhi,
        "hhi_label": "Concentrated" if hhi > 2500 else ("Moderate" if hhi > 1500 else "Diversified"),
        "top_position_pct": top1,
        "top_5_pct": top5_weight,
        "sector_count": sector_count,
        "position_count": len(positions),
        "unvalued_position_count": unvalued_position_count,
        "complete": unvalued_position_count == 0,
    }

    day_pl_breakdown.sort(key=lambda x: abs(float(x.get("day_pl", 0) or 0)), reverse=True)
    recommendation = _build_portfolio_recommendation(
        concentration=concentration,
        sector_allocation=sector_allocation,
        positions_weighted=weighted_positions,
        day_pl_breakdown=day_pl_breakdown,
    )
    return {
        "total_value": round(total_value, 2),
        "position_count": len(positions),
        "sector_allocation": sector_allocation,
        "concentration": concentration,
        "positions_weighted": weighted_positions,
        "day_pl_total": round(day_pl_total, 2) if day_pl_breakdown else None,
        "day_pl_breakdown": day_pl_breakdown[:10],
        "recommendation": recommendation,
    }


def _build_portfolio_recommendation(
    *,
    concentration: dict[str, Any],
    sector_allocation: list[dict[str, Any]],
    positions_weighted: list[dict[str, Any]],
    day_pl_breakdown: list[dict[str, Any]],
) -> dict[str, str]:
    """Return one high-level portfolio recommendation from risk metrics."""
    top_position_pct = float(concentration.get("top_position_pct", 0) or 0)
    top_5_pct = float(concentration.get("top_5_pct", 0) or 0)
    sector_count = int(concentration.get("sector_count", 0) or 0)
    largest_sector = sector_allocation[0] if sector_allocation else {}
    largest_sector_name = str(largest_sector.get("sector") or "Unknown")
    largest_sector_weight = float(largest_sector.get("weight_pct", 0) or 0)

    largest_position = (
        max(positions_weighted, key=lambda row: float(row.get("weight_pct", 0) or 0)) if positions_weighted else {}
    )
    largest_position_symbol = str(largest_position.get("symbol") or "largest holding")

    if top_position_pct >= 25:
        return {
            "headline": "Reduce single-position concentration",
            "reason": f"{largest_position_symbol} represents {top_position_pct:.2f}% of portfolio value, which raises idiosyncratic drawdown risk.",
            "suggested_action": f"Trim or hedge {largest_position_symbol} and redeploy exposure across additional uncorrelated names.",
            "priority": "high",
        }

    if top_5_pct >= 60:
        return {
            "headline": "Broaden exposure beyond top holdings",
            "reason": f"The top 5 holdings represent {top_5_pct:.2f}% of total portfolio value.",
            "suggested_action": "Add smaller positions outside the current top 5 names to reduce concentration shocks.",
            "priority": "medium",
        }

    if largest_sector_weight >= 35 or (sector_count > 0 and sector_count < 4):
        return {
            "headline": "Improve sector diversification",
            "reason": f"{largest_sector_name} is {largest_sector_weight:.2f}% of portfolio exposure across {sector_count} sectors.",
            "suggested_action": "Rebalance incremental capital toward underrepresented sectors to smooth regime-specific volatility.",
            "priority": "medium",
        }

    biggest_mover = day_pl_breakdown[0] if day_pl_breakdown else {}
    biggest_mover_day_pl = float(biggest_mover.get("day_pl", 0) or 0)
    biggest_mover_contrib = abs(float(biggest_mover.get("contribution_pct", 0) or 0))
    biggest_mover_symbol = str(biggest_mover.get("symbol") or "a single name")
    if biggest_mover_day_pl < 0 and biggest_mover_contrib >= 0.75:
        return {
            "headline": "Limit single-name downside contribution",
            "reason": f"{biggest_mover_symbol} is driving {biggest_mover_contrib:.2f}% of portfolio value in daily downside.",
            "suggested_action": "Use tighter position-size/risk limits for this name and offset with lower-correlation exposure.",
            "priority": "medium",
        }

    return {
        "headline": "Maintain balance and rebalance on schedule",
        "reason": "Current concentration and sector mix appear broadly balanced.",
        "suggested_action": "Keep periodic rebalancing rules in place and cap new positions near current portfolio risk limits.",
        "priority": "low",
    }


def quote_health_hint(meta: dict[str, Any], quote_ok: bool) -> str | None:
    """Translate a `get_current_quote_with_status` meta dict into a UX hint."""
    if quote_ok:
        return None
    reason = str(meta.get("reason") or "") if isinstance(meta, dict) else ""
    detail = str(meta.get("error_detail") or "") if isinstance(meta, dict) else ""
    http_status = meta.get("http_status") if isinstance(meta, dict) else None
    if http_status == 401 or "401" in detail or "unauthorized" in detail.lower():
        return (
            "Schwab returned 401 Unauthorized for market-data quotes while the market app is "
            "linked. This is an entitlement problem, not a login problem: the Schwab market app "
            "is authenticated but not authorized for the Market Data API. Re-authenticating will "
            "NOT fix it. Verify the app has the 'Market Data Production' product with status "
            "'Ready For Use' (not 'Approved - Pending') at developer.schwab.com, then re-auth once."
        )
    if reason == "http_error":
        return (
            "Schwab returned an error for the market-data quotes request. "
            "Run `python healthcheck.py` and re-authenticate the market app if it keeps failing."
        )
    if reason == "no_matching_symbol_in_response":
        return (
            "The quotes response did not contain the probe symbol. "
            "Confirm the Schwab API is up and your market token has quotes access."
        )
    if reason == "last_price_not_parseable":
        return (
            "Quote JSON was received but no usable last/mark/close price was found. "
            "If this persists after a Schwab API update, extend extract_schwab_last_price in market_data.py."
        )
    if "circuit" in detail.lower() or reason == "RuntimeError":
        return (
            "Repeated connection failures may have opened the Schwab circuit breaker. "
            "Wait a minute, check network/DNS, then retry."
        )
    if reason:
        return f"Quote check failed ({reason}). See trading_bot.log for details."
    return "Quote check failed for an unknown reason. See trading_bot.log for details."


def rollup_connection_state(market_ok: bool, account_ok: bool, quote_ok: bool) -> str:
    """Roll up live Schwab health into a tri-state for the diagnostics UI.

    This is the single source of truth for the honest Green/Yellow/Red model the
    dashboard renders. It is intentionally driven by a *live* probe (the AAPL
    quote in ``/api/health/deep``) rather than token presence, so a token that
    was saved once but is now revoked no longer reads as "Connected".

    - ``"connected"`` (GREEN): both sessions are usable AND the live market-data
      probe returned a quote. This is the only state that should render green.
    - ``"disconnected"`` (RED): a required session is missing or its refresh
      token is expired / needs reauth (``market_ok``/``account_ok`` already fold
      that in upstream).
    - ``"unverified"`` (YELLOW): tokens are present but the live probe has not
      confirmed the API is actually working yet (revoked-but-young token,
      transient outage, entitlement gap, or the probe has not run).
    """
    if market_ok and account_ok and quote_ok:
        return "connected"
    if not market_ok or not account_ok:
        return "disconnected"
    return "unverified"


def manual_jwt_entry_enabled(default: bool) -> bool:
    """Resolve the `WEB_ALLOW_MANUAL_JWT` flag.

    The local app defaults to ``True`` (developers paste JWTs into the
    debug-only manual entry box), the SaaS app defaults to ``False`` (browser
    sign-in only). Operators can override either default explicitly.
    """
    raw = (os.getenv("WEB_ALLOW_MANUAL_JWT") or "").strip().lower()
    if raw in ("1", "true", "yes", "on"):
        return True
    if raw in ("0", "false", "no", "off"):
        return False
    return bool(default)
