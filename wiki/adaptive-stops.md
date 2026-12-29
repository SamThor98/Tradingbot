---
source: Brain/Strategies/Adaptive Stops.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [strategy, risk, stops]
---

# Adaptive Stops

> ATR-based trailing stop sizing that adjusts to each stock's volatility and trend regime.

## How It Works

Instead of a fixed percentage stop, adaptive stops set stop distance proportional to the stock's actual volatility using the Average True Range (ATR). `_compute_adaptive_stop_pct()` in `execution.py`:

1. `stop_pct = (atr_14 / price) * ADAPTIVE_STOP_ATR_MULT`
2. Trend adjustment over `ADAPTIVE_STOP_TREND_LOOKBACK` bars (floored at 10): return below -3% widens the stop ×1.2; return above +6% tightens it ×0.9
3. Result is clamped to `[ADAPTIVE_STOP_MIN_PCT, ADAPTIVE_STOP_MAX_PCT]`
4. Falls back to `ADAPTIVE_STOP_BASE_PCT` (clamped) when history or ATR is unavailable; with `ADAPTIVE_STOP_ENABLED=false` the base percent is used directly

`backtest.py` reads the same getters.

## Configuration

| Env Var | Default | Description |
|---------|---------|-------------|
| `ADAPTIVE_STOP_ENABLED` | true | Enable adaptive sizing |
| `ADAPTIVE_STOP_BASE_PCT` | 7% | Fallback when ATR unavailable |
| `ADAPTIVE_STOP_MIN_PCT` | 5% | Minimum stop clamp |
| `ADAPTIVE_STOP_MAX_PCT` | 12% | Maximum stop clamp |
| `ADAPTIVE_STOP_ATR_MULT` | 2.5 | ATR multiplier for stop distance |
| `ADAPTIVE_STOP_TREND_LOOKBACK` | 20 | Lookback for trend regime adjustment |
| `STOP_ORDER_DURATION` | `GOOD_TILL_CANCEL` | Stop order time-in-force: `DAY` or `GOOD_TILL_CANCEL` (other values fall back to GTC) |

## Related Pages

- [[guardrails]] — stops attached after BUY
- [[execution-engine]] — stop order placement

---

*Last compiled: 2026-12-21*
