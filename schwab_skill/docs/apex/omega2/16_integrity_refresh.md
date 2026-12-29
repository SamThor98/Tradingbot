# 16 — Data-integrity bundle refresh

Date: 2026-12-28. Refresh of the recovered integrity inputs so the RT-04 gate measures the latest completed session, plus a standalone CLI fix so a no-dates run uses the same anchored bundle window as `validate_all`. Plugin modes, `.env`, the promotion ledger, historical research artifacts, `scripts/validate_all.py`, `backtest.py`, and `research/price_source.py` were left unchanged. No live order was placed. Thresholds were not weakened. `validate_all` was not run.

Ledger quotes, unchanged: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. Phase-1 `control_legacy` PF mean 1.089 / worst era 0.903 remains the documented same-close measurement. `phase1_progress_signal_gate.json` still ranks only measured samples.

## Status

**Bundle refreshed. Standalone no-dates CLI now anchors to that bundle and passed.**

The previous bundle ended 2026-12-24. It is preserved at `validation_artifacts/omega2/data_integrity_inputs_frozen_20261224/` with the original `pm_sha256` `54fa0476cf62f916ac19bf3edf231e66d7a3fe9f266c907cca851348137c2a88`. The live bundle now ends on the latest completed session, 2026-12-28.

The first no-dates CLI run used a rolling 365-day window 2025-12-29 to 2026-12-29. That window cannot hold `DATA_INTEGRITY_MIN_HISTORY_BARS=260`, so history coverage was 0/20 and the step exited 1.

`scripts/validate_data_integrity.py` now treats unset CLI and env dates as the implicit window. The default span is `max(420, ceil(min_bars * 365 / 250) + 30)` calendar days, matching `validate_all`. When the recovered bundle loads, that request is replaced by the bundle window, the report records `anchored: true`, and a bundle that ends before the latest completed session still fails stale. Explicit `--start-date` / `--end-date` pairs, including a 365-day window that ends today, stay as requested.

The rerun of `python scripts/validate_data_integrity.py` with no dates anchored to 2025-11-03 through 2026-12-28 and **passed** with exit 0. Prediction-market coverage is 382/840 = 45.4762%, above the 25% floor.

## Evidence

Commands, from `schwab_skill/`:

- `.\.venv\Scripts\python.exe scripts/report_data_coverage.py --recover-integrity --no-report --budget-seconds 1200`
- Schwab sidecar refetch after correcting the inclusive session-end bound
- `.\.venv\Scripts\python.exe scripts/validate_data_integrity.py` (first run, 365-day window, failed)
- `.\.venv\Scripts\python.exe scripts/validate_data_integrity.py --implicit-window` (passed)
- `.\.venv\Scripts\python.exe -m ruff check scripts/validate_data_integrity.py tests/test_omega2_data_coverage.py`
- `.\.venv\Scripts\python.exe -m pytest -q --override-ini addopts= tests/test_omega2_data_coverage.py tests/test_omega2_redteam_validation.py::test_rt04_hash_mismatch_refuses_bundle tests/test_omega2_redteam_validation.py::test_rt04_explicit_365_day_window_is_not_substituted tests/test_data_integrity_gate.py`: 27 passed
- `.\.venv\Scripts\python.exe scripts/validate_data_integrity.py` (after the CLI fix, no dates, passed)

Artifacts:

- `validation_artifacts/omega2/data_integrity_inputs/` (current universe, Polymarket snapshots, Schwab history, manifest)
- `validation_artifacts/omega2/data_integrity_inputs_frozen_20261224/` (immutable prior bundle)
- `validation_artifacts/omega2/data_integrity_inputs.bak-20261229T010157Z/`
- `validation_artifacts/data_integrity_20261229T011614Z.json` (first no-dates CLI, 365-day window, failed)
- `validation_artifacts/data_integrity_20261229T012044Z.json` (`--implicit-window`, passed)
- `validation_artifacts/data_integrity_20261229T012748Z.json` (no-dates CLI after the fix, passed)
- `validation_artifacts/omega2/integrity_refresh.json`

Sources: Schwab `pricehistory` for the frozen 20-ticker universe (`SCHWAB_ONLY_DATA=true`, no yfinance fallback) and public Polymarket gamma events plus data-api v2 prices-history. No synthetic rows.

| Bundle field | Value |
|---|---|
| Window | 2025-11-03 to 2026-12-28 |
| Latest completed session | 2026-12-28 |
| Universe | 20 tickers from `experiments/pm_ab_frozen_universe_2024-01-01.json` |
| PM rows | 9,536 |
| Synthetic PM rows | 0 |
| `universe_sha256` | `425378caebc6fd740ad769f3781c090370bed926fdf20bdedfa012d306615556` |
| `pm_sha256` | `b161ff49b04947880daedae8f05cfcd50609ce15bb8ea9ab25805b65e45afd9f` |
| `schwab_history_sha256` | `0e8d5f68c057ebbe6ca5dc90524434188a4334c858ae02cfba5b4716fdbd83f9` |
| Schwab bars | 20/20 tickers, 289 sessions each, last bar 2026-12-28 |

A first Schwab pull that passed `end_date=2026-12-28` stopped at 2026-12-24 because a date bound is midnight UTC and drops that session's bar. The recovery path now uses an inclusive end-of-day bound. The stored sidecar was refetched; no prices were filled in.

## Gate outcomes

Thresholds unchanged: history coverage 95%, 260 bars, PM coverage 25%, silent fallbacks 0, synthetic PM rows 0.

### First no-dates run, before the CLI fix

Window: 2025-12-29 to 2026-12-29. Bundle loaded. Not anchored.

| Check | Result | Threshold |
|---|---|---|
| History coverage | 0/20 (0%) | 95% |
| PM coverage | 0/0 (0%) | 25% |
| Synthetic PM rows | 0 | 0 |
| Silent fallbacks | 0 | 0 |
| Providers | Schwab 20 | — |

Outcome: **failed**, exit 1. Failures: `history_coverage_below_threshold:0.0000<95.0000`, `pm_coverage_below_threshold:0.0000<25.0000`. Schwab returned bars for all 20 names; none had 260 bars inside the 365-day window. PM matching never ran because no ticker cleared the bar floor.

### No-dates run after the CLI fix

Requested window: 2025-11-04 to 2026-12-29. Substituted bundle window: 2025-11-03 to 2026-12-28. `window_source: bundle_manifest`. `bundle_end_date` equals `latest_completed_session` 2026-12-28, so the stale check did not fire.

| Check | Result | Threshold |
|---|---|---|
| History coverage | 20/20 (100%), all Schwab | 95% |
| PM coverage | 382/840 (45.4762%) | 25% |
| Synthetic PM rows | 0 | 0 |
| Silent fallbacks | 0 | 0 |
| Matches within 24h | 366 | — |

Outcome: **passed**, exit 0. The earlier `--implicit-window` run measured the same window and the same coverage.

## Universe concentration

The 20-ticker list was not changed. The pass is still narrow.

Each ticker contributed 42 sampled sessions. Match counts:

| Group | Tickers | Matches | Share of 382 |
|---|---|---|---|
| Mega-cap technology | AAPL, MSFT, GOOGL, AMZN, META, NVDA, TSLA | 294 | 76.96% |
| JPM | JPM | 22 | 5.76% |
| Remaining 12 | V, UNH, HD, PG, MA, DIS, BAC, XOM, CVX, KO, PEP, WMT | 66 | 17.28% |

The seven mega-cap technology names matched all 42 sampled sessions. The other twelve names outside JPM matched 3 to 8 of 42 sessions each. On the 13 names outside mega-cap technology, coverage is 88/546 = 16.12%, below the 25% floor. The aggregate 45.48% pass is carried by mega-cap technology. Equity prediction markets on Polymarket still start around late 2025, so this gate says nothing about earlier eras.

Recommendation, without changing the universe in this assignment: keep the frozen 20-ticker file for the PM A/B experiment, and add a separate breadth check that the non-mega-cap names, or a broader liquid universe, also clear a declared floor. Do not treat a mega-cap-carried 25% pass as evidence that prediction-market coverage is adequate for the rest of the book.

## Limitations

- `validate_data_integrity.py` still fetches Schwab history live. The sidecar is provenance for this refresh; the gate does not read it.
- Polymarket recovery is a new public snapshot, not a splice of the frozen 2026-12-24 file. Window start moved from 2025-10-30 to 2025-11-03 because the 420-day span is anchored to the new end date.
- `validate_all.py` was not run, per this follow-up.

## Required next action

1. Keep plugin LIVE blocked. This refresh does not change the promotion ledger.
2. Decide whether the integrity gate should also require coverage outside mega-cap technology before a pass is treated as broad.
