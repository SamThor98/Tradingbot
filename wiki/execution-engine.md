---
source: Brain/Architecture/Execution Engine.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [architecture, execution, orders]
---

# Execution Engine

> Order placement with guardrail wrapper, plugin hooks, and adaptive stops.

## Execution Flow

1. Signal passes all quality gates and guardrails
2. Position size computed (adaptive stops, regime multiplier, sector caps)
3. Order submitted via Schwab account session
4. Stop-loss order attached on fill confirmation
5. Execution logged to DB and Discord

Human approval of a pending trade in the [[webapp-dashboard]] is what triggers execution.

## Order Checks in `place_order`

In order, a BUY passes through:

1. Kill switch / user halt — blocks risk-increasing orders (and exits too when `LIVE_TRADING_KILL_SWITCH_BLOCKS_EXITS=true`)
2. Multi-sleeve allocator (when `ALLOCATOR_MODE` is live)
3. `GuardrailWrapper._check_guardrails` — data-quality policy, hard limits, and sector concentration (see [[guardrails]])
4. Shadow-mode branch, regime gate, and plugin hooks
5. Submit to Schwab, with the protective stop attached (see [[guardrails]])

Any block returns an error string to the caller, sends a Discord `guardrail` alert, and no order is submitted.

## Plugin Hooks

All plugins follow OFF → SHADOW → LIVE rollout:

| Plugin | Env Var | Purpose |
|--------|---------|---------|
| Execution Quality | `EXEC_QUALITY_MODE` | Spread/slippage checks, limit orders |
| Exit Manager | `EXIT_MANAGER_MODE` | Partial TP, breakeven stops, time stops |
| Event Risk | `EVENT_RISK_MODE` | Earnings/macro blackout windows |
| Regime v2 | `REGIME_V2_MODE` | Score-based sizing multipliers |
| Correlation Guard | `CORRELATION_GUARD_MODE` | Pairwise correlation limits |

## Shadow Mode

`EXECUTION_SHADOW_MODE=true` or `PAPER_TRADING_ENABLED=true`: compute everything but don't submit orders. All diagnostics still logged; shadow events are counted in `execution_safety_metrics.json`.

## Kill Switch

`LIVE_TRADING_KILL_SWITCH=true` halts all BUY orders. `LIVE_TRADING_KILL_SWITCH_BLOCKS_EXITS=true` also blocks SELLs. `USER_TRADING_HALTED` is the per-user pause (SaaS).

## Key Functions

In `schwab_skill/execution.py`:

- `place_order(ticker, qty, side, order_type, limit_price=None, ...)` — main entry point (account session only)
- `get_account_status(auth, skill_dir)` — retrieve balances and positions
- `get_position_size_usd(ticker, price, skill_dir)` — compute position size

## Related Pages

- [[guardrails]] — risk limits wrapped around execution
- [[adaptive-stops]] — ATR-based stop sizing
- [[plugin-modes]] — plugin rollout pattern
- [[schwab-auth]] — account session used for orders
- [[webapp-dashboard]] — approve/reject workflow triggers execution
- [[system-overview]] — pipeline context

---

*Last compiled: 2026-12-21*
