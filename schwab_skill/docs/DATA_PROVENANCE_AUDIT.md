# Data provenance audit

Sam trades long-only US equities. This note is the map of what each local dashboard number is, how old it is, and where a missing source used to look like a real print. The local dashboard is `python scripts/start_local_dashboard.py` at `https://127.0.0.1:8182/`. SaaS and order placement were not changed.

Ledger quote from `schwab_skill/signal_edge_ledger.json` (`updated` 2026-10-08): `plugin_live` is `regime_v2_only`. Floors are profit-factor mean 1.20 and worst-era 1.00. Book `bare_pre_cap` does not clear them (1.1624 / 1.0323). Book `bare_pts52w_cap37` clears them (1.2137 / 1.1054) and is the signed regime-v2 replay. `setup_confidence.promote` is false. Further plugin LIVE is unsigned. `schwab_skill/phase1_progress_signal_gate.json` is not in this checkout. The test fixture at `tests/fixtures/phase1_progress_signal_gate.json` has a stub `control_legacy` row (`pf_mean_treatment` 1.1) and is not a promotion result.

Three profit-factor stories must stay labeled when they appear on screen:

1. A phase-1 gate file row, when that file is on disk.
2. The ledger book `bare_pts52w_cap37` (1.2137 / 1.1054).
3. One backtest run's own profit factor.

## Ranked risks

### High

1. **Sector heatmap treated a missing SPY return as 0%.** `get_sector_heatmap` used `perf.get("SPY", 0.0)` after the yfinance fallback. Every sector with a positive return was then "winning." The scanner gate `get_winning_sector_etfs` already fails closed when SPY is missing. The heatmap did not. The heatmap now leaves `spy_return` and `winning` null, sets `spy_available` false, and stamps `provenance.kind` `missing`. The Research sector cards say "SPY missing" instead of a fake relative number. Discord's sector embed uses the same payload and no longer formats a null SPY as `+0.0%`.

2. **Portfolio freshness used the browser clock.** `panels/portfolio.js` called `applyFreshness` with `new Date().toISOString()`, so the positions table looked fresh on every paint. `/api/portfolio` now sends `provenance` with `as_of: null` and a note that the Schwab account payload has no per-position quote time. The chip says the quote time was not reported.

3. **Cockpit badge said "live" when `as_of` was missing.** `provBadge` in `panels/cockpit.js` used the word live as the fallback clock. It now says "as-of unknown" and uses `provenance.kind` from the DTO (`live`, `delayed`, `computed`, and the other operator kinds).

4. **Quote health called a prior close a live print.** `extract_schwab_last_price` falls through to `quote.closePrice` when there is no last or mark. `/api/health/deep` counted that as `quote_ok` and the ribbon said "Live AAPL quote returned successfully." The probe still counts a prior close as a successful read, so a closed market does not flip the connection pill to failed. `quote_health.price_basis` is `live`, `prior_close`, or `missing`. `provenance.kind` is `delayed` for a prior close, and `as_of` is the trade clock from the quote (`quoteTimeInLong` and the same keys `data_health` already reads). The ribbon text matches that basis. Stale is computed from `scan_quote_max_age_sec` (10 minutes inside the extended session, longer after the close) so a Friday print is not called stale on Saturday.

### Medium

5. **Decision-dashboard `generated_at` is page-build time.** `build_decision_dashboard_snapshot` still sets `generated_at` to `datetime.now`. The System card already preferred the signal-stack artifact time for its freshness line. `/api/decision-dashboard` now adds `provenance.kind` `backtest` (or `missing` when no artifact time exists). `provenance.as_of` is the oldest of the stack, shadow, early-stop, entry-timing, book-width, and last-scan timestamps. It goes stale 14 days after that stamp. The note says this is not the capped-replay book and not a single run.

6. **Manual book day P&L was hardcoded `0.0`.** `ManualPortfolioProvider.build` put `day_pl: 0.0` on every row, and the positions table rendered `+$0.00`. The field is now `null`, so the cell is an em dash. `/api/portfolio/manual/positions` no longer sets `as_of` to the request clock. `provenance.kind` is `manual`. Prices are still the last close used to mark the book.

7. **Risk drawdown can be a reconstructed curve.** `core/portfolio_analytics_service.py` builds `_synthetic_equity_curve` when equity snapshots are missing and labels `data_quality.drawdown_source` `current_weight_backfill`. The Risk tab already printed a warning. The route now sets `provenance.kind` to `synthetic` for that source, with `as_of` left null so the compute clock is not the equity date. A five-minute cache hit is marked stale.

8. **Scan studio can show the bundled catalog as the live list.** `FALLBACK_CATALOG` in `panels/scanStudio.js` includes rows whose mode string is `live`. It is used when `/api/scan-catalog` fails and the bootstrap JSON is empty. The panel now shows an Example badge and says the list is the bundled page copy, not the live catalog. A successful catalog response is `provenance.kind` `computed` from `core/scan_catalog.py`.

9. **Calibration demo seed can render as a win rate.** `self_study.py` recognizes the seed (12 round trips, 58.3% win rate, 2.41% average return, conviction floor 40, advisory hit rate 0.62). Settled lessons already refuse it as evidence ("Still paper — calibration demo seed is not evidence."). The calibration snapshot now sets `demo_seed` and `provenance.kind` `example`, and the panel prints that these numbers are not live round trips. The seed values stay in the file so the fingerprint test still matches. They are labeled, not deleted.

10. **Sector "updated" time was the browser clock**, including when `/api/sectors` served the last computed heatmap after a timeout. The success path now stamps `provenance` (`delayed`, or `missing` when SPY is absent) and does not invent a quote time. The timeout path sets `kind` `cached`, `stale` true, and `as_of` to the cache timestamp. The note says the rows are the last computed heatmap, not a forward-filled price.

11. **Backtest summaries are one window.** `run_backtest` returns one `profit_factor` / `profit_factor_net` for `start_date` through `end_date`. It does not split in-sample and out-of-sample. `result_metrics_summary` and `/api/backtest-hub` now include `sample_split.separated: false` and the fill note below. `core/setup_rule_search.py` `baseline_report` does keep `discovery` and `oos` apart (holdout starts `2022-01-01`). That report is not the hub summary. A test covers both facts.

12. **Onboarding paper-order step can hint a price of 100.** `POST /api/onboarding/step/test_paper_order` does `extract_schwab_last_price(quote) or 100.0` and passes that to `place_order` under `EXECUTION_SHADOW_MODE=1`. This pass did not change order placement. If that step runs without a quote, the shadow hint is $100, not a market print.

### Lower, left as-is on purpose

13. **Research feature panels forward-fill.** `research/paper_book_clean_replay.py` and `research/paper_book_ablation.py` `_ffill` copy the last finite ETF or SPY feature (`r63`, `r126`) across later empty calendar slots. They do not read a future value. They do make a missing day look like the previous day inside those studies. Changing that would change study results. It was not changed. It is not the dashboard quote path.

14. **Backtest marks use the last close at or before the day.** `run_backtest` `_price_at_or_before` uses pandas `pad` so an open position can be marked when that name has no bar on the timeline day. That is the previous close, not a future close, and it feeds equity and sizing. It was not changed.

15. **`DEMO_SIGNAL=1` injects a scanner row.** `signal_scanner.py` logs `DEMO_SIGNAL: injected test signal`. It does not run unless that env var is set. The dashboard does not badge it. Leave the env unset.

16. **Grok review and the morning note are model text.** `/api/agents/grok` returns LLM output. It is not a price. This pass did not add a badge on that panel.

17. **Book, journal, and tax routes are the paper or broker ledger**, not a fresh quote. They were not given a new badge in this pass. Settled lessons, which quotes the self-study file and the phase-1 gate, did get one.

## What each screen uses

`provenance` on an API body is `{kind, source, as_of, fetched_at, stale, stale_after_sec, note, fallback}`. `as_of` is the data clock. `fetched_at` is when this process built the payload. The UI badge reads `kind` and warns when `stale` is true or when `as_of` is older than `stale_after_sec`. It does not invent a kind.

| Screen | Panel | Endpoint | Source | Freshness |
| --- | --- | --- | --- | --- |
| Today | Scan studio | `GET /api/scan-catalog` | Computed catalog in `core/scan_catalog.py`. Bundled `FALLBACK_CATALOG` only if that call fails. | Catalog is not a quote. Example badge on the fallback. |
| Today | Scan table | `POST /api/scan`, `GET /api/status` `last_scan` | Last stored scan. Stage A rejects bars older than the stage-A max age. | Status provenance `as_of` is `last_scan.at`, stale after 36 hours. |
| Today | Pending | `GET /api/pending-trades` | Local pending-trade rows. | Existing freshness chip uses row timestamps. |
| Today | Settled lessons | `GET /api/settled-lessons` | `.self_study.json`, hypothesis ledger, `phase1_progress_signal_gate.json` when present. | `example` for the demo seed, otherwise `paper` or `backtest`. |
| Today | Grok review | `POST /api/agents/grok` | LLM text. | Not badged in this pass. |
| Research | Portfolio | `GET /api/portfolio` | Schwab account pull. | `live`, `as_of` null. No invented quote time. |
| Research | Manual book | `POST /api/portfolio/manual/positions` | Typed quantities, last close. | `manual`. Day P&L omitted. |
| Research | Risk | `GET /api/portfolio/risk-dashboard` | Computed from positions, history, and snapshots. | `synthetic` when the drawdown curve is a current-weight replay. |
| Research | Sectors | `GET /api/sectors` | Schwab daily bars, yfinance if a name fails. | `delayed`, or `cached` when the timeout path serves the last heatmap, or `missing` when SPY is absent. |
| Research | Chart / quick check | `GET /api/chart/{ticker}` | Schwab daily history, vendor fallback flagged. | `delayed` or `vendor`. `as_of` is the last bar. Stale after 7 days. |
| Research | Cockpit lanes | `GET /api/cockpit/market`, `portfolio`, `opportunities`, `blotter` | Diagnostics, account, scan cards, pending rows. Existing `Provenance` DTO. | `kind` filled from `source` (`schwab` and not stale → `live`). |
| Research | Movers | `GET /api/cockpit/movers` | Same market stack as the cockpit. | Lane badge when the payload carries provenance. |
| Intel | Position intel | `GET /api/position-intel` | Last daily close plus the option chain. Lookup with no shares is a hypothetical covered call. | `delayed`, or `cached` inside the 5-minute cache. |
| System | Health | `GET /api/status`, `GET /api/health/deep` | Token files plus one AAPL quote. | Quote kind follows `price_basis`. |
| System | Decision dashboard | `GET /api/decision-dashboard` | Validation artifacts and the last scan. | `backtest`. `as_of` is the oldest artifact time, not `generated_at`. |
| System | Calibration | `GET /api/calibration/summary` | `.self_study.json` and the hypothesis ledger. | `example` when the file is the demo seed. |
| Backtest | Hub, queue, leaderboard | `GET /api/backtest-hub`, `GET /api/backtest-runs` | Stored runs and allowlisted artifact cards. | `backtest`. One window. Stops fill on the daily close. |

## Backtest fills and sample splits

Portfolio replay (`backtest.py`):

- Entry default is `next_open` (the next session's open). `same_close` fills the signal bar's close. `resolve_entry_fill` does not read bars after the fill bar.
- Exits in `_simulate_exit` use the daily close. A low that trades through the stop while the close stays above it does not fill. `tests/test_no_lookahead.py` locks that.
- Maximum favorable and adverse excursion walk high and low. Those fields do not change the fill price.

Tab-agent book (`core/tab_agent_book.py` `walk_long_position`):

- Entry is the next open after the signal date.
- If that session's low touches the stop, the fill is `min(stop, open)`. A gap through the stop fills at the open. This book does assume a touch can fill. The test locks that rule and names it so it is not confused with the portfolio replay.

In-sample versus out-of-sample:

- Hub and `result_metrics_summary` set `sample_split.separated` false.
- `baseline_report` in `core/setup_rule_search.py` reports `discovery`, `oos`, and `all` as separate slices. Holdout entry dates are on or after 2022-01-01.

## Look-ahead

`tests/test_no_lookahead.py` fixes a date `t` and checks that crashing or dropping bars after `t` does not change the decision at `t`:

- `stage2_mask` and `is_stage_2` (the mask is what the backtest computes on the full frame and then indexes).
- `check_vcp_volume` and `compute_signal_components` on the prefix the replay passes in (`df.iloc[:idx+1]`).
- `_evaluate_backtest_entry_admit` for the stage2 family.
- `resolve_entry_fill`.
- `conviction_paper.evaluate_symbol` and `swing_paper.evaluate_symbol` at `asof`.
- `walk_long_position` does not read bars after its horizon.

Crashing the bar at `t` does change the stage-2 decision. That is the point of the last bar. No test is marked xfail. No scanner threshold was edited.

## What this pass changed

Display and tests only. Order placement, live sizing, Schwab trading calls, SaaS, billing, `paper_book_rules_v1.json`, `SCAN_ALLOW_BEAR_REGIME`, `LLM_MODEL_NAME`, and `LLM_BASE_URL` were not edited. No strategy was promoted.

Badges and stale warnings read `provenance` from the response. The Scan studio example list is the one client-side label, and it says the live catalog was not used.

## Follow-up after Sam's decisions

- The onboarding shadow step refuses when the AAPL quote is missing. It does not hint $100, and it does not call `place_order`.
- Paper-book research replays carry ETF and SPY feature gaps for at most 3 trading sessions. Older gaps stay missing and the existing finite-value checks skip them. `legacy_ffill=True` or `--legacy-ffill` restores the old unlimited fill.
- Grok responses are `kind: llm` (badge "AI-generated") with the model name and the generation time. Book calendar, tax, journal, and export status carry the same provenance object.

## Still open

- Which profit-factor story a given card is allowed to show when more than one file is on disk. The decision card says the files are artifacts. It does not retune gates.
- SaaS onboarding in `tenant_dashboard.py` still has the old $100 hint. That file was left alone because SaaS code is frozen.
