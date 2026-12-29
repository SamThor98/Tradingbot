# Project Apex — remaining issues

Wave 2 continued after wave 1. These items are still open.

## Must not ship as “done”

1. Point-in-time S&P membership file and labeling when backtests fall back to the live watchlist.
2. Paper-book replay: next-open fills, traded OHLC, gap-through stops. Do not quote the 2026-12-09 ablation as edge.
3. `/api/health/deep` first probe still takes ~1.4–4 s; the 20 s cache only helps repeats.
4. Portfolio and book GETs remain unauthenticated on the local app.
5. `WEB_API_KEY` unset still allows local trade writes (`unsafe-local-user`). Safe only while bound to 127.0.0.1.
6. XSS leftovers in other `innerHTML` panels beyond three-minds paper.
7. Intel first compute ~10 s; page says so, but the workspace is still a loading card.
8. Dark theme, compact density, and the 3840–390 viewport matrix were not completed.
10. `validate_all.py --profile local --strict --skip-backtest` now passes docs governance, then fails `validate_typecheck_ratchet` on pre-existing mypy errors in `tests/test_backtest_data_refresh.py` and `tests/test_property_invariants.py`.
11. Full visual reconstruction of Research, Intel, Backtest, and System is not done.
12. Independent financial reference cases for Sharpe, drawdown, weights, and options multipliers were not re-run this wave.
13. Scan completion notices now branch on blocked / insufficient / valid zero. Confirm on the next live scan.
14. Discord approve still skips `typed_ticker`.
15. `/api/backtest-hub` p50 1.23 s, p95 4.95 s, payload 423 KB.
16. Tab-agent manual `approve()` can skip the sample gate.
17. `/api/government-news` and `/api/retest-status` still take tens of seconds. Today boot no longer waits on them, but System still will.

## Closed this wave

- Empty backtest books report `profit_factor` / `profit_factor_net` as `None` with `sample_status: empty`.
- Leaderboard sort no longer treats a missing profit factor as `0.0`.
- Promotion validator treats a missing profit factor as missing, not `0.000`.
- Allocator LIVE evaluation fails closed on exception.
- `/api/status` recomputes `diagnostics_summary.scan_outcome`.
- SaaS scan-results hydrate surfaces the API error instead of returning silently.
- Blocked-scan diagnostics no longer print `quality unknown` / `VCP unknown`.
- Empty scan table no longer reserves a 220–480 px blank shell.
- Research next-action copy no longer says Connect when Schwab is already connected and the book is simply unloaded.
- Heartbeat live path is cached for 15 s; second probe was ~18 ms.
- Today boot no longer starts government-news, job-heartbeat, retest, or three-minds fetches before status/health settle.

## Intentionally unchanged

- Strategy thresholds, plugin modes, and promotion floors.
- Locked paper-book rules.
- Live order path confirmation (`typed_ticker`).
- Existing uncommitted operator work (agent monitor, three-minds paper panel, weekly last-scan preference).
