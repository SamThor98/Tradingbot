---
source: Brain/Config/Plugin Modes Config.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-29
tags: [config, plugins]
---

# Plugin Modes Config

> All environment variables for the plugin mode system.

**Current deployment note (2026-10-06):** `REGIME_V2_MODE=live` in `.env`
(ledger seq 20). `EXIT_MANAGER_MODE` defaults to live. `CORRELATION_GUARD_MODE`
stays off. See [[plugin-modes]].

## Execution Quality

| Env Var | Default | Description |
|---------|---------|-------------|
| `EXEC_QUALITY_MODE` | live | off / shadow / live (promoted to live 2026-04-18, see promotion ledger) |
| `EXEC_QUALITY_MIN_SIGNAL_SCORE` | 55 | Minimum signal score (getter documented as unused for now) |
| `EXEC_SPREAD_MAX_BPS` | 35 | Max spread in basis points |
| `EXEC_SLIPPAGE_MAX_BPS` | 20 | Max slippage in bps |
| `EXEC_REPRICE_ATTEMPTS` | 2 | Cancel/replace attempts |
| `EXEC_REPRICE_INTERVAL_SEC` | 3 | Seconds between reprices |
| `EXEC_USE_LIMIT_FOR_LIQUID` | true | Prefer limit orders for liquid names |

## Exit Manager

| Env Var | Default | Description |
|---------|---------|-------------|
| `EXIT_MANAGER_MODE` | live | off / shadow / live (promoted after the exit-grace shadow run and operator approval) |
| `EXIT_MANAGER_TRAIL_ATR_MULT` | 2.0 | Trailing stop ATR multiplier |
| `EXIT_PARTIAL_TP_R_MULT` | 1.5 | R-multiple for first partial TP |
| `EXIT_PARTIAL_TP_FRACTION` | 0.5 | Fraction to trim (clamped 0.05-0.95) |
| `EXIT_BREAKEVEN_AFTER_PARTIAL` | true | Move stop to breakeven after partial |
| `EXIT_MAX_HOLD_DAYS` | 40 | Max hold days before time-stop |

## Event Risk

| Env Var | Default | Description |
|---------|---------|-------------|
| `EVENT_RISK_MODE` | live | off / shadow / live (promoted to live 2026-04-18, see promotion ledger) |
| `EVENT_RISK_BLACKOUT_MINUTES` | 30 | Blackout window around events |
| `EVENT_BLOCK_EARNINGS_DAYS` | 2 | Flag symbols within +/- N days of earnings |
| `EVENT_MACRO_BLACKOUT_ENABLED` | false | Check macro blackout dates |
| `EVENT_ACTION` | block | `block` or `downsize` |
| `EVENT_DOWNSIZE_FACTOR` | 0.5 | Position multiplier for downsize (clamped 0.1-1.0) |

## Regime v2

| Env Var | Default | Description |
|---------|---------|-------------|
| `REGIME_V2_MODE` | off | off / shadow / live |
| `REGIME_V2_MIN_CONFIDENCE` | 0.55 | Minimum confidence threshold |
| `REGIME_V2_ENTRY_MIN_SCORE` | 55 | Minimum regime score for entries |
| `REGIME_V2_SIZE_MULT_HIGH` | 1.0 | Size multiplier: high regime |
| `REGIME_V2_SIZE_MULT_MED` | 0.7 | Size multiplier: medium regime |
| `REGIME_V2_SIZE_MULT_LOW` | 0.4 | Size multiplier: low regime |

## Sector Map Overrides

| Env Var | Default | Description |
|---------|---------|-------------|
| `SECTOR_MAP_OVERRIDE_MODE` | off | off / shadow / live. Point-in-time sponsor holdings (SPDR + IJH + IJR, as of 2026-10-27), not a historical map. Off keeps the yfinance ETF, including unresolved Consumer Defensive. Shadow records disagreements. Live uses the sponsor ETF and applies Consumer Defensive → XLP for unlisted names. See [[sector-strength]]. |

## Correlation Guard

| Env Var | Default | Description |
|---------|---------|-------------|
| `CORRELATION_GUARD_MODE` | off | off / shadow / live |
| `CORRELATION_GUARD_MAX_PAIR_CORR` | 0.85 | Max pairwise correlation |

## Strategy Ensemble

| Env Var | Default | Description |
|---------|---------|-------------|
| `STRATEGY_PULLBACK_MODE` | shadow | Pullback strategy mode |
| `STRATEGY_REGIME_ROUTER_MODE` | shadow | Regime-based weight routing |
| `STRATEGY_ENSEMBLE_MODE` | shadow | Final ensemble ranking mode |

## Strategy Weights

| Env Var | Default | Description |
|---------|---------|-------------|
| `STRATEGY_WEIGHT_BREAKOUT_HIGH` | 1.00 | Breakout weight: high regime |
| `STRATEGY_WEIGHT_BREAKOUT_MED` | 1.00 | Breakout weight: medium regime |
| `STRATEGY_WEIGHT_BREAKOUT_LOW` | 0.95 | Breakout weight: low regime |
| `STRATEGY_WEIGHT_PULLBACK_HIGH` | 0.90 | Pullback weight: high regime |
| `STRATEGY_WEIGHT_PULLBACK_MED` | 1.05 | Pullback weight: medium regime |
| `STRATEGY_WEIGHT_PULLBACK_LOW` | 1.10 | Pullback weight: low regime |

## Related Pages

- [[plugin-modes]] — behavior descriptions and rollout sequence
- [[execution-engine]] — where plugins hook in
- [[canary-rollout]] — canary process for promotion
- [[sector-strength]] — ticker ETF override map

---

*Last compiled: 2026-12-29*
