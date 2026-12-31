# 75 — Measured market terrain adapter

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / NOT WIRED / NO PROMOTION**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. Owned files were new, so no overwrite backup was required.

This pass created only:

- `core/market_terrain.py`
- `tests/test_market_terrain.py`
- `docs/apex/omega2/75_market_terrain.md`

Routes, panels, shared nav, `research_desk.py`, scanner, scoring, backtest, exits, quality gates, config, modes, ledgers, `.env`, and Schwab/order paths were not edited. The dashboard at `https://127.0.0.1:8182/` was not restarted.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This adapter does not score a trading book.

## Reference observed

The assigned CIO Brain market sandbox is an illustrative topography: subsector tiles, importance altitude, sector colors, trading-day versus long-view, macro context, and scenario modes. This pass copied that information architecture only. It did not copy branding, proprietary datasets, synthetic importance scores, or unsupported metrics.

The local payload is an original measured terrain:

- 11 Select Sector SPDR ETFs, labeled as ETFs, not entire sectors or subsectors
- SPY as the matched market reference
- optional allowlisted theme ETFs (`SMH`, `SOXX`, `XBI`, `CIBR`, `HACK`, `ITA`, `QTUM`)
- stable taxonomy and identity colors from the source-adapter labels
- display altitude from absolute relative percentage-point moves on a **fixed** horizon scale, not causal importance
- trading-day view at horizon 1; long-view at horizons 5 and 20

## Contract

Pure JSON, `schema_id: market_terrain_v1`.

```text
build_market_terrain_payload(as_of, data_scope, audience="tenant", horizon=1|5|20, *, selected=None, include_themes=True)
apply_market_terrain_scenario(*, market_shock_pct, residual_shocks=None, tickers=None)
market_terrain_contract()
```

Rules:

- Default `audience` is `tenant` and fail-closes with `tenant_scope_required`. No disk read occurs.
- Operator callers also fail closed until `data_scope.compact_dir` is injected.
- Bars are read only through `core.driver_study_sources`. No network, live API, Schwab, or fetch.
- `as_of` accepts exact `YYYY-MM-DD` or a full ISO datetime. Trailing junk is invalid.
- Horizon must be 1, 5, or 20 matched SPY sessions. The window is the last `horizon+1` SPY dates on or before `as_of`.
- An ETF return is emitted only when every window date is present on both SPY and the ETF. Missing sessions are not spliced or forward-filled.
- Simple return is close-to-close percent. Relative move is ETF percent minus matched SPY percent, in percentage points.
- Unknown stays `null`. A measured `0.0` stays `0.0` and counts as breadth `flat`.
- Compact `close` is split-adjusted and labeled price-only.
- Payloads omit absolute paths (`abspath_omitted: true`).
- Hypothetical scenario output is a separate arithmetic calculation. Unspecified residuals stay unknown. No forecast, probability, alpha, or trade recommendation.

Display half-range, fixed by horizon and not fitted to the day's maximum:

| Horizon | View | Scale |
|---|---|---|
| 1 | trading_day | ±2.0 pp |
| 5 | long_view | ±5.0 pp |
| 20 | long_view | ±10.0 pp |

Macro context uses only cached VIX level/change on the same matched window, plus the SPY reference. `USO`, `GLD`, `TLT`, `HYG`, and `UUP` are listed unavailable when absent. No substitute series is loaded or relabeled.

## Real cached smoke, as_of 2026-12-29

Injected operator `compact_dir`. Original files were not modified. Tenant default remained `unavailable` / `tenant_scope_required` / `authorized: false`.

First horizon-1 load: **2863.5 ms**, **37515 bytes**. Cached horizon-1 reload: **42.2 ms**, **37515 bytes**. Horizon 5: **28.1 ms**, **37513 bytes**. Horizon 20: **67.6 ms**, **37761 bytes**. No absolute compact path appeared in the JSON.

All 11 sector ETFs and all 7 theme ETFs measured on every horizon. Window ends are `2026-12-29`. Price basis `split_adjusted_close`, `price_only: true`.

| Horizon | SPY window | SPY return | Breadth up/down/flat/unknown | Relative range | VIX level / change |
|---|---|---|---|---|---|
| 1 | 2026-12-28 to 2026-12-29 | -0.3128% | 3 / 8 / 0 / 0 | 2.1378 pp | 15.55 / +0.12 |
| 5 | 2026-12-21 to 2026-12-29 | +0.6548% | 10 / 1 / 0 / 0 | 5.5862 pp | 15.55 / -1.45 |
| 20 | 2026-11-30 to 2026-12-29 | +0.4571% | 6 / 5 / 0 / 0 | 9.7750 pp | 15.55 / -6.41 |

Horizon-1 leaders by relative pp: XLE +1.6129, XLB +0.5333, XLV +0.5113. Horizon-1 laggards: XLC -0.5248, XLRE -0.3734, XLK -0.3087. Selected XLE 1-session return +1.3002% versus SPY. Missing macro series: USO, GLD, TLT, HYG, UUP. These figures are measured ETF comparisons, not alpha and not a promotion input.

## Verification

From `schwab_skill/`:

- `python -m ruff check core/market_terrain.py tests/test_market_terrain.py` — pass
- `python -m ruff format --check core/market_terrain.py tests/test_market_terrain.py` — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_market_terrain.py` — **14 passed**

Covered: tenant fail-closed without file reads, strict dates, invalid horizon/audience, matched-session math, unspliced gaps, incomplete history, zero versus null breadth, close/price-only basis, VIX gap, explicit missing macros, optional themes, hypothetical residuals including stored zero, no network imports, no absolute path leak.

`validate_all.py` was not run. Live 8182 was not restarted, so the surface is unwired.

## Limitations

- Each row is an ETF proxy. Constituent breadth, subsector membership, and a complete universe are not measured.
- Same-day bars dated on `as_of` are included when present. Session-close completeness is not certified.
- Compact ETF `close` currently matches `adjusted_close` on the measured local files; the series remain price-only.
- Theme ETFs overlap sector exposures. They are listed separately and are not a subsector map.
- VIX is an index level, not a tradeable ETF and not a causal driver.
- Scenario shocks are user-specified arithmetic. They are not forecasts.
- Route and panel owners still need to host this payload. Tenant routes must not inject the operator compact root.

## Required next action

1. Root integration may add an isolated read-only route and panel. Keep tenant calls fail-closed unless a tenant-scoped path is injected.
2. Keep ETF labels, percentage-point units, fixed display scale, and Unknown versus zero.
3. Do not treat relative ETF moves as causal importance, alpha, or a trade recommendation. Plugin LIVE stays `regime_v2_only`.
