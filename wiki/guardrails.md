---
source: Brain/Architecture/Guardrails.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [architecture, risk, guardrails]
---

# Guardrails

> Risk limits, circuit breaker, and position sizing constraints that wrap execution.

## Hard Limits

Checked by `GuardrailWrapper._check_guardrails` in `execution.py` before every risk-increasing order:

| Guardrail | Env Var | Default |
|-----------|---------|---------|
| Max total account value | `MAX_TOTAL_ACCOUNT_VALUE` | $500,000 |
| Max per-ticker position | `MAX_POSITION_PER_TICKER` | $50,000 |
| Max trades per day | `MAX_TRADES_PER_DAY` | 20 |
| Max sector fraction | `MAX_SECTOR_ACCOUNT_FRACTION` | 0 (disabled) |

Position-reducing orders (exits) skip these checks.

## Behavior on Block

- Returns an error string to the caller
- Sends a Discord `guardrail` alert via `notifier.py`
- Trade is **not** submitted to Schwab

## Position Sizing

- Adaptive stops set per-trade risk based on ATR (see [[adaptive-stops]])
- Regime v2 multipliers scale size by market conditions
- `MAX_SECTOR_ACCOUNT_FRACTION` caps single-sector exposure

### Volatility Position Sizing

Optional alternative to fixed `POSITION_SIZE_USD` (default 500), in `get_position_size_usd`:

- `VOLATILITY_SIZING_ENABLED` (default false)
- `VOLATILITY_BASE_USD` — base USD when ATR_mult=1.0 (default $5,000)
- `VOLATILITY_ATR_MULT` — target ATR multiple for stop distance (default 2.0)

## Protective Stops

Every successful BUY gets a protective stop:

- `ENTRY_PROTECTION_MODE=bracket` (default) sends one TRIGGER order whose child is the stop; `separate` is the older two-request path kept for rollback
- Stop distance from adaptive sizing: `ADAPTIVE_STOP_ENABLED` (default true) uses ATR + trend regime, `ADAPTIVE_STOP_ATR_MULT` (2.5x), clamped between `ADAPTIVE_STOP_MIN_PCT` (5%) and `ADAPTIVE_STOP_MAX_PCT` (12%); `ADAPTIVE_STOP_BASE_PCT` (7%) is the fallback
- With `EXIT_MIN_HOLD_DAYS_BEFORE_TRAIL` > 0 (default 15) the initial stop is a fixed hard stop during the grace period; otherwise it is a trailing stop
- Duration: `STOP_ORDER_DURATION` — `DAY` or `GOOD_TILL_CANCEL` (default GTC)
- A failed stop placement raises a `trailing_stop_failed` Discord alert

## Circuit Breaker

`schwab_circuit` (in `circuit_breaker.py`) is a process-wide latch for **network instability** (DNS / connect / read timeout), not HTTP 401s.

- Trips only after **consecutive** unstable errors (default 3; `SCHWAB_CIRCUIT_FAILURE_THRESHOLD`). A single scan timeout must not latch the process.
- Stays open for `SCHWAB_CIRCUIT_COOLDOWN_SECONDS` (default 300) unless a live Schwab HTTP response or successful OAuth call calls `record_success()`.
- Market-data fetches fast-fail while open so a scan does not thrash per ticker.
- **OAuth token exchange and refresh are not blocked** while the breaker is open — completing auth is the recovery path after a scan timeout.
- Market-data `_request_with_backoff` retries a transient timeout once before counting a failure.

Health check: `GET /api/health/deep` shows circuit breaker status via `quote_health` / operator hint. See [[troubleshooting]] and [[schwab-auth]].

## Kill Switches

| Env Var | Scope | Effect |
|---------|-------|--------|
| `LIVE_TRADING_KILL_SWITCH` | Platform-wide | Halt all BUY orders |
| `LIVE_TRADING_KILL_SWITCH_BLOCKS_EXITS` | Platform-wide | Also block SELL orders |
| `USER_TRADING_HALTED` | Per-user (SaaS) | Pause individual user trading |

## Data Quality Policy

`DATA_QUALITY_EXEC_POLICY`: `off`, `warn`, or `block_risk_increasing`

Checks quote staleness (`DATA_QUOTE_MAX_AGE_SEC`), bar freshness (`DATA_BAR_MAX_STALENESS_DAYS`), and optional cross-source validation (`DATA_CROSSCHECK_ENABLED`).

## Related Pages

- [[execution-engine]] — guardrails wrap execution
- [[adaptive-stops]] — stop sizing within guardrails
- [[plugin-modes]] — additional risk gates (event risk, regime v2, correlation)
- [[scanner-tunables]] — scanner-side regime gate (`SCAN_ALLOW_BEAR_REGIME`)
- [[feature-flags]] — kill switches and data quality flags
- [[system-overview]] — pipeline context
- [[schwab-auth]] — OAuth must still complete while the breaker is open
- [[troubleshooting]] — circuit-breaker recovery
- [[multi-sleeve-trading-system-constitution]] — target allocator caps, DD staircase, crash mode

---

*Last compiled: 2026-12-21*
