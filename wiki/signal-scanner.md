---
source: Brain/Architecture/Signal Scanner.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [architecture, scanner, signals]
---

# Signal Scanner

> Two-stage parallel scan pipeline: Stage A (cheap structural filters) → Stage B (enrichment and ranking).

## Stage A — Fast Filters

Workers: `SCAN_STAGE_A_MAX_WORKERS` (default 4; 8-core ops box: 6 — see [[local-ops-box]])

1. [[stage-2-analysis]] — price within 85% of 52W high + rising 200 SMA
2. [[vcp-detection]] — consecutive days of volume contraction
3. Sector filter (optional) — stock's sector outperforms SPY

Output: shortlist sized by `SIGNAL_TOP_N * SCAN_STAGE_A_SHORTLIST_MULTIPLIER` (default 3.0), capped at `SCAN_STAGE_A_SHORTLIST_CAP` (default 40). Per-ticker timeout: `SCAN_STAGE_TASK_TIMEOUT_SEC` (default 120s).

## Stage B — Enrichment

Workers: `SCAN_STAGE_B_MAX_WORKERS` (default 4)

1. [[pead]] — post-earnings drift scoring
2. [[forensic-accounting]] — Sloan, Beneish, Altman checks
3. SEC enrichment — filing analysis and score hints
4. [[advisory-model]] — calibrated P(up) overlay
5. [[mirofish-engine]] — multi-persona votes aggregated into `mirofish_conviction`
6. [[prediction-market]] — Polymarket overlay (shadow/live; gated by liquidity + spread)
7. [[quality-gates]] — weak signal filtering
8. Strategy ensemble — breakout + pullback weighted by regime
9. Breakout confirmation — optional intraday price check
10. [[meta-policy]] — final emit / suppress / downweight (via [[agent-intelligence]])

Scoring adjustments in Stage B also include guidance-tone boost/penalty (`GUIDANCE_SCORE_ENABLED`, default true) and bounded SEC score hints (`SEC_SCORE_HINT_ENABLED`, default false). The advisory result is attached to each signal under the `advisory` key.

## Quality Gate Modes

`QUALITY_GATES_MODE`: `off`, `shadow` (tracks would-filter counts), `soft` (default), `hard`.

- `soft` filters only when at least `QUALITY_SOFT_MIN_REASONS` (default 2) weak reasons exist
- `hard` filters on any single weak reason
- `weak_breakout_volume` is one soft reason. Soft mode drops it only with a second reason. Hard mode drops it alone. `expansion_volume_ratio` is recorded and is not a gate.

See [[quality-gates]].

## Regime Gate

SPY must be above 200 SMA unless `SCAN_ALLOW_BEAR_REGIME=true`. Blocked scans report `scan_blocked_reason: bear_regime_spy_below_200sma` in diagnostics.

## Diagnostics

Every scan returns `(signals, diagnostics)` with counters: `watchlist_size`, `df_empty`, `stage2_fail`, `vcp_fail`, `sector_not_winning`, `breakout_not_confirmed`, `exceptions`, etc., plus `data_quality` / `data_quality_reasons` and `scan_blocked` / `scan_blocked_reason`. Powers the dashboard's "why no signals?" UI.

## Key Functions

In `schwab_skill/signal_scanner.py`:

- `scan_for_signals_detailed()` — main entry point, returns `(signals, diagnostics)`
- `scan_for_signals()` — signals list only
- `run_scan_and_notify()` — scan plus Discord notification
- `get_signal_quality_summary()` — aggregates diagnostics across stored scans

## Related Pages

- [[local-ops-box]] — dedicated host worker caps (do not scale Stage A to 16 threads)
- [[signal-ranking]] — how signals are scored and sorted
- [[scanner-tunables]] — all env var knobs
- [[quality-gates]] — quality filtering modes
- [[system-overview]] — pipeline context
- [[agent-intelligence]] — dynamic weighting + meta-policy applied to scanner output
- [[mirofish-engine]] — Stage B persona simulation
- [[agent-session-handoff]] — read-only review after scanner or backtest edits
- [[prediction-market]] — Stage B prediction-market overlay
- [[backtest]] — historical replay that reuses these same Stage A/B rules
- [[scan-catalog]] — timeframe / universe picker in front of this pipeline
- [[horizon-strategies]] — extra sleeves dual-admit at Stage A when selected; horizon-only and dedicated PEAD are non-executable, ranked on that sleeve's own score, and get a full Stage B budget when Stage 2 is not selected
- [[feature-store]] — every emitted signal is recorded here
- [[edge-discovery]] — isolated research study; production scanner path unchanged

---

*Last compiled: 2026-12-21*
