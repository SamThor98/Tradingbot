# Project Apex — Wave V issue register

Date: 2026-12-28. Status values follow the Wave IV register.

Ledger quote: `plugin_live` is `regime_v2_only`. Phase-1 `control_legacy` PF mean 1.089 / worst era 0.903.

| ID | Wave IV leftover | Wave V disposition |
|---|---|---|
| A3 XSS | TESTING | TESTING. Independent SENTINEL closed non-operator sinks. Operator-owned paper/monitor counts remain. |
| C2 Intel | TESTING | TESTING. Cached intel now stamps unknown rather than fresh. Live process still blocks first compute; SWR after TTL is on disk and needs a restart. |
| C3 Hub payload | TESTING | OPEN. Live summary still unreloaded. Disk compact estimate 57,545 decoded. 50 KB not met. |
| C4 News/retest | TESTING | TESTING. Cached/stale news and retest paint partial. Background failure paths written; live process needs restart. |
| C5 Perf profile | OPEN | TESTING. Warm samples recorded. Cold-start unmeasured. |
| D1–D9 Visual | IMPLEMENTING | TESTING. 390 Research/Intel/System KPI and input defects measured fixed. Full visual reconstruction is incomplete. |
| B1 PIT / delisted bars | BLOCKED EXTERNAL | BLOCKED EXTERNAL. 186 of 737 ended unique still lack exact local bars. Membership is not price coverage. |
| B2 fills / multi-era | TESTING | OPEN. Paper fill model recorded. Multi-era and 2×2 not run. Next-open portfolio clock leak remains in `backtest.py` and is an xfail characterization. |
| E2 Stage 2b / live scan | BLOCKED | BLOCKED. Latest compare `skip`. Validator unchanged. Running scan has not replaced last_scan. |
| F Independent review | OPEN | TESTING. SENTINEL XSS_CLOSED for non-operator files. Red team kept hub 50KB, unreloaded Python, and freshness honesty open. Cockpit Live/as-of and ribbon-vs-validation were patched after that review and still need independent re-audit. |

Operator-owned agent monitor, three-minds paper panel, and weekly last-scan preference were not overwritten.
