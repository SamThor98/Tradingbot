"""Cockpit service: build the four lane payloads from normalized DTOs.

Shared by local (`webapp.main`) and SaaS (`webapp.main_saas` / tenant) surfaces
so the cockpit stays at parity by construction. Functions accept already-fetched
inputs (scan diagnostics/signals, account status, pending-trade rows) and return
plain dicts (DTO ``model_dump``) ready for ``ApiResponse`` envelopes.

The provider/contract layer does the normalization; this module orchestrates and
applies the Phase 1 pre-trade gates. It performs no Schwab I/O itself — callers
fetch (mirroring the existing /api/portfolio, /api/sectors routes) and pass data
in, which keeps these functions unit-testable offline.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

from core import post_fill_risk, pretrade_gates, scan_delta
from core.contracts.execution import ExecutionQuality, ExecutionState, OrderIntent
from core.contracts.market import HmmRegimeView
from core.contracts.provenance import Provenance, utc_now
from core.providers import (
    ExecutionProvider,
    MarketContextProvider,
    OptionsProvider,
    PortfolioProvider,
    SymbolIntelProvider,
)
from core.providers import market_provider as clocks

LOG = logging.getLogger(__name__)


def _f(value: Any) -> float | None:
    try:
        if value is None:
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _restate(prov: Provenance, timeline: dict[str, Any], *, as_of: Any, kind: str | None = None) -> Provenance:
    """Keep lineage and confidence while replacing the envelope clock."""
    stamp = clocks._as_of_stamp(as_of)
    resolved = kind or prov.kind or "computed"
    if resolved == "live" and not timeline["live"]:
        resolved = "delayed" if stamp or timeline["state"] != "unknown" else "missing"
    stale = prov.is_stale or timeline["state"] != "fresh"
    reason = prov.stale_reason if prov.is_stale and prov.stale_reason else None
    if stale and reason is None:
        reason = timeline["reason"]
    notes = {
        **prov.notes,
        "freshness_state": "stale" if stale else timeline["state"],
        "freshness_reason": timeline["reason"],
        "fetched_at_basis": "snapshot_generated_at",
    }
    return prov.model_copy(
        update={"as_of": stamp, "kind": resolved, "is_stale": stale, "stale_reason": reason, "notes": notes}
    )


def _signal_timeline(
    sig: dict[str, Any], now: datetime, *, scan_at: Any = None, requested_at: Any = None
) -> dict[str, Any]:
    source = str(sig.get("data_provider") or "unknown")
    quote_at = sig.get("quote_as_of") or sig.get("price_as_of")
    bar = sig.get("bar_date") or sig.get("last_bar_date")
    scan = sig.get("scan_at") or sig.get("scanned_at") or scan_at
    bar_row = clocks.bar_observation("signal_bar", bar, now, source=source, captured_at=scan)
    cutoff = bar_row["cutoff"]
    if clocks._as_of_stamp(quote_at) is not None:
        primary = clocks.quote_observation("signal_price", quote_at, now, source=source)
        observed = primary["source_at"]
        others = [bar_row]
    else:
        primary = {**bar_row, "name": "signal_price"}
        observed = cutoff["market_observed_at"]
        others = []
    return clocks.build_timeline(
        primary,
        clocks.build_clocks(
            market_observed_at=observed,
            last_completed_bar=cutoff["last_completed_bar"],
            provider_retrieved_at=sig.get("retrieved_at"),
            scan_completed_at=scan,
            calculated_at=sig.get("calculated_at"),
            snapshot_generated_at=now,
            requested_at=requested_at,
        ),
        others,
    )


# --------------------------------------------------------------------------- #
# Lane 1: Market Regime
# --------------------------------------------------------------------------- #
def build_market(
    diagnostics: dict[str, Any] | None,
    *,
    hmm_regime: dict[str, Any] | None = None,
    as_of: Any = None,
    spy_bars: Any = None,
    requested_at: Any = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Market lane. ``hmm_regime`` is advisory and is dropped if it does not validate.

    ``as_of`` is the scan completion time. ``timeline`` carries the separate
    market, retrieval, calculation, and snapshot clocks.
    """
    clock_now = now or utc_now()
    snap = MarketContextProvider.from_diagnostics(
        diagnostics, as_of=as_of, spy_bars=spy_bars, requested_at=requested_at, now=clock_now
    )
    payload = snap.model_dump(mode="json")
    timeline = clocks.regime_timeline(
        diagnostics or {}, scan_at=as_of, spy_bars=spy_bars, requested_at=requested_at, now=clock_now
    )
    payload["timeline"] = timeline
    if hmm_regime is None:
        payload["hmm_regime"] = None
        return payload
    try:
        payload["hmm_regime"] = HmmRegimeView.model_validate(hmm_regime).model_dump(mode="json")
    except Exception as exc:
        LOG.warning("HMM regime card dropped: %s", exc)
        payload["hmm_regime"] = HmmRegimeView(
            status="unavailable",
            reason="invalid_hmm_payload",
            action="flat",
            action_reason="invalid_hmm_payload",
            entries_frozen=True,
            freeze_reasons=["invalid_hmm_payload"],
        ).model_dump(mode="json")
    hmm = payload["hmm_regime"]
    hmm_bar = hmm.get("as_of") if hmm.get("status") != "unavailable" else None
    timeline["observations"]["hmm_regime"] = clocks.bar_observation(
        "hmm_regime",
        hmm_bar,
        clock_now,
        source="hmm_regime",
        captured_at=hmm_regime.get("calculated_at"),
        fit_through=hmm.get("refit_as_of"),
        bars_used=hmm.get("bars_used"),
    )
    return payload


# --------------------------------------------------------------------------- #
# Lane 2: Ranked Opportunities
# --------------------------------------------------------------------------- #
def build_opportunities(
    signals: list[dict[str, Any]] | None,
    *,
    shortlist: list[dict[str, Any]] | None = None,
    skill_dir: Path | None = None,
    include_filtered: bool = True,
    limit: int | None = None,
    scan_at: Any = None,
    requested_at: Any = None,
) -> list[dict[str, Any]]:
    """Normalize scan signals into decision cards with pre-trade gates applied.

    ``signals`` are the tradeable, ranked rows. ``shortlist`` (optional) adds
    near-miss / filtered candidates so operators can see "why not" cards.
    """
    rows: list[dict[str, Any]] = list(signals or [])
    if include_filtered and shortlist:
        seen = {str((s or {}).get("ticker", "")).upper() for s in rows}
        for s in shortlist:
            if str((s or {}).get("ticker", "")).upper() not in seen:
                rows.append(s)

    mode = pretrade_gates.gates_mode(skill_dir)
    clock_now = utc_now()
    cards: list[dict[str, Any]] = []
    for sig in rows:
        if not isinstance(sig, dict):
            continue
        card = SymbolIntelProvider.normalize_signal(sig)
        if mode != "off":
            card.pre_trade = pretrade_gates.from_signal(sig, skill_dir=skill_dir)
        timeline = _signal_timeline(sig, clock_now, scan_at=scan_at, requested_at=requested_at)
        card.provenance = _restate(card.provenance, timeline, as_of=timeline["clocks"]["market_observed_at"])
        dumped = card.model_dump(mode="json")
        dumped["timeline"] = timeline
        cards.append(dumped)

    def _display_rank(card: dict[str, Any]) -> float:
        """Sort on the score the opportunities lane actually renders."""
        rank = card.get("rank") or {}
        for key in ("historical_rank", "rank_score_v2", "composite_score", "rank_score"):
            value = rank.get(key)
            if value is not None:
                return float(value)
        return -1e9

    cards.sort(key=_display_rank, reverse=True)
    if limit is not None:
        cards = cards[: max(0, int(limit))]
    return cards


# --------------------------------------------------------------------------- #
# Lane 3: Portfolio Risk + Exposure
# --------------------------------------------------------------------------- #
def build_portfolio(
    account_status: dict[str, Any] | None,
    *,
    sector_lookup: Callable[[str], str | None] | None = None,
    stop_lookup: Callable[[str], bool] | None = None,
    skill_dir: Path | None = None,
    retrieved_at: Any = None,
    requested_at: Any = None,
) -> dict[str, Any]:
    state = PortfolioProvider.normalize_account(account_status or {}, sector_lookup=sector_lookup)
    clock_now = utc_now()
    account = account_status if isinstance(account_status, dict) else {}
    primary = clocks.quote_observation(
        "account_marks", account.get("marks_as_of"), clock_now, source="schwab account positions"
    )
    timeline = clocks.build_timeline(
        primary,
        clocks.build_clocks(
            market_observed_at=primary["source_at"],
            provider_retrieved_at=retrieved_at or account.get("retrieved_at"),
            calculated_at=clock_now,
            snapshot_generated_at=clock_now,
            requested_at=requested_at,
        ),
    )
    state.provenance = _restate(state.provenance, timeline, as_of=primary["source_at"])
    out = state.model_dump(mode="json")
    out["timeline"] = timeline
    # Phase 3 post-fill risk controls (stop integrity, exposure/concentration drift).
    out["risk_flags"] = post_fill_risk.assess(out, stop_lookup=stop_lookup, skill_dir=skill_dir)
    try:
        from config import get_portfolio_analytics_enabled

        if get_portfolio_analytics_enabled(skill_dir):
            from core.portfolio_analytics_service import build_portfolio_analytics

            out["analytics"] = build_portfolio_analytics(state, skill_dir=skill_dir).model_dump(mode="json")
    except Exception as exc:
        out["analytics_error"] = f"{type(exc).__name__}: {str(exc)[:160]}"
    return out


# --------------------------------------------------------------------------- #
# Lane 4: Execution Blotter
# --------------------------------------------------------------------------- #
def build_blotter(
    pending_rows: list[dict[str, Any]] | None,
    *,
    order_results: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    clock_now = utc_now()

    def _append(state: ExecutionState, raw: dict[str, Any]) -> None:
        recorded = raw.get("updated_at") or raw.get("created_at") or raw.get("filled_at")
        primary = clocks.clock_observation(
            "order_record", "recorded_at", recorded, clock_now, source="trade_ledger", basis="record"
        )
        timeline = clocks.build_timeline(primary, clocks.build_clocks(snapshot_generated_at=clock_now))
        state.provenance = _restate(
            state.provenance,
            timeline,
            as_of=primary["source_at"],
            kind="cached" if primary["source_at"] else "missing",
        )
        dumped = state.model_dump(mode="json")
        dumped["timeline"] = timeline
        out.append(dumped)

    for row in pending_rows or []:
        if isinstance(row, dict):
            _append(ExecutionProvider.from_pending_trade(row), row)
    for res in order_results or []:
        if isinstance(res, dict):
            _append(ExecutionProvider.from_order_result(res), res)
    return out


# --------------------------------------------------------------------------- #
# One-click order-intent preview (read-only; no broker POST)
# --------------------------------------------------------------------------- #
def build_order_intent_preview(
    *,
    ticker: str,
    qty: int | None,
    price: float | None,
    side: str = "BUY",
    order_type: str = "MARKET",
    signal: dict[str, Any] | None = None,
    bid: float | None = None,
    ask: float | None = None,
    quote_age_sec: float | None = None,
    skill_dir: Path | None = None,
    quote_as_of: Any = None,
    quote_retrieved_at: Any = None,
    requested_at: Any = None,
) -> dict[str, Any]:
    """Build a staged :class:`ExecutionState` previewing an order intent.

    Read-only: computes spread / expected price / pre-trade verdict without
    contacting the broker. This mirrors what ``place_order`` would evaluate at
    its guardrail boundary, so the operator sees the verdict before approving.
    """
    sig = signal or {}
    px = _f(price) or _f(sig.get("price"))
    checks = pretrade_gates.compute_checks(
        price=px,
        bid=bid,
        ask=ask,
        quote_age_sec=quote_age_sec,
        avg_vol_50=_f(sig.get("avg_vol_50")),
        event_risk=sig.get("event_risk") if isinstance(sig.get("event_risk"), dict) else None,
        skill_dir=skill_dir,
    )

    # Expected price: mid when we have a 2-sided quote, else last/price.
    b, a = _f(bid), _f(ask)
    expected = (a + b) / 2.0 if (a and b) else px

    clock_now = utc_now()
    age = _f(quote_age_sec)
    quote_at = quote_as_of or (clock_now - timedelta(seconds=age) if age is not None and age >= 0 else None)
    quote_row = clocks.quote_observation("quote", quote_at, clock_now, source="quote")
    calc_row = clocks.clock_observation("preview", "calculated_at", clock_now, clock_now, source="computed")
    timeline = clocks.build_timeline(
        quote_row,
        clocks.build_clocks(
            market_observed_at=quote_row["source_at"],
            provider_retrieved_at=quote_retrieved_at,
            calculated_at=clock_now,
            snapshot_generated_at=clock_now,
            requested_at=requested_at,
        ),
        [calc_row],
    )
    state = ExecutionState(
        ticker=str(ticker).upper(),
        side=side.upper(),
        qty=_f(qty),
        state="staged",
        intent=OrderIntent(side=side.upper(), order_type=order_type.upper(), limit_price=px),
        quality=ExecutionQuality(
            expected_price=round(expected, 4) if expected is not None else None,
            spread_bps_at_submit=checks.spread_bps,
        ),
        reason=None if checks.tradeable else "; ".join(checks.blockers) or "pre_trade_block",
        shadow=True,
        provenance=clocks.provenance_for(
            timeline,
            source="computed",
            kind="computed",
            as_of=quote_row["source_at"],
            confidence="high",
            notes={"calculated_at": timeline["clocks"]["calculated_at"]},
        ),
    )
    out = state.model_dump(mode="json")
    out["timeline"] = timeline
    out["pre_trade"] = checks.model_dump(mode="json")
    out["gates_mode"] = pretrade_gates.gates_mode(skill_dir)
    return out


# --------------------------------------------------------------------------- #
# Phase 2: stateful deltas, adaptive watchlists, movers, options intel
# --------------------------------------------------------------------------- #
def _signals_of(scan: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not isinstance(scan, dict):
        return []
    rows = scan.get("signals")
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def build_deltas(
    prev_scan: dict[str, Any] | None,
    curr_scan: dict[str, Any] | None,
) -> dict[str, Any]:
    """What changed since last cycle. Accepts last_scan-shaped payloads."""
    return scan_delta.compute_delta(_signals_of(prev_scan), _signals_of(curr_scan))


def build_watchlists(
    prev_scan: dict[str, Any] | None,
    curr_scan: dict[str, Any] | None,
    *,
    skill_dir: Path | None = None,
) -> dict[str, Any]:
    """Adaptive watchlists: breaking out now / setup improving / risk rising."""
    return scan_delta.adaptive_watchlists(_signals_of(prev_scan), _signals_of(curr_scan), skill_dir=skill_dir)


def build_movers(movers_json: dict[str, Any] | None) -> dict[str, Any]:
    """Normalize a Schwab /movers payload into gainers/losers/most_active."""
    return MarketContextProvider.normalize_movers(movers_json)


def build_symbol_options(chain_json: dict[str, Any] | None) -> dict[str, Any]:
    """Normalize a Schwab /chains payload into OptionsIntel."""
    out = OptionsProvider.normalize_chain(chain_json).model_dump(mode="json")
    clock_now = utc_now()
    primary = clocks.quote_observation("options_chain", _chain_quote_time(chain_json), clock_now, source="schwab")
    out["timeline"] = clocks.build_timeline(
        primary,
        clocks.build_clocks(
            market_observed_at=primary["source_at"], calculated_at=clock_now, snapshot_generated_at=clock_now
        ),
    )
    return out


def _chain_quote_time(chain: dict[str, Any] | None) -> float | None:
    latest = 0.0
    for side in ("callExpDateMap", "putExpDateMap"):
        expiries = (chain or {}).get(side)
        if not isinstance(expiries, dict):
            continue
        for strikes in expiries.values():
            if not isinstance(strikes, dict):
                continue
            for contracts in strikes.values():
                for contract in contracts if isinstance(contracts, list) else []:
                    if isinstance(contract, dict):
                        stamp = _f(contract.get("quoteTimeInLong"))
                        if stamp is not None and stamp > latest:
                            latest = stamp
    return latest or None


def build_execution_quality(
    exec_metrics_summary: dict[str, Any] | None,
    blotter: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Execution-quality attribution: lifecycle counts + slippage stats.

    ``exec_metrics_summary`` is the dict from
    ``execution_persistence.get_execution_safety_summary`` (event counters).
    ``blotter`` is the normalized ExecutionState list.
    """
    events = (exec_metrics_summary or {}).get("events", {}) or {}
    rows = blotter or []

    # Lifecycle state counts.
    state_counts: dict[str, int] = {}
    slippages: list[float] = []
    spreads: list[float] = []
    reprices: list[int] = []
    for r in rows:
        st = str(r.get("state") or "unknown")
        state_counts[st] = state_counts.get(st, 0) + 1
        q = r.get("quality") or {}
        if q.get("realized_slippage_bps") is not None:
            slippages.append(float(q["realized_slippage_bps"]))
        if q.get("spread_bps_at_submit") is not None:
            spreads.append(float(q["spread_bps_at_submit"]))
        if q.get("reprice_count") is not None:
            reprices.append(int(q["reprice_count"]))

    def _avg(xs: list[float]) -> float | None:
        return round(sum(xs) / len(xs), 2) if xs else None

    evaluated = int(events.get("exec_quality_evaluated", 0) or 0)
    blocked = int(events.get("exec_quality_live_blocked", 0) or 0)
    would_block = int(events.get("exec_quality_shadow_would_block", 0) or 0)
    prefer_limit = int(events.get("exec_quality_shadow_would_prefer_limit", 0) or 0)

    return {
        "lifecycle_counts": state_counts,
        "slippage": {
            "avg_realized_bps": _avg(slippages),
            "max_realized_bps": round(max(slippages), 2) if slippages else None,
            "samples": len(slippages),
        },
        "spread": {"avg_bps": _avg(spreads), "samples": len(spreads)},
        "reprice": {
            "avg_count": _avg([float(x) for x in reprices]),
            "samples": len(reprices),
        },
        "policy_events": {
            "evaluated": evaluated,
            "live_blocked": blocked,
            "shadow_would_block": would_block,
            "shadow_would_prefer_limit": prefer_limit,
        },
    }


# --------------------------------------------------------------------------- #
# Shadow scoreboard: would-have counters across all shadow-mode plugins
# --------------------------------------------------------------------------- #
def build_shadow_scoreboard(
    diagnostics: dict[str, Any] | None,
    execution_summary: dict[str, Any] | None,
    *,
    modes: dict[str, str] | None = None,
    scan_at: str | None = None,
) -> dict[str, Any]:
    """Merge last-scan diagnostics counters with execution-side shadow events.

    ``diagnostics`` is the last scan's diagnostics dict; ``execution_summary``
    is ``execution_persistence.get_execution_safety_summary`` output. ``modes``
    is the caller-resolved {plugin_id: mode} map from config getters, so this
    builder stays pure/offline-testable.
    """
    diag = diagnostics or {}
    events = (execution_summary or {}).get("events") or {}
    modes = modes or {}

    def _i(src: dict[str, Any], key: str) -> int:
        try:
            return int(src.get(key) or 0)
        except (TypeError, ValueError):
            return 0

    plugins: list[dict[str, Any]] = [
        {
            "id": "confluence_gate",
            "label": "Confluence gate",
            "mode": str(diag.get("confluence_gate_mode") or modes.get("confluence_gate") or "off"),
            "scope": "scan",
            "counters": {
                "confirmed": _i(diag, "confluence_confirmed"),
                "would_block": _i(diag, "confluence_would_block"),
                "blocked": _i(diag, "confluence_blocked"),
            },
        },
        {
            "id": "correlation_guard",
            "label": "Correlation guard",
            "mode": str(diag.get("correlation_guard_mode") or modes.get("correlation_guard") or "off"),
            "scope": "scan",
            "counters": {
                "would_demote": _i(diag, "correlation_guard_would_demote"),
                "demoted": _i(diag, "correlation_guard_demoted"),
            },
        },
        {
            "id": "regime_v2",
            "label": "Regime v2",
            "mode": str(diag.get("regime_v2_mode") or modes.get("regime_v2") or "off"),
            "scope": "scan+execution",
            "counters": {
                "scan_blocked": _i(diag, "regime_v2_blocked"),
                "exec_blocked": _i(events, "regime_v2_blocked"),
                "exec_sized": _i(events, "regime_v2_sized"),
            },
            "context": {
                "score": diag.get("regime_v2_score"),
                "bucket": diag.get("regime_v2_bucket"),
            },
        },
        {
            "id": "management_integrity",
            "label": "Management integrity",
            "mode": str(
                (diag.get("management_integrity") or {}).get("mode")
                or modes.get("management_integrity")
                or "off"
            ),
            "scope": "scan",
            "counters": {
                "scored": _i(diag.get("management_integrity") or {}, "scored"),
                "high": _i(diag.get("management_integrity") or {}, "high"),
                "medium": _i(diag.get("management_integrity") or {}, "medium"),
                "low": _i(diag.get("management_integrity") or {}, "low"),
                "would_filter": _i(diag.get("management_integrity") or {}, "would_filter"),
                "unavailable": _i(diag.get("management_integrity") or {}, "unavailable"),
                "errors": _i(diag.get("management_integrity") or {}, "errors"),
            },
        },
        {
            "id": "exit_manager",
            "label": "Exit manager",
            "mode": str(modes.get("exit_manager") or "off"),
            "scope": "execution",
            "counters": {
                "would_partial_tp": _i(events, "exit_manager_shadow_would_partial_tp"),
                "would_move_stop": _i(events, "exit_manager_shadow_would_move_stop"),
                "would_time_stop": _i(events, "exit_manager_shadow_would_time_stop"),
            },
        },
        {
            "id": "quality_gates",
            "label": "Quality gates",
            "mode": str(diag.get("quality_gates_mode") or modes.get("quality_gates") or "off"),
            "scope": "scan",
            "counters": {
                "would_filter": _i(diag, "quality_gates_would_filter"),
                "filtered": _i(diag, "quality_gates_filtered"),
            },
        },
    ]

    clock_now = utc_now()
    scan_row = clocks.clock_observation(
        "scan", "scan_completed_at", scan_at, clock_now, source="scan_diagnostics", budget_sec=3600, basis="scan"
    )
    timeline = clocks.build_timeline(
        scan_row,
        clocks.build_clocks(scan_completed_at=scan_at, calculated_at=clock_now, snapshot_generated_at=clock_now),
    )
    return {
        "scan_at": scan_at,
        "timeline": timeline,
        "execution_window_days": int((execution_summary or {}).get("window_days") or 0) or None,
        "execution_days_present": int((execution_summary or {}).get("days_present") or 0),
        "plugins": plugins,
        "provenance": clocks.provenance_for(
            timeline,
            source="computed",
            kind="computed",
            as_of=scan_row["source_at"],
            confidence="high",
            notes={"scan_diagnostics": bool(diag), "execution_metrics": bool(events)},
        ).model_dump(mode="json"),
    }
