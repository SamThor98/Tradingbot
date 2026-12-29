# Project Apex — Wave IV issue register

Date: 2026-12-28. Status values follow the Wave III register.

Ledger quote: `plugin_live` is `regime_v2_only`. Phase-1 `control_legacy` PF mean 1.089 / worst era 0.903.

| ID | Wave III leftover | Wave IV disposition |
|---|---|---|
| A3 XSS | IMPLEMENTING | TESTING. High-traffic SEC/Intel/quick-check/log sinks escaped. Other panels still interpolate `safeText` into HTML. |
| C2 Intel | OPEN | TESTING. Workspace shell stays visible. First compute still provider-bound. |
| C3 Hub payload | OPEN | TESTING. Summary 94,514 decoded / 9,986 gzip. Full view still 425,530 decoded. 50 KB preferred size not met. |
| C4 News/retest | OPEN | TESTING. Cached/stale first responses now milliseconds. Cold first-ever compute not re-timed this continuation. |
| C5 Perf profile | OPEN | OPEN. Warm samples only. |
| D1–D9 Visual | OPEN | IMPLEMENTING. Dark Backtest/Research/Intel/System inspected. 390 wrap landed. Full viewport/theme/density matrix incomplete. Research holdings still below the fold. |
| B1 PIT / delisted bars | TESTING | BLOCKED EXTERNAL for missing bars. 332 of 737 ended S&P 500 PIT tickers lack local parquet. |
| B2 fills / multi-era | IMPLEMENTING | TESTING for unit/reference cases. Multi-era rerun not executed. |
| E2 Stage 2b / live scan | OPEN | BLOCKED. Fresh live scan required. `validate_all` exit 1. |
| F Independent review | OPEN | OPEN. |

Operator-owned agent monitor, three-minds paper panel, and weekly last-scan preference were not overwritten.
