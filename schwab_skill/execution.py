"""
Risk guardrails and order execution using ONLY the Account Session.

All orders pass through the Guardrail Wrapper and regime gate. On block: return
error string and send warning via notifier. On BUY: send one TRIGGER bracket
whose child is the protective stop, so the stop is in the same Schwab order as
the entry. Later stop changes replace that working order. A timeout or HTTP 5xx
locks the symbol until the operator resolves it. On fill: success alert.
Includes sector filter and regime gate (SPY > 200 SMA).
"""

from __future__ import annotations

import json
import logging
import math
import threading
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import requests

from circuit_breaker import maybe_trip_breaker, schwab_circuit
from core.order_ambiguity import (
    AMBIGUOUS_ORDER_ID,
    AmbiguityLocked,
    AmbiguityStoreError,
    begin_intent,
    finish_known,
    get_lock,
    mark_unknown,
    take_lock,
    unknown_outcome_message,
)
from core.protective_orders import (
    build_entry_bracket,
    child_stop_order_id,
    round_price,
    shift_trigger_limit,
    trailing_stop_order,
)
from execution_persistence import (
    _load_exit_manager_state,
    _record_execution_metric,
    _save_exit_manager_state,
    get_execution_safety_summary,  # noqa: F401
)
from market_data import extract_schwab_last_price, get_current_quote
from notifier import send_alert
from schwab_auth import DualSchwabAuth

SCHWAB_BASE = "https://api.schwabapi.com"
SKILL_DIR = Path(__file__).resolve().parent

LOG = logging.getLogger(__name__)

_DEFAULT_MAX_TOTAL = 500_000.0
_DEFAULT_MAX_POSITION = 50_000.0
_DEFAULT_MAX_TRADES = 20
_EXIT_MANAGER_LOCK = threading.Lock()


def _exit_position_key(ticker: str, entry_order_id: str) -> str:
    return f"{ticker.upper()}:{entry_order_id}"


def _load_guardrail_config(skill_dir: Path) -> tuple[float, float, int]:
    """Load guardrail limits from .env. Defaults scale for larger accounts."""
    env_path = skill_dir / ".env"
    vals = {}
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                k, _, v = line.partition("=")
                vals[k.strip()] = v.strip().strip('"\'')
    max_total = float(vals.get("MAX_TOTAL_ACCOUNT_VALUE", _DEFAULT_MAX_TOTAL))
    max_pos = float(vals.get("MAX_POSITION_PER_TICKER", _DEFAULT_MAX_POSITION))
    max_trades = int(vals.get("MAX_TRADES_PER_DAY", _DEFAULT_MAX_TRADES))
    return max_total, max_pos, max_trades


def get_position_size_usd(
    ticker: str | None = None,
    price: float | None = None,
    skill_dir: Path | str | None = None,
) -> int:
    """
    Dollar amount per position for signal-based trades.
    When VOLATILITY_SIZING_ENABLED=true and ticker/price provided, sizes by ATR
    so risk per trade is consistent (target VOLATILITY_ATR_MULT ATRs).
    Otherwise uses POSITION_SIZE_USD (default 500).
    """
    skill_dir = Path(skill_dir or SKILL_DIR)
    try:
        from config import (
            get_volatility_atr_mult,
            get_volatility_base_usd,
            get_volatility_sizing_enabled,
        )
    except ImportError:
        pass
    else:
        if get_volatility_sizing_enabled(skill_dir) and ticker and price and price > 0:
            base_usd = get_volatility_base_usd(skill_dir)
            atr_mult = get_volatility_atr_mult(skill_dir)
            try:
                from market_data import get_daily_history
                from schwab_auth import DualSchwabAuth
                from stage_analysis import add_indicators
                auth = DualSchwabAuth(skill_dir=skill_dir)
                df = get_daily_history(ticker, days=50, auth=auth, skill_dir=skill_dir)
                if not df.empty and len(df) >= 14:
                    df = add_indicators(df)
                    atr = float(df["atr_14"].iloc[-1]) if "atr_14" in df.columns else 0
                    if atr and atr > 0:
                        risk_per_share = atr * atr_mult
                        shares = base_usd / risk_per_share
                        position_usd = shares * price
                        return max(100, int(position_usd))
            except Exception as exc:
                LOG.debug("Volatility sizing failed for %s: %s", ticker, exc)
    env_path = skill_dir / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            if line.strip().startswith("POSITION_SIZE_USD="):
                val = line.split("=", 1)[1].strip().strip('"\'')
                try:
                    return max(1, int(float(val)))
                except (ValueError, TypeError):
                    pass
    return 500


def _env_bool(key: str, default: bool = True) -> bool:
    from config import _get_bool
    return _get_bool(key, default)


def _get_headers(access_token: str, for_get: bool = False) -> dict:
    h = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
    }
    if not for_get:
        h["Content-Type"] = "application/json"
    return h


def _load_trade_log(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        with open(path) as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_trade_log(path: Path, entries: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(entries, f, indent=2)


class GuardrailWrapper:
    """
    Enforces: max account value, max per ticker, max trades/day (configurable via .env).
    Uses Account Session for orders/balances, Market Session for quotes.
    Requests positions for accurate per-ticker limits.
    """

    def __init__(self, auth: DualSchwabAuth, skill_dir: Path | str | None = None):
        self.auth = auth
        self.skill_dir = Path(skill_dir or SKILL_DIR)
        self._trade_log_path = self.skill_dir / "guardrail_trades.json"
        self._lock = threading.Lock()
        self._max_total, self._max_pos, self._max_trades = _load_guardrail_config(self.skill_dir)

    def _get_accounts(self, access_token: str) -> list[dict]:
        if not schwab_circuit.connection_stable:
            raise RuntimeError("Schwab connection unstable (circuit breaker)")
        url = f"{SCHWAB_BASE}/trader/v1/accounts"
        try:
            resp = requests.get(
                url,
                headers=_get_headers(access_token, for_get=True),
                params={"fields": "positions"},
                timeout=30,
            )
        except Exception as e:
            maybe_trip_breaker(e, schwab_circuit)
            raise
        if resp.status_code == 401 and self.auth.account_session.force_refresh():
            access_token = self.auth.get_account_token()
            try:
                resp = requests.get(
                    url,
                    headers=_get_headers(access_token, for_get=True),
                    params={"fields": "positions"},
                    timeout=30,
                )
            except Exception as e:
                maybe_trip_breaker(e, schwab_circuit)
                raise
        resp.raise_for_status()
        data = resp.json()
        return data if isinstance(data, list) else []

    def _get_account_balances(self, access_token: str) -> tuple[float, dict[str, float]]:
        accounts = self._get_accounts(access_token)
        total = 0.0
        positions: dict[str, float] = {}
        for acc in accounts:
            sec = acc.get("securitiesAccount", acc)
            equity = float(sec.get("currentBalances", {}).get("equity", 0) or 0)
            cash = float(sec.get("currentBalances", {}).get("cashBalance", 0) or 0)
            total += equity if equity else cash
            for pos in sec.get("positions", []):
                sym = pos.get("instrument", {}).get("symbol", "")
                if sym:
                    mv = float(pos.get("marketValue", 0) or 0)
                    positions[sym] = positions.get(sym, 0) + mv
        return total, positions

    def _trades_today(self) -> int:
        today = date.today().isoformat()
        return sum(1 for e in _load_trade_log(self._trade_log_path) if e.get("date") == today)

    def _record_trade(self, ticker: str, order_id: str | None = None) -> None:
        with self._lock:
            log = _load_trade_log(self._trade_log_path)
            log.append({
                "date": date.today().isoformat(),
                "ticker": ticker,
                "order_id": order_id,
                "ts": datetime.now(timezone.utc).isoformat(),
            })
            _save_trade_log(self._trade_log_path, log)

    def _get_quote_price(self, ticker: str) -> float | None:
        q = get_current_quote(ticker, auth=self.auth, skill_dir=self.skill_dir)
        p = extract_schwab_last_price(q) if isinstance(q, dict) else None
        if p is not None and p > 0:
            return p
        # Fallback: yfinance when Schwab quote fails (e.g. DTE, rate limits)
        try:
            import yfinance as yf

            from _io_utils import yfinance_call

            with yfinance_call():
                t = yf.Ticker(ticker.upper())
                fi = getattr(t, "fast_info", None)
                last = None
                if fi is not None:
                    last = getattr(fi, "lastPrice", None) or getattr(fi, "last_price", None)
                    if last is None and isinstance(fi, dict):
                        last = fi.get("lastPrice") or fi.get("last_price")
            if last is not None and float(last) > 0:
                return float(last)
        except Exception as exc:
            LOG.debug("yfinance guardrail quote fallback failed for %s: %s", ticker, exc)
        return None

    def _order_instruction(self, order: dict) -> str:
        legs = order.get("orderLegCollection", [])
        if legs:
            return (legs[0].get("instruction") or "").upper()
        return ""

    def _increases_position(self, order: dict) -> bool:
        inc = ("BUY", "SELL_SHORT", "BUY_TO_OPEN", "SELL_TO_OPEN")
        inst = self._order_instruction(order)
        if inst:
            return inst in inc
        return True

    def _reduces_position(self, order: dict) -> bool:
        dec = ("SELL", "BUY_TO_CLOSE", "BUY_TO_COVER", "SELL_TO_CLOSE")
        inst = self._order_instruction(order)
        return bool(inst and inst in dec)

    def _check_guardrails(
        self,
        ticker: str,
        quantity: int | float,
        order: dict,
        order_value_usd: float | None = None,
    ) -> str | None:
        if order and self._reduces_position(order):
            _record_execution_metric(self.skill_dir, "guardrail_exit_allowed")
            return None

        dq_err = self._check_data_quality_guard(order, ticker)
        if dq_err:
            return dq_err

        access_token = self.auth.get_account_token()
        if self._trades_today() >= self._max_trades:
            _record_execution_metric(self.skill_dir, "guardrail_block_max_trades")
            return f"GUARDRAIL: Maximum daily trades ({self._max_trades}) exceeded. Blocking trade request."
        total, positions = self._get_account_balances(access_token)
        if total > self._max_total:
            _record_execution_metric(self.skill_dir, "guardrail_block_max_total")
            return f"GUARDRAIL: Total account value ${total:,.2f} exceeds maximum ${self._max_total:,.2f}. Blocking trade request."
        if order_value_usd is None:
            price = self._get_quote_price(ticker)
            if price is None or price <= 0:
                _record_execution_metric(self.skill_dir, "guardrail_block_price_unavailable")
                return f"GUARDRAIL: Could not resolve price for {ticker}. Blocking trade request."
            order_value_usd = abs(float(quantity)) * price
        else:
            order_value_usd = abs(float(order_value_usd))
        existing = positions.get(ticker.upper(), 0.0)
        new_val = existing + order_value_usd
        if new_val > self._max_pos:
            _record_execution_metric(self.skill_dir, "guardrail_block_max_position")
            return f"GUARDRAIL: Position size for {ticker} would be ${new_val:,.2f}, exceeding maximum ${self._max_pos:,.2f} per ticker. Blocking trade request."
        sec_err = self._check_sector_concentration(
            ticker, order_value_usd, total, positions
        )
        if sec_err:
            return sec_err
        return None

    def _check_sector_concentration(
        self,
        ticker: str,
        order_value_usd: float,
        total_equity: float,
        positions: dict[str, float],
    ) -> str | None:
        try:
            from config import get_max_sector_account_fraction

            max_frac = float(get_max_sector_account_fraction(self.skill_dir))
        except Exception:
            max_frac = 0.0
        if max_frac <= 0 or total_equity <= 0:
            return None
        try:
            from sector_strength import get_ticker_sector_etf
        except ImportError:
            return None
        target_etf = get_ticker_sector_etf(ticker, skill_dir=self.skill_dir)
        if not target_etf:
            return None
        sector_totals: dict[str, float] = {}
        for sym, mv in positions.items():
            etf = get_ticker_sector_etf(sym, skill_dir=self.skill_dir)
            key = etf or "UNKNOWN"
            sector_totals[key] = sector_totals.get(key, 0.0) + float(mv or 0)
        current = sector_totals.get(target_etf, 0.0)
        projected = current + float(order_value_usd)
        frac = projected / total_equity
        if frac > max_frac:
            _record_execution_metric(
                self.skill_dir,
                "guardrail_block_sector_concentration",
                reason=target_etf,
            )
            return (
                f"GUARDRAIL: Sector {target_etf} would be {frac:.1%} of account "
                f"(limit {max_frac:.1%}) after this order. Blocking new risk."
            )
        return None

    def _check_data_quality_guard(self, order: dict, ticker: str) -> str | None:
        """
        Degraded-mode policy at the guardrail boundary: optional block/warn for
        risk-increasing orders when market data quality is not ok.
        """
        try:
            from config import get_data_quality_exec_policy

            policy = get_data_quality_exec_policy(self.skill_dir)
        except Exception:
            policy = "off"
        if policy == "off":
            return None
        if not order or not self._increases_position(order):
            return None
        try:
            from data_health import assess_symbol_data_health

            snap = assess_symbol_data_health(ticker, self.auth, self.skill_dir)
        except Exception as e:
            if policy == "block_risk_increasing":
                _record_execution_metric(
                    self.skill_dir, "guardrail_block_data_health_error", reason=str(e)
                )
                return (
                    "GUARDRAIL: Data quality assessment failed "
                    f"({e}). Blocking risk-increasing order."
                )
            return None
        status = str(snap.get("data_quality") or "ok")
        if status == "ok":
            return None
        reasons = snap.get("reasons") or []
        rtxt = "; ".join(str(x) for x in reasons[:4])
        if policy == "warn":
            _record_execution_metric(self.skill_dir, "data_quality_warn", reason=f"{status}:{rtxt}")
            logging.getLogger(__name__).warning(
                "Data quality %s for %s: %s", status, ticker, rtxt
            )
            return None
        if policy == "block_risk_increasing":
            _record_execution_metric(self.skill_dir, "guardrail_block_data_quality", reason=status)
            msg = (
                f"GUARDRAIL: Data quality is '{status}' ({rtxt}). "
                "Blocking new risk-increasing order "
                "(DATA_QUALITY_EXEC_POLICY=block_risk_increasing)."
            )
            return msg
        return None


def _equity_order_payload(
    ticker: str,
    qty: int,
    side: str,
    order_type: str,
    limit_price: float | None = None,
) -> dict[str, Any]:
    leg = {
        "instruction": side,
        "quantity": qty,
        "instrument": {"symbol": ticker.upper(), "assetType": "EQUITY"},
    }
    payload: dict[str, Any] = {
        "orderStrategyType": "SINGLE",
        "session": "NORMAL",
        "duration": "DAY",
        "orderType": order_type,
        "orderLegCollection": [leg],
    }
    if order_type == "LIMIT" and limit_price is not None:
        payload["price"] = float(limit_price)
    return payload


def _initial_stop_payload_for_entry(
    ticker: str,
    qty: int,
    exec_price: float | None,
    skill_dir: Path | str | None = None,
    stop_pct: float | None = None,
) -> tuple[dict[str, Any], str]:
    """Return initial protective stop payload and kind (``hard_grace`` | ``trailing``)."""
    if stop_pct is None:
        stop_pct = _compute_adaptive_stop_pct(ticker, exec_price, skill_dir=skill_dir)
    min_grace = 0
    try:
        from config import get_exit_min_hold_days_before_trail

        min_grace = max(0, int(get_exit_min_hold_days_before_trail(Path(skill_dir or SKILL_DIR))))
    except Exception:
        min_grace = 0
    if min_grace > 0 and exec_price is not None and exec_price > 0:
        return (
            _hard_stop_payload(
                ticker,
                qty,
                stop_price=float(exec_price) * (1.0 - float(stop_pct)),
                skill_dir=skill_dir,
            ),
            "hard_grace",
        )
    return _trailing_stop_payload(
        ticker, qty, exec_price, skill_dir=skill_dir, stop_pct=stop_pct
    ), "trailing"


def _trailing_stop_payload(
    ticker: str,
    qty: int,
    exec_price: float | None,
    skill_dir: Path | str | None = None,
    stop_pct: float | None = None,
) -> dict[str, Any]:
    if stop_pct is None:
        stop_pct = _compute_adaptive_stop_pct(ticker, exec_price, skill_dir=skill_dir)
    try:
        from config import get_stop_order_duration
        duration = get_stop_order_duration(Path(skill_dir or SKILL_DIR))
    except Exception:
        duration = "GOOD_TILL_CANCEL"
    if exec_price is not None and exec_price > 0:
        link_type, offset = "VALUE", round_price(float(exec_price) * float(stop_pct))
    else:
        link_type, offset = "PERCENT", round(float(stop_pct) * 100.0, 2)
    return trailing_stop_order(
        ticker,
        qty,
        offset=float(offset),
        link_type=link_type,
        basis="LAST",
        duration=duration,
    )


def _hard_stop_payload(
    ticker: str,
    qty: int,
    stop_price: float,
    skill_dir: Path | str | None = None,
) -> dict[str, Any]:
    try:
        from config import get_stop_order_duration

        duration = get_stop_order_duration(Path(skill_dir or SKILL_DIR))
    except Exception:
        duration = "GOOD_TILL_CANCEL"
    return {
        "orderStrategyType": "SINGLE",
        "session": "NORMAL",
        "duration": duration,
        "orderType": "STOP",
        "stopPrice": round_price(float(stop_price)),
        "orderLegCollection": [
            {
                "instruction": "SELL",
                "quantity": qty,
                "instrument": {"symbol": ticker.upper(), "assetType": "EQUITY"},
            }
        ],
    }


def _get_exit_manager_settings(skill_dir: Path) -> dict[str, Any]:
    mode = "off"
    partial_r = 1.5
    partial_fraction = 0.5
    breakeven_after_partial = True
    max_hold_days = 40
    min_hold_days_before_trail = 15
    try:
        from config import (
            get_exit_breakeven_after_partial,
            get_exit_manager_mode,
            get_exit_max_hold_days,
            get_exit_min_hold_days_before_trail,
            get_exit_partial_tp_fraction,
            get_exit_partial_tp_r_mult,
        )

        mode = str(get_exit_manager_mode(skill_dir) or "off").strip().lower()
        partial_r = float(get_exit_partial_tp_r_mult(skill_dir))
        partial_fraction = float(get_exit_partial_tp_fraction(skill_dir))
        breakeven_after_partial = bool(get_exit_breakeven_after_partial(skill_dir))
        max_hold_days = int(get_exit_max_hold_days(skill_dir))
        min_hold_days_before_trail = int(get_exit_min_hold_days_before_trail(skill_dir))
    except Exception as exc:
        LOG.debug("Exit manager settings load failed; using defaults: %s", exc)
    return {
        "mode": mode,
        "partial_r_mult": max(0.1, partial_r),
        "partial_fraction": max(0.05, min(0.95, partial_fraction)),
        "breakeven_after_partial": breakeven_after_partial,
        "max_hold_days": max(1, max_hold_days),
        "min_hold_days_before_trail": max(0, min_hold_days_before_trail),
    }


def register_exit_manager_entry(
    *,
    skill_dir: Path | str | None,
    ticker: str,
    entry_order_id: str,
    qty: int,
    entry_price: float | None,
    stop_order_id: str | None = None,
    stop_pct: float | None = None,
) -> None:
    skill_dir_p = Path(skill_dir or SKILL_DIR)
    settings = _get_exit_manager_settings(skill_dir_p)
    if settings["mode"] == "off":
        return
    if entry_price is None or entry_price <= 0:
        return
    key = _exit_position_key(ticker, entry_order_id)
    with _EXIT_MANAGER_LOCK:
        state = _load_exit_manager_state(skill_dir_p)
        positions = state.setdefault("positions", {})
        links = state.setdefault("order_links", {})
        pending_meta = (state.setdefault("pending_entry_meta", {}) or {}).get(entry_order_id, {})
        staged_stop_order_id = pending_meta.get("stop_order_id")
        staged_stop_pct = _safe_float(pending_meta.get("stop_pct"))
        staged_stop_grace = pending_meta.get("stop_grace_active")
        existing = positions.get(key) or {}
        if existing.get("status") == "closed":
            return
        now = datetime.now(timezone.utc).isoformat()
        pos = {
            "position_key": key,
            "ticker": ticker.upper(),
            "entry_order_id": entry_order_id,
            "entry_qty": int(qty),
            "remaining_qty": int(existing.get("remaining_qty") or qty),
            "entry_price": float(entry_price),
            "entry_date": existing.get("entry_date") or date.today().isoformat(),
            "created_at": existing.get("created_at") or now,
            "updated_at": now,
            "status": existing.get("status") or "active",
            "stop_order_id": stop_order_id or staged_stop_order_id or existing.get("stop_order_id"),
            "stop_attached": bool(
                existing.get("stop_attached")
                or pending_meta.get("stop_attached")
                or stop_order_id
                or staged_stop_order_id
            ),
            "stop_pct": (
                float(stop_pct)
                if stop_pct and stop_pct > 0
                else float(staged_stop_pct if staged_stop_pct and staged_stop_pct > 0 else (existing.get("stop_pct") or 0.07))
            ),
            "partial_tp_done": bool(existing.get("partial_tp_done")),
            "partial_tp_order_id": existing.get("partial_tp_order_id"),
            "pending_breakeven_move": bool(existing.get("pending_breakeven_move")),
            "breakeven_done": bool(existing.get("breakeven_done")),
            "breakeven_stop_order_id": existing.get("breakeven_stop_order_id"),
            "time_stop_done": bool(existing.get("time_stop_done")),
            "time_stop_order_id": existing.get("time_stop_order_id"),
            "shadow_partial_recorded": bool(existing.get("shadow_partial_recorded")),
            "shadow_breakeven_recorded": bool(existing.get("shadow_breakeven_recorded")),
            "shadow_time_stop_recorded": bool(existing.get("shadow_time_stop_recorded")),
            "stop_grace_active": bool(existing.get("stop_grace_active") or staged_stop_grace),
            "trailing_stop_armed": bool(existing.get("trailing_stop_armed")),
            "shadow_trailing_armed_recorded": bool(existing.get("shadow_trailing_armed_recorded")),
        }
        positions[key] = pos
        links[entry_order_id] = {"position_key": key, "action": "entry"}
        if stop_order_id:
            links[stop_order_id] = {"position_key": key, "action": "initial_stop"}
        state.setdefault("pending_entry_meta", {}).pop(entry_order_id, None)
        _save_exit_manager_state(skill_dir_p, state)
    _record_execution_metric(skill_dir_p, "exit_manager_entry_registered")


def stage_exit_manager_entry_meta(
    *,
    skill_dir: Path | str | None,
    entry_order_id: str,
    ticker: str,
    stop_order_id: str | None,
    stop_pct: float | None,
    stop_grace_active: bool | None = None,
    stop_attached: bool | None = None,
) -> None:
    skill_dir_p = Path(skill_dir or SKILL_DIR)
    settings = _get_exit_manager_settings(skill_dir_p)
    if settings["mode"] == "off":
        return
    with _EXIT_MANAGER_LOCK:
        state = _load_exit_manager_state(skill_dir_p)
        pending = state.setdefault("pending_entry_meta", {})
        existing = pending.get(entry_order_id) or {}
        pending[entry_order_id] = {
            "ticker": ticker.upper(),
            "stop_order_id": stop_order_id or existing.get("stop_order_id"),
            "stop_pct": float(stop_pct) if stop_pct and stop_pct > 0 else existing.get("stop_pct"),
            "stop_grace_active": (
                bool(stop_grace_active)
                if stop_grace_active is not None
                else existing.get("stop_grace_active")
            ),
            "stop_attached": (
                bool(stop_attached)
                if stop_attached is not None
                else bool(existing.get("stop_attached") or stop_order_id or existing.get("stop_order_id"))
            ),
        }
        state["pending_entry_meta"] = pending
        _save_exit_manager_state(skill_dir_p, state)


def on_exit_manager_sell_fill(
    *,
    skill_dir: Path | str | None,
    ticker: str,
    order_id: str,
    qty: int,
) -> None:
    skill_dir_p = Path(skill_dir or SKILL_DIR)
    settings = _get_exit_manager_settings(skill_dir_p)
    if settings["mode"] == "off":
        return
    with _EXIT_MANAGER_LOCK:
        state = _load_exit_manager_state(skill_dir_p)
        positions = state.setdefault("positions", {})
        links = state.setdefault("order_links", {})
        link = links.get(order_id)
        position_key = link.get("position_key") if isinstance(link, dict) else None
        pos = positions.get(position_key) if position_key else None
        if not pos:
            for key, item in positions.items():
                if item.get("ticker") == ticker.upper() and item.get("status") == "active":
                    position_key = key
                    pos = item
                    break
        if not pos:
            return
        action = (link or {}).get("action") if isinstance(link, dict) else "sell_fill"
        remaining = max(0, int(pos.get("remaining_qty") or 0) - max(0, int(qty)))
        pos["remaining_qty"] = remaining
        pos["updated_at"] = datetime.now(timezone.utc).isoformat()
        if action == "partial_tp":
            pos["partial_tp_done"] = True
            if settings["breakeven_after_partial"]:
                pos["pending_breakeven_move"] = True
        if action == "time_stop":
            pos["time_stop_done"] = True
        if remaining <= 0:
            pos["status"] = "closed"
            pos["closed_at"] = datetime.now(timezone.utc).isoformat()
            try:
                from core.debate_committee import attach_committee_sample_to_position

                attach_committee_sample_to_position(pos, skill_dir_p)
            except Exception as exc:
                LOG.debug("Committee sample join skipped for %s: %s", pos.get("ticker"), exc)
        positions[position_key] = pos
        _save_exit_manager_state(skill_dir_p, state)
    _record_execution_metric(skill_dir_p, "exit_manager_sell_fill_processed", reason=action or "sell_fill")


class _BrokerSubmit:
    """Result of one order request that was not retried."""

    def __init__(
        self,
        response: requests.Response | None,
        error: str | None,
        unknown: bool,
        order_id: str | None,
    ):
        self.response = response
        self.error = error
        self.unknown = unknown
        self.order_id = order_id


def _order_id_from_response(resp: requests.Response | None) -> str | None:
    if resp is None:
        return None
    headers = getattr(resp, "headers", {}) or {}
    location = headers.get("Location") or headers.get("location") or ""
    part = str(location).rstrip("/").split("/")[-1]
    return part or None


def _force_unknown_lock(
    skill_dir: Path,
    ticker: str,
    action: str,
    reason: str,
    *,
    position_key: str | None = None,
) -> None:
    try:
        if get_lock(skill_dir, ticker):
            return
        intent_id = begin_intent(skill_dir, ticker, action, position_key=position_key)
        mark_unknown(skill_dir, ticker, intent_id, reason)
    except (AmbiguityLocked, AmbiguityStoreError) as exc:
        LOG.warning("Could not lock %s after an unclear order result: %s", ticker, exc)


def _lock_message(skill_dir: Path, ticker: str) -> str | None:
    try:
        record = get_lock(skill_dir, ticker)
    except AmbiguityStoreError as exc:
        return str(exc)
    if not record:
        return None
    return unknown_outcome_message(ticker, str(record.get("reason") or "unresolved order"))


def _submit_broker_order(
    *,
    method: str,
    url: str,
    payload: dict[str, Any],
    auth: "DualSchwabAuth",
    skill_dir: Path,
    ticker: str,
    action: str,
    position_key: str | None = None,
) -> _BrokerSubmit:
    """Send one POST or PUT. Timeouts and HTTP 5xx stay locked. 4xx clears the lock.

    The intent row is written before the request. The request is not retried.
    """
    try:
        existing = get_lock(skill_dir, ticker)
    except AmbiguityStoreError as exc:
        return _BrokerSubmit(None, str(exc), True, None)
    if existing:
        return _BrokerSubmit(
            None,
            unknown_outcome_message(ticker, str(existing.get("reason") or "unresolved order")),
            True,
            None,
        )
    try:
        intent_id = begin_intent(skill_dir, ticker, action, position_key=position_key)
    except AmbiguityLocked as exc:
        return _BrokerSubmit(None, str(exc), True, None)
    except AmbiguityStoreError as exc:
        return _BrokerSubmit(None, str(exc), True, None)

    try:
        if method == "put":
            resp = _replace_order_with_refresh(url, payload, auth)
        else:
            resp = _post_order_with_refresh(url, payload, auth)
    except requests.RequestException as exc:
        reason = f"{action}: {exc}"
        try:
            mark_unknown(skill_dir, ticker, intent_id, reason)
        except AmbiguityStoreError:
            LOG.warning("Could not persist unknown order outcome for %s", ticker)
        return _BrokerSubmit(None, unknown_outcome_message(ticker, reason), True, None)

    status = int(getattr(resp, "status_code", 0) or 0)
    if status >= 500 or status == 408:
        body = ""
        try:
            body = (resp.text or "")[:180]
        except Exception:
            body = ""
        reason = f"{action}: HTTP {status} {body}".strip()
        try:
            mark_unknown(skill_dir, ticker, intent_id, reason)
        except AmbiguityStoreError:
            LOG.warning("Could not persist unknown order outcome for %s", ticker)
        return _BrokerSubmit(resp, unknown_outcome_message(ticker, reason), True, None)
    if not getattr(resp, "ok", False):
        try:
            finish_known(skill_dir, ticker, intent_id)
        except AmbiguityStoreError:
            LOG.warning("Could not clear order intent for %s after a refusal", ticker)
        body = ""
        try:
            body = (resp.text or "")[:300]
        except Exception:
            body = ""
        return _BrokerSubmit(resp, f"API Error: {status} - {body}", False, None)
    try:
        finish_known(skill_dir, ticker, intent_id)
    except AmbiguityStoreError:
        LOG.warning("Order for %s was accepted and the intent ledger could not be cleared", ticker)
        try:
            mark_unknown(skill_dir, ticker, intent_id, f"{action}: accepted, intent ledger unreadable")
        except AmbiguityStoreError:
            pass
        return _BrokerSubmit(
            resp,
            unknown_outcome_message(ticker, f"{action}: accepted, intent ledger unreadable"),
            True,
            _order_id_from_response(resp),
        )
    return _BrokerSubmit(resp, None, False, _order_id_from_response(resp))


def _read_child_stop_id(orders_url: str, order_id: str, auth: "DualSchwabAuth") -> str | None:
    try:
        resp = _get_order_with_refresh(f"{orders_url.rstrip('/')}/{order_id}", auth)
    except Exception as exc:
        LOG.debug("Bracket child read failed: %s", exc)
        return None
    if not getattr(resp, "ok", False):
        return None
    try:
        body = resp.json() if resp.text else {}
    except Exception:
        return None
    if not isinstance(body, dict):
        return None
    return child_stop_order_id(body)


def _resolve_stop_order_id(
    pos: dict[str, Any],
    orders_url: str,
    auth: "DualSchwabAuth",
) -> str | None:
    existing = str(pos.get("stop_order_id") or "")
    if existing and existing != AMBIGUOUS_ORDER_ID:
        return existing
    if not pos.get("stop_attached"):
        return None
    entry_id = str(pos.get("entry_order_id") or "")
    if not entry_id or not orders_url:
        return None
    return _read_child_stop_id(orders_url, entry_id, auth)


def _install_protective_stop(
    *,
    orders_url: str,
    auth: "DualSchwabAuth",
    skill_dir: Path,
    ticker: str,
    pos: dict[str, Any],
    payload: dict[str, Any],
    action: str,
    position_key: str,
) -> _BrokerSubmit:
    """Replace the working stop, or post one when the position has none.

    Never cancels the current stop first. A rejected replace leaves it working.
    """
    existing = str(pos.get("stop_order_id") or "")
    if existing == AMBIGUOUS_ORDER_ID:
        return _BrokerSubmit(
            None,
            "protective stop id was not captured; not sending a second stop",
            False,
            None,
        )
    target_id = existing or (_resolve_stop_order_id(pos, orders_url, auth) or "")
    if target_id:
        return _submit_broker_order(
            method="put",
            url=f"{orders_url.rstrip('/')}/{target_id}",
            payload=payload,
            auth=auth,
            skill_dir=skill_dir,
            ticker=ticker,
            action=action,
            position_key=position_key,
        )
    if pos.get("stop_attached"):
        return _BrokerSubmit(
            None,
            "entry bracket holds the stop but its order id is not known yet",
            False,
            None,
        )
    return _submit_broker_order(
        method="post",
        url=orders_url,
        payload=payload,
        auth=auth,
        skill_dir=skill_dir,
        ticker=ticker,
        action=action,
        position_key=position_key,
    )


def _remember_exit_order(
    state: dict[str, Any],
    *,
    order_id: str | None,
    position_key: str,
    action: str,
) -> None:
    if not order_id or order_id == AMBIGUOUS_ORDER_ID:
        return
    state.setdefault("order_links", {})[order_id] = {
        "position_key": position_key,
        "action": action,
    }


def _start_exit_sell_watch(
    *,
    account_hash: str | None,
    order_id: str | None,
    auth: "DualSchwabAuth",
    ticker: str,
    qty: int,
    price: float | None,
    skill_dir: Path,
) -> None:
    if not order_id or order_id == AMBIGUOUS_ORDER_ID:
        return
    try:
        from self_study import register_pending_order

        register_pending_order(order_id, ticker, "SELL", int(qty), price, skill_dir=skill_dir)
    except Exception as exc:
        LOG.debug("Exit manager pending register failed: %s", exc)
    if not account_hash:
        return
    try:
        from order_monitor import start_fill_monitor

        start_fill_monitor(
            account_hash,
            order_id,
            auth.get_account_token(),
            ticker,
            "SELL",
            int(qty),
            skill_dir,
            auth=auth,
        )
    except Exception as exc:
        LOG.debug("Exit manager monitor start failed: %s", exc)


def run_exit_manager_sweep(
    *,
    auth: "DualSchwabAuth",
    skill_dir: Path | str | None,
    account_hash: str | None = None,
    ticker_filter: str | None = None,
) -> None:
    skill_dir_p = Path(skill_dir or SKILL_DIR)
    settings = _get_exit_manager_settings(skill_dir_p)
    mode = settings["mode"]
    if mode == "off":
        return

    with _EXIT_MANAGER_LOCK:
        state = _load_exit_manager_state(skill_dir_p)

    positions = state.get("positions", {}) or {}
    if not positions:
        return

    token = auth.get_account_token()
    resolved_hash = account_hash or _get_account_hash_for_orders(token, skill_dir_p, auth=auth)
    orders_url = f"{SCHWAB_BASE}/trader/v1/accounts/{resolved_hash}/orders" if resolved_hash else ""
    changed = False

    for key, pos in list(positions.items()):
        if not isinstance(pos, dict):
            continue
        if pos.get("status") != "active":
            continue
        ticker = str(pos.get("ticker") or "").upper()
        if not ticker:
            continue
        if ticker_filter and ticker != ticker_filter.upper():
            continue
        if _lock_message(skill_dir_p, ticker):
            _record_execution_metric(skill_dir_p, "order_ambiguity_blocked", reason=ticker)
            continue
        remaining_qty = max(0, int(pos.get("remaining_qty") or 0))
        if remaining_qty <= 0:
            pos["status"] = "closed"
            try:
                from core.debate_committee import attach_committee_sample_to_position

                attach_committee_sample_to_position(pos, skill_dir_p)
            except Exception as exc:
                LOG.debug("Committee sample join skipped for %s: %s", pos.get("ticker"), exc)
            changed = True
            continue

        quote = _get_quote_quality_snapshot(ticker, auth, skill_dir_p)
        last = _safe_float(quote.get("last")) or _safe_float(quote.get("mid")) or _safe_float(quote.get("bid"))
        entry_px = _safe_float(pos.get("entry_price"))
        stop_pct = max(0.01, _safe_float(pos.get("stop_pct")) or 0.07)
        entry_date_raw = str(pos.get("entry_date") or date.today().isoformat())
        try:
            held_days = max(0, (date.today() - date.fromisoformat(entry_date_raw)).days)
        except Exception:
            held_days = 0

        partial_trigger = (
            entry_px * (1.0 + (settings["partial_r_mult"] * stop_pct))
            if entry_px and entry_px > 0
            else None
        )
        exit_grace_active = held_days < int(settings.get("min_hold_days_before_trail") or 0)

        if (
            pos.get("stop_grace_active")
            and not pos.get("trailing_stop_armed")
            and not exit_grace_active
        ):
            if mode == "shadow":
                if not pos.get("shadow_trailing_armed_recorded"):
                    _record_execution_metric(skill_dir_p, "exit_manager_shadow_would_arm_trailing")
                    pos["shadow_trailing_armed_recorded"] = True
                    pos["trailing_stop_armed"] = True
                    changed = True
            elif orders_url and entry_px and entry_px > 0:
                if _lock_message(skill_dir_p, ticker):
                    _record_execution_metric(skill_dir_p, "order_ambiguity_blocked", reason=ticker)
                else:
                    trail = _trailing_stop_payload(
                        ticker,
                        remaining_qty,
                        entry_px,
                        skill_dir=skill_dir_p,
                    )
                    submit = _install_protective_stop(
                        orders_url=orders_url,
                        auth=auth,
                        skill_dir=skill_dir_p,
                        ticker=ticker,
                        pos=pos,
                        payload=trail,
                        action="trailing_stop",
                        position_key=key,
                    )
                    if submit.error:
                        _record_execution_metric(
                            skill_dir_p,
                            "exit_manager_live_error",
                            reason=f"trailing_arm:{submit.error}"[:120],
                        )
                    else:
                        if submit.order_id:
                            pos["stop_order_id"] = submit.order_id
                            _remember_exit_order(
                                state, order_id=str(submit.order_id), position_key=key, action="trailing_stop"
                            )
                        else:
                            pos["stop_order_id"] = AMBIGUOUS_ORDER_ID
                        pos["trailing_stop_armed"] = True
                        pos["stop_grace_active"] = False
                        pos["stop_attached"] = True
                        _record_execution_metric(skill_dir_p, "exit_manager_trailing_armed")
                        changed = True

        if (
            not exit_grace_active
            and not pos.get("partial_tp_done")
            and not pos.get("partial_tp_order_id")
            and partial_trigger
            and last
            and last >= partial_trigger
        ):
            partial_qty = max(1, int(round(float(pos.get("entry_qty") or remaining_qty) * settings["partial_fraction"])))
            partial_qty = min(partial_qty, remaining_qty)
            if mode == "shadow":
                if not pos.get("shadow_partial_recorded"):
                    _record_execution_metric(skill_dir_p, "exit_manager_shadow_would_partial_tp")
                    pos["shadow_partial_recorded"] = True
                    changed = True
            else:
                if not orders_url:
                    _record_execution_metric(skill_dir_p, "exit_manager_live_error", reason="missing_account_hash")
                elif _lock_message(skill_dir_p, ticker):
                    _record_execution_metric(skill_dir_p, "order_ambiguity_blocked", reason=ticker)
                else:
                    payload = _equity_order_payload(ticker, partial_qty, "SELL", "MARKET")
                    submit = _submit_broker_order(
                        method="post",
                        url=orders_url,
                        payload=payload,
                        auth=auth,
                        skill_dir=skill_dir_p,
                        ticker=ticker,
                        action="partial_tp",
                        position_key=key,
                    )
                    if submit.unknown:
                        pos["partial_tp_order_id"] = AMBIGUOUS_ORDER_ID
                        _record_execution_metric(skill_dir_p, "exit_manager_live_error", reason=submit.error)
                        changed = True
                    elif submit.error:
                        _record_execution_metric(skill_dir_p, "exit_manager_live_error", reason=submit.error)
                    else:
                        order_id = submit.order_id or AMBIGUOUS_ORDER_ID
                        pos["partial_tp_order_id"] = order_id
                        if submit.order_id:
                            _remember_exit_order(state, order_id=submit.order_id, position_key=key, action="partial_tp")
                            _start_exit_sell_watch(
                                account_hash=resolved_hash,
                                order_id=order_id,
                                auth=auth,
                                ticker=ticker,
                                qty=partial_qty,
                                price=last,
                                skill_dir=skill_dir_p,
                            )
                        _record_execution_metric(skill_dir_p, "exit_manager_partial_tp_placed")
                        changed = True

        if pos.get("pending_breakeven_move") and not pos.get("breakeven_done") and remaining_qty > 0:
            if mode == "shadow":
                if not pos.get("shadow_breakeven_recorded"):
                    _record_execution_metric(skill_dir_p, "exit_manager_shadow_would_move_stop")
                    pos["shadow_breakeven_recorded"] = True
                    changed = True
            else:
                if not orders_url:
                    _record_execution_metric(skill_dir_p, "exit_manager_live_error", reason="missing_account_hash")
                elif _lock_message(skill_dir_p, ticker):
                    _record_execution_metric(skill_dir_p, "order_ambiguity_blocked", reason=ticker)
                elif not entry_px or entry_px <= 0:
                    _record_execution_metric(skill_dir_p, "exit_manager_live_error", reason="breakeven_missing_entry_price")
                else:
                    be_stop = _hard_stop_payload(
                        ticker,
                        remaining_qty,
                        stop_price=float(entry_px),
                        skill_dir=skill_dir_p,
                    )
                    submit = _install_protective_stop(
                        orders_url=orders_url,
                        auth=auth,
                        skill_dir=skill_dir_p,
                        ticker=ticker,
                        pos=pos,
                        payload=be_stop,
                        action="breakeven_stop",
                        position_key=key,
                    )
                    if submit.error:
                        _record_execution_metric(skill_dir_p, "exit_manager_live_error", reason=submit.error)
                    else:
                        if submit.order_id:
                            pos["breakeven_stop_order_id"] = submit.order_id
                            pos["stop_order_id"] = submit.order_id
                            _remember_exit_order(
                                state, order_id=str(submit.order_id), position_key=key, action="breakeven_stop"
                            )
                        else:
                            pos["stop_order_id"] = AMBIGUOUS_ORDER_ID
                        pos["breakeven_done"] = True
                        pos["pending_breakeven_move"] = False
                        pos["stop_attached"] = True
                        _record_execution_metric(skill_dir_p, "exit_manager_breakeven_stop_moved")
                        changed = True

        if (
            not exit_grace_active
            and not pos.get("time_stop_done")
            and not pos.get("time_stop_order_id")
            and held_days >= int(settings["max_hold_days"])
        ):
            if mode == "shadow":
                if not pos.get("shadow_time_stop_recorded"):
                    _record_execution_metric(skill_dir_p, "exit_manager_shadow_would_time_stop")
                    pos["shadow_time_stop_recorded"] = True
                    changed = True
            else:
                if not orders_url:
                    _record_execution_metric(skill_dir_p, "exit_manager_live_error", reason="missing_account_hash")
                elif _lock_message(skill_dir_p, ticker):
                    _record_execution_metric(skill_dir_p, "order_ambiguity_blocked", reason=ticker)
                else:
                    payload = _equity_order_payload(ticker, remaining_qty, "SELL", "MARKET")
                    submit = _submit_broker_order(
                        method="post",
                        url=orders_url,
                        payload=payload,
                        auth=auth,
                        skill_dir=skill_dir_p,
                        ticker=ticker,
                        action="time_stop",
                        position_key=key,
                    )
                    if submit.unknown:
                        pos["time_stop_order_id"] = AMBIGUOUS_ORDER_ID
                        _record_execution_metric(skill_dir_p, "exit_manager_live_error", reason=submit.error)
                        changed = True
                    elif submit.error:
                        _record_execution_metric(skill_dir_p, "exit_manager_live_error", reason=submit.error)
                    else:
                        order_id = submit.order_id
                        pos["time_stop_done"] = True
                        if order_id:
                            pos["time_stop_order_id"] = order_id
                            _remember_exit_order(state, order_id=order_id, position_key=key, action="time_stop")
                            _start_exit_sell_watch(
                                account_hash=resolved_hash,
                                order_id=order_id,
                                auth=auth,
                                ticker=ticker,
                                qty=remaining_qty,
                                price=last,
                                skill_dir=skill_dir_p,
                            )
                        else:
                            pos["time_stop_order_id"] = AMBIGUOUS_ORDER_ID
                        _record_execution_metric(skill_dir_p, "exit_manager_time_stop_placed")
                        changed = True

        pos["updated_at"] = datetime.now(timezone.utc).isoformat()
        positions[key] = pos

    if changed:
        with _EXIT_MANAGER_LOCK:
            state["positions"] = positions
            _save_exit_manager_state(skill_dir_p, state)


def _compute_adaptive_stop_pct(
    ticker: str,
    exec_price: float | None,
    skill_dir: Path | str | None = None,
) -> float:
    skill_dir_p = Path(skill_dir or SKILL_DIR)
    try:
        from config import (
            get_adaptive_stop_atr_mult,
            get_adaptive_stop_base_pct,
            get_adaptive_stop_enabled,
            get_adaptive_stop_max_pct,
            get_adaptive_stop_min_pct,
            get_adaptive_stop_trend_lookback,
        )

        base_pct = float(get_adaptive_stop_base_pct(skill_dir_p))
        if not get_adaptive_stop_enabled(skill_dir_p):
            return max(0.01, base_pct)
        min_pct = float(get_adaptive_stop_min_pct(skill_dir_p))
        max_pct = float(get_adaptive_stop_max_pct(skill_dir_p))
        atr_mult = float(get_adaptive_stop_atr_mult(skill_dir_p))
        lookback = max(10, int(get_adaptive_stop_trend_lookback(skill_dir_p)))
    except Exception:
        return 0.07

    try:
        from market_data import get_daily_history
        from stage_analysis import add_indicators

        auth = DualSchwabAuth(skill_dir=skill_dir_p)
        df = get_daily_history(ticker, days=max(lookback + 35, 60), auth=auth, skill_dir=skill_dir_p)
        if df.empty or len(df) < 20:
            return max(min_pct, min(max_pct, base_pct))
        df = add_indicators(df)
        price = float(exec_price) if exec_price and exec_price > 0 else float(df["close"].iloc[-1])
        atr = float(df["atr_14"].iloc[-1]) if "atr_14" in df.columns else 0.0
        if price <= 0 or atr <= 0:
            return max(min_pct, min(max_pct, base_pct))
        atr_pct = atr / price
        trend_prev = float(df["close"].iloc[-(lookback + 1)]) if len(df) > lookback else float(df["close"].iloc[0])
        trend_lookback = ((price / trend_prev) - 1.0) if trend_prev > 0 else 0.0
        stop_pct = atr_pct * atr_mult
        if trend_lookback < -0.03:
            stop_pct *= 1.2
        elif trend_lookback > 0.06:
            stop_pct *= 0.9
        return max(min_pct, min(max_pct, stop_pct))
    except Exception:
        return max(min_pct, min(max_pct, base_pct))


def _parse_trader_error(resp: requests.Response) -> str:
    """Extract user-friendly message from Trader API error response."""
    try:
        data = resp.json()
        errors = data.get("errors", [])
        if errors:
            first = errors[0]
            detail = str(first.get("detail") or "").strip()
            title = str(first.get("title") or "").strip()
            blob = f"{title} {detail}".lower()
            if "client not authorized" in blob or "not authorized" in blob:
                return (
                    "Client not authorized for Schwab trading API. Reconnect Schwab in Setup and confirm "
                    "your app has Accounts and Trading Production access with your brokerage account linked."
                )
            if first.get("title") == "Internal Server Error":
                return (
                    "Trader API unavailable. In Schwab Developer Portal: "
                    "1) Ensure Account app has 'Accounts and Trading Production' "
                    "2) Link your brokerage account to the app "
                    "3) Contact traderapi@schwab.com if approved but still failing."
                )
            return detail or title or resp.text[:200]
    except Exception as exc:
        LOG.debug("Trader error JSON parse failed (status=%s): %s", getattr(resp, "status_code", "?"), exc)
    return resp.text[:200] if resp.text else str(resp.status_code)


def _safe_float(value: Any) -> float | None:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out


def _safe_telemetry_float(value: Any) -> float | None:
    try:
        out = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return out if math.isfinite(out) else None


def _safe_telemetry_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return None


def _build_standard_telemetry(
    *,
    mirofish_conviction: Any,
    advisory_prob: Any,
    agent_uncertainty: Any,
    vcp_volume_ratio: Any,
    sector_rs_rank: Any,
) -> dict[str, Any]:
    return {
        "mirofish_conviction": _safe_telemetry_float(mirofish_conviction),
        "advisory_prob": _safe_telemetry_float(advisory_prob),
        "agent_uncertainty": _safe_telemetry_float(agent_uncertainty),
        "vcp_volume_ratio": _safe_telemetry_float(vcp_volume_ratio),
        "sector_rs_rank": _safe_telemetry_int(sector_rs_rank),
    }


def _extract_quote_number(quote: dict[str, Any], keys: list[str]) -> float | None:
    layers: list[dict[str, Any]] = []
    if isinstance(quote, dict):
        layers.append(quote)
        nested = quote.get("quote")
        if isinstance(nested, dict):
            layers.append(nested)
    for layer in layers:
        for key in keys:
            if key in layer:
                num = _safe_float(layer.get(key))
                if num is not None and num > 0:
                    return num
    return None


def _get_quote_quality_snapshot(
    ticker: str,
    auth: "DualSchwabAuth",
    skill_dir: Path,
) -> dict[str, Any]:
    q = get_current_quote(ticker, auth=auth, skill_dir=skill_dir) or {}
    bid = _extract_quote_number(q, ["bidPrice", "bid", "bid_price"])
    ask = _extract_quote_number(q, ["askPrice", "ask", "ask_price"])
    last = _extract_quote_number(q, ["lastPrice", "mark", "closePrice", "regularMarketLastPrice"])
    mid = None
    spread_bps = None
    if bid is not None and ask is not None and ask >= bid and (ask + bid) > 0:
        mid = (ask + bid) / 2.0
        if mid > 0:
            spread_bps = ((ask - bid) / mid) * 10000.0
    return {
        "bid": bid,
        "ask": ask,
        "last": last,
        "mid": mid,
        "spread_bps": spread_bps,
    }


def _estimate_expected_slippage_bps(
    side: str,
    order_type: str,
    quote_snapshot: dict[str, Any],
    limit_price: float | None = None,
) -> float | None:
    side_n = side.strip().upper()
    order_type_n = order_type.strip().upper()
    ref = quote_snapshot.get("last") or quote_snapshot.get("mid")
    if ref is None or ref <= 0:
        return None

    touch = None
    if order_type_n == "MARKET":
        if side_n == "BUY":
            touch = quote_snapshot.get("ask") or ref
            return max(0.0, ((float(touch) - float(ref)) / float(ref)) * 10000.0)
        touch = quote_snapshot.get("bid") or ref
        return max(0.0, ((float(ref) - float(touch)) / float(ref)) * 10000.0)

    if order_type_n == "LIMIT" and limit_price is not None:
        lp = float(limit_price)
        if side_n == "BUY":
            return max(0.0, ((lp - float(ref)) / float(ref)) * 10000.0)
        return max(0.0, ((float(ref) - lp) / float(ref)) * 10000.0)
    return None


def _post_order_with_refresh(url: str, payload: dict[str, Any], auth: "DualSchwabAuth") -> requests.Response:
    token = auth.get_account_token()
    try:
        resp = requests.post(url, headers=_get_headers(token), json=payload, timeout=30)
    except Exception as e:
        maybe_trip_breaker(e, schwab_circuit)
        raise
    if resp.status_code == 401 and auth.account_session.force_refresh():
        token = auth.get_account_token()
        try:
            resp = requests.post(url, headers=_get_headers(token), json=payload, timeout=30)
        except Exception as e:
            maybe_trip_breaker(e, schwab_circuit)
            raise
    return resp


def _get_order_with_refresh(order_url: str, auth: "DualSchwabAuth") -> requests.Response:
    token = auth.get_account_token()
    try:
        resp = requests.get(order_url, headers=_get_headers(token, for_get=True), timeout=30)
    except Exception as e:
        maybe_trip_breaker(e, schwab_circuit)
        raise
    if resp.status_code == 401 and auth.account_session.force_refresh():
        token = auth.get_account_token()
        try:
            resp = requests.get(order_url, headers=_get_headers(token, for_get=True), timeout=30)
        except Exception as e:
            maybe_trip_breaker(e, schwab_circuit)
            raise
    return resp


def _replace_order_with_refresh(order_url: str, payload: dict[str, Any], auth: "DualSchwabAuth") -> requests.Response:
    token = auth.get_account_token()
    try:
        resp = requests.put(order_url, headers=_get_headers(token), json=payload, timeout=30)
    except Exception as e:
        maybe_trip_breaker(e, schwab_circuit)
        raise
    if resp.status_code == 401 and auth.account_session.force_refresh():
        token = auth.get_account_token()
        try:
            resp = requests.put(order_url, headers=_get_headers(token), json=payload, timeout=30)
        except Exception as e:
            maybe_trip_breaker(e, schwab_circuit)
            raise
    return resp


def _cancel_order_with_refresh(order_url: str, auth: "DualSchwabAuth") -> requests.Response:
    token = auth.get_account_token()
    try:
        resp = requests.delete(order_url, headers=_get_headers(token, for_get=True), timeout=30)
    except Exception as e:
        maybe_trip_breaker(e, schwab_circuit)
        raise
    if resp.status_code == 401 and auth.account_session.force_refresh():
        token = auth.get_account_token()
        try:
            resp = requests.delete(order_url, headers=_get_headers(token, for_get=True), timeout=30)
        except Exception as e:
            maybe_trip_breaker(e, schwab_circuit)
            raise
    return resp


def _run_limit_reprice_loop(
    *,
    orders_url: str,
    order_id: str | None,
    initial_payload: dict[str, Any],
    side: str,
    ticker: str,
    auth: "DualSchwabAuth",
    skill_dir: Path,
    attempts: int,
    interval_sec: int,
) -> tuple[str | None, dict[str, Any], list[dict[str, Any]]]:
    if not order_id or attempts <= 0:
        return order_id, initial_payload, []

    active_order_id = order_id
    active_payload = dict(initial_payload)
    history: list[dict[str, Any]] = []
    terminal_statuses = {"FILLED", "REJECTED", "CANCELED", "EXPIRED"}

    for idx in range(attempts):
        time.sleep(max(1, int(interval_sec)))
        order_url = f"{orders_url}/{active_order_id}"
        try:
            status_resp = _get_order_with_refresh(order_url, auth)
            status = ""
            if status_resp.ok:
                status_data = status_resp.json() if status_resp.text else {}
                status = str((status_data or {}).get("status") or "").upper()
            if status == "FILLED":
                _record_execution_metric(skill_dir, "exec_quality_reprice_order_filled")
                history.append({"attempt": idx + 1, "status": "filled", "order_id": active_order_id})
                break
            if status in terminal_statuses and status:
                history.append({"attempt": idx + 1, "status": status.lower(), "order_id": active_order_id})
                break

            snap = _get_quote_quality_snapshot(ticker, auth, skill_dir)
            new_limit = snap.get("ask") if side == "BUY" else snap.get("bid")
            old_limit = _safe_float(active_payload.get("price"))
            if new_limit is None or new_limit <= 0 or old_limit is None:
                _record_execution_metric(skill_dir, "exec_quality_reprice_skipped_no_quote")
                history.append({"attempt": idx + 1, "status": "skipped_no_quote", "order_id": active_order_id})
                continue
            new_limit = round(float(new_limit), 2)
            old_limit = round(float(old_limit), 2)
            if abs(new_limit - old_limit) < 0.01:
                history.append({"attempt": idx + 1, "status": "skipped_no_change", "order_id": active_order_id})
                continue

            new_payload = shift_trigger_limit(active_payload, new_limit)
            if new_payload is None:
                _record_execution_metric(skill_dir, "exec_quality_reprice_kept_protection")
                history.append(
                    {
                        "attempt": idx + 1,
                        "status": "kept_protection",
                        "order_id": active_order_id,
                        "reason": "shifted stop would cross the new limit",
                    }
                )
                continue

            replaced = False
            try:
                replace_resp = _replace_order_with_refresh(order_url, new_payload, auth)
                if replace_resp.ok:
                    replaced = True
                    active_payload = new_payload
                    _record_execution_metric(skill_dir, "exec_quality_reprice_replace")
                    history.append(
                        {
                            "attempt": idx + 1,
                            "status": "replaced",
                            "from_price": old_limit,
                            "to_price": new_limit,
                            "order_id": active_order_id,
                        }
                    )
                elif int(getattr(replace_resp, "status_code", 0) or 0) >= 500 or int(
                    getattr(replace_resp, "status_code", 0) or 0
                ) == 408:
                    _force_unknown_lock(
                        skill_dir,
                        ticker,
                        "entry_reprice",
                        f"replace HTTP {getattr(replace_resp, 'status_code', '')}",
                    )
            except requests.RequestException as replace_err:
                logging.getLogger(__name__).debug("Limit replace failed: %s", replace_err)
                if active_payload.get("childOrderStrategies"):
                    _force_unknown_lock(skill_dir, ticker, "entry_reprice", f"replace: {replace_err}")
            except Exception as replace_err:
                logging.getLogger(__name__).debug("Limit replace failed: %s", replace_err)

            if replaced:
                continue

            if active_payload.get("childOrderStrategies") or active_payload.get("orderStrategyType") == "TRIGGER":
                _record_execution_metric(skill_dir, "exec_quality_reprice_kept_protection")
                history.append(
                    {
                        "attempt": idx + 1,
                        "status": "kept_protection",
                        "order_id": active_order_id,
                    }
                )
                break

            cancel_resp = _cancel_order_with_refresh(order_url, auth)
            if not (cancel_resp.ok or cancel_resp.status_code in (200, 202, 204)):
                _record_execution_metric(
                    skill_dir,
                    "exec_quality_reprice_cancel_failed",
                    reason=f"status={cancel_resp.status_code}",
                )
                history.append(
                    {"attempt": idx + 1, "status": "cancel_failed", "order_id": active_order_id}
                )
                continue

            repost_resp = _post_order_with_refresh(orders_url, new_payload, auth)
            repost_resp.raise_for_status()
            new_location = repost_resp.headers.get("Location", "")
            new_order_id = new_location.split("/")[-1] if new_location else active_order_id
            active_order_id = new_order_id
            active_payload = new_payload
            _record_execution_metric(skill_dir, "exec_quality_reprice_cancel_replace")
            history.append(
                {
                    "attempt": idx + 1,
                    "status": "cancel_replace",
                    "from_price": old_limit,
                    "to_price": new_limit,
                    "order_id": active_order_id,
                }
            )
        except Exception as e:
            _record_execution_metric(skill_dir, "exec_quality_reprice_error", reason=str(e))
            history.append({"attempt": idx + 1, "status": "error", "error": str(e), "order_id": active_order_id})
            break

    return active_order_id, active_payload, history


def _get_account_hash_for_orders(access_token: str, skill_dir: Path, auth: "DualSchwabAuth | None" = None) -> str | None:
    """
    Fetch account hash from /accounts/accountNumbers - REQUIRED for order placement.
    GET /accounts may return accountNumber (masked) but orders need hashValue from this endpoint.
    """
    # Env override
    env_path = skill_dir / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            if line.strip().startswith("SCHWAB_ACCOUNT_HASH="):
                val = line.split("=", 1)[1].strip().strip('"\'')
                if val:
                    return val
    url = f"{SCHWAB_BASE}/trader/v1/accounts/accountNumbers"
    if not schwab_circuit.connection_stable:
        return None
    try:
        resp = requests.get(url, headers=_get_headers(access_token, for_get=True), timeout=30)
        if resp.status_code == 401 and auth and auth.account_session.force_refresh():
            access_token = auth.get_account_token()
            resp = requests.get(url, headers=_get_headers(access_token, for_get=True), timeout=30)
        if not resp.ok:
            return None
        data = resp.json()
        # Response: array of {accountNumber, hashValue} or single object
        if isinstance(data, list) and data:
            first = data[0]
            return first.get("hashValue") or first.get("hash_value")
        if isinstance(data, dict):
            return data.get("hashValue") or data.get("hash_value")
    except Exception as e:
        maybe_trip_breaker(e, schwab_circuit)
        pass
    return None


def get_account_status(
    auth: DualSchwabAuth | None = None,
    skill_dir: Path | str | None = None,
) -> dict | str:
    """Fetch account status using Account Session."""
    auth = auth or DualSchwabAuth(skill_dir=skill_dir or SKILL_DIR)
    try:
        if not schwab_circuit.connection_stable:
            return "Error: Schwab connection unstable (circuit breaker)"
        from core.tls_get import getter_for

        tls_get = getter_for(requests)
        token = auth.get_account_token()
        url = f"{SCHWAB_BASE}/trader/v1/accounts"
        resp = tls_get(
            url,
            headers=_get_headers(token, for_get=True),
            params={"fields": "positions"},
            timeout=30,
        )
        if resp.status_code == 401 and auth.account_session.force_refresh():
            token = auth.get_account_token()
            resp = tls_get(
                url,
                headers=_get_headers(token, for_get=True),
                params={"fields": "positions"},
                timeout=30,
            )
        if not resp.ok and resp.status_code in (400, 404):
            # Some account configurations reject optional fields; retry base endpoint.
            resp = tls_get(url, headers=_get_headers(token, for_get=True), timeout=30)
        if not resp.ok:
            return _parse_trader_error(resp)
        data = resp.json()
        if isinstance(data, list):
            accounts = data
        elif isinstance(data, dict) and isinstance(data.get("accounts"), list):
            accounts = data.get("accounts", [])
        elif isinstance(data, dict) and isinstance(data.get("securitiesAccount"), dict):
            accounts = [data]
        else:
            accounts = []
        ids = []
        for acc in accounts:
            sec = acc.get("securitiesAccount", acc)
            aid = sec.get("hashValue") or sec.get("accountNumber")
            if aid:
                ids.append(str(aid))
        return {"accounts": accounts, "account_ids": ids}
    except requests.RequestException as e:
        maybe_trip_breaker(e, schwab_circuit)
        return f"Error: {e}"


def _prepare_entry_protection(
    primary: dict[str, Any],
    *,
    ticker: str,
    qty: int,
    order_type: str,
    limit_price: float | None,
    price_hint: float | None,
    auth: "DualSchwabAuth",
    skill_dir: Path,
) -> tuple[dict[str, Any], dict[str, Any]] | str:
    """Attach a TRIGGER child stop, or leave the single order on the rollback path."""
    from config import get_entry_protection_mode

    mode = get_entry_protection_mode(skill_dir)
    snap: dict[str, Any] = {}
    try:
        snap = _get_quote_quality_snapshot(ticker, auth, skill_dir)
    except Exception as exc:
        LOG.debug("Entry protection quote failed for %s: %s", ticker, exc)
    ref: float | None = None
    if order_type == "LIMIT" and limit_price is not None and float(limit_price) > 0:
        ref = float(limit_price)
    else:
        for key in ("ask", "last", "mid"):
            val = _safe_float(snap.get(key))
            if val is not None and val > 0:
                ref = float(val)
                break
        if ref is None and price_hint is not None and float(price_hint) > 0:
            ref = float(price_hint)
    if mode == "bracket" and (ref is None or ref <= 0):
        return (
            f"GUARDRAIL: Refusing BUY {qty} {ticker}. "
            "No price to attach a protective stop (ENTRY_PROTECTION_MODE=bracket)."
        )
    stop_pct = _compute_adaptive_stop_pct(ticker, ref, skill_dir=skill_dir)
    stop_order, stop_kind = _initial_stop_payload_for_entry(
        ticker, qty, ref, skill_dir=skill_dir, stop_pct=stop_pct
    )
    info: dict[str, Any] = {
        "mode": mode,
        "enabled": True,
        "stop_kind": stop_kind,
        "stop_pct": stop_pct,
        "duration": stop_order.get("duration"),
        "reference_price": ref,
        "stop_grace_active": stop_kind == "hard_grace",
    }
    if mode != "bracket":
        return primary, info
    if stop_order.get("orderType") == "STOP":
        stop_px = _safe_float(stop_order.get("stopPrice"))
        if stop_px is None or stop_px <= 0 or stop_px >= float(ref):
            return (
                f"GUARDRAIL: Refusing BUY {qty} {ticker}. "
                f"Protective stop {stop_px} is not below the entry reference {ref}."
            )
    try:
        bracket = build_entry_bracket(primary, stop_order)
    except ValueError as exc:
        return f"GUARDRAIL: Refusing BUY {qty} {ticker}. Protective bracket rejected: {exc}"
    return bracket, info


def place_order(
    ticker: str,
    qty: int,
    side: str,
    order_type: str,
    limit_price: float | None = None,
    auth: DualSchwabAuth | None = None,
    skill_dir: Path | str | None = None,
    price_hint: float | None = None,
    mirofish_conviction: int | float | None = None,
    advisory_prob: int | float | None = None,
    agent_uncertainty: int | float | None = None,
    vcp_volume_ratio: int | float | None = None,
    sector_rs_rank: int | None = None,
    sector_etf: str | None = None,
) -> str | dict:
    """
    Place equity order using ONLY Account Session. Passes through Guardrail Wrapper.
    On block: returns error string and sends warning via notifier.
    On BUY in bracket mode: one TRIGGER order whose child is the protective stop.
    On an unclear send: locks the symbol until the operator resolves it.
    """
    auth = auth or DualSchwabAuth(skill_dir=skill_dir or SKILL_DIR)
    wrapper = GuardrailWrapper(auth, skill_dir)
    skill_dir = Path(skill_dir or SKILL_DIR)

    side_n = side.strip().upper()
    order_type_n = order_type.strip().upper()
    ticker_n = ticker.upper().strip()
    telemetry = _build_standard_telemetry(
        mirofish_conviction=mirofish_conviction,
        advisory_prob=advisory_prob,
        agent_uncertainty=agent_uncertainty,
        vcp_volume_ratio=vcp_volume_ratio,
        sector_rs_rank=sector_rs_rank,
    )

    data_quality_payload: dict[str, Any] | None = None
    try:
        from data_health import assess_symbol_data_health, merge_operator_payload

        data_quality_payload = merge_operator_payload(
            assess_symbol_data_health(ticker_n, auth, skill_dir)
        )
    except Exception:
        data_quality_payload = None

    if side_n not in ("BUY", "SELL"):
        return "Error: side must be BUY or SELL"
    if order_type_n not in ("MARKET", "LIMIT"):
        return "Error: order_type must be MARKET or LIMIT"
    if order_type_n == "LIMIT" and limit_price is None:
        return "Error: limit_price required for LIMIT orders"

    try:
        token = auth.get_account_token()
        # Orders require hashValue from /accounts/accountNumbers, not from GET /accounts
        account_hash = _get_account_hash_for_orders(token, skill_dir, auth=auth)
        if not account_hash:
            # Fallback: try hashValue/accountNumber from GET /accounts (may cause 400 for orders)
            accts = wrapper._get_accounts(token)
            for acc in accts:
                sec = acc.get("securitiesAccount", acc)
                aid = sec.get("hashValue") or acc.get("hashValue")
                if aid:
                    account_hash = str(aid)
                    break
            if not account_hash:
                return "Error: No Schwab accounts available. Add SCHWAB_ACCOUNT_HASH to .env if needed."
    except Exception as e:
        return f"Error: {e}"

    try:
        run_exit_manager_sweep(auth=auth, skill_dir=skill_dir, account_hash=account_hash)
    except Exception as e:
        logging.getLogger(__name__).debug("Exit manager sweep skipped: %s", e)

    primary = _equity_order_payload(ticker_n, int(qty), side_n, order_type_n, limit_price)
    order_value = None
    if order_type_n == "LIMIT" and limit_price is not None:
        order_value = abs(float(qty)) * abs(float(limit_price))
    elif order_type_n == "MARKET":
        px = wrapper._get_quote_price(ticker_n)
        if px is None and price_hint is not None and price_hint > 0:
            px = float(price_hint)
        if px is not None:
            order_value = abs(float(qty)) * px

    try:
        from config import (
            get_live_trading_kill_switch,
            get_live_trading_kill_switch_blocks_exits,
            get_user_trading_halted,
        )

        halted = get_live_trading_kill_switch(skill_dir) or get_user_trading_halted(
            skill_dir
        )
        blocks_exits = get_live_trading_kill_switch_blocks_exits(skill_dir)
    except Exception as halt_exc:
        LOG.warning("Kill switch state unreadable: %s", halt_exc)
        if wrapper._increases_position(primary):
            _record_execution_metric(skill_dir, "guardrail_block_halt_state_unreadable")
            msg = (
                "GUARDRAIL: Live trading halt state could not be read. "
                "Risk-increasing orders are blocked. No order was sent."
            )
            send_alert(msg, kind="guardrail", env_path=skill_dir / ".env")
            return msg
        halted = False
        blocks_exits = False
    if halted and (blocks_exits or wrapper._increases_position(primary)):
        _record_execution_metric(skill_dir, "guardrail_block_trading_halted")
        msg = (
            "GUARDRAIL: Live trading is halted (platform kill switch or account pause). "
            "No order was sent."
        )
        send_alert(msg, kind="guardrail", env_path=skill_dir / ".env")
        return msg

    # Multi-sleeve allocator (constitution): block new risk when live mode says so.
    try:
        from config import get_allocator_mode
        from core.portfolio_allocator import evaluate_allocator

        alloc_mode = str(get_allocator_mode(skill_dir) or "off").strip().lower()
        if alloc_mode in ("shadow", "live") and wrapper._increases_position(primary):
            decision = evaluate_allocator(mode=alloc_mode, data_quality="ok")
            if alloc_mode == "live" and not decision.allow_new_risk:
                _record_execution_metric(skill_dir, "allocator_block_new_risk")
                msg = (
                    "ALLOCATOR: New risk blocked by multi-sleeve constitution "
                    f"({', '.join(decision.reasons) or 'policy'}). No order was sent."
                )
                send_alert(msg, kind="guardrail", env_path=skill_dir / ".env")
                return msg
    except Exception as alloc_exc:
        LOG.warning("allocator check failed: %s", alloc_exc)
        alloc_mode = "unknown"
        try:
            from config import get_allocator_mode

            alloc_mode = str(get_allocator_mode(skill_dir) or "off").strip().lower()
        except Exception:
            alloc_mode = "unknown"
        if alloc_mode in ("live", "unknown") and wrapper._increases_position(primary):
            _record_execution_metric(skill_dir, "allocator_block_eval_failed")
            msg = (
                "ALLOCATOR: New risk blocked because allocator state could not be read. "
                "No order was sent."
            )
            send_alert(msg, kind="guardrail", env_path=skill_dir / ".env")
            return msg

    err = wrapper._check_guardrails(ticker_n, int(qty), primary, order_value)
    if err:
        _record_execution_metric(skill_dir, "guardrail_blocked_order")
        send_alert(f"Guardrail block: {err}", kind="guardrail", env_path=skill_dir / ".env")
        return err

    exec_quality_mode = "off"
    exec_spread_max_bps = 35
    exec_slippage_max_bps = 20
    exec_reprice_attempts = 2
    exec_reprice_interval_sec = 3
    exec_use_limit_for_liquid = True
    event_risk_mode = "off"
    event_action = "block"
    event_downsize_factor = 0.5
    regime_v2_mode = "off"
    regime_v2_entry_min_score = 55
    regime_v2_size_mult = {"high": 1.0, "medium": 0.7, "low": 0.4}
    try:
        from config import (
            get_event_action,
            get_event_downsize_factor,
            get_event_risk_mode,
            get_exec_quality_mode,
            get_exec_reprice_attempts,
            get_exec_reprice_interval_sec,
            get_exec_slippage_max_bps,
            get_exec_spread_max_bps,
            get_exec_use_limit_for_liquid,
            get_execution_shadow_mode,
            get_regime_v2_entry_min_score,
            get_regime_v2_mode,
            get_regime_v2_size_mult_high,
            get_regime_v2_size_mult_low,
            get_regime_v2_size_mult_med,
        )

        shadow_mode = get_execution_shadow_mode(skill_dir)
        exec_quality_mode = str(get_exec_quality_mode(skill_dir) or "off").strip().lower()
        exec_spread_max_bps = int(get_exec_spread_max_bps(skill_dir))
        exec_slippage_max_bps = int(get_exec_slippage_max_bps(skill_dir))
        exec_reprice_attempts = int(get_exec_reprice_attempts(skill_dir))
        exec_reprice_interval_sec = int(get_exec_reprice_interval_sec(skill_dir))
        exec_use_limit_for_liquid = bool(get_exec_use_limit_for_liquid(skill_dir))
        event_risk_mode = str(get_event_risk_mode(skill_dir) or "off").strip().lower()
        event_action = str(get_event_action(skill_dir) or "block").strip().lower()
        event_downsize_factor = float(get_event_downsize_factor(skill_dir))
        regime_v2_mode = str(get_regime_v2_mode(skill_dir) or "off").strip().lower()
        regime_v2_entry_min_score = int(get_regime_v2_entry_min_score(skill_dir))
        regime_v2_size_mult = {
            "high": float(get_regime_v2_size_mult_high(skill_dir)),
            "medium": float(get_regime_v2_size_mult_med(skill_dir)),
            "low": float(get_regime_v2_size_mult_low(skill_dir)),
        }
    except Exception:
        shadow_mode = False

    # Regime gate: block BUY orders when SPY < 200 SMA
    if not shadow_mode and side_n == "BUY":
        try:
            from sector_strength import is_market_regime_bullish
            regime_ok, regime_ctx = is_market_regime_bullish(auth, skill_dir)
            if not regime_ok:
                _record_execution_metric(skill_dir, "regime_blocked_order")
                msg = (
                    f"REGIME GATE: SPY ${regime_ctx.get('spy_price', '?')} below 200 SMA "
                    f"${regime_ctx.get('spy_sma_200', '?')}. No new BUY orders in bear regime."
                )
                send_alert(msg, kind="regime_block", env_path=skill_dir / ".env")
                return msg
        except Exception as e:
            logging.getLogger(__name__).warning("Regime check failed in execution: %s", e)

    # Sector filter: only trade in winning sectors (unless disabled)
    if not shadow_mode and _env_bool("SECTOR_FILTER_ENABLED", True):
        try:
            from sector_strength import get_winning_sector_etfs, is_ticker_in_winning_sector
            winning = get_winning_sector_etfs(auth, skill_dir)
            ok, msg = is_ticker_in_winning_sector(ticker_n, winning)
            if not ok:
                _record_execution_metric(skill_dir, "sector_blocked_order", reason=msg)
                send_alert(f"Sector block: {msg}", kind="sector_block", env_path=skill_dir / ".env")
                return msg
        except Exception as e:
            logging.getLogger(__name__).warning("Sector filter failed: %s", e)
            _record_execution_metric(skill_dir, "sector_filter_error", reason=str(e))
            send_alert(f"Sector filter error: {e}. Blocking trade for safety.", kind="sector_block", env_path=skill_dir / ".env")
            return f"Sector filter error: {e}"

    if not shadow_mode and not schwab_circuit.connection_stable:
        return "Error: Schwab connection unstable (circuit breaker)"

    exec_quality_diag: dict[str, Any] = {"mode": exec_quality_mode}
    try:
        from core import execution_policies as _exec_policies

        _policy_mode = _exec_policies.policy_mode(skill_dir)
    except Exception:
        _policy_mode = "off"
    _policy_live = _policy_mode == "live"
    _policy_enabled = _policy_mode != "off"
    if exec_quality_mode in {"shadow", "live"} or _policy_enabled:
        _record_execution_metric(skill_dir, "exec_quality_evaluated")
        snap = _get_quote_quality_snapshot(ticker_n, auth, skill_dir)
        spread_bps = _safe_float(snap.get("spread_bps"))
        expected_slippage_bps = _estimate_expected_slippage_bps(
            side_n,
            order_type_n,
            snap,
            limit_price=limit_price,
        )
        block_reasons: list[str] = []
        if spread_bps is not None and spread_bps > float(exec_spread_max_bps):
            block_reasons.append(f"spread_bps {spread_bps:.1f} > max {exec_spread_max_bps}")
        if expected_slippage_bps is not None and expected_slippage_bps > float(exec_slippage_max_bps):
            block_reasons.append(
                f"expected_slippage_bps {expected_slippage_bps:.1f} > max {exec_slippage_max_bps}"
            )

        liquid = (
            snap.get("bid") is not None
            and snap.get("ask") is not None
            and spread_bps is not None
            and spread_bps <= float(exec_spread_max_bps)
        )
        preferred_limit_price = snap.get("ask") if side_n == "BUY" else snap.get("bid")
        should_prefer_limit = bool(
            exec_use_limit_for_liquid
            and order_type_n == "MARKET"
            and liquid
            and preferred_limit_price is not None
            and float(preferred_limit_price) > 0
        )
        exec_quality_diag.update(
            {
                "spread_bps": round(float(spread_bps), 2) if spread_bps is not None else None,
                "expected_slippage_bps": (
                    round(float(expected_slippage_bps), 2)
                    if expected_slippage_bps is not None
                    else None
                ),
                "spread_max_bps": int(exec_spread_max_bps),
                "slippage_max_bps": int(exec_slippage_max_bps),
                "would_block": bool(block_reasons),
                "block_reasons": block_reasons,
                "would_prefer_limit": bool(should_prefer_limit),
                "quote_snapshot": {
                    "bid": snap.get("bid"),
                    "ask": snap.get("ask"),
                    "last": snap.get("last"),
                },
            }
        )

        # Phase 3 smart-execution-policy shadow hook: advisory only. Computes a
        # named, attributable routing decision and records it WITHOUT changing
        # order routing. Promotion to live happens via EXEC_POLICY_MODE=live in
        # a future change that consumes exec_quality_diag["policy"].
        try:
            if _policy_enabled:
                _dq = (data_quality_payload or {}).get("data_quality") or snap.get("data_quality")
                policy_decision = _exec_policies.decide(
                    side=side_n,
                    base_order_type=order_type_n,
                    spread_bps=spread_bps,
                    expected_slippage_bps=expected_slippage_bps,
                    liquid=bool(liquid),
                    preferred_limit_price=preferred_limit_price,
                    data_quality=str(_dq or "") or None,
                    is_risk_increasing=(side_n == "BUY"),
                    skill_dir=skill_dir,
                )
                exec_quality_diag["policy"] = policy_decision
                _record_execution_metric(
                    skill_dir, "exec_policy_evaluated", reason=policy_decision.get("policy_id")
                )
        except Exception as _pol_exc:
            logging.getLogger(__name__).debug("exec policy hook skipped: %s", _pol_exc)

        if exec_quality_mode == "shadow":
            if block_reasons:
                _record_execution_metric(
                    skill_dir,
                    "exec_quality_shadow_would_block",
                    reason="; ".join(block_reasons),
                )
            if should_prefer_limit:
                _record_execution_metric(skill_dir, "exec_quality_shadow_would_prefer_limit")
        elif exec_quality_mode == "live":
            if block_reasons:
                reason_txt = "; ".join(block_reasons)
                _record_execution_metric(skill_dir, "exec_quality_live_blocked", reason=reason_txt)
                msg = f"EXECUTION QUALITY BLOCK: {reason_txt}"
                send_alert(msg, kind="guardrail", env_path=skill_dir / ".env")
                return msg
            if should_prefer_limit and preferred_limit_price is not None:
                limit_px = round(float(preferred_limit_price), 2)
                primary = _equity_order_payload(ticker_n, int(qty), side_n, "LIMIT", limit_px)
                order_type_n = "LIMIT"
                limit_price = limit_px
                order_value = abs(float(qty)) * abs(float(limit_px))
                exec_quality_diag.update(
                    {
                        "limit_upgrade_applied": True,
                        "limit_upgrade_price": limit_px,
                    }
                )
                _record_execution_metric(skill_dir, "exec_quality_live_limit_upgrade")
                # Re-check guardrails using final adapted order payload/value.
                guardrail_recheck = wrapper._check_guardrails(ticker_n, int(qty), primary, order_value)
                if guardrail_recheck:
                    _record_execution_metric(skill_dir, "guardrail_blocked_order")
                    send_alert(
                        f"Guardrail block: {guardrail_recheck}",
                        kind="guardrail",
                        env_path=skill_dir / ".env",
                    )
                    return guardrail_recheck

        # Smart-execution-policy LIVE application (EXEC_POLICY_MODE=live). Reuses
        # the same payload/guardrail/reprice machinery; the only net-new action
        # is the fail-closed auto-throttle HOLD on degraded data. Limit upgrades
        # are skipped if exec-quality already applied one (no double mutation).
        _policy = exec_quality_diag.get("policy")
        if _policy_live and isinstance(_policy, dict):
            if _policy.get("recommend_hold"):
                reason_txt = "; ".join(_policy.get("reasons") or []) or "degraded_data_quality"
                _record_execution_metric(skill_dir, "exec_policy_live_throttle_hold", reason=reason_txt)
                msg = f"EXECUTION POLICY HOLD (auto-throttle on degraded data): {reason_txt}"
                send_alert(msg, kind="guardrail", env_path=skill_dir / ".env")
                return msg
            if (
                _policy.get("recommended_order_type") == "LIMIT"
                and order_type_n == "MARKET"
                and preferred_limit_price is not None
                and float(preferred_limit_price) > 0
                and not exec_quality_diag.get("limit_upgrade_applied")
            ):
                limit_px = round(float(preferred_limit_price), 2)
                primary = _equity_order_payload(ticker_n, int(qty), side_n, "LIMIT", limit_px)
                order_type_n = "LIMIT"
                limit_price = limit_px
                order_value = abs(float(qty)) * abs(float(limit_px))
                exec_quality_diag.update(
                    {
                        "limit_upgrade_applied": True,
                        "limit_upgrade_price": limit_px,
                        "limit_upgrade_source": "exec_policy",
                    }
                )
                _record_execution_metric(skill_dir, "exec_policy_live_limit_upgrade")
                guardrail_recheck = wrapper._check_guardrails(ticker_n, int(qty), primary, order_value)
                if guardrail_recheck:
                    _record_execution_metric(skill_dir, "guardrail_blocked_order")
                    send_alert(
                        f"Guardrail block: {guardrail_recheck}",
                        kind="guardrail",
                        env_path=skill_dir / ".env",
                    )
                    return guardrail_recheck

    event_risk_diag: dict[str, Any] = {"mode": event_risk_mode, "action": event_action}
    if side_n == "BUY" and event_risk_mode in {"shadow", "live"}:
        try:
            from signal_scanner import evaluate_event_risk_policy

            policy = evaluate_event_risk_policy(ticker_n, skill_dir=skill_dir)
            flagged = bool(policy.get("flagged"))
            event_risk_diag.update(policy)
            if flagged:
                _record_execution_metric(skill_dir, "event_risk_flagged", reason=";".join(policy.get("reasons", [])))
                if event_risk_mode == "shadow":
                    if event_action == "downsize":
                        _record_execution_metric(skill_dir, "event_risk_shadow_would_downsize")
                    else:
                        _record_execution_metric(skill_dir, "event_risk_shadow_would_block")
                elif event_risk_mode == "live":
                    if event_action == "block":
                        _record_execution_metric(skill_dir, "event_risk_blocked", reason=";".join(policy.get("reasons", [])))
                        msg = (
                            "EVENT RISK BLOCK: "
                            + ", ".join(policy.get("reasons", [])[:2])
                            + f" for {ticker_n}. Try after event window."
                        )
                        send_alert(msg, kind="guardrail", env_path=skill_dir / ".env")
                        return msg
                    if event_action == "downsize":
                        before_qty = int(qty)
                        factor = max(0.10, min(1.0, float(event_downsize_factor)))
                        downsized_qty = max(1, int(round(before_qty * factor)))
                        if downsized_qty < before_qty:
                            qty = downsized_qty
                            primary = _equity_order_payload(
                                ticker_n,
                                int(qty),
                                side_n,
                                order_type_n,
                                limit_price,
                            )
                            if order_type_n == "LIMIT" and limit_price is not None:
                                order_value = abs(float(qty)) * abs(float(limit_price))
                            elif order_type_n == "MARKET":
                                px = wrapper._get_quote_price(ticker_n)
                                if px is None and price_hint is not None and price_hint > 0:
                                    px = float(price_hint)
                                order_value = abs(float(qty)) * px if px is not None else None
                            event_risk_diag["downsized_qty_before"] = before_qty
                            event_risk_diag["downsized_qty_after"] = int(qty)
                            _record_execution_metric(
                                skill_dir,
                                "event_risk_downsized",
                                reason=f"{before_qty}->{int(qty)}",
                            )
        except Exception as e:
            _record_execution_metric(skill_dir, "event_risk_eval_error", reason=str(e))

    regime_v2_diag: dict[str, Any] = {"mode": regime_v2_mode}
    if side_n == "BUY" and regime_v2_mode in {"shadow", "live"}:
        try:
            from sector_strength import get_regime_v2_snapshot, regime_v2_is_unavailable

            snap = get_regime_v2_snapshot(auth, skill_dir)
            if regime_v2_is_unavailable(snap):
                regime_v2_diag["unavailable"] = True
                regime_v2_diag["bucket"] = "unavailable"
                regime_v2_diag["score"] = None
                _record_execution_metric(skill_dir, "regime_v2_unavailable")
                if regime_v2_mode == "live":
                    msg = "REGIME V2 BLOCK: regime snapshot unavailable. Entry skipped."
                    send_alert(msg, kind="regime_block", env_path=skill_dir / ".env")
                    return msg
                regime_v2_diag["shadow_action"] = "would_block_unavailable"
                snap = None
            if snap is not None:
                score = float(snap.get("score", 0) or 0)
                bucket = str(snap.get("bucket") or "low").lower()
                mult = float(regime_v2_size_mult.get(bucket, regime_v2_size_mult.get("low", 0.4)))
                regime_v2_diag.update(
                    {
                        "score": round(score, 2),
                        "bucket": bucket,
                        "entry_min_score": int(regime_v2_entry_min_score),
                        "size_multiplier": mult,
                        "components": snap.get("components"),
                    }
                )
            _record_execution_metric(skill_dir, "regime_v2_evaluated")
            if regime_v2_mode == "shadow":
                if snap is not None:
                    regime_v2_diag["shadow_action"] = "would_gate_or_resize"
            elif snap is not None:
                if score < float(regime_v2_entry_min_score):
                    _record_execution_metric(
                        skill_dir,
                        "regime_v2_blocked",
                        reason=f"score {score:.1f} < min {regime_v2_entry_min_score}",
                    )
                    msg = (
                        f"REGIME V2 BLOCK: composite score {score:.1f} below threshold "
                        f"{regime_v2_entry_min_score}. Entry skipped."
                    )
                    send_alert(msg, kind="regime_block", env_path=skill_dir / ".env")
                    return msg
                before_qty = int(qty)
                after_qty = max(1, int(round(float(before_qty) * max(0.10, min(1.5, mult)))))
                if after_qty != before_qty:
                    qty = after_qty
                    primary = _equity_order_payload(ticker_n, int(qty), side_n, order_type_n, limit_price)
                    if order_type_n == "LIMIT" and limit_price is not None:
                        order_value = abs(float(qty)) * abs(float(limit_price))
                    elif order_type_n == "MARKET":
                        px = wrapper._get_quote_price(ticker_n)
                        if px is None and price_hint is not None and price_hint > 0:
                            px = float(price_hint)
                        order_value = abs(float(qty)) * px if px is not None else None
                    regime_v2_diag["qty_before"] = before_qty
                    regime_v2_diag["qty_after"] = int(qty)
                    _record_execution_metric(
                        skill_dir,
                        "regime_v2_sized",
                        reason=f"bucket={bucket}:{before_qty}->{int(qty)}",
                    )
        except Exception as e:
            _record_execution_metric(skill_dir, "regime_v2_eval_error", reason=str(e))

    entry_protection: dict[str, Any] = {"mode": "separate", "enabled": False}
    if side_n == "BUY":
        prepared = _prepare_entry_protection(
            primary,
            ticker=ticker_n,
            qty=int(qty),
            order_type=order_type_n,
            limit_price=limit_price,
            price_hint=price_hint,
            auth=auth,
            skill_dir=skill_dir,
        )
        if isinstance(prepared, str):
            _record_execution_metric(skill_dir, "stop_protection_refused", reason=prepared[:120])
            send_alert(prepared, kind="guardrail", env_path=skill_dir / ".env")
            return prepared
        primary, entry_protection = prepared

    lock_msg = _lock_message(skill_dir, ticker_n)
    if lock_msg:
        _record_execution_metric(skill_dir, "order_ambiguity_blocked", reason=ticker_n)
        return lock_msg

    url = f"{SCHWAB_BASE}/trader/v1/accounts/{account_hash}/orders"

    if shadow_mode:
        _record_execution_metric(skill_dir, "action_shadow")
        shadow_result: dict[str, Any] = {
            "shadow_mode": True,
            "shadow_action": "would_place_order",
            "ticker": ticker_n,
            "qty": int(qty),
            "side": side_n,
            "order_type": order_type_n,
            "estimated_order_value_usd": round(float(order_value), 2) if order_value is not None else None,
            "guardrails_passed": True,
            "sector_filter_passed": True,
            "order_payload_preview": primary,
            "execution_quality": exec_quality_diag,
            "event_risk": event_risk_diag,
            "regime_v2": regime_v2_diag,
            "telemetry": telemetry,
            "data_quality": (data_quality_payload or {}).get("data_quality"),
            "data_quality_reasons": (data_quality_payload or {}).get("data_quality_reasons"),
        }
        if side_n == "BUY":
            shadow_result["_stop_protection"] = {
                "enabled": True,
                "status": (
                    "shadow_bracket" if entry_protection.get("mode") == "bracket" else "shadow_simulated"
                ),
                "mode": entry_protection.get("mode"),
                "duration": entry_protection.get("duration"),
            }
        else:
            shadow_result["_stop_protection"] = {"enabled": False, "status": "not_applicable"}
        send_alert(
            f"[SHADOW MODE] Would place {side_n} {qty} {ticker_n} ({order_type_n}). No live order was submitted.",
            kind="order_filled",
            env_path=skill_dir / ".env",
        )
        return shadow_result

    entry_action = "entry_bracket" if entry_protection.get("mode") == "bracket" and side_n == "BUY" else "entry"
    submit = _submit_broker_order(
        method="post",
        url=url,
        payload=primary,
        auth=auth,
        skill_dir=skill_dir,
        ticker=ticker_n,
        action=entry_action,
    )
    if submit.error:
        send_alert(
            submit.error,
            kind="guardrail" if submit.unknown else "order_rejected",
            env_path=skill_dir / ".env",
        )
        return submit.error
    resp = submit.response
    if resp is None:
        return "Error: order response was empty"

    try:
        _record_execution_metric(skill_dir, "action_live")
        result = resp.json() if resp.text else {}
        order_id = submit.order_id
        if (exec_quality_mode == "live" or _policy_live) and primary.get("orderType") == "LIMIT":
            order_id, primary, reprice_history = _run_limit_reprice_loop(
                orders_url=url,
                order_id=order_id,
                initial_payload=primary,
                side=side_n,
                ticker=ticker_n,
                auth=auth,
                skill_dir=skill_dir,
                attempts=max(0, int(exec_reprice_attempts)),
                interval_sec=max(1, int(exec_reprice_interval_sec)),
            )
            if reprice_history:
                result["_execution_quality_reprice"] = reprice_history
                exec_quality_diag["reprice_attempts"] = len(reprice_history)
        wrapper._record_trade(ticker_n, order_id or "")
        if order_id and "orderId" not in result:
            result["orderId"] = order_id
        if exec_quality_mode in {"shadow", "live"}:
            result["_execution_quality"] = exec_quality_diag
        if event_risk_mode in {"shadow", "live"}:
            result["_event_risk"] = event_risk_diag
        if regime_v2_mode in {"shadow", "live"}:
            result["_regime_v2"] = regime_v2_diag
        if data_quality_payload:
            result["_data_quality"] = data_quality_payload
        result["telemetry"] = telemetry

        # Self-study: record trade outcome for learning
        if order_id:
            try:
                from self_study import register_pending_order
                register_pending_order(
                    order_id, ticker_n, side_n, int(qty), price_hint,
                    skill_dir=skill_dir,
                    mirofish_conviction=mirofish_conviction,
                    sector_etf=sector_etf,
                )
            except Exception as e:
                logging.getLogger(__name__).debug("Self-study register failed: %s", e)

        # Start fill monitor (notify on FILLED/REJECTED)
        if order_id:
            try:
                from order_monitor import start_fill_monitor
                start_fill_monitor(
                    account_hash, order_id, auth.get_account_token(),
                    ticker_n,
                    side_n,
                    int(qty),
                    skill_dir,
                    auth=auth,
                    exit_context={"entry_order_id": order_id} if side_n == "BUY" else None,
                )
            except Exception as e:
                logging.getLogger(__name__).debug("Fill monitor not started: %s", e)

        if side_n == "BUY" and entry_protection.get("mode") == "bracket":
            child_id = _read_child_stop_id(url, order_id, auth) if order_id else None
            exit_stop_pct = _safe_float(entry_protection.get("stop_pct"))
            if exit_stop_pct is None:
                exit_stop_pct = _compute_adaptive_stop_pct(
                    ticker_n,
                    _safe_float(entry_protection.get("reference_price")),
                    skill_dir=skill_dir,
                )
            if order_id:
                try:
                    stage_exit_manager_entry_meta(
                        skill_dir=skill_dir,
                        entry_order_id=order_id,
                        ticker=ticker_n,
                        stop_order_id=child_id,
                        stop_pct=exit_stop_pct,
                        stop_grace_active=bool(entry_protection.get("stop_grace_active")),
                        stop_attached=True,
                    )
                except Exception as exc:
                    LOG.debug("Exit manager meta stage failed: %s", exc)
            if child_id:
                _start_exit_sell_watch(
                    account_hash=account_hash,
                    order_id=child_id,
                    auth=auth,
                    ticker=ticker_n,
                    qty=int(qty),
                    price=_safe_float(entry_protection.get("reference_price")),
                    skill_dir=skill_dir,
                )
            _record_execution_metric(skill_dir, "stop_protection_attached")
            result["_stop_placed"] = True
            result["_stop_protection"] = {
                "enabled": True,
                "status": "attached" if child_id else "attached_child_unconfirmed",
                "mode": "bracket",
                "duration": entry_protection.get("duration"),
                "stop_order_id": child_id,
            }
            child_note = (
                "Protective stop is on the same Schwab bracket."
                if child_id
                else "Protective stop is on the same Schwab bracket. Child stop id was not in the order read-back."
            )
            send_alert(
                f"Order placed: {side_n} {qty} {ticker_n}. {child_note}",
                kind="order_filled",
                env_path=skill_dir / ".env",
            )
        elif side_n == "BUY":
            exec_price = wrapper._get_quote_price(ticker_n)
            exit_stop_pct = _compute_adaptive_stop_pct(ticker_n, exec_price, skill_dir=skill_dir)
            stop_order, stop_kind = _initial_stop_payload_for_entry(
                ticker_n, int(qty), exec_price, skill_dir=skill_dir
            )
            stop_grace_active = stop_kind == "hard_grace"
            stop_resp = None
            hard_resp = None
            for attempt in range(3):  # Retry up to 3 times
                token = auth.get_account_token()
                try:
                    stop_resp = requests.post(url, headers=_get_headers(token), json=stop_order, timeout=30)
                except Exception as e:
                    maybe_trip_breaker(e, schwab_circuit)
                    raise
                if stop_resp.status_code == 401 and auth.account_session.force_refresh():
                    token = auth.get_account_token()
                    try:
                        stop_resp = requests.post(url, headers=_get_headers(token), json=stop_order, timeout=30)
                    except Exception as e:
                        maybe_trip_breaker(e, schwab_circuit)
                        raise
                if stop_resp.ok:
                    break
                if attempt < 2:
                    import time
                    time.sleep(2)
            stop_ok = stop_resp is not None and stop_resp.ok
            used_fallback_stop = False
            if not stop_ok:
                try:
                    base_price = exec_price if exec_price and exec_price > 0 else wrapper._get_quote_price(ticker_n)
                    stop_pct = _compute_adaptive_stop_pct(ticker_n, base_price, skill_dir=skill_dir)
                    if base_price and base_price > 0:
                        hard_stop = _hard_stop_payload(
                            ticker_n,
                            int(qty),
                            stop_price=float(base_price) * (1.0 - float(stop_pct)),
                            skill_dir=skill_dir,
                        )
                        token = auth.get_account_token()
                        hard_resp = requests.post(url, headers=_get_headers(token), json=hard_stop, timeout=30)
                        if hard_resp.status_code == 401 and auth.account_session.force_refresh():
                            token = auth.get_account_token()
                            hard_resp = requests.post(url, headers=_get_headers(token), json=hard_stop, timeout=30)
                        if hard_resp.ok:
                            used_fallback_stop = True
                            stop_ok = True
                            _record_execution_metric(skill_dir, "stop_protection_fallback_attached")
                except Exception as fallback_e:
                    logging.getLogger(__name__).debug("Hard-stop fallback failed: %s", fallback_e)
            if stop_ok:
                active_stop_resp = hard_resp if used_fallback_stop and hard_resp is not None else stop_resp
                stop_location = active_stop_resp.headers.get("Location", "") if active_stop_resp is not None else ""
                stop_order_id = stop_location.split("/")[-1] if stop_location else None
                if order_id:
                    try:
                        stage_exit_manager_entry_meta(
                            skill_dir=skill_dir,
                            entry_order_id=order_id,
                            ticker=ticker_n,
                            stop_order_id=stop_order_id,
                            stop_pct=exit_stop_pct,
                            stop_grace_active=stop_grace_active,
                        )
                    except Exception as e:
                        logging.getLogger(__name__).debug("Exit manager meta stage failed: %s", e)
                if stop_order_id:
                    try:
                        from self_study import register_pending_order
                        register_pending_order(
                            stop_order_id, ticker_n, "SELL", int(qty),
                            exec_price if exec_price else None,
                            skill_dir=skill_dir,
                        )
                    except Exception as e:
                        logging.getLogger(__name__).debug("Self-study trailing stop register failed: %s", e)
                    try:
                        from order_monitor import start_fill_monitor
                        start_fill_monitor(
                            account_hash, stop_order_id, auth.get_account_token(),
                            ticker_n, "SELL", int(qty), skill_dir, auth=auth,
                        )
                    except Exception as e:
                        logging.getLogger(__name__).debug("Stop fill monitor not started: %s", e)
            if not stop_ok:
                err_text = stop_resp.text[:200] if stop_resp else "No response"
                err_code = getattr(stop_resp, "status_code", "?") if stop_resp else "?"
                if order_id:
                    try:
                        stage_exit_manager_entry_meta(
                            skill_dir=skill_dir,
                            entry_order_id=order_id,
                            ticker=ticker_n,
                            stop_order_id=None,
                            stop_pct=exit_stop_pct,
                        )
                    except Exception as exc:
                        LOG.warning(
                            "Exit manager staging failed after stop protection error ticker=%s order_id=%s: %s",
                            ticker_n,
                            order_id,
                            exc,
                        )
                _record_execution_metric(skill_dir, "stop_protection_failed", reason=f"{err_code}: {err_text}")
                send_alert(
                    f"BUY placed but trailing stop FAILED: {err_code} {err_text}. "
                    f"Manually add stop for {qty} {ticker_n}!",
                    kind="trailing_stop_failed",
                    env_path=skill_dir / ".env",
                )
                result["_stop_placed"] = False
                result["_stop_protection"] = {
                    "enabled": True,
                    "status": "failed",
                    "error_code": str(err_code),
                    "error_text": err_text,
                }
            else:
                _record_execution_metric(skill_dir, "stop_protection_attached")
                result["_stop_placed"] = True
                result["_stop_protection"] = {
                    "enabled": True,
                    "status": "attached_fallback" if used_fallback_stop else "attached",
                    "duration": stop_order.get("duration"),
                }
            send_alert(
                f"Order placed: {side_n} {qty} {ticker_n}. Trailing stop {'attached' if stop_ok else 'FAILED—add manually'}.",
                kind="order_filled" if stop_ok else "trailing_stop_failed",
                env_path=skill_dir / ".env",
            )
        else:
            result["_stop_protection"] = {"enabled": False, "status": "not_applicable"}
        return result
    except requests.HTTPError as e:
        msg = f"API Error: {e.response.status_code} - {e.response.text[:300]}"
        send_alert(msg, kind="order_rejected", env_path=skill_dir / ".env")
        return msg
    except Exception as e:
        msg = f"Error: {e}"
        send_alert(msg, kind="order_rejected", env_path=skill_dir / ".env")
        return msg


def _resolution_detail(outcome: str, lock: dict[str, Any]) -> str:
    action = str(lock.get("action") or "order")
    if outcome == "absent":
        return (
            f"{action} was not at Schwab. The lock is cleared and this bot may send that action again."
        )
    if action in {"trailing_stop", "breakeven_stop"}:
        return (
            f"{action} was confirmed at Schwab. The new stop id was not captured, "
            "so this bot will not move that stop again."
        )
    if action == "partial_tp":
        return (
            "The partial sale was confirmed at Schwab. Share count updates when the fill is matched. "
            "This bot will not send another partial until you mark it Absent."
        )
    if action == "time_stop":
        return "The time stop was confirmed at Schwab. This bot will not send another until you mark it Absent."
    return (
        f"{action} was confirmed at Schwab. If this book did not record the order id, "
        "check the working stop there before sending another order."
    )


def _apply_ambiguity_resolution(
    skill_dir: Path,
    ticker: str,
    outcome: str,
    lock: dict[str, Any],
) -> None:
    action = str(lock.get("action") or "")
    with _EXIT_MANAGER_LOCK:
        state = _load_exit_manager_state(skill_dir)
        positions = state.get("positions") or {}
        changed = False
        for pos in positions.values():
            if not isinstance(pos, dict):
                continue
            if str(pos.get("ticker") or "").upper() != ticker:
                continue
            if outcome == "absent":
                for field in ("partial_tp_order_id", "time_stop_order_id", "stop_order_id"):
                    if pos.get(field) == AMBIGUOUS_ORDER_ID:
                        pos[field] = None
                        changed = True
                continue
            if action == "trailing_stop":
                pos["trailing_stop_armed"] = True
                pos["stop_grace_active"] = False
                pos["stop_attached"] = True
                pos["stop_order_id"] = AMBIGUOUS_ORDER_ID
                changed = True
            elif action == "breakeven_stop":
                pos["breakeven_done"] = True
                pos["pending_breakeven_move"] = False
                pos["stop_attached"] = True
                pos["stop_order_id"] = AMBIGUOUS_ORDER_ID
                changed = True
            elif action == "partial_tp":
                pos["partial_tp_order_id"] = AMBIGUOUS_ORDER_ID
                changed = True
            elif action == "time_stop":
                pos["time_stop_order_id"] = AMBIGUOUS_ORDER_ID
                changed = True
        if changed:
            state["positions"] = positions
            _save_exit_manager_state(skill_dir, state)


def resolve_order_ambiguity(
    skill_dir: Path | str,
    ticker: str,
    outcome: str,
) -> dict[str, Any]:
    """Clear a symbol lock after the operator checks the order at Schwab."""
    outcome_n = outcome.strip().lower()
    symbol = ticker.upper().strip()
    if outcome_n not in {"landed", "absent"}:
        return {"ok": False, "error": "outcome must be landed or absent"}
    if not symbol:
        return {"ok": False, "error": "ticker is required"}
    skill_dir_p = Path(skill_dir)
    try:
        lock = take_lock(skill_dir_p, symbol)
    except AmbiguityStoreError as exc:
        return {"ok": False, "error": str(exc)}
    if lock is None:
        return {"ok": False, "error": f"No unknown order is locked for {symbol}."}
    _apply_ambiguity_resolution(skill_dir_p, symbol, outcome_n, lock)
    _record_execution_metric(skill_dir_p, "order_ambiguity_resolved", reason=f"{symbol}:{outcome_n}")
    return {
        "ok": True,
        "ticker": symbol,
        "outcome": outcome_n,
        "action": lock.get("action"),
        "detail": _resolution_detail(outcome_n, lock),
    }
