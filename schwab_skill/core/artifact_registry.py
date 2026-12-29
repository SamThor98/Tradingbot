"""Methodology registry for stored backtest and research artifacts.

The registry is a sidecar keyed by content hash. Building it never rewrites an
original artifact. Execution clocks come only from recorded metadata or from
trade-level fill evidence; results and artifact age are never used.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import sqlite3
import subprocess
import sys
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

REGISTRY_SCHEMA = "omega2_artifact_registry_v1"
REGISTRY_RELPATH = Path("validation_artifacts") / "omega2" / "artifact_registry.json"
INDEX_RELPATH = Path("validation_artifacts") / "omega2" / "artifact_registry_index.json"
REVALIDATION_RELDIR = Path("validation_artifacts") / "omega2" / "revalidations"
MULTI_ERA_PREFIX = "multi_era_backtest_schwab_only_"
MULTI_ERA_CONTRACT = "omega2_temporal_v1"

CLASSES: tuple[str, ...] = (
    "verified_same_close",
    "verified_next_open_pending",
    "legacy_next_open",
    "clock_unstamped",
    "methodology_unknown",
    "superseded",
    "research_only",
)
AGGREGABLE_CLASSES = frozenset({"verified_same_close", "verified_next_open_pending"})
RANKING_CLASS = "verified_next_open_pending"

CLOCK_PENDING = "next_open_pending"
CLOCK_SAME_CLOSE = "same_close"
CLOCK_LEGACY_NEXT_OPEN = "legacy_next_open"
CLOCK_UNKNOWN = "unknown"
_STAMPED_CLOCKS = frozenset({CLOCK_PENDING, CLOCK_SAME_CLOSE})

UNKNOWN = "unknown"
MIN_RANK_TRADES = 35
MIN_PROMOTION_ERAS = 3
PF_MEAN_FLOOR = 1.20
WORST_ERA_FLOOR = 1.00
MIN_FILL_EVIDENCE = 3
MAX_FILL_SAMPLE = 400
BOARD_SCAN_CAP = 400

_PIT_MODES = frozenset({"pit_membership", "historical_membership_per_date"})
_START_MODES = frozenset({"historical_membership_start_date"})
_FIXED_MODES = frozenset(
    {
        "fixed_watchlist",
        "membership_missing_live_fallback",
        "named_universe_live_constituents",
        "live_watchlist_fallback",
        "live_watchlist",
        "current_membership_used_historically",
        "unknown_historical_membership",
    }
)
_EXPLICIT_MODES = frozenset({"explicit_watchlist_override", "explicit_tickers"})

_CONFIG_RESULT_KEYS = (
    "avg_holding_days",
    "backtest_min_hold_days_before_trail",
    "backtest_min_hold_defer_soft_exits",
    "trailing_stop_pct",
    "adaptive_stop_enabled",
    "adaptive_guardrails_enabled",
    "backtest_position_size_pct",
    "backtest_risk_per_trade_pct",
    "slippage_bps_per_side",
    "fee_per_share",
    "min_fee_per_order",
    "max_adv_participation",
    "quality_gates_mode",
    "prediction_market_mode",
    "intelligence_overlay",
    "portfolio_enabled",
)
_CONFIG_DIAG_KEYS = ("entry_family", "rank_filter_v2_mode", "rank_filter_v2_threshold", "prob_rank_mode")
_CONFIG_MAP_KEYS = ("effective_config", "run_config", "env", "env_overrides", "config", "params", "started_with")
_SECRET_RE = re.compile(r"(secret|token|password|passwd|api_?key|credential|private_key|auth)", re.I)
_PERF_MARKERS = (b"profit_factor", b"pf_mean", b'"pf"', b"worst_era", b"expectancy_r")
_SKIP_DIRS = frozenset({"price_cache", "bars", "multi_era_chunks", "omega2", "phase1_env_overrides"})
_MAX_ARTIFACT_BYTES = 40_000_000

# The only clock statement taken from documentation. It is pinned to one exact row.
DOCUMENTED_CLOCKS: tuple[dict[str, Any], ...] = (
    {
        "path": "phase1_progress_signal_gate.json",
        "config_id": "control_legacy",
        "pf_mean_treatment": 1.089,
        "worst_era_pf_treatment": 0.903,
        "clock": CLOCK_SAME_CLOSE,
        "evidence": (
            "docs/apex/omega2/00_brief.md documents phase-1 control_legacy PF mean 1.089 / "
            "worst era 0.903 as the same-close measurement; docs/apex/WAVE_OMEGA_EVIDENCE.md agrees."
        ),
    },
)


# --------------------------------------------------------------------------- helpers


def _d(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _l(value: Any) -> list[Any]:
    return list(value) if isinstance(value, (list, tuple)) else []


def _num(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) else None


def _int(value: Any) -> int:
    n = _num(value)
    return int(n) if n is not None else 0


def _text(value: Any) -> str:
    return str(value).strip() if isinstance(value, (str, int, float)) and not isinstance(value, bool) else ""


def canonical_bytes(payload: Any) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")


def content_hash(payload: Any) -> str:
    raw = payload if isinstance(payload, (bytes, bytearray)) else canonical_bytes(payload)
    return hashlib.sha256(raw).hexdigest()


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _short(payload: Any) -> str:
    return content_hash(payload)[:12]


def _read_json(path: Path) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        LOG.warning("Unreadable artifact %s: %s", path, exc)
        return None


def _decode_json(raw: Any) -> dict[str, Any]:
    value = raw
    for _ in range(2):
        if isinstance(value, (bytes, bytearray)):
            value = value.decode("utf-8", "replace")
        if not isinstance(value, str):
            break
        try:
            value = json.loads(value or "{}")
        except ValueError:
            return {}
    return value if isinstance(value, dict) else {}


def _rel(root: Path, path: Path) -> str:
    try:
        return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return Path(path).as_posix()


def _safe_config(values: Mapping[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in values.items():
        name = str(key)
        if _SECRET_RE.search(name) or value is None:
            continue
        if isinstance(value, Mapping):
            nested = _safe_config(value)
            if nested:
                out[name] = nested
        elif isinstance(value, (str, int, float, bool)):
            out[name] = value if not isinstance(value, str) else value[:200]
        elif (
            isinstance(value, list) and len(value) <= 20 and all(isinstance(v, (str, int, float, bool)) for v in value)
        ):
            out[name] = list(value)
    return out


# --------------------------------------------------------------------------- clock


def _price_match(a: float, b: float) -> bool:
    # Stored entry prices are rounded to four decimals.
    return abs(a - b) <= 0.00006 + 1e-9 * abs(a)


def _day(value: Any) -> str:
    return _text(value)[:10]


def fill_evidence(trades: Iterable[Any]) -> dict[str, Any]:
    """Classify recorded fills against the signal close and the entry bar."""
    counts: Counter[str] = Counter()
    stamped: Counter[str] = Counter()
    seen = 0
    for trade in trades:
        if not isinstance(trade, Mapping):
            continue
        clock = _text(trade.get("execution_clock"))
        if clock:
            stamped[clock] += 1
        if seen >= MAX_FILL_SAMPLE:
            continue
        seen += 1
        entry = _num(trade.get("entry_price"))
        ref = _num(trade.get("entry_price_ref"))
        signal_day, entry_day = _day(trade.get("signal_date")), _day(trade.get("entry_date"))
        if signal_day and entry_day and signal_day != entry_day:
            counts["next_session" if signal_day < entry_day else "conflict"] += 1
            continue
        if entry is None or entry <= 0 or ref is None or ref <= 0:
            continue
        sma, trend = _num(trade.get("entry_sma_200")), _num(trade.get("close_vs_sma200_pct"))
        if sma and sma > 0 and trend is not None and abs(sma * (1.0 + trend) - ref) > 1e-4 * ref + 0.0001:
            counts["conflict"] += 1
            continue
        path = trade.get("ohlc_path")
        bar = path[0] if isinstance(path, list) and path and isinstance(path[0], Mapping) else None
        if bar is not None and _day(bar.get("date")) == entry_day:
            close, open_ = _num(bar.get("close")), _num(bar.get("open"))
            if close is None or open_ is None:
                continue
            at_close, at_open = _price_match(entry, close), _price_match(entry, open_)
            if at_close and _price_match(entry, ref):
                counts["close_bar"] += 1
            elif at_open and not at_close and not _price_match(entry, ref):
                counts["open_bar"] += 1
            else:
                counts["conflict"] += 1
            continue
        counts["ref_equal" if _price_match(entry, ref) else "ref_differs"] += 1
    return {"counts": dict(counts), "stamped": dict(stamped), "sampled": seen}


def _merge_fill(parts: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    counts: Counter[str] = Counter()
    stamped: Counter[str] = Counter()
    sampled = 0
    for part in parts:
        counts.update(part.get("counts") or {})
        stamped.update(part.get("stamped") or {})
        sampled += _int(part.get("sampled"))
    return {"counts": dict(counts), "stamped": dict(stamped), "sampled": sampled}


def _book_trade_count(payload: Mapping[str, Any]) -> int:
    measured = _metrics(payload)
    return _int(measured.get("trades"))


def _sample_covers_book(payload: Mapping[str, Any], evidence: Mapping[str, Any] | None) -> bool:
    """True when recorded fills cover every trade that produced the book."""
    book = _book_trade_count(payload)
    if book <= 0:
        return True
    sampled = _int((evidence or {}).get("sampled"))
    stored = 0
    saw_sample = False
    for key in ("trades", "trades_sample", "first_trades"):
        rows = payload.get(key)
        if isinstance(rows, list):
            saw_sample = True
            stored = max(stored, len(rows))
    if not saw_sample and sampled <= 0:
        return True
    return sampled >= book or stored >= book


def _fills_contradict_clock(clock: str, evidence: Mapping[str, Any] | None) -> bool:
    counts = _d((evidence or {}).get("counts"))
    same = _int(counts.get("close_bar")) + _int(counts.get("ref_equal"))
    nxt = _int(counts.get("open_bar")) + _int(counts.get("next_session"))
    other = _int(counts.get("conflict")) + _int(counts.get("ref_differs"))
    if clock == CLOCK_SAME_CLOSE:
        return bool(nxt or other)
    if clock in {CLOCK_PENDING, CLOCK_LEGACY_NEXT_OPEN}:
        return bool(same or other)
    return bool(other)


def _clock_from_fill(evidence: Mapping[str, Any] | None) -> tuple[str, str] | None:
    counts = _d((evidence or {}).get("counts"))
    same = _int(counts.get("close_bar")) + _int(counts.get("ref_equal"))
    nxt = _int(counts.get("open_bar")) + _int(counts.get("next_session"))
    other = _int(counts.get("conflict")) + _int(counts.get("ref_differs"))
    if same >= MIN_FILL_EVIDENCE and not nxt and not other:
        detail = f"{same} recorded trades filled at the signal close (entry_price equals entry_price_ref"
        if counts.get("close_bar"):
            detail += f"; {counts['close_bar']} also equal the entry bar close in ohlc_path"
        return CLOCK_SAME_CLOSE, detail + ")."
    if nxt >= MIN_FILL_EVIDENCE and not same and not _int(counts.get("conflict")):
        return CLOCK_LEGACY_NEXT_OPEN, f"{nxt} recorded trades filled on a later session or at the entry bar open."
    return None


def _collect_stamps(payload: Mapping[str, Any]) -> tuple[set[str], set[str], list[str]]:
    clocks: set[str] = set()
    fills: set[str] = set()
    sources: list[str] = []
    diag = _d(payload.get("diagnostics"))
    labels = _d(_d(payload.get("methodology")).get("labels"))
    run_config = _d(payload.get("run_config"))
    for where, holder in (
        ("", payload),
        ("diagnostics.", diag),
        ("methodology.labels.", labels),
        ("run_config.", run_config),
    ):
        clock = _text(holder.get("execution_clock")).lower()
        if clock and clock != "unstamped":
            clocks.add(clock)
            sources.append(f"{where}execution_clock={clock}")
        fill = _text(holder.get("entry_fill")).lower()
        if fill in {"next_open", "same_close"}:
            fills.add(fill)
            sources.append(f"{where}entry_fill={fill}")
    for key in ("env", "env_overrides", "effective_config", "config", "params"):
        holder = _d(payload.get(key))
        fill = _text(holder.get("BACKTEST_ENTRY_FILL") or holder.get("entry_fill")).lower()
        if fill in {"next_open", "same_close"}:
            fills.add(fill)
            sources.append(f"{key} entry fill={fill}")
    for era in _l(payload.get("results")):
        if isinstance(era, Mapping) and "era" in era:
            clock = _text(era.get("execution_clock")).lower()
            if clock and clock != "unstamped":
                clocks.add(clock)
            fill = _text(era.get("entry_fill")).lower()
            if fill in {"next_open", "same_close"}:
                fills.add(fill)
    return clocks, fills, sources


def resolve_clock(
    payload: Mapping[str, Any] | None,
    *,
    evidence: Mapping[str, Any] | None = None,
    documented: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Return the execution clock and the evidence that supports it."""
    data = payload if isinstance(payload, Mapping) else {}
    clocks, fills, sources = _collect_stamps(data)
    if evidence is None:
        trades = data.get("trades_sample") or data.get("trades") or data.get("first_trades")
        evidence = fill_evidence(trades) if isinstance(trades, list) else {}
    for clock in _d(evidence.get("stamped")):
        if clock != "unstamped":
            clocks.add(clock)
            sources.append(f"trade execution_clock={clock}")

    def out(clock: str, basis: str, notes: list[str]) -> dict[str, Any]:
        fill = next(iter(fills)) if len(fills) == 1 else None
        return {"clock": clock, "basis": basis, "entry_fill": fill, "evidence": notes}

    if len(clocks) > 1 or len(fills) > 1 or (clocks and not clocks <= _STAMPED_CLOCKS):
        return out(CLOCK_UNKNOWN, "conflict", sources + [f"conflicting clocks {sorted(clocks)} fills {sorted(fills)}"])
    covers = _sample_covers_book(data, evidence)
    if clocks:
        clock = next(iter(clocks))
        expected = "next_open" if clock == CLOCK_PENDING else "same_close"
        if fills and expected not in fills:
            return out(CLOCK_UNKNOWN, "conflict", sources + [f"{clock} contradicts entry fill {sorted(fills)}"])
        if _fills_contradict_clock(clock, evidence):
            return out(
                CLOCK_UNKNOWN,
                "conflict",
                sources + ["sampled fills contradict the recorded execution_clock stamp"],
            )
        if not covers:
            return out(
                CLOCK_UNKNOWN,
                "truncated_sample",
                sources + ["trade sample does not cover the book; verification refused"],
            )
        return out(clock, "stamped", sources)
    derived = _clock_from_fill(evidence) if covers else None
    if fills:
        fill = next(iter(fills))
        clock = CLOCK_SAME_CLOSE if fill == "same_close" else CLOCK_LEGACY_NEXT_OPEN
        if not covers:
            return out(
                CLOCK_UNKNOWN,
                "truncated_sample",
                sources + ["trade sample does not cover the book; verification refused"],
            )
        if derived and derived[0] != clock:
            return out(CLOCK_UNKNOWN, "conflict", sources + [derived[1]])
        if _fills_contradict_clock(clock, evidence):
            return out(CLOCK_UNKNOWN, "conflict", sources + ["sampled fills contradict the recorded entry fill"])
        return out(clock, "entry_fill", sources)
    if derived:
        return out(derived[0], "trade_fill_evidence", [derived[1]])
    if not covers and _book_trade_count(data) > 0:
        return out(
            CLOCK_UNKNOWN,
            "truncated_sample",
            ["trade sample does not cover the book; verification refused"],
        )
    if documented:
        return out(str(documented["clock"]), "documented", [str(documented["evidence"])])
    return out(CLOCK_UNKNOWN, "none", ["No execution_clock, entry_fill, or conclusive trade fill evidence is stored."])


def clock_class(clock: Mapping[str, Any]) -> str:
    value = clock.get("clock")
    if value == CLOCK_PENDING:
        return "verified_next_open_pending"
    if value == CLOCK_SAME_CLOSE:
        return "verified_same_close"
    if value == CLOCK_LEGACY_NEXT_OPEN:
        return "legacy_next_open"
    if clock.get("basis") == "conflict":
        return "methodology_unknown"
    return "clock_unstamped"


# --------------------------------------------------------------------------- methodology


def universe_bucket(mode: Any) -> str:
    key = _text(mode).lower()
    if key in _PIT_MODES:
        return "pit_membership"
    if key in _START_MODES:
        return "start_date_membership"
    if key in _FIXED_MODES:
        return "fixed_watchlist"
    if key in _EXPLICIT_MODES:
        return "explicit_tickers"
    return UNKNOWN


def _integrity(payload: Mapping[str, Any]) -> dict[str, Any]:
    integrity = _d(payload.get("data_integrity"))
    if integrity:
        return integrity
    eras = [
        e for e in _l(payload.get("results")) if isinstance(e, Mapping) and isinstance(e.get("data_integrity"), Mapping)
    ]
    if not eras:
        return {}
    merged: dict[str, Any] = {}
    for era in eras:
        for key, value in era["data_integrity"].items():
            if isinstance(value, (int, float)) and not isinstance(value, bool) and key.startswith("history_"):
                merged[key] = merged.get(key, 0) + value
            else:
                merged.setdefault(key, value)
    return merged


def universe_methodology(payload: Mapping[str, Any], spec: Mapping[str, Any] | None = None) -> dict[str, Any]:
    spec = spec or {}
    integrity = _integrity(payload)
    raw = (
        _text(payload.get("universe_methodology"))
        or _text(_d(payload.get("run_config")).get("universe_methodology"))
        or _text(payload.get("membership_filter_mode"))
        or _text(integrity.get("membership_filter_mode"))
    )
    bucket = universe_bucket(raw)
    basis = f"recorded membership mode {raw}" if raw else "no membership methodology recorded"
    scope = _text(payload.get("universe_scope"))
    if bucket == UNKNOWN and scope:
        lowered = scope.lower()
        if "point-in-time" in lowered:
            bucket, basis = "pit_membership", f"universe_scope: {scope}"
        elif "delisted" in lowered:
            bucket, basis = "research_universe", f"universe_scope: {scope}"
    preset = (
        _text(payload.get("universe_preset"))
        or _text(spec.get("universe_preset"))
        or _text(integrity.get("universe_preset"))
        or _text(payload.get("universe"))
        or _text(spec.get("universe_mode"))
        or _text(payload.get("universe_mode"))
    )
    size = _int(payload.get("universe_size"))
    if not size:
        for era in _l(payload.get("results")):
            if isinstance(era, Mapping) and era.get("universe_size"):
                size = _int(era.get("universe_size"))
                break
    if not size and isinstance(payload.get("tickers"), int):
        size = int(payload["tickers"])
    return {
        "methodology": bucket,
        "recorded_mode": raw or None,
        "universe": preset or UNKNOWN,
        "size": size or None,
        "basis": basis,
    }


def effective_configuration(
    payload: Mapping[str, Any],
    spec: Mapping[str, Any] | None = None,
    extra: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    spec = spec or {}
    values: dict[str, Any] = {}
    sources: list[str] = []
    for key in _CONFIG_MAP_KEYS:
        holder = _d(payload.get(key))
        if holder:
            values[key] = _safe_config(holder)
            sources.append(key)
    recorded = _safe_config({k: payload.get(k) for k in _CONFIG_RESULT_KEYS if k in payload})
    if recorded:
        values["recorded"] = recorded
        sources.append("result")
    diag = _d(payload.get("diagnostics"))
    diag_cfg = _safe_config({k: diag.get(k) for k in _CONFIG_DIAG_KEYS if k in diag})
    if diag_cfg:
        values["diagnostics"] = diag_cfg
    overrides = _safe_config(_d(spec.get("overrides")))
    if overrides:
        values["spec_overrides"] = overrides
        sources.append("spec.overrides")
    if extra:
        for key, value in extra.items():
            if isinstance(value, Mapping) and value:
                values[key] = _safe_config(value)
                sources.append(key)
    stamp = _d(payload.get("methodology"))
    if stamp.get("mode_config_id"):
        values["mode_config_id"] = stamp["mode_config_id"]
        sources.append("methodology.mode_config_id")
    if not values:
        return {"status": UNKNOWN, "digest": None, "sources": [], "values": {}}
    status = "recorded" if "effective_config" in values else "partial"
    return {"status": status, "digest": _short(values), "sources": sources, "values": values}


def strategy_version(payload: Mapping[str, Any], spec: Mapping[str, Any] | None = None) -> dict[str, Any]:
    spec = spec or {}
    stamp = _d(payload.get("methodology"))
    ids = [str(s) for s in _l(spec.get("strategy_ids") or _d(payload.get("diagnostics")).get("strategy_ids"))]
    if not ids and _text(payload.get("strategy")):
        ids = [_text(payload.get("strategy"))]
    version, basis = UNKNOWN, "no code or strategy version recorded"
    for key, value in (
        ("methodology.methodology_id", stamp.get("methodology_id")),
        ("runner_contract", payload.get("runner_contract")),
        ("methodology_version", payload.get("methodology_version")),
        ("rules_commit", payload.get("rules_commit")),
        ("strategy_version", payload.get("strategy_version")),
        ("code_version", payload.get("code_version")),
        ("spec_id", payload.get("spec_id")),
    ):
        if _text(value):
            version, basis = _text(value), key
            break
    out: dict[str, Any] = {"version": version, "basis": basis, "strategies": ids}
    if stamp.get("source_identity"):
        out["source_identity"] = stamp["source_identity"]
    if _text(spec.get("scan_timeframe")):
        out["timeframe"] = _text(spec.get("scan_timeframe"))
    return out


def data_version(payload: Mapping[str, Any]) -> dict[str, Any]:
    integrity = _integrity(payload)
    research = _d(integrity.get("research_price_source") or payload.get("research_price_source"))
    source = (
        _text(payload.get("price_source"))
        or _text(integrity.get("price_source"))
        or _text(_d(payload.get("run_config")).get("price_source"))
    )
    providers = {
        key.removeprefix("history_provider_"): _int(value)
        for key, value in integrity.items()
        if key.startswith("history_provider_") and _int(value) > 0
    }
    if not source:
        if payload.get("schwab_only") is True:
            source = "schwab_only"
        elif providers:
            source = "+".join(sorted(providers))
        else:
            source = _text(payload.get("data_provider")) or _text(payload.get("provider")) or UNKNOWN
    version = _text(payload.get("data_version")) or _text(integrity.get("data_version"))
    if not version and research.get("store_end"):
        version = f"research_local@{research.get('store_end')}"
    return {
        "version": version or UNKNOWN,
        "source": source,
        "providers": providers,
        "fallback_used": _int(integrity.get("history_fallback_used")) if integrity else None,
    }


def family_key(engine: str, cls: str, universe: str, strategy: str, data_source: str) -> str:
    return "|".join((engine, cls, universe or UNKNOWN, strategy or UNKNOWN, data_source or UNKNOWN))


def is_aggregable(cls: str) -> bool:
    return cls in AGGREGABLE_CLASSES


def _metrics(payload: Mapping[str, Any]) -> dict[str, Any]:
    eras = [e for e in _l(payload.get("results")) if isinstance(e, Mapping) and "era" in e]
    if eras:
        traded = [e for e in eras if _int(e.get("total_trades")) > 0]
        pfs = [_num(e.get("profit_factor_net")) for e in traded]
        unmeasured = sum(1 for p in pfs if p is None)
        finite = [p for p in pfs if p is not None]
        measured_ok = unmeasured == 0 and bool(finite)
        out = {
            "trades": sum(_int(e.get("total_trades")) for e in eras),
            "eras": len(eras),
            "pf_mean": round(sum(finite) / len(finite), 4) if measured_ok else None,
            "worst_era_pf": min(finite) if measured_ok else None,
            "failed_eras": len(_l(payload.get("failed_eras"))),
        }
        empty = len(eras) - len(traded)
        if empty:
            out["empty_eras"] = empty
        if unmeasured:
            out["unmeasured_eras"] = unmeasured
        return out
    trades = next((_int(payload[k]) for k in ("total_trades", "n_trades", "n_closed", "n_total") if k in payload), 0)
    pf = None
    for key in ("profit_factor_net", "pf_mean", "pf_mean_treatment", "profit_factor"):
        if payload.get(key) is not None:
            pf = _num(payload.get(key))
            break
    worst = _num(payload.get("worst_era_pf", payload.get("worst_era_pf_treatment")))
    return {
        "trades": trades,
        "eras": 0,
        "pf_mean": pf if (trades or "total_trades" not in payload) else None,
        "worst_era_pf": worst,
    }


def classify_artifact(
    payload: Mapping[str, Any] | None,
    *,
    kind: str,
    engine: str,
    spec: Mapping[str, Any] | None = None,
    evidence: Mapping[str, Any] | None = None,
    documented: Mapping[str, Any] | None = None,
    inherited: Mapping[str, Any] | None = None,
    config_extra: Mapping[str, Any] | None = None,
    research_reason: str | None = None,
    superseded_reason: str | None = None,
    current_methodology_id: str | None = None,
    metrics: Mapping[str, Any] | None = None,
    limitations: Iterable[str] = (),
) -> dict[str, Any]:
    data = payload if isinstance(payload, Mapping) else {}
    clock = resolve_clock(data, evidence=evidence, documented=documented)
    universe = universe_methodology(data, spec)
    config = effective_configuration(data, spec, config_extra)
    strategy = strategy_version(data, spec)
    dataset = data_version(data)
    if inherited:
        ref = str(inherited.get("content_hash") or "")[:12]
        if clock["basis"] == "none" and inherited["execution_clock"]["clock"] != CLOCK_UNKNOWN:
            parent = inherited["execution_clock"]
            clock = {
                "clock": parent["clock"],
                "basis": "inherited",
                "entry_fill": parent.get("entry_fill"),
                "evidence": [f"Inherited from linked artifact {ref} ({parent['basis']})."] + list(parent["evidence"]),
            }
        if universe["methodology"] == UNKNOWN:
            universe = dict(inherited["universe_methodology"])
        if config["status"] == UNKNOWN:
            config = dict(inherited["effective_configuration"])
        if strategy["version"] == UNKNOWN and inherited["strategy_version"]["version"] != UNKNOWN:
            strategy = dict(inherited["strategy_version"])
        if dataset["source"] == UNKNOWN:
            dataset = dict(inherited["data_version"])
    base = clock_class(clock)
    measured = dict(metrics) if metrics is not None else _metrics(data)

    stamp_id = _text(_d(data.get("methodology")).get("methodology_id"))
    if not superseded_reason and _text(data.get("superseded_by")):
        superseded_reason = f"superseded_by {_text(data.get('superseded_by'))}"
    if not superseded_reason and stamp_id and current_methodology_id and stamp_id != current_methodology_id:
        superseded_reason = f"methodology_id {stamp_id} differs from current {current_methodology_id}"

    cls = base
    class_reason = f"execution clock {clock['clock']} ({clock['basis']})"
    if superseded_reason:
        cls, class_reason = "superseded", superseded_reason
    elif research_reason:
        cls, class_reason = "research_only", research_reason
    elif base == "clock_unstamped" and not _has_replay_shape(data, spec, measured):
        cls, class_reason = "methodology_unknown", "no clock and no identifiable replay methodology"

    notes = list(limitations)
    if clock["clock"] == CLOCK_UNKNOWN:
        notes.append("Execution clock is unknown; results cannot be compared with stamped books.")
    elif clock["clock"] == CLOCK_SAME_CLOSE:
        notes.append("Same-close fills trade at the signal close and are comparison-only.")
    elif clock["clock"] == CLOCK_LEGACY_NEXT_OPEN:
        notes.append("Next-open fill without the pending-clock stamp; signal-day accounting may be leaky.")
    if universe["methodology"] == "fixed_watchlist":
        notes.append("Universe uses present-day constituents, so survivorship bias is possible.")
    elif universe["methodology"] == UNKNOWN:
        notes.append("Universe membership methodology is not recorded.")
    if config["status"] != "recorded":
        notes.append(f"Effective configuration is {config['status']}.")
    if strategy["version"] == UNKNOWN:
        notes.append("Strategy code version is not recorded.")
    if dataset["version"] == UNKNOWN:
        notes.append("Price data vintage is not recorded.")
    if engine in {"dashboard_replay", "multi_era_replay"} and strategy["version"] == UNKNOWN:
        notes.append("Predates the stamped omega2 temporal-integrity contract.")
    if _int(measured.get("failed_eras")):
        notes.append(f"{measured['failed_eras']} era(s) failed.")
    if _int(measured.get("trades")) == 0 and "trades" in measured:
        notes.append("No trades recorded.")

    trades = _int(measured.get("trades"))
    pf = _num(measured.get("pf_mean"))
    rank_ok = cls == RANKING_CLASS and trades >= MIN_RANK_TRADES and pf is not None
    rank_reason = (
        "pending next-open book with a measured sample"
        if rank_ok
        else f"class {cls} is not on the pending-clock podium"
        if cls != RANKING_CLASS
        else f"needs at least {MIN_RANK_TRADES} trades and a finite PF"
    )
    promo_blockers: list[str] = []
    if cls != RANKING_CLASS:
        promo_blockers.append(f"class {cls}")
    if _int(measured.get("eras")) < MIN_PROMOTION_ERAS:
        promo_blockers.append(f"fewer than {MIN_PROMOTION_ERAS} eras")
    if _int(measured.get("failed_eras")):
        promo_blockers.append("failed eras")
    if _int(measured.get("empty_eras")):
        promo_blockers.append("empty eras")
    if _int(measured.get("unmeasured_eras")):
        promo_blockers.append("unmeasured eras")
    if universe["methodology"] != "pit_membership":
        promo_blockers.append("universe is not point-in-time membership")
    if strategy["version"] == UNKNOWN:
        promo_blockers.append("strategy version unrecorded")
    if trades < MIN_RANK_TRADES or pf is None:
        promo_blockers.append("insufficient sample")
    worst = _num(measured.get("worst_era_pf"))
    return {
        "kind": kind,
        "engine": engine,
        "class": cls,
        "class_reason": class_reason,
        "clock_class": base,
        "execution_clock": clock,
        "universe_methodology": universe,
        "effective_configuration": config,
        "strategy_version": strategy,
        "data_version": dataset,
        "known_limitations": list(dict.fromkeys(notes)),
        "comparable_family": family_key(engine, cls, universe["methodology"], strategy["version"], dataset["source"]),
        "aggregable": is_aggregable(cls),
        "ranking": {"eligible": rank_ok, "reason": rank_reason},
        "promotion_consideration": {
            "eligible": not promo_blockers,
            "blockers": promo_blockers,
            "floors_cleared": bool(
                pf is not None and worst is not None and pf >= PF_MEAN_FLOOR and worst >= WORST_ERA_FLOOR
            ),
            "promote": False,
        },
        "metrics": measured,
    }


def _has_replay_shape(data: Mapping[str, Any], spec: Mapping[str, Any] | None, measured: Mapping[str, Any]) -> bool:
    if spec and spec.get("start_date"):
        return True
    if data.get("start_date") and ("total_trades" in data or "profit_factor_net" in data):
        return True
    if _int(measured.get("eras")):
        return True
    return bool(data.get("config_id") or data.get("treatment_results") or data.get("bare"))


# --------------------------------------------------------------------------- dashboard view


def run_methodology(result: Mapping[str, Any] | None, *, current_methodology_id: str | None = None) -> dict[str, Any]:
    """Compact methodology for one dashboard replay or its stored summary."""
    data = result if isinstance(result, Mapping) else {}
    cached = data.get("artifact_methodology")
    if isinstance(cached, Mapping) and cached.get("family"):
        out = dict(cached)
        parts = str(out["family"]).split("|")
        stamp = parts[3] if len(parts) == 5 else UNKNOWN
        if current_methodology_id and stamp not in (UNKNOWN, current_methodology_id):
            parts[1] = "superseded"
            out.update({"class": "superseded", "family": "|".join(parts), "aggregable": False})
        return out
    clock = resolve_clock(data)
    cls = clock_class(clock)
    stamp_id = _text(_d(data.get("methodology")).get("methodology_id"))
    if stamp_id and current_methodology_id and stamp_id != current_methodology_id:
        cls = "superseded"
    integrity = _d(data.get("data_integrity"))
    mode = data.get("membership_filter_mode") or integrity.get("membership_filter_mode")
    universe = universe_bucket(mode)
    source = _text(integrity.get("price_source")) or "default"
    family = family_key("dashboard_replay", cls, universe, stamp_id or UNKNOWN, source)
    return {
        "class": cls,
        "clock": clock["clock"],
        "basis": clock["basis"],
        "universe": universe,
        "family": family,
        "aggregable": is_aggregable(cls),
    }


def aggregate_by_family(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Summarize PF per methodology family. Mixed or unverified inputs get no pooled mean."""
    groups: dict[str, list[float]] = {}
    counts: Counter[str] = Counter()
    allowed: dict[str, bool] = {}
    for row in rows:
        family = str(row.get("family") or UNKNOWN)
        counts[family] += 1
        allowed[family] = bool(row.get("aggregable")) and allowed.get(family, True)
        pf = _num(row.get("profit_factor_net"))
        groups.setdefault(family, [])
        if pf is not None:
            groups[family].append(pf)
    families = []
    for family in sorted(groups):
        values = groups[family]
        ok = allowed[family] and bool(values)
        families.append(
            {
                "family": family,
                "count": counts[family],
                "aggregable": allowed[family],
                "mean_pf": round(sum(values) / len(values), 4) if ok else None,
                "min_pf": min(values) if ok else None,
                "max_pf": max(values) if ok else None,
            }
        )
    pooled = families[0]["mean_pf"] if len(families) == 1 else None
    return {
        "families": families,
        "mixed": len(families) > 1,
        "pooled_mean_pf": pooled,
        "status": "single_family" if pooled is not None else ("mixed_methodology" if len(families) > 1 else "withheld"),
    }


# --------------------------------------------------------------------------- sources


class _Builder:
    def __init__(self, root: Path, current_methodology_id: str | None) -> None:
        self.root = Path(root)
        self.current = current_methodology_id
        self.artifacts: dict[str, dict[str, Any]] = {}
        self.multi_era: dict[str, dict[str, Any]] = {}
        self.by_path: dict[str, dict[str, Any]] = {}
        self.skipped: Counter[str] = Counter()

    def add(self, digest: str, location: str, entry: dict[str, Any], **meta: Any) -> dict[str, Any]:
        existing = self.artifacts.get(digest)
        if existing is not None:
            if location not in existing["locations"]:
                existing["locations"].append(location)
            self.by_path[location] = existing
            return existing
        record = {"content_hash": digest, "locations": [location], **meta, **entry}
        self.artifacts[digest] = record
        self.by_path[location] = record
        return record

    def classify(self, payload: Any, **kwargs: Any) -> dict[str, Any]:
        kwargs.setdefault("current_methodology_id", self.current)
        return classify_artifact(payload, **kwargs)


def _chunk_set(directory: Path) -> dict[str, Any]:
    digest = hashlib.sha256()
    per_era: Counter[str] = Counter()
    fills: list[dict[str, Any]] = []
    files = 0
    chunk_size = None
    clocks: set[str] = set()
    tickers: dict[str, set[str]] = {}
    for path in sorted(directory.rglob("*.json")):
        rel = path.relative_to(directory)
        if "price_cache" in rel.parts:
            continue
        raw = path.read_bytes()
        digest.update(rel.as_posix().encode("utf-8") + b"\0" + hashlib.sha256(raw).digest())
        files += 1
        try:
            payload = json.loads(raw)
        except ValueError:
            continue
        era = rel.parts[0] if len(rel.parts) > 1 else path.stem
        if isinstance(payload, list):
            chunk = path.with_name(path.name.replace("_tickers.json", ".json"))
            if chunk != path and chunk.is_file():
                tickers.setdefault(era, set()).update(str(t) for t in payload)
            continue
        if not isinstance(payload, dict):
            continue
        if _text(payload.get("execution_clock")):
            clocks.add(_text(payload.get("execution_clock")))
        chunk_size = chunk_size or payload.get("chunk_size")
        trades = payload.get("trades")
        if isinstance(trades, list):
            per_era[str(payload.get("era") or era)] += len(trades)
            if trades and sum(f["sampled"] for f in fills) < MAX_FILL_SAMPLE * 5:
                fills.append(fill_evidence(trades))
    sets = [s for s in tickers.values() if s]
    overlap = len(set.intersection(*sets)) / len(set.union(*sets)) if len(sets) > 1 else 0.0
    identical = overlap >= 0.99
    return {
        "hash": digest.hexdigest(),
        "files": files,
        "per_era": dict(per_era),
        "evidence": _merge_fill(fills),
        "chunk_size": chunk_size,
        "clocks": sorted(clocks),
        "identical_ticker_sets": identical,
        "ticker_count": len(sets[0]) if sets else 0,
    }


def _multi_era_universe(entry: dict[str, Any], chunks: Mapping[str, Any] | None, payload: Mapping[str, Any]) -> None:
    universe = entry["universe_methodology"]
    if universe["methodology"] != UNKNOWN:
        return
    sizes = {_int(e.get("universe_size")) for e in _l(payload.get("results")) if isinstance(e, Mapping)}
    if chunks and chunks.get("identical_ticker_sets"):
        universe["methodology"] = "fixed_watchlist"
        universe["basis"] = "at least 99% identical ticker lists across eras in the chunk ticker files"
    elif len(sizes) == 1 and len(_l(payload.get("results"))) > 1 and 0 not in sizes:
        universe["basis"] = "same universe_size in every era; membership methodology not recorded"
        return
    else:
        return
    entry["known_limitations"] = [
        "Universe uses present-day constituents, so survivorship bias is possible."
        if n == "Universe membership methodology is not recorded."
        else n
        for n in entry["known_limitations"]
    ]
    parts = entry["comparable_family"].split("|")
    parts[2] = "fixed_watchlist"
    entry["comparable_family"] = "|".join(parts)


def _phase1_env(art: Path, run_id: str, payload: Mapping[str, Any]) -> tuple[dict[str, Any], str | None]:
    result_path = art / "phase1_results" / f"{run_id}.json"
    if result_path.is_file():
        result = _d(_read_json(result_path))
        treatment = _d(result.get("treatment_results"))
        eras = {str(e.get("era")): e for e in _l(payload.get("results")) if isinstance(e, Mapping)}
        if (
            treatment
            and eras
            and set(treatment) == set(eras)
            and all(
                _d(treatment[k]).get("total_trades") == eras[k].get("total_trades")
                and _d(treatment[k]).get("profit_factor_net") == eras[k].get("profit_factor_net")
                for k in eras
            )
        ):
            return _d(result.get("env")), f"phase1_results/{run_id}.json"
    return {}, None


def _add_multi_era(b: _Builder, art: Path) -> None:
    chunk_root = art / "multi_era_chunks"
    used_chunks: set[str] = set()
    finals: dict[str, dict[str, Any]] = {}
    progress: list[Path] = []
    for path in sorted(art.glob(f"{MULTI_ERA_PREFIX}*.json")):
        payload = _d(_read_json(path))
        if not payload:
            b.skipped["unreadable"] += 1
            continue
        if "results" not in payload:
            progress.append(path)
            continue
        run_id = _text(payload.get("run_id")) or path.stem.removeprefix(MULTI_ERA_PREFIX)
        chunk_dir = chunk_root / run_id
        chunks = _chunk_set(chunk_dir) if chunk_dir.is_dir() else None
        notes: list[str] = []
        evidence: dict[str, Any] = {}
        linked_chunks = False
        if chunks:
            eras = {
                str(e.get("era")): _int(e.get("total_trades"))
                for e in _l(payload.get("results"))
                if isinstance(e, Mapping)
            }
            present = {k: v for k, v in chunks["per_era"].items()}
            linked_chunks = bool(eras) and all(present.get(k, 0) == v for k, v in eras.items())
            partial = not linked_chunks and bool(present) and all(eras.get(k) == v for k, v in present.items())
            if linked_chunks or partial:
                if partial:
                    notes.append("Chunk directory covers only some eras; those eras match the recorded trade counts.")
                linked_chunks = True
                evidence = chunks["evidence"]
                used_chunks.add(run_id)
            else:
                notes.append("Chunk directory with this run_id does not match the recorded era trade counts.")
        env, env_source = _phase1_env(art, run_id, payload)
        extra: dict[str, Any] = {}
        if env:
            extra["phase1_env"] = env
        elif (art / "phase1_env_overrides" / f"{run_id}.json").is_file():
            extra["named_env_override_file"] = _d(_read_json(art / "phase1_env_overrides" / f"{run_id}.json"))
            notes.append(
                "Env overrides come from a same-named phase1_env_overrides file and are not bound to this run."
            )
        view = dict(payload)
        if env:
            view["env"] = env
        if linked_chunks and chunks and len(chunks["clocks"]) == 1 and not view.get("execution_clock"):
            view["execution_clock"] = chunks["clocks"][0]
        alternate = _text(payload.get("strategy"))
        research = None
        if alternate:
            research = f"alternate strategy engine {alternate}"
            mode = _text(payload.get("entry_mode"))
            if mode:
                notes.append(f"Alternate engine records entry_mode={mode}.")
        elif "smoke" in run_id:
            research = "smoke run"
        entry = b.classify(
            view,
            kind="multi_era",
            engine=f"alternate:{alternate}" if alternate else "multi_era_replay",
            evidence=evidence,
            config_extra=extra,
            research_reason=research,
            limitations=notes,
        )
        if env_source:
            entry["effective_configuration"]["sources"].append(env_source)
        _multi_era_universe(entry, chunks if linked_chunks else None, payload)
        record = b.add(
            file_hash(path),
            _rel(b.root, path),
            entry,
            source="validation_artifacts",
            run_id=run_id,
            generated_at=payload.get("generated_at"),
        )
        if linked_chunks and chunks:
            record["chunks"] = {
                "path": _rel(b.root, chunk_dir),
                "hash": chunks["hash"],
                "files": chunks["files"],
                "chunk_size": chunks["chunk_size"],
            }
        record["revalidation"] = {
            "runner": None if alternate else "multi_era",
            "universe_preset": _text(payload.get("universe_preset")) or None,
            "eras": [str(e.get("era")) for e in _l(payload.get("results")) if isinstance(e, Mapping)],
            "env_overrides": _safe_config(env or extra.get("named_env_override_file") or {}),
            "env_overrides_bound": bool(env),
            "chunk_size": chunks["chunk_size"] if linked_chunks and chunks else None,
        }
        finals[run_id] = record
        b.multi_era[run_id] = record

    for path in progress:
        payload = _d(_read_json(path))
        run_id = _text(payload.get("run_id"))
        parent = finals.get(run_id)
        completed = [e for e in _l(payload.get("completed")) if isinstance(e, Mapping)]
        if parent is not None and payload.get("status") == "completed":
            parent.setdefault("companions", []).append({"path": _rel(b.root, path), "hash": file_hash(path)})
            continue
        view = {**payload, "results": completed}
        entry = b.classify(
            view,
            kind="multi_era_progress",
            engine="multi_era_replay",
            research_reason=f"incomplete progress checkpoint ({payload.get('status')})",
        )
        b.add(
            file_hash(path),
            _rel(b.root, path),
            entry,
            source="validation_artifacts",
            run_id=run_id,
            generated_at=payload.get("generated_at"),
        )

    if chunk_root.is_dir():
        for directory in sorted(p for p in chunk_root.iterdir() if p.is_dir()):
            if directory.name in used_chunks:
                continue
            chunks = _chunk_set(directory)
            if not chunks["files"]:
                continue
            view = {"execution_clock": chunks["clocks"][0]} if len(chunks["clocks"]) == 1 else {}
            entry = b.classify(
                view,
                kind="multi_era_chunks",
                engine="multi_era_replay",
                evidence=chunks["evidence"],
                research_reason="chunk trade set without a matching multi-era result",
                metrics={
                    "trades": sum(chunks["per_era"].values()),
                    "eras": len(chunks["per_era"]),
                    "pf_mean": None,
                    "worst_era_pf": None,
                },
            )
            b.add(chunks["hash"], _rel(b.root, directory), entry, source="validation_artifacts", run_id=directory.name)


def _linked_parent(b: _Builder, payload: Mapping[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    """Find the multi-era book a derived artifact was computed from."""
    refs: list[tuple[str, int]] = []

    def scan(holder: Mapping[str, Any], depth: int) -> None:
        run_id = _text(holder.get("run_id"))
        if run_id in b.multi_era:
            for key in ("n_total", "n_trades", "n", "trades", "total_trades", "exit_replayed_trades"):
                count = holder.get(key)
                if isinstance(count, int) and count > 0:
                    refs.append((run_id, count))
            for nested_key in ("baseline",):
                nested = _d(holder.get(nested_key))
                if isinstance(nested.get("n"), int):
                    refs.append((run_id, nested["n"]))
        if depth <= 0:
            return
        for value in holder.values():
            if isinstance(value, Mapping):
                scan(value, depth - 1)
            elif isinstance(value, list):
                for item in value[:20]:
                    if isinstance(item, Mapping):
                        scan(item, depth - 1)

    scan(payload, 2)
    matched = {rid for rid, n in refs if b.multi_era[rid]["metrics"].get("trades") == n}
    if not matched:
        if refs:
            rid, n = refs[0]
            return None, f"References run_id {rid} with {n} trades, which does not match the stored multi-era book."
        return None, None
    primary = _text(_d(payload.get("bare")).get("run_id")) or _text(payload.get("run_id"))
    order = sorted(matched, key=lambda rid: (rid != primary, rid))
    parents = [b.multi_era[rid] for rid in order]
    clocks = {p["execution_clock"]["clock"] for p in parents}
    if len(clocks) > 1:
        return None, "Derived from multi-era books with different execution clocks."
    return parents[0], None


def _artifact_files(art: Path) -> Iterable[Path]:
    for current, dirs, files in os.walk(art):
        here = Path(current)
        dirs[:] = sorted(d for d in dirs if d not in _SKIP_DIRS and not d.startswith("_quarantine"))
        for name in sorted(files):
            if name.endswith(".json"):
                yield here / name


def _add_validation(b: _Builder) -> None:
    art = b.root / "validation_artifacts"
    if not art.is_dir():
        return
    _add_multi_era(b, art)
    for path in _artifact_files(art):
        if path.parent == art and path.name.startswith(MULTI_ERA_PREFIX):
            continue
        size = path.stat().st_size
        if size > _MAX_ARTIFACT_BYTES:
            b.skipped["too_large"] += 1
            continue
        raw = path.read_bytes()
        if not any(marker in raw for marker in _PERF_MARKERS):
            b.skipped["no_performance_metrics"] += 1
            continue
        try:
            payload = json.loads(raw)
        except ValueError:
            b.skipped["unreadable"] += 1
            continue
        if not isinstance(payload, dict):
            b.skipped["non_object"] += 1
            continue
        _add_validation_file(b, path, raw, payload)

    for quarantine in sorted(art.glob("_quarantine*")):
        for path in sorted(quarantine.rglob("*.json")):
            if "multi_era_chunks" in path.parts:
                continue
            payload = _d(_read_json(path))
            if not payload or path.name.endswith("_progress.json"):
                continue
            view = _phase1_view(payload)
            entry = b.classify(
                view,
                kind="quarantined",
                engine="multi_era_replay",
                superseded_reason=f"quarantined in {quarantine.name}",
            )
            b.add(
                file_hash(path),
                _rel(b.root, path),
                entry,
                source="validation_artifacts",
                run_id=_text(payload.get("run_id") or payload.get("config_id")),
            )


def _phase1_view(payload: Mapping[str, Any]) -> dict[str, Any]:
    treatment = payload.get("treatment_results")
    if isinstance(treatment, Mapping):
        return {**payload, "results": [v for v in treatment.values() if isinstance(v, Mapping)]}
    return dict(payload)


def _add_validation_file(b: _Builder, path: Path, raw: bytes, payload: dict[str, Any]) -> None:
    name = path.name
    loc = _rel(b.root, path)
    digest = content_hash(raw)
    meta = {
        "source": "validation_artifacts",
        "run_id": _text(payload.get("run_id") or payload.get("config_id")) or None,
        "generated_at": payload.get("generated_at")
        or payload.get("run_at")
        or payload.get("created_at_utc")
        or payload.get("completed_at"),
    }
    if name.startswith("phase1_progress") and isinstance(payload.get("ranking"), list):
        _add_phase1_rows(b, path, payload, source="validation_artifacts")
        return
    if isinstance(payload.get("treatment_results"), Mapping):
        view = _phase1_view(payload)
        parent = b.multi_era.get(_text(payload.get("config_id")))
        measured = _metrics(view)
        linked = parent if parent and parent["metrics"] == measured else None
        entry = b.classify(view, kind="phase1_result", engine="multi_era_replay", inherited=linked)
        if linked:
            entry["derived_from"] = linked["content_hash"]
        b.add(digest, loc, entry, **meta)
        return
    if isinstance(payload.get("bare"), Mapping) and isinstance(payload.get("control"), Mapping):
        parent, note = _linked_parent(b, payload)
        bare = _d(payload["bare"])
        measured = {
            "trades": _int(bare.get("n_total")),
            "eras": len(_l(payload.get("aligned_eras"))),
            "pf_mean": _num(bare.get("pf_mean")),
            "worst_era_pf": _num(bare.get("worst_era_pf")),
        }
        entry = b.classify(
            payload,
            kind="phase2_audit",
            engine="multi_era_replay",
            inherited=parent,
            metrics=measured,
            limitations=[note] if note else [],
        )
        if parent:
            entry["derived_from"] = parent["content_hash"]
        b.add(digest, loc, entry, **meta)
        return
    if "total_trades" in payload and (payload.get("start_date") or payload.get("run_at")):
        note_text = _text(payload.get("note")).lower()
        research = None
        engine = "dashboard_replay"
        if _text(payload.get("strategy")) and isinstance(payload.get("params"), Mapping):
            engine, research = f"alternate:{payload['strategy']}", "alternate strategy engine"
        elif "smoke" in name or "sample" in name or "not a phase-1 or promotion book" in note_text:
            research = "diagnostic or smoke sample"
        entry = b.classify(payload, kind="backtest_file", engine=engine, research_reason=research)
        if payload.get("start_date") and payload.get("end_date") and engine == "dashboard_replay":
            tickers = payload.get("tickers") if isinstance(payload.get("tickers"), list) else []
            entry["revalidation"] = {
                "runner": "single_window" if tickers else None,
                "spec": {"start_date": payload["start_date"], "end_date": payload["end_date"], "tickers": tickers},
            }
        b.add(digest, loc, entry, **meta)
        return
    parent, note = _linked_parent(b, payload)
    folder = path.parent.name if path.parent.name != "validation_artifacts" else re.split(r"_20\d{6}", path.stem)[0]
    entry = b.classify(
        payload,
        kind="derived_research",
        engine=f"derived:{folder[:40]}",
        inherited=parent,
        research_reason="derived research, optimization, or validation report",
        limitations=[note] if note else [],
    )
    if parent:
        entry["derived_from"] = parent["content_hash"]
    b.add(digest, loc, entry, **meta)


def _documented_for(loc: str, row: Mapping[str, Any]) -> dict[str, Any] | None:
    for doc in DOCUMENTED_CLOCKS:
        if doc["path"] == loc and all(
            row.get(k) == doc[k] for k in ("config_id", "pf_mean_treatment", "worst_era_pf_treatment")
        ):
            return doc
    return None


def _add_phase1_rows(b: _Builder, path: Path, payload: Mapping[str, Any], *, source: str) -> None:
    loc = _rel(b.root, path)
    parent_hash = file_hash(path)
    for section in ("ranking", "unranked_insufficient_sample"):
        for row in _l(payload.get(section)):
            if not isinstance(row, Mapping):
                continue
            cid = _text(row.get("config_id"))
            result_path = b.root / "validation_artifacts" / "phase1_results" / f"{cid}.json"
            result = _d(_read_json(result_path)) if result_path.is_file() else {}
            summary = _d(result.get("summary"))
            bound = (
                bool(summary)
                and bool(_num(row.get("pf_mean_treatment")))
                and summary.get("pf_mean_treatment") == row.get("pf_mean_treatment")
                and (summary.get("worst_era_pf_treatment") == row.get("worst_era_pf_treatment"))
            )
            notes: list[str] = []
            view: dict[str, Any] = dict(row)
            parent = None
            if bound:
                view = {**_phase1_view(result), **row}
                candidate = b.multi_era.get(cid)
                if candidate and candidate["metrics"] == _metrics(_phase1_view(result)):
                    parent = candidate
            elif result:
                notes.append(f"phase1_results/{cid}.json holds a different measurement than this row.")
            measured = (
                _metrics(view)
                if bound
                else {
                    "trades": None,
                    "eras": 0,
                    "pf_mean": _num(row.get("pf_mean_treatment")),
                    "worst_era_pf": _num(row.get("worst_era_pf_treatment")),
                }
            )
            if measured.get("trades") is None:
                measured.pop("trades")
            thin = len(_l(row.get("thin_eras")))
            research = None
            if section != "ranking" or row.get("sample_status") == "insufficient_sample":
                research = "insufficient sample"
            elif "smoke" in path.name:
                research = "smoke run"
            elif thin >= 5:
                research = "every era is thin"
            entry = b.classify(
                view,
                kind="phase1_gate_row",
                engine="multi_era_replay",
                documented=_documented_for(loc, row),
                inherited=parent,
                metrics=measured,
                research_reason=research,
                limitations=notes,
            )
            if parent:
                entry["derived_from"] = parent["content_hash"]
            entry["revalidation"] = {
                "runner": "multi_era",
                "universe_preset": None,
                "eras": [],
                "env_overrides": _safe_config(_d(result.get("env"))) if bound else {},
                "env_overrides_bound": bound,
            }
            b.add(
                content_hash(row),
                f"{loc}#{section}/{cid}",
                entry,
                source=source,
                run_id=cid,
                generated_at=payload.get("finished_at"),
                container_hash=parent_hash,
            )


def _add_ledger(b: _Builder) -> None:
    path = b.root / "signal_edge_ledger.json"
    if not path.is_file():
        return
    ledger = _d(_read_json(path))
    parent_hash = file_hash(path)
    books: list[tuple[str, dict[str, Any]]] = []
    for idx, book in enumerate(_l(ledger.get("books"))):
        if isinstance(book, Mapping):
            books.append((_text(book.get("role")) or f"book_{idx}", dict(book)))
    for key in ("capped_replay", "sort_shadow", "capped_rank"):
        if isinstance(ledger.get(key), Mapping):
            books.append((key, dict(ledger[key])))
    for role, book in books:
        src = _text(book.get("source")).replace("\\", "/")
        linked = b.by_path.get(src)
        notes = [_text(book.get("note"))] if _text(book.get("note")) else []
        if (
            linked is not None
            and book.get("generated_at")
            and linked.get("generated_at") not in (None, book.get("generated_at"))
        ):
            notes.append(f"{src} has since been regenerated ({linked.get('generated_at')}).")
            linked = None
        if linked is None:
            candidate = b.multi_era.get(_text(book.get("run_id")))
            if (
                candidate
                and _int(book.get("n_trades"))
                and candidate["metrics"].get("trades") == _int(book.get("n_trades"))
            ):
                linked = candidate
        if linked is None and src:
            notes.append(f"Could not bind this book to {src}.")
        measured: dict[str, Any] = {
            "eras": len(_d(book.get("max_dd_pct_by_era"))) or (linked["metrics"].get("eras", 0) if linked else 0),
            "pf_mean": _num(book.get("pf_mean")),
            "worst_era_pf": _num(book.get("worst_era_pf")),
        }
        if book.get("n_trades") is not None:
            measured["trades"] = _int(book.get("n_trades"))
        research = "shadow sort comparison" if role in {"sort_shadow", "capped_rank", "setup_confidence"} else None
        entry = b.classify(
            book,
            kind="ledger_book",
            engine="multi_era_replay",
            inherited=linked,
            metrics=measured,
            research_reason=research,
            config_extra={"equity_replay": _d(book.get("equity_replay"))},
            limitations=notes,
        )
        if linked:
            entry["derived_from"] = linked["content_hash"]
        base = b.multi_era.get(_text(book.get("run_id")))
        if base and linked:
            entry["revalidation"] = dict(base.get("revalidation") or {})
        b.add(
            content_hash(book),
            f"signal_edge_ledger.json#{role}",
            entry,
            source="ledger",
            run_id=_text(book.get("run_id")),
            generated_at=book.get("generated_at"),
            container_hash=parent_hash,
        )


def _add_research_out(b: _Builder) -> None:
    out_dir = b.root / "research" / "out"
    if not out_dir.is_dir():
        return
    for path in sorted(out_dir.glob("*.json")):
        payload = _d(_read_json(path))
        if not payload:
            b.skipped["unreadable"] += 1
            continue
        loc = _rel(b.root, path)
        digest = file_hash(path)
        engine = "research:" + re.sub(r"_(search|us_all|paper|swarm)$", "", path.stem)
        notes = []
        if _text(payload.get("fill_model")):
            notes.append(f"Research fill model {payload['fill_model']} is separate from the backtest.py clock.")
        else:
            notes.append("The stored research output does not record its fill model.")
        header = {
            k: v for k, v in payload.items() if k not in {"variants", "books", "stages", "trades", "open_positions"}
        }
        entry = b.classify(
            header,
            kind="research_output",
            engine=engine,
            evidence={},
            research_reason="independent research engine output",
            limitations=notes,
            metrics={
                "trades": _int(payload.get("n_closed")),
                "eras": 0,
                "pf_mean": _num(payload.get("profit_factor")),
                "worst_era_pf": None,
            }
            if "n_closed" in payload
            else {"eras": 0, "pf_mean": None, "worst_era_pf": None},
        )
        b.add(digest, loc, entry, source="research_out", generated_at=payload.get("generated_at"))
        for group in ("variants", "books"):
            for name, variant in _d(payload.get(group)).items():
                if not isinstance(variant, Mapping):
                    continue
                dev = _d(variant.get("development"))
                hold = _d(variant.get("holdout"))
                view = {**header, "config": _d(variant.get("spec")), "strategy": name}
                sub = b.classify(
                    view,
                    kind="research_book",
                    engine=engine,
                    evidence={},
                    research_reason="independent research engine book",
                    limitations=notes,
                    metrics={
                        "trades": _int(dev.get("n_closed")),
                        "eras": 0,
                        "pf_mean": _num(dev.get("profit_factor")),
                        "worst_era_pf": None,
                        "holdout_pf": _num(hold.get("profit_factor")),
                    },
                )
                b.add(
                    content_hash(variant),
                    f"{loc}#{group}/{name}",
                    sub,
                    source="research_out",
                    run_id=name,
                    container_hash=digest,
                )


def _db_rows(db_path: Path) -> list[tuple[Any, ...]]:
    if not db_path.is_file():
        return []
    con = sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        return con.execute(
            "SELECT id, status, spec_json, result_json, created_at FROM backtest_runs "
            "WHERE status = 'success' AND result_json IS NOT NULL ORDER BY created_at DESC"
        ).fetchall()
    except sqlite3.Error as exc:
        LOG.warning("Could not read backtest_runs from %s: %s", db_path, exc)
        return []
    finally:
        con.close()


def dashboard_hash(spec: Mapping[str, Any], result: Mapping[str, Any]) -> str:
    return content_hash({"spec": spec, "result": result})


def _off_podium_ids(rows: list[tuple[str, dict[str, Any], dict[str, Any], str]]) -> dict[str, str]:
    """Mark the dashboard books the leaderboard currently lists outside the podium."""
    try:
        from webapp.backtest_hub import result_metrics_summary
        from webapp.backtest_leaderboard import SCAN_CAP, leaderboard_item_from_parts, rank_backtests
    except Exception as exc:
        LOG.warning("Leaderboard unavailable for registry annotation: %s", exc)
        return {}
    items = [
        leaderboard_item_from_parts(
            run_id=rid, status="success", spec=spec, summary=result_metrics_summary(res), created_at=ca
        )
        for rid, spec, res, ca in rows[:SCAN_CAP]
    ]
    board = rank_backtests(items)
    marks: dict[str, str] = {}
    for key in ("qualified", "thin", "legacy", "legacy_thin"):
        for row in board.get(key) or []:
            marks[str(row.get("id"))] = key
    return marks


def _add_dashboard(b: _Builder, db_path: Path) -> None:
    rows = [(str(rid), _decode_json(sp), _decode_json(rs), str(ca)) for rid, _st, sp, rs, ca in _db_rows(db_path)]
    rows = [r for r in rows if "total_trades" in r[2]]
    marks = _off_podium_ids(rows)
    for rid, spec, result, created in rows:
        entry = b.classify(result, kind="dashboard_run", engine="dashboard_replay", spec=spec)
        live = run_methodology(result, current_methodology_id=b.current)
        if live["class"] == entry["class"]:
            entry["comparable_family"] = live["family"]
        entry["revalidation"] = {"runner": "dashboard_spec", "run_id": rid}
        theory = _text(spec.get("theory_name"))
        b.add(
            dashboard_hash(spec, result),
            f"webapp/webapp.db#backtest_runs/{rid}",
            entry,
            source="dashboard",
            run_id=rid,
            generated_at=created,
            label=theory[:120] or None,
            campaign=theory.startswith("wknd "),
            leaderboard_bucket=marks.get(rid),
        )


def _add_revalidations(b: _Builder) -> None:
    base = b.root / REVALIDATION_RELDIR
    if not base.is_dir():
        return
    for manifest_path in sorted(base.glob("*/revalidation.json")):
        manifest = _d(_read_json(manifest_path))
        if manifest.get("status") != "completed":
            continue
        result_path = manifest_path.parent / _text(manifest.get("result_file"))
        if not result_path.is_file():
            continue
        payload = _d(_read_json(result_path))
        multi = manifest.get("runner") == "multi_era"
        entry = b.classify(
            payload,
            kind="revalidation",
            engine="multi_era_replay" if multi else "dashboard_replay",
            spec=_d(manifest.get("spec")),
        )
        entry["revalidates"] = manifest.get("original_hash")
        record = b.add(
            file_hash(result_path),
            _rel(b.root, result_path),
            entry,
            source="revalidation",
            run_id=manifest.get("run_tag"),
            generated_at=manifest.get("finished_at"),
        )
        original = b.artifacts.get(_text(manifest.get("original_hash")))
        if original is not None:
            original.setdefault("revalidated_by", []).append(record["content_hash"])
            _mark_superseded(original, f"revalidated by {record['content_hash'][:12]}")


def _mark_superseded(entry: dict[str, Any], reason: str) -> None:
    entry["class"] = "superseded"
    entry["class_reason"] = reason
    entry["aggregable"] = False
    parts = entry["comparable_family"].split("|")
    parts[1] = "superseded"
    entry["comparable_family"] = "|".join(parts)
    entry["ranking"] = {"eligible": False, "reason": reason}
    entry["promotion_consideration"] = {
        **entry["promotion_consideration"],
        "eligible": False,
        "blockers": [reason, *entry["promotion_consideration"]["blockers"]],
    }


def current_backtest_methodology_id() -> str | None:
    try:
        from webapp.runtime_identity import methodology_id

        return methodology_id("backtest")
    except Exception as exc:
        LOG.warning("Current backtest methodology id unavailable: %s", exc)
        return None


def build_registry(
    root: Path,
    *,
    db_path: Path | None = None,
    current_methodology_id: str | None = None,
    include_dashboard: bool = True,
) -> dict[str, Any]:
    root = Path(root)
    b = _Builder(root, current_methodology_id)
    _add_validation(b)
    for path in sorted(root.glob("phase1_progress_*.json")):
        payload = _d(_read_json(path))
        if payload:
            _add_phase1_rows(b, path, payload, source="phase1_gate")
    _add_ledger(b)
    snapshot = root / ".backtest_results.json"
    if snapshot.is_file():
        raw = snapshot.read_bytes()
        payload = _d(_read_json(snapshot))
        if payload:
            entry = b.classify(payload, kind="backtest_file", engine="dashboard_replay")
            b.add(
                content_hash(raw), _rel(root, snapshot), entry, source="skill_root", generated_at=payload.get("run_at")
            )
    _add_research_out(b)
    if include_dashboard:
        _add_dashboard(b, db_path or root / "webapp" / "webapp.db")
    _add_revalidations(b)

    records = list(b.artifacts.values())
    counts = Counter(r["class"] for r in records)
    by_source: dict[str, Counter[str]] = {}
    for r in records:
        by_source.setdefault(r["source"], Counter())[r["class"]] += 1
    families: dict[str, dict[str, Any]] = {}
    for r in records:
        fam = families.setdefault(
            r["comparable_family"], {"class": r["class"], "aggregable": r["aggregable"], "count": 0}
        )
        fam["count"] += 1
    off_podium = [r for r in records if r.get("leaderboard_bucket") == "legacy"]
    return {
        "schema": REGISTRY_SCHEMA,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "current_backtest_methodology_id": current_methodology_id,
        "classes": list(CLASSES),
        "policy": {
            "clock_inference": "Recorded stamps, recorded entry fills, trade fill evidence, or pinned documentation only.",
            "ranking_class": RANKING_CLASS,
            "aggregable_classes": sorted(AGGREGABLE_CLASSES),
            "promotion_floors": {"pf_mean": PF_MEAN_FLOOR, "worst_era_pf": WORST_ERA_FLOOR},
            "promotion": "Eligibility is for consideration only; promote stays false.",
        },
        "total": len(records),
        "counts_by_class": {c: counts.get(c, 0) for c in CLASSES},
        "counts_by_source": {s: dict(sorted(c.items())) for s, c in sorted(by_source.items())},
        "off_podium_dashboard_books": {
            "count": len(off_podium),
            "by_class": dict(Counter(r["class"] for r in off_podium)),
        },
        "ranking_eligible": sum(1 for r in records if r["ranking"]["eligible"]),
        "promotion_consideration_eligible": sum(1 for r in records if r["promotion_consideration"]["eligible"]),
        "skipped": dict(b.skipped),
        "families": dict(sorted(families.items())),
        "artifacts": b.artifacts,
    }


# --------------------------------------------------------------------------- persistence


def _guard_output(root: Path, target: Path) -> Path:
    root = Path(root).resolve()
    target = Path(target).resolve()
    allowed = (root / "validation_artifacts" / "omega2").resolve()
    if root in target.parents and allowed not in target.parents:
        raise ValueError(f"refusing to write outside validation_artifacts/omega2: {target}")
    return target


def write_registry(registry: Mapping[str, Any], root: Path, target: Path | None = None) -> Path:
    path = _guard_output(root, target or Path(root) / REGISTRY_RELPATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(registry, indent=1, default=str), encoding="utf-8")
    os.replace(tmp, path)
    if target is None:
        index = {
            "schema": REGISTRY_SCHEMA,
            "generated_at": registry.get("generated_at"),
            "total": registry.get("total"),
            "counts_by_class": registry.get("counts_by_class"),
            "artifacts": {
                h: {
                    "class": a["class"],
                    "clock_class": a.get("clock_class"),
                    "execution_clock": {"clock": a["execution_clock"]["clock"]},
                    "comparable_family": a["comparable_family"],
                    "aggregable": a["aggregable"],
                    "derived_from": a.get("derived_from"),
                }
                for h, a in _d(registry.get("artifacts")).items()
                if a.get("source") in {"validation_artifacts", "skill_root"} and not a.get("container_hash")
            },
        }
        index_path = Path(root) / INDEX_RELPATH
        tmp = index_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(index, separators=(",", ":")), encoding="utf-8")
        os.replace(tmp, index_path)
    return path


_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}


def load_registry(root: Path, path: Path | None = None) -> dict[str, Any]:
    target = Path(path or Path(root) / REGISTRY_RELPATH)
    try:
        mtime = target.stat().st_mtime
    except OSError:
        return {}
    key = str(target.resolve())
    cached = _CACHE.get(key)
    if cached and cached[0] == mtime:
        return cached[1]
    payload = _d(_read_json(target))
    if payload.get("schema") != REGISTRY_SCHEMA:
        return {}
    _CACHE[key] = (mtime, payload)
    return payload


def load_index(root: Path) -> dict[str, Any]:
    return load_registry(root, Path(root) / INDEX_RELPATH)


def lookup_file(root: Path, path: Path) -> dict[str, Any] | None:
    registry = load_index(root)
    artifacts = registry.get("artifacts") if registry else None
    if not isinstance(artifacts, dict) or not Path(path).is_file():
        return None
    return artifacts.get(file_hash(path))


def describe_stored_artifact(root: Path, path: Path, payload: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Methodology label for a stored artifact shown on a dashboard."""
    path = Path(path)
    entry = lookup_file(root, path) if path.is_file() else None
    registered = entry is not None
    if entry is None:
        data = payload if isinstance(payload, Mapping) else (_read_json(path) if path.is_file() else {})
        entry = classify_artifact(
            data if isinstance(data, Mapping) else {},
            kind="derived_research",
            engine=f"derived:{path.stem[:40]}",
            research_reason="derived research report",
        )
    clock = entry["execution_clock"]["clock"]
    clock_cls = entry.get("clock_class") or clock_class({"clock": clock, "basis": "none"})
    source = entry.get("derived_from")
    return {
        "class": entry["class"],
        "clock_class": clock_cls,
        "execution_clock": clock,
        "family": entry["comparable_family"],
        "source_book": str(source)[:12] if source else None,
        "registered": registered,
    }


def find_artifact(registry: Mapping[str, Any], ref: str) -> dict[str, Any]:
    artifacts = _d(registry.get("artifacts"))
    ref = str(ref).strip()
    if ref in artifacts:
        return artifacts[ref]
    hits = [
        a
        for h, a in artifacts.items()
        if (len(ref) >= 8 and h.startswith(ref)) or ref in a.get("locations", []) or a.get("run_id") == ref
    ]
    if len(hits) > 1:
        primary = [a for a in hits if a.get("kind") in {"multi_era", "dashboard_run"}]
        if len(primary) == 1:
            return primary[0]
    if len(hits) != 1:
        raise LookupError(f"{len(hits)} artifacts match {ref!r}; use a content hash")
    return hits[0]


def _db_run(root: Path, rid: str, db_path: Path | None = None) -> tuple[dict[str, Any], dict[str, Any]] | None:
    db = Path(db_path or Path(root) / "webapp" / "webapp.db")
    if not db.is_file():
        return None
    con = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        row = con.execute("SELECT spec_json, result_json FROM backtest_runs WHERE id = ?", (rid,)).fetchone()
    finally:
        con.close()
    return (_decode_json(row[0]), _decode_json(row[1])) if row else None


def verify_original(root: Path, entry: Mapping[str, Any], db_path: Path | None = None) -> bool:
    """True when the original artifact still has the registered content hash."""
    root = Path(root)
    location = str(entry["locations"][0])
    if location.startswith("webapp/webapp.db#backtest_runs/"):
        stored = _db_run(root, location.rsplit("/", 1)[-1], db_path)
        return stored is not None and dashboard_hash(*stored) == entry["content_hash"]
    file_part = location.split("#", 1)[0]
    path = root / file_part
    if path.is_dir():
        return _chunk_set(path)["hash"] == entry["content_hash"]
    if not path.is_file():
        return False
    expected = entry.get("container_hash") or entry["content_hash"]
    return file_hash(path) == expected


# --------------------------------------------------------------------------- revalidation


def plan_revalidation(
    root: Path,
    entry: Mapping[str, Any],
    *,
    entry_fill: str = "next_open",
    universe_methodology: str | None = None,
    price_source: str | None = None,
    universe_preset: str | None = None,
    ticker_limit: int = 0,
    output_root: Path | None = None,
    stamp: str | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    if entry_fill not in {"next_open", "same_close"}:
        raise ValueError(f"unsupported entry fill {entry_fill!r}")
    spec_info = _d(entry.get("revalidation"))
    runner = spec_info.get("runner")
    if not runner:
        raise ValueError(f"{entry.get('kind')} artifact has no reproducible replay specification")
    root = Path(root)
    base = _guard_output(root, Path(output_root or root / REVALIDATION_RELDIR) / "x").parent
    when = stamp or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    short = str(entry["content_hash"])[:12]
    out_dir = base / f"{short}_{entry_fill}_{when}"
    run_tag = f"reval_{short}_{entry_fill}"
    target_clock = CLOCK_PENDING if entry_fill == "next_open" else CLOCK_SAME_CLOSE
    plan: dict[str, Any] = {
        "schema": REGISTRY_SCHEMA,
        "status": "planned",
        "original_hash": entry["content_hash"],
        "original_locations": list(entry.get("locations") or []),
        "original_class": entry.get("class"),
        "runner": runner,
        "run_tag": run_tag,
        "entry_fill": entry_fill,
        "target_execution_clock": target_clock,
        "output_dir": str(out_dir),
        "notes": [],
    }
    if runner == "multi_era":
        preset = universe_preset or spec_info.get("universe_preset")
        if not preset:
            preset = "sp1500"
            plan["notes"].append("Original universe preset is unrecorded; plan uses sp1500.")
        method = universe_methodology or ("pit_membership" if preset in {"sp1500", "sp500"} else "fixed_watchlist")
        source = price_source or "research_local"
        overrides = {str(k): str(v) for k, v in _d(spec_info.get("env_overrides")).items()}
        if overrides and not spec_info.get("env_overrides_bound"):
            plan["notes"].append("Env overrides were matched by name only.")
        if not overrides:
            plan["notes"].append("No bound env overrides; the rerun uses current configuration.")
        overrides["BACKTEST_ENTRY_FILL"] = entry_fill
        cmd = [
            sys.executable,
            str(root / "scripts" / "run_multi_era_backtest_schwab_only.py"),
            "--output-dir",
            str(out_dir),
            "--run-tag",
            run_tag,
            "--no-resume",
            "--universe-preset",
            preset,
            "--universe-methodology",
            method,
            "--price-source",
            source,
            "--env-overrides",
            str(out_dir / "env_overrides.json"),
        ]
        eras = [e for e in _l(spec_info.get("eras")) if e]
        if eras and len(eras) < 5:
            cmd += ["--only-eras", ",".join(eras)]
        if _int(spec_info.get("chunk_size")):
            cmd += ["--chunk-size", str(_int(spec_info.get("chunk_size")))]
        if ticker_limit:
            cmd += ["--ticker-limit", str(int(ticker_limit))]
        plan.update(
            command=cmd,
            env_overrides=overrides,
            universe_preset=preset,
            universe_methodology=method,
            price_source=source,
            result_file=f"{MULTI_ERA_PREFIX}{run_tag}.json",
        )
    else:
        spec = _d(spec_info.get("spec"))
        if runner == "dashboard_spec":
            stored = _db_run(root, str(spec_info.get("run_id")), db_path)
            spec = stored[0] if stored else {}
        if not spec.get("start_date") or not spec.get("end_date"):
            raise ValueError("replay specification has no date window")
        plan.update(
            spec=spec,
            universe_methodology=universe_methodology,
            price_source=price_source,
            result_file="result.json",
        )
        plan["notes"].append("Unrecorded configuration follows the current environment.")
    return plan


def _run_single(root: Path, plan: Mapping[str, Any]) -> dict[str, Any]:
    from backtest import run_backtest

    spec = _d(plan.get("spec"))
    overrides: dict[str, str] = {}
    kwargs: dict[str, Any] = {}
    if plan["runner"] == "dashboard_spec":
        from webapp.backtest_spec import parse_strategy_spec

        parsed = parse_strategy_spec(spec)
        overrides.update(parsed.env_overrides_merged() or {})
        kwargs = {
            "tickers": parsed.tickers if parsed.universe_mode == "tickers" else None,
            "universe_preset": parsed.universe_preset if parsed.universe_mode != "tickers" else None,
            "strategy_ids": list(parsed.strategy_ids or []) or None,
            "slippage_bps_per_side": parsed.slippage_bps_per_side,
            "fee_per_share": parsed.fee_per_share,
            "min_fee_per_order": parsed.min_fee_per_order,
            "max_adv_participation": parsed.max_adv_participation,
        }
    else:
        kwargs = {"tickers": list(spec.get("tickers") or [])}
    overrides["BACKTEST_ENTRY_FILL"] = str(plan["entry_fill"])
    if plan.get("price_source"):
        kwargs["price_source"] = plan["price_source"]
    if plan.get("universe_methodology") == "pit_membership":
        kwargs["pit_membership"] = str(kwargs.get("universe_preset") or "sp1500")
    return run_backtest(
        start_date=spec["start_date"],
        end_date=spec["end_date"],
        skill_dir=Path(root),
        env_overrides=overrides,
        **kwargs,
    )


def execute_revalidation(
    root: Path,
    entry: Mapping[str, Any],
    plan: Mapping[str, Any],
    *,
    db_path: Path | None = None,
    runner: Callable[[Mapping[str, Any]], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run a planned rerun into its new directory and confirm the original is unchanged."""
    root = Path(root)
    if not verify_original(root, entry, db_path):
        raise RuntimeError("original artifact no longer matches its registered content hash")
    out_dir = _guard_output(root, Path(plan["output_dir"]))
    if out_dir.exists():
        raise FileExistsError(f"revalidation output already exists: {out_dir}")
    out_dir.mkdir(parents=True)
    manifest = dict(plan)
    manifest["started_at"] = datetime.now(timezone.utc).isoformat()
    manifest_path = out_dir / "revalidation.json"
    result_path = out_dir / str(plan["result_file"])
    try:
        if runner is not None:
            result_path.write_text(json.dumps(runner(plan), indent=1, default=str), encoding="utf-8")
        elif plan["runner"] == "multi_era":
            (out_dir / "env_overrides.json").write_text(json.dumps(plan["env_overrides"], indent=1), encoding="utf-8")
            env = dict(os.environ, BACKTEST_ARTIFACT_DIR=str(out_dir), BACKTEST_ENTRY_FILL=str(plan["entry_fill"]))
            proc = subprocess.run(list(plan["command"]), cwd=str(root), env=env, check=False)
            manifest["returncode"] = proc.returncode
        else:
            result = _run_single(root, plan)
            try:
                from webapp.runtime_identity import METHODOLOGY_KEY, methodology_stamp

                result = {
                    **result,
                    METHODOLOGY_KEY: methodology_stamp(
                        "backtest",
                        labels={
                            "execution_clock": result.get("execution_clock"),
                            "entry_fill": result.get("entry_fill"),
                        },
                    ),
                }
            except Exception as exc:
                LOG.warning("Could not stamp revalidation methodology: %s", exc)
            result_path.write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        payload = _d(_read_json(result_path)) if result_path.is_file() else {}
        clock = resolve_clock(payload)
        manifest["result_execution_clock"] = clock["clock"]
        if clock["basis"] == "stamped" and clock["clock"] == plan["target_execution_clock"]:
            manifest["status"] = "completed"
            manifest["result_hash"] = file_hash(result_path)
        else:
            manifest["status"] = "failed"
            manifest["error"] = f"rerun did not produce stamped {plan['target_execution_clock']}"
    except Exception as exc:
        LOG.warning("Revalidation failed for %s: %s", entry.get("content_hash"), exc)
        manifest["status"] = "failed"
        manifest["error"] = str(exc)
    manifest["finished_at"] = datetime.now(timezone.utc).isoformat()
    manifest["original_unchanged"] = verify_original(root, entry, db_path)
    if not manifest["original_unchanged"]:
        manifest["status"] = "failed"
        manifest["error"] = "original artifact changed during revalidation"
    manifest_path.write_text(json.dumps(manifest, indent=1, default=str), encoding="utf-8")
    return manifest
