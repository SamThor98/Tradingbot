"""Read-only effective-configuration inspector for plugin and execution modes.

Nothing in this module writes ``.env``, ``os.environ``, ledgers, or the
database. Values leave this module only when the key is allowlisted and the
value matches that key's permitted shape.
"""

from __future__ import annotations

import ast
import hashlib
import json
import logging
import math
import os
import re
import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

SKILL_DIR = Path(__file__).resolve().parent.parent
REDACTED = "[REDACTED]"
SCHEMA_VERSION = 1

STANDARD = ("off", "shadow", "live")
QUALITY = ("off", "shadow", "soft", "hard")
GATE = ("hard", "shadow")
BOOL_TRUE = frozenset({"1", "true", "yes", "on"})
BOOL_FALSE = frozenset({"0", "false", "no", "off"})

PRECEDENCE = (
    "runtime_overlay",
    "process_env",
    "dotenv",
    "legacy_alias",
    "config_default",
)

LEDGER_DESIGNATIONS: dict[str, dict[str, str]] = {
    "regime_v2_only": {"REGIME_V2_MODE": "live", "CORRELATION_GUARD_MODE": "off"},
    "blocked": {},
}
LEDGER_SETTINGS: dict[str, dict[str, str]] = {
    "regime_v2_only": {"SCAN_LIVE_SORT_KEY": "signal_score"},
    "blocked": {},
}

# Modes documented as promoted in repo runbooks without a promotion_ledger row.
DOCUMENTED_UNSIGNED = {
    "PTS_52W_CAP_MODE": "SIGNAL_QUALITY_ROLLOUT.md Stage 2b-ii; signal_edge_ledger.json bare_pts52w_cap37",
}

TRADING_AUTHORITIES = frozenset({"scan_selection", "ranking", "order_gating", "exit_management", "sizing"})


@dataclass(frozen=True)
class ModeSpec:
    key: str
    getter: str
    default: str
    authority: str
    scope: str
    consumers: tuple[str, ...]
    allowed: tuple[str, ...] = STANDARD
    live_policy: str = "enforce"
    note: str = ""
    diag_keys: tuple[str, ...] = field(default=())

    @property
    def plugin_id(self) -> str:
        return self.key.removesuffix("_MODE").lower()

    @property
    def live_values(self) -> frozenset[str]:
        if self.allowed == QUALITY:
            return frozenset({"soft", "hard"})
        if self.allowed == GATE:
            return frozenset({"hard"})
        return frozenset({"live"})


def _m(
    key: str,
    default: str,
    authority: str,
    scope: str,
    consumers: tuple[str, ...],
    *,
    getter: str | None = None,
    allowed: tuple[str, ...] = STANDARD,
    live_policy: str = "enforce",
    note: str = "",
    diag: tuple[str, ...] = (),
) -> ModeSpec:
    return ModeSpec(
        key=key,
        getter=getter or f"get_{key.lower()}",
        default=default,
        authority=authority,
        scope=scope,
        consumers=consumers,
        allowed=allowed,
        live_policy=live_policy,
        note=note,
        diag_keys=diag or (key.lower(),),
    )


S = "signal_scanner.py"
B = "backtest.py"
E = "execution.py"
BI = "backtest_intelligence.py"
SA = "stage_analysis.py"
AI = "agent_intelligence.py"

MODE_SPECS: tuple[ModeSpec, ...] = (
    _m("REGIME_V2_MODE", "off", "order_gating", "scan+execution", (S, E)),
    _m("CORRELATION_GUARD_MODE", "off", "ranking", "scan", (S,)),
    _m("EXIT_MANAGER_MODE", "live", "exit_management", "execution", (E, B, BI)),
    _m("EXEC_QUALITY_MODE", "live", "order_gating", "execution", (E, BI)),
    _m("EVENT_RISK_MODE", "live", "order_gating", "scan+execution", (S, E, BI)),
    _m("ENTRY_TIMING_SHADOW_MODE", "live", "scan_selection", "scan", (S, SA, "core/entry_timing_live_compare.py")),
    _m("RANK_FILTER_V2_MODE", "live", "scan_selection", "scan", (S, B)),
    _m("PTS_52W_CAP_MODE", "live", "scan_selection", "scan", (S, SA)),
    _m(
        "QUALITY_GATES_MODE",
        "shadow",
        "scan_selection",
        "scan",
        (S, B),
        allowed=QUALITY,
        note="QUALITY_GATES_ENABLED=true maps to hard when QUALITY_GATES_MODE is unset.",
    ),
    _m(
        "FORENSIC_FILTER_MODE",
        "shadow",
        "scan_selection",
        "scan",
        (S, B, "sharadar_research.py"),
        allowed=QUALITY,
        note="Only enforced while QUALITY_GATES_MODE is soft or hard.",
    ),
    _m(
        "SCAN_VCP_GATE_MODE",
        "shadow",
        "scan_selection",
        "scan",
        (S, B),
        allowed=GATE,
        note="shadow still applies a score penalty.",
    ),
    _m(
        "SCAN_SECTOR_GATE_MODE",
        "shadow",
        "scan_selection",
        "scan",
        (S, B),
        allowed=GATE,
        note="shadow still applies a score penalty.",
    ),
    _m("EARLY_STOP_GATE_MODE", "shadow", "scan_selection", "scan", (S, SA)),
    _m("CONFLUENCE_GATE_MODE", "shadow", "scan_selection", "scan", (S, B)),
    _m(
        "WEEKLY_SWING_ENTRY_BUFFER_MODE",
        "shadow",
        "scan_selection",
        "scan",
        (S, SA),
        note="Applies to weekly_swing admits only.",
    ),
    _m(
        "SELF_STUDY_MODE",
        "off",
        "scan_selection",
        "scan",
        ("self_study.py",),
        note="Legacy SELF_STUDY_ENABLED=true maps to live when SELF_STUDY_MODE is unset.",
    ),
    _m("META_POLICY_MODE", "shadow", "scan_selection", "scan", (AI, S, BI)),
    _m("UNCERTAINTY_MODE", "shadow", "sizing", "scan", (AI, S, BI)),
    _m("PROB_RANK_MODE", "off", "scan_selection", "scan", (S, B, "research/runtime.py")),
    _m(
        "PRED_MARKET_MODE",
        "off",
        "ranking",
        "scan",
        ("prediction_market.py", S, B),
        note="Requires PRED_MARKET_ENABLED=true.",
    ),
    _m(
        "RANK_SCORE_V2_MODE",
        "shadow",
        "diagnostics",
        "scan",
        (S,),
        live_policy="observe",
        note="Computes rank_score_v2; sorting is SCAN_LIVE_SORT_KEY and trimming is RANK_FILTER_V2_MODE.",
    ),
    _m("SIGNAL_EDGE_SHADOW_MODE", "shadow", "diagnostics", "scan", (S,), live_policy="observe"),
    _m(
        "HISTORICAL_RANK_MODE",
        "shadow",
        "ranking",
        "scan",
        (S,),
        note="Docstring says live is not approved, but signal_scanner applies live sorting when an artifact exists.",
    ),
    _m("ANALOG_OVERLAY_MODE", "shadow", "diagnostics", "scan", (S,), live_policy="refuse"),
    _m(
        "CONFIDENCE_RANK_MODE", "shadow", "diagnostics", "scan", (S, "core/scoring_confidence.py"), live_policy="refuse"
    ),
    _m("EXTENSION_SORT_MODE", "shadow", "diagnostics", "scan", ("core/extension_sort.py",), live_policy="refuse"),
    _m(
        "PEAD_EXTENSION_DROP_MODE",
        "shadow",
        "diagnostics",
        "scan",
        ("core/pead_extension_drop.py",),
        live_policy="refuse",
    ),
    _m("NEUTRAL_RANK_MODE", "shadow", "ranking", "scan", (S, B, "core/neutral_rank.py")),
    _m("STRATEGY_PULLBACK_MODE", "shadow", "ranking", "scan", (S, "strategy_plugins.py")),
    _m(
        "STRATEGY_PEAD_PRIMARY_MODE",
        "off",
        "diagnostics",
        "scan",
        (S,),
        live_policy="observe",
        note="live coerces to shadow unless STRATEGY_PEAD_PRIMARY_ALLOW_LIVE; PEAD-only names stay non-executable.",
        diag=("strategy_pead_primary_effective_mode", "strategy_pead_primary_mode"),
    ),
    _m(
        "STRATEGY_REGIME_ROUTER_MODE",
        "shadow",
        "ranking",
        "scan",
        ("strategy_plugins.py",),
        diag=("strategy_router_mode",),
    ),
    _m("STRATEGY_ENSEMBLE_MODE", "shadow", "ranking", "scan", ("strategy_plugins.py",)),
    _m(
        "MANAGEMENT_INTEGRITY_MODE",
        "off",
        "diagnostics",
        "scan",
        (S,),
        live_policy="observe",
        diag=("management_integrity",),
    ),
    _m("MIROFISH_WEIGHTING_MODE", "off", "ranking", "scan", (AI, "engine_analysis.py", S)),
    _m("MIROFISH_ABSTAIN_MODE", "shadow", "ranking", "scan", ("core/research_wave.py",)),
    _m("DEBATE_GRADE_MODE", "shadow", "diagnostics", "scan", ("core/debate_grade.py",), live_policy="coerce_shadow"),
    _m(
        "DEBATE_COMMITTEE_MODE",
        "shadow",
        "diagnostics",
        "scan",
        ("core/debate_committee.py",),
        live_policy="coerce_shadow",
    ),
    _m("FRED_REGIME_MODE", "off", "diagnostics", "research", ("research/fred_regime.py",), live_policy="coerce_shadow"),
    _m(
        "LIQUID_OVERLAY_MODE",
        "shadow",
        "ranking",
        "scan",
        ("core/liquid_positioning/settings.py", B, "main.py", "webapp/routes/liquid.py"),
    ),
    _m(
        "OPTIONS_SCORING_MODE",
        "shadow",
        "ranking",
        "scan",
        (S, "core/options_scoring.py"),
        note="Requires OPTIONS_INTEL_MODE != off.",
    ),
    _m("ALLOCATOR_MODE", "off", "order_gating", "execution", (E, "core/portfolio_allocator.py")),
    _m("EXEC_POLICY_MODE", "shadow", "order_gating", "execution", (E, "core/execution_policies.py")),
    _m("PRE_TRADE_GATES_MODE", "shadow", "order_gating", "execution", ("core/pretrade_gates.py",)),
    _m("MARKET_MOVERS_MODE", "live", "data_provider", "dashboard", ("market_data.py", "webapp/main.py")),
    _m(
        "OPTIONS_INTEL_MODE",
        "live",
        "data_provider",
        "dashboard",
        ("market_data.py", "core/options_scoring.py", "webapp/main.py"),
    ),
    _m("INSTRUMENTS_MODE", "live", "data_provider", "dashboard", ("market_data.py",)),
    _m("MINUTE_HISTORY_MODE", "off", "unused", "none", ()),
    _m(
        "EVENT_PROB_MODE",
        "off",
        "display",
        "dashboard",
        ("core/event_probability/settings.py",),
        note="Requires EVENT_PROB_ENABLED=true; live shows the panel only.",
    ),
    _m("COCKPIT_PROVIDERS_MODE", "off", "display", "dashboard", ("core/providers/__init__.py",)),
    _m(
        "OPERATOR_DESK_MODE",
        "off",
        "research_agent",
        "scheduler",
        ("main.py", "operator_desk.py"),
        note="Never places orders.",
    ),
    _m(
        "GROK_AGENT_MODE",
        "off",
        "research_agent",
        "research",
        ("core/grok_agent.py", "core/hybrid_orchestrator.py", "webapp/strategy_chat.py"),
        note="Never places orders.",
    ),
    _m(
        "SECTOR_MAP_OVERRIDE_MODE",
        "off",
        "scan_selection",
        "scan",
        (S, B, "sector_strength.py"),
        note="Point-in-time sponsor map. Off keeps the yfinance ETF, including Consumer Defensive to XLP.",
    ),
)

SPEC_BY_KEY: dict[str, ModeSpec] = {spec.key: spec for spec in MODE_SPECS}

# A live mode here only takes effect when the gating mode is also enforced.
DEPENDS_ON: dict[str, str] = {
    "FORENSIC_FILTER_MODE": "QUALITY_GATES_MODE",
    "UNCERTAINTY_MODE": "META_POLICY_MODE",
    "STRATEGY_REGIME_ROUTER_MODE": "STRATEGY_ENSEMBLE_MODE",
    "STRATEGY_PULLBACK_MODE": "STRATEGY_ENSEMBLE_MODE",
}

# Non-plugin settings that change authority or the meaning of a mode.
ENUM_SETTINGS: dict[str, tuple[tuple[str, ...], str]] = {
    "SCAN_LIVE_SORT_KEY": (("signal_score", "composite_score", "rank_score", "rank_score_v2"), "signal_score"),
    "DATA_QUALITY_EXEC_POLICY": (("off", "warn", "block_risk_increasing"), "off"),
    "EVENT_ACTION": (("block", "downsize"), "block"),
    "ENTRY_PROTECTION_MODE": (("bracket", "separate"), "bracket"),
    "SIGNAL_UNIVERSE_MODE": (("focused", "broad"), "broad"),
    "BACKTEST_ENTRY_FILL": (("next_open", "same_close"), "next_open"),
    "BACKTEST_ENTRY_FAMILY": (("stage2", "pullback", "pead_primary"), "stage2"),
    "POSITION_SIZE_MODE": (("fixed", "vol_target", "kelly_capped"), "fixed"),
    "PROB_RANK_SIZING_MODE": (("equal", "edge_vol", "dynamic", "edge", "off"), "equal"),
    "SCAN_PRIMARY_PROVIDER_MODE": (("allow", "hard"), "allow"),
}

BOOL_SETTINGS: dict[str, bool] = {
    "EXECUTION_SHADOW_MODE": False,
    "PAPER_TRADING_ENABLED": False,
    "LIVE_TRADING_KILL_SWITCH": False,
    "LIVE_TRADING_KILL_SWITCH_BLOCKS_EXITS": False,
    "USER_TRADING_HALTED": False,
    "RISK_FAIL_CLOSED_ON_DATA_OUTAGE": True,
    "SCAN_ALLOW_BEAR_REGIME": False,
    "STRATEGY_PEAD_PRIMARY_ALLOW_LIVE": False,
    "MULTI_SLEEVE_S1_LIVE": False,
    "MULTI_SLEEVE_S1_PROMOTED_CAP": False,
    "SELF_STUDY_ENABLED": False,
    "QUALITY_GATES_ENABLED": False,
    "PRED_MARKET_ENABLED": False,
    "EVENT_PROB_ENABLED": False,
    "SEC_SHADOW_MODE": True,
    "SEC_SCORE_HINT_ENABLED": False,
    "ENTRY_SHADOW_DISABLE_SMA50_FILTERS": True,
    "BREAKOUT_CONFIRM_ENABLED": True,
    "FORENSIC_ENABLED": True,
    "PEAD_ENABLED": True,
    "ADVISORY_MODEL_ENABLED": True,
    "VOLATILITY_SIZING_ENABLED": False,
    "COUNTERFACTUAL_LOGGING_ENABLED": True,
    "HYPOTHESIS_LEDGER_ENABLED": False,
    "EXPERIMENT_COLLECTOR_ENABLED": True,
    "WEEKEND_CAMPAIGN_AUTO_ENABLED": True,
    "NIGHTLY_VALIDATE_ENABLED": True,
}

NUMBER_SETTINGS: dict[str, float] = {
    "SIGNAL_TOP_N": 5,
    "RANK_FILTER_SHADOW_MIN_PERCENTILE_RANK_V2": 76,
    "PTS_52W_CAP_MAX": 37,
    "ENTRY_SHADOW_MIN_BREAKOUT_BUFFER_PCT": 0.01,
    "EXIT_MIN_HOLD_DAYS_BEFORE_TRAIL": 15,
    "EXIT_MAX_HOLD_DAYS": 40,
}

ALLOWLIST: frozenset[str] = (
    frozenset(SPEC_BY_KEY) | frozenset(ENUM_SETTINGS) | frozenset(BOOL_SETTINGS) | frozenset(NUMBER_SETTINGS)
)

_NUMBER_RE = re.compile(r"^-?\d{1,9}(\.\d{1,9})?$")
_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d{1,9})?)?(Z|[+-]\d{2}:?\d{2})?)?$")
_ID_RE = re.compile(r"^[a-z0-9_]{1,48}$")


def redact_value(key: str, value: Any) -> str | None:
    """Return a displayable value only for allowlisted keys with permitted shapes."""
    if value is None:
        return None
    if key not in ALLOWLIST:
        return REDACTED
    text = str(value).strip().lower()
    if text == "":
        return None
    if key in SPEC_BY_KEY:
        return text if text in SPEC_BY_KEY[key].allowed else REDACTED
    if key in ENUM_SETTINGS:
        return text if text in ENUM_SETTINGS[key][0] else REDACTED
    if key in BOOL_SETTINGS:
        return text if text in BOOL_TRUE or text in BOOL_FALSE else REDACTED
    return text if _NUMBER_RE.match(text) else REDACTED


def redact_mapping(values: Mapping[str, Any]) -> dict[str, Any]:
    """Allowlist-filter a mapping. Unknown keys are counted and never echoed."""
    shown: dict[str, str | None] = {}
    hidden = 0
    for key, value in values.items():
        name = str(key)
        if name in ALLOWLIST:
            shown[name] = redact_value(name, value)
        else:
            hidden += 1
    return {"values": dict(sorted(shown.items())), "redacted_key_count": hidden}


def _safe_ts(value: Any) -> str | None:
    text = str(value or "").strip()
    return text if _TS_RE.match(text) else None


def _mtime(path: Path) -> str | None:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()
    except OSError:
        return None


def parse_env_text(text: str) -> dict[str, str]:
    """Mirror ``config._parse_env_file``."""
    vals: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            k, _, v = line.partition("=")
            vals[k.strip()] = v.strip().strip("\"'")
    return vals


def read_env_file(path: Path) -> dict[str, str]:
    try:
        return parse_env_text(path.read_text(errors="replace"))
    except OSError:
        return {}


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _read_jsonl(path: Path) -> tuple[list[dict[str, Any]], int]:
    rows: list[dict[str, Any]] = []
    bad = 0
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return rows, 0
    for raw in text.splitlines():
        raw = raw.strip()
        if not raw:
            continue
        try:
            row = json.loads(raw)
        except ValueError:
            bad += 1
            continue
        if isinstance(row, dict):
            rows.append(row)
        else:
            bad += 1
    return rows, bad


def _verify_chain(rows: list[dict[str, Any]]) -> bool:
    expected = ""
    for row in rows:
        prev = str(row.get("prev_sig") or "")
        sig = str(row.get("sig") or "")
        if prev != expected:
            return False
        payload = {k: v for k, v in row.items() if k != "sig"}
        blob = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        if hashlib.sha256((prev + blob).encode("utf-8")).hexdigest() != sig:
            return False
        expected = sig
    return True


class Resolver:
    """Pure re-implementation of ``config._env_value`` precedence."""

    def __init__(
        self,
        file_env: Mapping[str, str],
        process_env: Mapping[str, str],
        overlay: Mapping[str, str] | None = None,
    ) -> None:
        self.file_env = dict(file_env)
        self.process_env = dict(process_env)
        self.overlay = {str(k): str(v) for k, v in (overlay or {}).items()}

    def raw(self, key: str) -> tuple[str, str]:
        if key in self.overlay and self.overlay[key].strip():
            return self.overlay[key], "runtime_overlay"
        proc = self.process_env.get(key)
        if proc is not None and str(proc).strip() != "":
            return str(proc), "process_env"
        file_val = str(self.file_env.get(key, ""))
        if file_val.strip():
            return file_val, "dotenv"
        return "", "config_default"

    def boolean(self, key: str) -> tuple[bool, str]:
        raw, source = self.raw(key)
        text = raw.strip().lower()
        if text in BOOL_TRUE:
            return True, source
        if text in BOOL_FALSE:
            return False, source
        return BOOL_SETTINGS[key], "config_default"

    def enum(self, key: str) -> tuple[str, str]:
        allowed, default = ENUM_SETTINGS[key]
        raw, source = self.raw(key)
        text = raw.strip().lower()
        if key == "SCAN_PRIMARY_PROVIDER_MODE" and source == "dotenv":
            return default, "config_default"
        if key == "POSITION_SIZE_MODE":
            if text in allowed:
                return text, source
            if text:
                return "fixed", "config_default"
            if self.boolean("VOLATILITY_SIZING_ENABLED")[0]:
                return "vol_target", "legacy_alias"
            return default, "config_default"
        if text in allowed:
            if key == "PROB_RANK_SIZING_MODE":
                text = {"off": "equal", "dynamic": "edge_vol", "edge": "edge_vol"}.get(text, text)
            return text, source
        return default, "config_default"

    def number(self, key: str) -> tuple[float, str]:
        raw, source = self.raw(key)
        default = float(NUMBER_SETTINGS[key])
        if not raw.strip():
            return default, "config_default"
        try:
            value = float(raw)
        except ValueError:
            return default, "config_default"
        if not math.isfinite(value):
            return default, "config_default"
        if key == "SIGNAL_TOP_N":
            value = max(0, int(value))
        elif key == "RANK_FILTER_SHADOW_MIN_PERCENTILE_RANK_V2":
            value = max(0, min(95, max(1, int(value))))
        elif key == "PTS_52W_CAP_MAX":
            value = max(0.0, min(40.0, value))
        elif key == "ENTRY_SHADOW_MIN_BREAKOUT_BUFFER_PCT":
            value = max(0.0, min(0.05, value))
        else:
            value = max(1, int(value))
        return value, source

    def configured_mode(self, spec: ModeSpec) -> tuple[str, str]:
        raw, source = self.raw(spec.key)
        text = raw.strip().lower()
        if text in spec.allowed:
            return text, source
        if spec.key == "SELF_STUDY_MODE" and self.boolean("SELF_STUDY_ENABLED")[0]:
            return "live", "legacy_alias"
        if spec.key == "QUALITY_GATES_MODE" and self.boolean("QUALITY_GATES_ENABLED")[0]:
            return "hard", "legacy_alias"
        return spec.default, "config_default"

    def getter_mode(self, spec: ModeSpec) -> str:
        mode, _ = self.configured_mode(spec)
        if spec.key == "FRED_REGIME_MODE" and mode == "live":
            return "shadow"
        return mode

    def effective_mode(self, spec: ModeSpec) -> tuple[str, str | None]:
        mode, _ = self.configured_mode(spec)
        if spec.key == "STRATEGY_PEAD_PRIMARY_MODE" and mode == "live":
            if not self.boolean("STRATEGY_PEAD_PRIMARY_ALLOW_LIVE")[0]:
                return "shadow", "STRATEGY_PEAD_PRIMARY_ALLOW_LIVE=false"
        if spec.live_policy == "coerce_shadow" and mode == "live":
            return "shadow", "consumer_coerces_live_to_shadow"
        if spec.live_policy == "refuse" and mode == "live":
            return "off", "consumer_refuses_live"
        if spec.key == "PRED_MARKET_MODE" and mode != "off" and not self.boolean("PRED_MARKET_ENABLED")[0]:
            return "off", "PRED_MARKET_ENABLED=false"
        if spec.key == "EVENT_PROB_MODE" and mode != "off" and not self.boolean("EVENT_PROB_ENABLED")[0]:
            return "off", "EVENT_PROB_ENABLED=false"
        if spec.key == "OPTIONS_SCORING_MODE" and mode != "off":
            if self.configured_mode(SPEC_BY_KEY["OPTIONS_INTEL_MODE"])[0] == "off":
                return "off", "OPTIONS_INTEL_MODE=off"
        return mode, None


def _diag_mode(diag: Mapping[str, Any], keys: tuple[str, ...]) -> str | None:
    for key in keys:
        raw = diag.get(key)
        if isinstance(raw, dict):
            raw = raw.get("mode")
        if raw is not None and str(raw).strip():
            return str(raw).strip().lower()
    return None


def _decode(blob: Any) -> Any:
    try:
        out = json.loads(blob) if isinstance(blob, (str, bytes)) else blob
        if isinstance(out, str):
            out = json.loads(out)
        return out
    except (TypeError, ValueError):
        return None


def read_database_state(skill_dir: Path, user_id: str = "local") -> dict[str, Any]:
    """Read operator settings and last-scan mode stamps from SQLite in read-only mode."""
    path = skill_dir / "webapp" / "webapp.db"
    out: dict[str, Any] = {"available": False, "ui_settings": None, "last_scan": None, "backtests": None}
    if not path.is_file():
        return out
    try:
        con = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=2.0)
    except sqlite3.Error as exc:
        LOG.warning("effective_config: database unavailable: %s", type(exc).__name__)
        return out
    try:
        out["available"] = True
        rows = con.execute(
            "SELECT key, value_json, updated_at FROM app_state WHERE user_id = ? AND key IN ('ui_settings', 'last_scan')",
            (user_id,),
        ).fetchall()
        for key, blob, updated in rows:
            data = _decode(blob)
            if not isinstance(data, dict):
                continue
            if key == "ui_settings":
                profile = str(data.get("profile") or "").lower()
                out["ui_settings"] = {
                    "profile": profile if _ID_RE.match(profile) else REDACTED,
                    "automation_opt_in": bool(data.get("automation_opt_in", False)),
                    "updated_at": _safe_ts(data.get("updated_at")) or _safe_ts(updated),
                }
            else:
                raw_diag = data.get("diagnostics")
                diag: dict[str, Any] = raw_diag if isinstance(raw_diag, dict) else {}
                modes: dict[str, str] = {}
                for spec in MODE_SPECS:
                    seen = _diag_mode(diag, spec.diag_keys)
                    if seen is not None:
                        modes[spec.key] = seen if seen in spec.allowed else REDACTED
                profile = str(diag.get("entry_timing_shadow_profile") or "")
                out["last_scan"] = {
                    "at": _safe_ts(data.get("at")),
                    "modes": modes,
                    "entry_timing_profile": profile
                    if re.fullmatch(r"off|default_sma50_and_buffer|breakout_buffer_only_\d\.\d{3}", profile)
                    else None,
                }
        status_counts = {
            str(s): int(n)
            for s, n in con.execute("SELECT status, COUNT(*) FROM backtest_runs GROUP BY status").fetchall()
            if _ID_RE.match(str(s))
        }
        active: list[dict[str, Any]] = []
        for (blob,) in con.execute("SELECT spec_json FROM backtest_runs WHERE status = 'running' LIMIT 20").fetchall():
            spec_data = _decode(blob)
            overrides = spec_data.get("overrides") if isinstance(spec_data, dict) else None
            if isinstance(overrides, dict):
                mapped = {str(k).upper(): v for k, v in overrides.items() if v is not None}
                active.append(redact_mapping(mapped))
        out["backtests"] = {"status_counts": status_counts, "running_overrides": active}
        halted = con.execute(
            "SELECT trading_halted, live_execution_enabled FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        if halted is not None:
            out["user_flags"] = {"trading_halted": bool(halted[0]), "live_execution_enabled": bool(halted[1])}
    except sqlite3.Error as exc:
        LOG.warning("effective_config: database read incomplete: %s", type(exc).__name__)
        out["incomplete"] = True
    finally:
        con.close()
    return out


def _halt_file(skill_dir: Path) -> bool:
    path = skill_dir / ".user_trading_halt.json"
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return False
    except OSError:
        return True
    try:
        payload = json.loads(raw)
    except ValueError:
        return True
    flag = payload.get("halted") if isinstance(payload, dict) else None
    return flag if isinstance(flag, bool) else True


def _workbench_catalog() -> dict[str, dict[str, str]]:
    try:
        from core.plugin_mode_workbench import plugin_catalog
    except Exception as exc:
        LOG.warning("effective_config: workbench catalog unavailable: %s", type(exc).__name__)
        return {}
    return {spec.env_key: {"id": spec.id, "scope": spec.scope} for spec in plugin_catalog()}


def _strategy_manifest() -> list[dict[str, Any]]:
    try:
        from core.scan_catalog import STRATEGIES
    except Exception as exc:
        LOG.warning("effective_config: scan catalog unavailable: %s", type(exc).__name__)
        return []
    rows = []
    for row in STRATEGIES:
        status = str(row.get("status") or "")
        rows.append(
            {
                "id": str(row.get("id")),
                "status": status,
                "runnable": bool(row.get("runnable")),
                "research_only": status not in {"live", "live_overlay"},
                "env_on_select": redact_mapping(row.get("env_on_select") or {})["values"],
            }
        )
    return rows


def _preset_profiles() -> dict[str, dict[str, str]]:
    try:
        from webapp.preset_catalog import PRESET_PROFILES
    except Exception as exc:
        LOG.warning("effective_config: preset catalog unavailable: %s", type(exc).__name__)
        return {}
    return PRESET_PROFILES


def _env_templates() -> dict[str, dict[str, str]]:
    from core import env_local

    names = (
        "ENTRY_TIMING_EXPERIMENT_ENV",
        "ENTRY_TIMING_LIVE_ENV",
        "SIGNAL_STACK_SHADOW_ENV",
        "SIGNAL_STACK_ENFORCED_ENV",
        "PEAD_CANARY_PAPER_ENV",
        "MULTI_SLEEVE_RTH_SHADOW_ENV",
        "MIROFISH_GROK_SHADOW_ENV",
    )
    return {name: dict(getattr(env_local, name)) for name in names if hasattr(env_local, name)}


def config_source_defaults(config_path: Path) -> dict[str, str]:
    """Extract ``_get_mode`` defaults from ``config.py`` without importing it."""
    try:
        tree = ast.parse(config_path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError):
        return {}
    found: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_get_mode":
            if (
                len(node.args) >= 3
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[2], ast.Constant)
            ):
                found[str(node.args[0].value)] = str(node.args[2].value)
    return found


def _env_history(skill_dir: Path) -> list[tuple[str, str | None, dict[str, str]]]:
    backups = [p for p in skill_dir.glob(".env.bak*") if p.is_file()]
    backups.sort(key=lambda p: p.stat().st_mtime)
    history = []
    for path in backups:
        parsed = read_env_file(path)
        history.append((path.name, _mtime(path), {k: v for k, v in parsed.items() if k in ALLOWLIST}))
    return history


def _last_modified(
    key: str,
    source: str,
    file_value: str | None,
    history: list[tuple[str, str | None, dict[str, str]]],
    audit: dict[str, Any] | None,
    env_mtime: str | None,
    config_mtime: str | None,
) -> dict[str, Any]:
    if source == "dotenv":
        since_name, since_ts = ".env", env_mtime
        for name, ts, values in reversed(history):
            if str(values.get(key, "")).strip().lower() != str(file_value or "").strip().lower():
                break
            since_name, since_ts = name, ts
        out: dict[str, Any] = {"basis": "dotenv_history", "observed_unchanged_since": since_ts, "evidence": since_name}
        if audit:
            out["last_audited_write"] = audit
        return out
    if source == "config_default":
        return {"basis": "config_py_mtime", "at": config_mtime, "evidence": "config.py"}
    return {"basis": source, "at": None, "evidence": "process-local; no persisted timestamp"}


def _conflict(
    cid: str,
    severity: str,
    kind: str,
    detail: str,
    *,
    key: str | None = None,
    blocker: bool = False,
) -> dict[str, Any]:
    return {
        "id": cid,
        "severity": severity,
        "class": kind,
        "key": key,
        "detail": detail,
        "release_blocker": blocker,
    }


def _authority_now(spec: ModeSpec, effective: str, resolver: Resolver, orders_blocked: bool) -> dict[str, Any]:
    enforced = effective in spec.live_values and spec.live_policy == "enforce"
    gate = DEPENDS_ON.get(spec.key)
    if gate and enforced:
        gate_spec = SPEC_BY_KEY[gate]
        enforced = resolver.effective_mode(gate_spec)[0] in gate_spec.live_values
    if effective == "off":
        level = "none"
    elif spec.authority == "unused":
        level = "none"
    elif enforced:
        level = spec.authority
    elif spec.allowed == GATE:
        level = "score_penalty"
    else:
        level = "observe_only"
    capital = level in TRADING_AUTHORITIES or level == "score_penalty"
    return {
        "level": level,
        "enforced": enforced and level != "none",
        "influences_real_capital": capital and not orders_blocked,
        "live_capability": spec.authority,
    }


def _research_eligibility(spec: ModeSpec, authorized_live: bool) -> dict[str, Any]:
    if spec.authority == "unused":
        return {"eligible": False, "research_only": True, "reason": "no_runtime_consumer"}
    if spec.live_policy in {"refuse", "coerce_shadow", "observe"}:
        return {"eligible": True, "research_only": True, "reason": f"live_policy_{spec.live_policy}"}
    if spec.authority in {"data_provider", "display", "research_agent"}:
        return {"eligible": True, "research_only": False, "reason": "non_trading_surface"}
    if authorized_live:
        return {"eligible": True, "research_only": False, "reason": "live_authorized"}
    return {"eligible": True, "research_only": True, "reason": "no_live_authorization"}


def _resolution_graph() -> dict[str, Any]:
    nodes = [
        ("runtime_overlay", "env_overrides.temporary_env / backtest._override_env", "process-global, call-scoped"),
        ("process_env", "os.environ", "one process and its children"),
        ("dotenv", "<skill_dir>/.env", "local install or ephemeral SaaS tenant dir"),
        ("legacy_alias", "SELF_STUDY_ENABLED, QUALITY_GATES_ENABLED, PAPER_TRADING_ENABLED", "same as key source"),
        ("config_default", "config.py getters", "code revision"),
        ("consumer_policy", "scanner/execution/core consumers", "per call"),
        ("dashboard_profile", "webapp/route_helpers.apply_profile_to_runtime", "API process until restart"),
        ("workbench_write", "core/plugin_mode_workbench.set_plugin_mode", ".env + dashboard process"),
        ("env_templates", "core/env_local.py apply_* helpers", ".env"),
        ("bootstrap", "config.bootstrap_dotenv_into_environ, notifier, auth, discord_confirm", "process"),
        ("backtest_spec", "webapp/backtest_spec.StrategyOverrides", "one backtest or scan"),
        ("scan_catalog", "core/scan_catalog.STRATEGIES", "one backtest or scan"),
        ("intelligence_overlay", "backtest_intelligence.BacktestIntelligenceConfig", "one backtest"),
        ("research_profiles", "research/env_overrides/*.json, webapp/tasks._phase2_stage1_overrides", "research run"),
        ("saas_tenant", "webapp/tenant_runtime.py", "one tenant task"),
        ("database", "app_state.ui_settings, users.trading_halted, users.live_execution_enabled", "user"),
        ("halt_file", ".user_trading_halt.json", "local install"),
        ("test_fixtures", "tests/conftest.py, monkeypatch.setenv, BacktestIntelligenceConfig.all_off", "test"),
        ("signal_edge_ledger", "signal_edge_ledger.json", "declaration only"),
        ("promotion_ledger", "scripts/promotion_ledger.jsonl", "approval record"),
    ]
    edges = [
        ("runtime_overlay", "process_env", "writes"),
        ("dashboard_profile", "process_env", "writes"),
        ("workbench_write", "dotenv", "writes"),
        ("workbench_write", "process_env", "reloads"),
        ("env_templates", "dotenv", "writes"),
        ("bootstrap", "process_env", "copies dotenv"),
        ("backtest_spec", "runtime_overlay", "supplies"),
        ("scan_catalog", "runtime_overlay", "supplies"),
        ("research_profiles", "runtime_overlay", "supplies"),
        ("saas_tenant", "dotenv", "materializes"),
        ("database", "saas_tenant", "USER_TRADING_HALTED"),
        ("database", "dashboard_profile", "records choice; not reapplied at startup"),
        ("test_fixtures", "process_env", "overrides"),
        ("test_fixtures", "intelligence_overlay", "pins all_off"),
        ("process_env", "intelligence_overlay", "from_env default"),
        ("process_env", "consumer_policy", "resolved mode"),
        ("dotenv", "consumer_policy", "fallback"),
        ("legacy_alias", "consumer_policy", "fallback"),
        ("config_default", "consumer_policy", "fallback"),
        ("halt_file", "consumer_policy", "pauses buys"),
        ("promotion_ledger", "workbench_write", "LIVE write gate"),
        ("signal_edge_ledger", "consumer_policy", "no runtime edge"),
    ]
    return {
        "precedence": list(PRECEDENCE),
        "nodes": [{"id": i, "location": loc, "scope": sc} for i, loc, sc in nodes],
        "edges": [{"from": a, "to": b, "relation": r} for a, b, r in edges],
    }


def _overlay_inventory(skill_dir: Path, resolver: Resolver) -> dict[str, Any]:
    profiles: dict[str, Any] = {}
    root = skill_dir / "research" / "env_overrides"
    if root.is_dir():
        for path in sorted(root.glob("*.json")):
            data = _read_json(path)
            if isinstance(data, dict):
                profiles[path.stem] = redact_mapping(data)
    templates = {name: redact_mapping(values) for name, values in _env_templates().items()}
    presets = {name: redact_mapping(values) for name, values in _preset_profiles().items()}
    intel = {
        name: resolver.getter_mode(SPEC_BY_KEY[key])
        for name, key in (
            ("meta_policy", "META_POLICY_MODE"),
            ("event_risk", "EVENT_RISK_MODE"),
            ("exit_manager", "EXIT_MANAGER_MODE"),
            ("exec_quality", "EXEC_QUALITY_MODE"),
        )
    }
    return {
        "research_profiles": profiles,
        "env_templates": templates,
        "dashboard_presets": presets,
        "dashboard_backtest_intelligence_overlay": intel,
        "clock_test_intelligence_overlay": {name: "off" for name in intel},
        "strategy_override_mode_keys": [
            "QUALITY_GATES_MODE",
            "FORENSIC_FILTER_MODE",
            "SIGNAL_UNIVERSE_MODE",
            "META_POLICY_MODE",
            "EVENT_RISK_MODE",
            "EXIT_MANAGER_MODE",
            "EXEC_QUALITY_MODE",
            "SCAN_VCP_GATE_MODE",
        ],
    }


def _example_drift(skill_dir: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for name in ("env.example", ".env.example"):
        values = read_env_file(skill_dir / name)
        for key, value in sorted(values.items()):
            if key in ALLOWLIST and value.strip() and redact_value(key, value) == REDACTED:
                out.append({"file": name, "key": key, "issue": "unparseable_value"})
    return out


def inspect_effective_config(
    skill_dir: Path | str | None = None,
    *,
    process_env: Mapping[str, str] | None = None,
    overlay: Mapping[str, str] | None = None,
    dashboard: Mapping[str, Any] | None = None,
    runtime_processes: Sequence[Mapping[str, Any]] | None = None,
    include_database: bool = True,
) -> dict[str, Any]:
    """Build the effective-configuration snapshot."""
    root = Path(skill_dir) if skill_dir is not None else SKILL_DIR
    proc = dict(os.environ if process_env is None else process_env)
    file_env = read_env_file(root / ".env")
    resolver = Resolver(file_env, proc, overlay)
    conflicts: list[dict[str, Any]] = []

    ledger_raw = _read_json(root / "signal_edge_ledger.json")
    ledger = ledger_raw if isinstance(ledger_raw, dict) else {}
    designation = str(ledger.get("plugin_live") or "")
    known = designation in LEDGER_DESIGNATIONS
    declared = LEDGER_DESIGNATIONS.get(designation, {})
    if not known:
        conflicts.append(
            _conflict(
                "ledger_designation_unknown",
                "critical",
                "authority",
                "signal_edge_ledger.json plugin_live is missing or unrecognized.",
                blocker=True,
            )
        )

    promo_path = root / "scripts" / "promotion_ledger.jsonl"
    promo_rows, promo_bad = _read_jsonl(promo_path)
    promo_ok = promo_bad == 0 and _verify_chain(promo_rows)
    if not promo_ok:
        conflicts.append(
            _conflict(
                "promotion_ledger_invalid",
                "critical",
                "authority",
                "scripts/promotion_ledger.jsonl failed chain verification; approvals ignored.",
                blocker=True,
            )
        )
    promotions: dict[str, dict[str, Any]] = {}
    if promo_ok:
        for row in promo_rows:
            key, _, value = str(row.get("target") or "").partition("=")
            if key in ALLOWLIST:
                seq = row.get("seq")
                promotions[key] = {
                    "seq": seq if isinstance(seq, int) else None,
                    "ts": _safe_ts(row.get("ts")),
                    "value": redact_value(key, value),
                }

    audit_rows, _ = _read_jsonl(root / "validation_artifacts" / "plugin_mode_audit" / "mode_writes.jsonl")
    audits: dict[str, dict[str, Any]] = {}
    for row in audit_rows:
        key = str(row.get("env_key") or "")
        if key in SPEC_BY_KEY:
            audits[key] = {"ts": _safe_ts(row.get("ts")), "to": redact_value(key, row.get("to"))}

    history = _env_history(root)
    env_mtime = _mtime(root / ".env")
    config_path = root / "config.py" if (root / "config.py").is_file() else SKILL_DIR / "config.py"
    config_mtime = _mtime(config_path)
    source_defaults = config_source_defaults(config_path)
    for key, default in source_defaults.items():
        spec = SPEC_BY_KEY.get(key)
        if spec is None:
            if key not in ALLOWLIST:
                conflicts.append(
                    _conflict(
                        f"uninspected_mode:{key}",
                        "high",
                        "coverage",
                        "config.py defines a mode this inspector does not cover.",
                        key=key,
                    )
                )
        elif spec.default != default:
            conflicts.append(
                _conflict(
                    f"inspector_default_drift:{key}",
                    "high",
                    "coverage",
                    "Inspector default differs from config.py.",
                    key=key,
                    blocker=True,
                )
            )

    user_id = (proc.get("WEB_LOCAL_USER_ID") or "local").strip() or "local"
    db: dict[str, Any] = read_database_state(root, user_id) if include_database else {"available": False}
    last_scan = db.get("last_scan") or {}
    scan_modes: dict[str, str] = last_scan.get("modes") or {}

    shadow_exec = resolver.boolean("PAPER_TRADING_ENABLED")[0] or resolver.boolean("EXECUTION_SHADOW_MODE")[0]
    kill = resolver.boolean("LIVE_TRADING_KILL_SWITCH")[0]
    user_halt = resolver.boolean("USER_TRADING_HALTED")[0] or _halt_file(root)
    orders_blocked = shadow_exec or kill or user_halt

    catalog = _workbench_catalog()
    dash_modes = dict((dashboard or {}).get("modes") or {})

    plugins: list[dict[str, Any]] = []
    for spec in MODE_SPECS:
        configured, source = resolver.configured_mode(spec)
        if source == "process_env" and str(file_env.get(spec.key, "")).strip().lower() == configured:
            origin = "dotenv_mirrored_in_process_env"
        else:
            origin = source
        effective, coercion = resolver.effective_mode(spec)
        getter_value = resolver.getter_mode(spec)
        file_raw = file_env.get(spec.key)
        proc_raw = proc.get(spec.key)
        file_val = redact_value(spec.key, file_raw)
        proc_val = redact_value(spec.key, proc_raw)
        raw_val, raw_src = resolver.raw(spec.key)
        if raw_val.strip() and raw_val.strip().lower() not in spec.allowed:
            conflicts.append(
                _conflict(
                    f"invalid_value:{spec.key}",
                    "high",
                    "invalid_value",
                    f"Unparseable value in {raw_src}; resolved to {configured}.",
                    key=spec.key,
                    blocker=spec.authority in TRADING_AUTHORITIES,
                )
            )
        if proc_val is not None and file_val is not None and proc_val != file_val:
            conflicts.append(
                _conflict(
                    f"process_overrides_dotenv:{spec.key}",
                    "high",
                    "configuration_drift",
                    f"process_env={proc_val} overrides .env={file_val}.",
                    key=spec.key,
                    blocker=spec.authority in TRADING_AUTHORITIES,
                )
            )
        elif proc_val is not None and file_val is None and proc_val != spec.default:
            conflicts.append(
                _conflict(
                    f"process_only_override:{spec.key}",
                    "medium",
                    "configuration_drift",
                    f"process_env={proc_val} with no .env entry (default {spec.default}).",
                    key=spec.key,
                    blocker=spec.authority in TRADING_AUTHORITIES,
                )
            )

        authority = _authority_now(spec, effective, resolver, orders_blocked)
        promo = promotions.get(spec.key)
        signed_live = bool(promo and promo["value"] in spec.live_values)
        ledger_mode = declared.get(spec.key, "not_declared_live" if known else "unknown")
        if ledger_mode == "live":
            basis = "ledger_declared"
        elif spec.authority not in TRADING_AUTHORITIES:
            basis = "non_trading"
        elif ledger_mode == "off":
            basis = "ledger_declared_off"
        elif signed_live and designation != "blocked":
            basis = "prior_signed_promotion"
        elif spec.key in DOCUMENTED_UNSIGNED:
            basis = "documented_without_signed_entry"
        else:
            basis = "unsigned"
        authorized = basis in {"ledger_declared", "prior_signed_promotion"}

        if authority["enforced"] and spec.authority in TRADING_AUTHORITIES:
            if basis == "prior_signed_promotion":
                conflicts.append(
                    _conflict(
                        f"label_scope:{spec.key}",
                        "info",
                        "incorrect_interpretation",
                        f"{effective} under prior signed promotion seq {promo['seq'] if promo else '?'}; "
                        f"outside the literal {designation} label.",
                        key=spec.key,
                    )
                )
            elif basis == "documented_without_signed_entry":
                conflicts.append(
                    _conflict(
                        f"unsigned_documented_live:{spec.key}",
                        "high",
                        "authority",
                        f"{effective} is documented ({DOCUMENTED_UNSIGNED[spec.key]}) but has no promotion_ledger entry.",
                        key=spec.key,
                        blocker=True,
                    )
                )
            elif basis == "ledger_declared_off":
                conflicts.append(
                    _conflict(
                        f"ledger_contradiction:{spec.key}",
                        "critical",
                        "execution_mode_mismatch",
                        f"Ledger declares off; runtime enforces {effective}.",
                        key=spec.key,
                        blocker=True,
                    )
                )
            elif basis == "unsigned":
                prior = f" Latest promotion_ledger entry is seq {promo['seq']} ({promo['value']})." if promo else ""
                conflicts.append(
                    _conflict(
                        f"unsigned_live:{spec.key}",
                        "critical",
                        "execution_mode_mismatch",
                        f"Runtime enforces {effective} without a signed live approval.{prior}",
                        key=spec.key,
                        blocker=True,
                    )
                )
        if ledger_mode == "live" and effective != "live":
            conflicts.append(
                _conflict(
                    f"ledger_live_not_active:{spec.key}",
                    "high",
                    "configuration_drift",
                    f"Ledger declares live; runtime is {effective}.",
                    key=spec.key,
                    blocker=True,
                )
            )
        if ledger_mode == "off" and effective not in {"off"} and not authority["enforced"]:
            conflicts.append(
                _conflict(
                    f"ledger_off_drift:{spec.key}",
                    "low",
                    "configuration_drift",
                    f"Ledger declares off; runtime is {effective}.",
                    key=spec.key,
                )
            )

        reg = catalog.get(spec.key)
        registered: dict[str, Any] = {"registered": reg is not None, "id": None, "mode": None, "basis": None}
        if reg is not None:
            seen = scan_modes.get(spec.key)
            registered = {
                "registered": True,
                "id": reg["id"],
                "mode": seen or getter_value,
                "basis": "last_scan_diagnostics" if seen else "config_getter",
                "getter_mode": getter_value,
            }
            if seen and seen != effective:
                conflicts.append(
                    _conflict(
                        f"stale_workbench:{spec.key}",
                        "medium",
                        "stale_presentation",
                        f"Workbench shows last-scan {seen}; runtime is {effective}.",
                        key=spec.key,
                    )
                )
        dash_mode = dash_modes.get(spec.key)
        if dash_mode is not None:
            dash_mode = redact_value(spec.key, dash_mode)
            registered["dashboard_mode"] = dash_mode
            if dash_mode != effective and dash_mode != getter_value:
                conflicts.append(
                    _conflict(
                        f"dashboard_mismatch:{spec.key}",
                        "medium",
                        "stale_presentation",
                        f"Dashboard scoreboard reports {dash_mode}; runtime is {effective}.",
                        key=spec.key,
                    )
                )

        plugins.append(
            {
                "plugin": spec.plugin_id,
                "env_key": spec.key,
                "ledger_declared_mode": ledger_mode,
                "runtime_effective_mode": effective,
                "configured_mode": configured,
                "getter_mode": getter_value,
                "coercion": coercion,
                "registered_plugin_mode": registered,
                "research_only_eligibility": _research_eligibility(spec, authorized),
                "execution_authority": authority,
                "authorization_basis": basis,
                "promotion_ledger": promo,
                "source": source,
                "origin": origin,
                "sources": {"process_env": proc_val, "dotenv": file_val, "config_default": spec.default},
                "override_precedence": list(PRECEDENCE),
                "scope": spec.scope,
                "last_modified": _last_modified(
                    spec.key,
                    "dotenv" if origin == "dotenv_mirrored_in_process_env" else source,
                    file_raw,
                    history,
                    audits.get(spec.key),
                    env_mtime,
                    config_mtime,
                ),
                "runtime_consumers": list(spec.consumers),
                "note": spec.note or None,
            }
        )

    settings: dict[str, dict[str, Any]] = {}
    for key in ENUM_SETTINGS:
        value, source = resolver.enum(key)
        settings[key] = {"value": value, "source": source}
    for key in BOOL_SETTINGS:
        flag, source = resolver.boolean(key)
        settings[key] = {"value": flag, "source": source}
    for key in NUMBER_SETTINGS:
        num, source = resolver.number(key)
        settings[key] = {"value": num, "source": source}
    for key, expected in LEDGER_SETTINGS.get(designation, {}).items():
        actual = settings[key]["value"]
        if actual != expected:
            conflicts.append(
                _conflict(
                    f"ledger_setting:{key}",
                    "critical",
                    "execution_mode_mismatch",
                    f"Ledger expects {expected}; runtime is {actual}.",
                    key=key,
                    blocker=True,
                )
            )
    for key in ("MULTI_SLEEVE_S1_LIVE", "STRATEGY_PEAD_PRIMARY_ALLOW_LIVE", "SCAN_ALLOW_BEAR_REGIME"):
        if settings[key]["value"]:
            conflicts.append(
                _conflict(
                    f"authority_flag:{key}",
                    "critical",
                    "execution_mode_mismatch",
                    f"{key} is enabled.",
                    key=key,
                    blocker=True,
                )
            )
    if not settings["RISK_FAIL_CLOSED_ON_DATA_OUTAGE"]["value"]:
        conflicts.append(
            _conflict(
                "fail_open_risk",
                "critical",
                "authority",
                "RISK_FAIL_CLOSED_ON_DATA_OUTAGE is false.",
                key="RISK_FAIL_CLOSED_ON_DATA_OUTAGE",
                blocker=True,
            )
        )
    if settings["SEC_SCORE_HINT_ENABLED"]["value"] and not settings["SEC_SHADOW_MODE"]["value"]:
        conflicts.append(
            _conflict(
                "sec_hint_live",
                "high",
                "authority",
                "SEC score hints alter ranking.",
                key="SEC_SHADOW_MODE",
                blocker=True,
            )
        )

    entry_mode = resolver.configured_mode(SPEC_BY_KEY["ENTRY_TIMING_SHADOW_MODE"])[0]
    if entry_mode == "off":
        entry_profile = "off"
    elif settings["ENTRY_SHADOW_DISABLE_SMA50_FILTERS"]["value"]:
        entry_profile = f"breakout_buffer_only_{settings['ENTRY_SHADOW_MIN_BREAKOUT_BUFFER_PCT']['value']:.3f}"
    else:
        entry_profile = "default_sma50_and_buffer"

    ui = db.get("ui_settings")
    if ui:
        preset = _preset_profiles().get(ui["profile"], {})
        diffs = {}
        for key, value in preset.items():
            if key in SPEC_BY_KEY:
                actual = resolver.configured_mode(SPEC_BY_KEY[key])[0]
            elif key in ENUM_SETTINGS:
                actual = resolver.enum(key)[0]
            else:
                continue
            if actual != value:
                diffs[key] = {"preset": value, "runtime": actual}
        ui["differs_from_runtime"] = diffs
        if diffs:
            conflicts.append(
                _conflict(
                    "saved_profile_not_applied",
                    "low",
                    "stale_presentation",
                    f"Saved dashboard profile '{ui['profile']}' differs from runtime for "
                    f"{', '.join(sorted(diffs))}; profiles apply only when re-saved.",
                )
            )

    running = (db.get("backtests") or {}).get("running_overrides") or []
    conflicts.append(
        _conflict(
            "shared_process_overlay",
            "high",
            "isolation_risk",
            "Dashboard backtests and scans apply env overrides to process-global os.environ in the same process "
            "that approves live trades." + (f" {len(running)} running backtest(s) observed." if running else ""),
            blocker=bool(running),
        )
    )

    processes_out: list[dict[str, Any]] = []
    for item in runtime_processes or []:
        role = str(item.get("role") or "process")
        role = role if _ID_RE.match(role) else "process"
        env = {k: str(v) for k, v in dict(item.get("env") or {}).items() if k in ALLOWLIST}
        other = Resolver(file_env, env)
        modes: dict[str, str] = {}
        for spec in MODE_SPECS:
            mode, _ = other.effective_mode(spec)
            modes[spec.key] = mode
            mine = resolver.effective_mode(spec)[0]
            if mode != mine:
                conflicts.append(
                    _conflict(
                        f"runtime_process_drift:{role}:{spec.key}",
                        "critical",
                        "configuration_drift",
                        f"{role} resolves {mode}; inspector resolves {mine}.",
                        key=spec.key,
                        blocker=True,
                    )
                )
        pid = item.get("pid")
        processes_out.append(
            {
                "role": role,
                "pid": pid if isinstance(pid, int) else None,
                "started_at": _safe_ts(item.get("started_at")),
                "modes": modes,
            }
        )

    for drift in _example_drift(root):
        conflicts.append(
            _conflict(
                f"example_unparseable:{drift['file']}:{drift['key']}",
                "low",
                "template_drift",
                f"{drift['file']} has a value config.py cannot parse.",
                key=drift["key"],
            )
        )

    enforced = [p["env_key"] for p in plugins if p["execution_authority"]["enforced"]]
    trading_live = [
        p["env_key"]
        for p in plugins
        if p["execution_authority"]["enforced"] and p["execution_authority"]["live_capability"] in TRADING_AUTHORITIES
    ]
    blockers = [c["id"] for c in conflicts if c["release_blocker"]]
    classes = {c["class"] for c in conflicts if c["release_blocker"]}
    if "execution_mode_mismatch" in classes:
        primary = "execution_mode_mismatch"
    elif "configuration_drift" in classes:
        primary = "configuration_drift"
    elif "authority" in classes:
        primary = "unresolved_authority"
    elif any(c["class"] == "incorrect_interpretation" for c in conflicts):
        primary = "incorrect_interpretation"
    elif any(c["class"] == "stale_presentation" for c in conflicts):
        primary = "stale_presentation"
    else:
        primary = "consistent"

    dash_out = None
    if dashboard is not None:
        dash_out = {
            "status": str(dashboard.get("status") or "unknown")
            if _ID_RE.match(str(dashboard.get("status") or "unknown"))
            else "unknown",
            "scan_at": _safe_ts(dashboard.get("scan_at")),
            "restart_required": bool(dashboard.get("restart_required", False)),
            "mode_count": len(dash_modes),
        }
        if dash_out["status"] != "ok":
            conflicts.append(
                _conflict(
                    "dashboard_probe_unavailable",
                    "low",
                    "coverage",
                    f"Dashboard scoreboard was not read ({dash_out['status']}).",
                )
            )
        if dash_out["restart_required"]:
            conflicts.append(
                _conflict(
                    "dashboard_restart_required",
                    "high",
                    "configuration_drift",
                    "Dashboard reports a plugin mode write that did not verify.",
                    blocker=True,
                )
            )
            blockers.append("dashboard_restart_required")
            if primary in {"consistent", "incorrect_interpretation", "stale_presentation"}:
                primary = "configuration_drift"

    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "read_only": True,
        "verdict": {
            "primary_class": primary,
            "release_blocked": bool(blockers),
            "release_blockers": blockers,
            "critical_warning": bool(blockers),
            "enforced_modes": enforced,
            "trading_enforced_modes": trading_live,
        },
        "ledger": {
            "plugin_live": designation if known else ("unrecognized" if designation else None),
            "updated": _safe_ts(ledger.get("updated")),
            "runtime_enforced": False,
            "promotion_ledger_chain_ok": promo_ok,
            "promotion_ledger_entries": len(promo_rows),
        },
        "capital_authority": {
            "execution_shadow": shadow_exec,
            "kill_switch": kill,
            "user_halted": user_halt,
            "live_orders_possible": not orders_blocked,
            "order_confirmation": "typed_ticker + confirm_live (unless automation_opt_in)",
            "data_quality_exec_policy": settings["DATA_QUALITY_EXEC_POLICY"]["value"],
        },
        "entry_timing_profile": entry_profile,
        "plugins": plugins,
        "settings": settings,
        "conflicts": conflicts,
        "resolution_graph": _resolution_graph(),
        "overlays": _overlay_inventory(root, resolver),
        "applied_overlay": redact_mapping(overlay or {}),
        "strategy_manifest": _strategy_manifest(),
        "database": db,
        "dashboard": dash_out,
        "runtime_processes": processes_out,
        "redaction": {
            "policy": "allowlist",
            "allowlisted_keys": len(ALLOWLIST),
            "dotenv_keys_redacted": sum(1 for k in file_env if k not in ALLOWLIST),
            "process_keys_redacted": sum(1 for k in proc if k not in ALLOWLIST),
        },
    }
