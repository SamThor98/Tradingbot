---
source: Brain/Strategies/Plugin Modes.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-29
tags: [strategy, plugins, risk]
---

# Plugin Modes

> All new plugins follow OFF → SHADOW → LIVE rollout.

## Mode Definitions

| Mode | Behavior |
|------|----------|
| `off` | Legacy behavior, plugin disabled |
| `shadow` | Compute + diagnostics only, no behavior changes |
| `live` | Enforce gates, resize positions, block/allow actions |

## Active Plugins

1. **Execution Quality** (`EXEC_QUALITY_MODE`) — spread/slippage checks
2. **Exit Manager** (`EXIT_MANAGER_MODE`) — partial TP, breakeven, time stops
3. **Event Risk** (`EVENT_RISK_MODE`) — earnings/macro blackouts
4. **Regime v2** (`REGIME_V2_MODE`) — score-based sizing
5. **Correlation Guard** (`CORRELATION_GUARD_MODE`) — pairwise limits

### Key tunables (code defaults)

| Plugin | Env Var | Default | Description |
|--------|---------|---------|-------------|
| Execution Quality | `EXEC_SPREAD_MAX_BPS` | 35 | Max allowed spread in bps |
| Execution Quality | `EXEC_SLIPPAGE_MAX_BPS` | 20 | Max expected slippage in bps |
| Execution Quality | `EXEC_REPRICE_ATTEMPTS` | 2 | Cancel/replace attempts for limits |
| Execution Quality | `EXEC_REPRICE_INTERVAL_SEC` | 3 | Seconds between reprices |
| Execution Quality | `EXEC_USE_LIMIT_FOR_LIQUID` | true | Prefer limit orders for liquid names |
| Exit Manager | `EXIT_PARTIAL_TP_R_MULT` | 1.5 | R-multiple for first partial TP |
| Exit Manager | `EXIT_PARTIAL_TP_FRACTION` | 0.5 | Fraction to trim at partial TP (clamped 0.05–0.95) |
| Exit Manager | `EXIT_BREAKEVEN_AFTER_PARTIAL` | true | Move stop to breakeven after partial |
| Exit Manager | `EXIT_MAX_HOLD_DAYS` | 40 | Max hold days before time-stop |
| Event Risk | `EVENT_BLOCK_EARNINGS_DAYS` | 2 | Flag symbols with earnings within ±N days |
| Event Risk | `EVENT_MACRO_BLACKOUT_ENABLED` | false | Check macro blackout dates |
| Event Risk | `EVENT_ACTION` | `block` | `block` or `downsize` |
| Event Risk | `EVENT_DOWNSIZE_FACTOR` | 0.5 | Position multiplier for downsize (clamped 0.10–1.0) |
| Regime v2 | `REGIME_V2_ENTRY_MIN_SCORE` | 55 | Minimum regime score for entries |
| Regime v2 | `REGIME_V2_SIZE_MULT_HIGH` / `_MED` / `_LOW` | 1.0 / 0.7 / 0.4 | Size multiplier by regime bucket |
| Correlation Guard | `CORRELATION_GUARD_MAX_PER_SECTOR` | 2 | Same-sector names allowed before the overflow is demoted (live) or flagged (shadow) in final ranking |
| Correlation Guard | `CORRELATION_GUARD_MAX_PAIR_CORR` | 0.85 | Pairwise-return threshold retained for a future true-correlation implementation; the guard currently uses the sector-diversity proxy |

`SECTOR_MAP_OVERRIDE_MODE` is config-ready and defaults to `off`. It is not part of the rollout sequence above. The map is a point-in-time sponsor classification (not historical). Shadow records disagreements; live uses the sponsor ETF. See [[sector-strength]].

## Recommended Rollout Sequence

1. `EXEC_QUALITY_MODE` shadow → live
2. `EVENT_RISK_MODE` shadow → live
3. `REGIME_V2_MODE` shadow → live
4. `EXIT_MANAGER_MODE` shadow → live
5. `CORRELATION_GUARD_MODE` after live-testing

**Rule**: Promote one at a time. Hold for at least one full market week.

## Current Status (2026-06-10)

| Plugin | Mode | Where set | Ledger seq |
|--------|------|-----------|------------|
| `EXEC_QUALITY_MODE` | live | config default (promoted 2026-04-18) | 1 |
| `EVENT_RISK_MODE` | live | config default (promoted 2026-04-18) | 2 |
| `REGIME_V2_MODE` | live | `.env` (operator-signed 2026-10-06) | 20 |
| `EXIT_MANAGER_MODE` | live | config default | 6 |
| `CORRELATION_GUARD_MODE` | off | config default | 5 |

`REGIME_V2_MODE` was signed live on 2026-10-06 after the capped
`stage2_pts52w_cap37` replay (PF mean 1.2137, worst era 1.1054).
`CORRELATION_GUARD_MODE` stays off until a later signed week.
`signal_edge_ledger.json` says `plugin_live: regime_v2_only`.
`POSITION_SIZE_MODE` vol_target/kelly and adaptive guardrails remain
backtest-only (not wired into `execution.py`) for the same reason.

## Related Pages

- [[execution-engine]] — plugins hook into execution flow
- [[canary-rollout]] — canary process
- [[plugin-modes-config]] — full env var reference
- [[scan-catalog]] — Scan studio can filter shadow sleeves without promoting them to LIVE
- [[horizon-strategies]] — new timeframe sleeves stay shadow/research
- [[grok-agent-orchestration]] — `GROK_AGENT_MODE` defaults off and does not place orders
- [[sector-strength]] — `SECTOR_MAP_OVERRIDE_MODE` ticker ETF map

---

*Last compiled: 2026-12-29*
