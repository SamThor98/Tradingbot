# Project Apex — Wave V status

Date: 2026-12-28. Dashboard: `https://127.0.0.1:8182/`. No live orders were placed.

Ledger quote: `plugin_live` is `regime_v2_only`. Phase-1 top measured row remains `control_legacy` PF mean 1.089 / worst era 0.903. Empty books are not a profit factor.

The application remains **DEVELOPMENT**.

## Closed with evidence

- Government-news 390 table: computed `min-width` 576px, headers nowrap. Letter-wrap of HEADLINE is gone.
- Compact Research `#screenContextCard` stays `display: flex`. 390 holdings first visible JAKK row starts at y=673 of 844.
- Research 390 KPI grid is two columns (`169px 169px`). Intel 390 ticker input is 38px tall. System 390 KPI grid is visible and two columns (`154px 154px`).
- System blockers stay unverified until health probes finish, then settle to FIX BLOCKERS / regime blocked.
- Paper snapshot GET is snapshot-only. `fill_model=next_open_entry_gap_open_else_next_open`, `n_closed=0`, `profit_factor=null`.
- PIT coverage recount: 551 of 737 ended unique have exact local bars; 186 missing. Union full-spell cover is 81.
- 160-combination overflow matrix: no document-level `overflowX` at 3840/2560/1920/1440/1280/1024/768/390 × light/dark × comfortable/compact × five screens.
- Cached government-news and retest snapshots paint `partial`, not success. Intel cache hits stamp `data-freshness=unknown`.
- Independent SENTINEL pass closed non-operator HTML sinks. Named DTE and shadow-window sinks remain escaped. Missing DTE now paints `—`.
- Live cockpit market badge is `Computed` with last-scan as-of `2026-12-28T17:50:12`, not request-time Live. Portfolio provenance chip is `Unknown` when quote as-of is missing.
- Health ribbon is `partial` and desk Health is `Health degraded` while Validation is Fail. Dark stale-warning text measures `rgb(212, 161, 90)` on `rgb(27, 33, 30)`.

## Still open

- Operator-owned `threeMindsPaper.js` and `agentMonitor.js` still interpolate unescaped counts. Non-operator XSS was independently closed.
- Live hub summary remains on the unreloaded 12:18 process. Disk `compact_hub_payload` of the live payload is 57,545 decoded. 50 KB is not met. Process was not restarted.
- Stage 2b still fails: latest live compare verdict is `skip`. Scan job `23b1e712ac` was still running after 4998s. Last scan remains 2026-12-28T17:50:12Z, regime-blocked. Validator was not weakened.
- Multi-era and 2×2 membership/execution attribution were not run.
- `backtest.py` next-open clock still sizes, deducts cash, and books the position on the signal day. `tests/test_no_lookahead.py` xfails that leak. Production clock was not changed.
- us_all bars still end 2026-12-18. `EODHD_API_KEY` is absent.
- Cold-start latency is unmeasured.
- Discord typed-ticker live send was not operator-verified.
- `python -m ruff check .` still fails on operator-dirty `scripts/refresh_backtest_bars.py` E741. That file was not rewritten.

## Intentionally unchanged

- Strategy thresholds, plugin modes, and promotion floors.
- Operator-owned agent monitor, three-minds paper panel, and weekly last-scan preference. `weeklyHoldings.js` still has a one-line `weekly_holdings_ready` dispatch used by Research trend cells.
