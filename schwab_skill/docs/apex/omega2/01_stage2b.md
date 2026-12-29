# 01 — Stage 2b forensics

**Status:** root cause found. The measurement defect is fixed. The Stage 2b gate still fails, now at 97.5%, because the live Stage 2 population no longer matches the offline population.

Ledger: `plugin_live = regime_v2_only`. Threshold (1.0% buffer) and acceptance band (29.9–90.0%, p10–p95 of offline daily rates) are unchanged.

## Root cause

The 231/1142 = 20.2% figure is arithmetically faithful to the old formula and is not a valid would-filter rate.

1. **Measurement defect (the direct cause of 20.2%).** The old formula was `entry_timing_blocked / (entry_timing_blocked + stage_a_candidates)`. The numerator counts only Stage 2 names. The denominator also counts 905 horizon-only research admits that `signal_scanner.py` exempts from enforcement. 876 of those 905 had `breakout_buffer_low` and were kept anyway. On the enforceable Stage 2 set the rate is **231/237 = 97.5%**.
2. **Population mismatch (why the corrected rate is also out of band).** Offline trades are breakout-confirmed: 16,381 of 16,402 replay rows have a buffer of at least 0. Live scans stopped applying breakout confirmation on 2026-08-24. Today `BREAKOUT_CONFIRM_ENABLED=true` is ignored unless the operator selects the `breakout_confirm` strategy. Without that step, every Stage 2 name reaches the buffer check.
3. **Market conditions (secondary).** The scan used a partial 2026-12-28 bar with SPY 0.05 above its 200 SMA. The same Stage 2 set was 90.8% (216/238) on the completed 2026-12-24 bar.

| Hypothesis | Verdict |
|---|---|
| Incorrect measurement | **Primary cause** |
| Implementation defect | **Yes**: the comparator was last changed 2026-07-21 and was never updated for research-sleeve admits |
| Different live and offline populations | **Yes**: breakout confirmation is absent live |
| Invalid historical expectation | **Partly**: the band is valid for breakout-confirmed entries and invalid for the unconfirmed Stage 2 universe |
| Actual market distribution | Secondary: 90.8% to 96.7% within the same day |
| Configuration divergence | The entry-timing profile matched. Breakout confirmation diverges through scan selection |
| Data-quality differences | Not a cause |
| Model drift | Not a cause: the rule is a fixed formula, and the post-June distribution matches history |

## Scan under investigation

`webapp/webapp.db` `app_state.last_scan`, job `23b1e712ac`, scan_id `931fc015c58b`, finished 2026-12-28T19:59:36Z. The comparison scan is `prev_scan`, job `f836fb5b54`, scan_id `7e455768bfe9`, finished 13:44:43Z.

| Field | 13:44 scan | 19:59 scan |
|---|---|---|
| Strategies requested | trend_breakout, weekly_swing | trend_breakout, pead_primary, 14 horizon sleeves |
| `want_breakout_quotes` | false | false |
| Stage 2 evaluated / would-filter | 238 / 216 | 239 / 231 |
| `entry_timing_blocked` | 216 | 231 |
| `pts_52w_cap_blocked` | 4 | 2 |
| Stage 2 admits kept | 18 | 6 |
| `horizon_admitted` | 40 | 905 |
| `stage_a_candidates` | 58 | 911 |
| Legacy rate | 216/274 = 78.8% (pass) | 231/1142 = 20.2% (fail) |
| Corrected rate | 216/234 = 92.3% (fail) | 231/237 = 97.5% (fail) |
| SPY / 200 SMA | 740.23 / 737.04 | 737.44 / 737.39 |
| Last bar | 2026-12-24, complete | 2026-12-28, partial |

## Decision pipeline

1. **Regime.** The scan stops if SPY is at or below its 200 SMA (`SCAN_ALLOW_BEAR_REGIME=false`) or the live regime-v2 score is below 55 (it was 65.82, bucket medium).
2. **Arms.** `core/scan_catalog.scan_arm_flags` maps the selected strategies. `trend_breakout` enables Stage 2. Only `breakout_confirm` sets `want_breakout_quotes`. `scan_timeframe=weekly` is a label; Stage A always uses daily bars.
3. **Executable pass.** `_run_coverage_stage_a` evaluates all 1,501 tickers on 420 calendar days of Schwab bars with no horizon sleeves.
4. **Data gates.** Empty frame, fewer than 50 bars, or last bar older than 4 days rejects the ticker.
5. **Stage 2.** Close > SMA50 > SMA150 > SMA200, SMA200 slope positive over 18 days, close at least 85% of the 252-session high.
6. **Entry-timing metric.** `breakout_buffer_pct = round((close[-1] - high[-2]) / high[-2], 4)`. `would_filter` when below 0.01. A missing buffer passes. SMA50 rules are disabled.
7. **Pre-gates.** VCP and sector gates are shadow. Breakout confirmation was off for this scan.
8. **Enforcement.** In live mode a Stage 2 name with `would_filter` becomes `entry_timing_blocked`. Horizon-only and PEAD-only admits skip this.
9. **Post-gates.** `pts_52w_cap` (live, 37) can remove a name that passed entry timing. The early-stop gate is shadow.
10. **Horizon sidecar.** A second pass on 560 calendar days adds horizon-only admits for tickers that failed Stage 2. Their penalties increment `entry_shadow_would_filter_any`, and they are included in `stage_a_candidates`.
11. **Compare.** `extract_live_entry_shadow_metrics` computes the rate and `compare_live_to_offline` checks the band, with 1 pp slack for `live_enforcement`.

## Observation-level attribution

`validation_artifacts/omega2/stage2b_observations.jsonl` has one row for each of the 1,501 tickers, taken from `feature_store`. The 1,142 legacy observations are the rows with `in_legacy_denominator=true`.

| Outcome | Count | Legacy denominator | Corrected denominator | Numerator |
|---|---:|---|---|---|
| `blocked`: Stage 2, buffer below 1% | 231 | yes | yes | yes |
| `passed`: Stage 2, buffer at least 1% | 6 | yes | yes | no |
| `exempt_would_filter`: horizon admit, buffer below 1% | 876 | yes | no | no |
| `exempt_pass`: horizon admit, buffer at least 1% | 29 | yes | no | no |
| `passed_then_blocked_later`: `pts_52w_cap_blocked` (COKE, PLMR) | 2 | no | no | no |
| `excluded_not_stage2` | 344 | no | no | no |
| `excluded_data_or_error`: 7 `df_empty`, 3 `too_few_candles`, 3 `bars_stale` | 13 | no | no | no |

- The six passing names are DLTR, SBUX, BAH, HCSG, SPNT and UFPT, with buffers from 1.08% to 1.96%.
- 904 of the 905 horizon admits are independently tagged `horizon` in `.shadow_signal_tags.jsonl`. All 46 shortlisted names carry the same family in `last_scan`.
- All 911 stored buffers agree with their `would_filter` flag and with the 2026-12-24 prior high in local bars.
- **Missing data:** `feature_store.log_stage_a_result` stores `entry_timing_shadow` only for admitted names. The 231 blocked tickers and their decision are known, but their buffer values were not saved.
- Horizon hits overlap. The most common were `tsmom_12m` (714), `monthly_position` (367), `weekly_reversal` (247) and `pullback` (216).
- Of the 231 blocked names, 198 were also blocked in the morning scan and 16 had passed it.
- Counting every would-filter flag across all 1,142 gives 1,107/1,142 = 96.9%.

## Live versus offline

| Dimension | Live scan | Offline `control_legacy_aug` |
|---|---|---|
| Input bars | Schwab daily, partial intraday bar | Schwab daily for trades; yfinance unadjusted bars for replay metrics |
| Universe | 1,501 current SP1500 | 1,503 SP1500 names; 1,440 shared with live |
| Window | One session, 2026-12-28 | Five eras, entries 2015-10-16 to 2026-06-29 |
| Unit | One ticker in one scan | One realized backtest trade |
| Stage 2 | `is_stage_2`, 0.85 / 18 days | Same function; July defaults 0.85 / 20 days, and the run's `.env` was not recorded |
| Breakout confirmation | Off | On (`breakout_enabled` in the July backtest) |
| VCP and sector | Shadow | Shadow by default |
| Entry timing | Live, 1.0% | Off during the backtest, applied afterward at 1.0% |
| `pts_52w` cap | Live at 37, after entry timing | Off |
| Regime | SPY above 200 SMA plus regime v2 | SPY above 200 SMA |
| Missing buffer | Passes | Trade dropped (31 of 16,433 not replayed) |
| Numerator | `entry_timing_blocked` | Trades with buffer below 0.01 (9,533) |
| Denominator | Old: blocked + all Stage A. New: blocked + Stage 2 admits | 16,402 replayed trades |
| Duplicates | None; each ticker counted once | None; 0 repeated ticker-dates |
| Plugin versions | No version stamp; profile string only | Cache written 2026-07-07 |

The buffer formula is identical in the July code and today. Other plugin modes recorded on the scan (`rank_filter_v2` live, `quality_gates` soft, several shadow rankers) act after Stage A. The scan also used `quality_min_signal_score=50` while `.env` says 52, which is a downstream per-scan override.

## Historical evidence

`validation_artifacts/omega2/stage2b_history.json` joins each `live_enforcement` evidence row to its `feature_store` scan.

| Period (watchlist at least 500) | Scans | Median legacy | Median corrected | In band, legacy / corrected |
|---|---:|---:|---:|---|
| 2026-06-28 to 08-20, breakout confirmation on | 59 | 72.9% | 72.9% | 58 / 58 |
| 2026-08-24 to 09-04, confirmation off, no sidecar | 16 | 92.0% | 92.0% | 7 / 7 |
| 2026-10-08 to 12-28, sidecar era, fully attributable | 30 | 68.1% | 90.4% | 22 / 17 |
| December 2026 | 9 | 69.4% | 91.3% | 8 / 4 |

In the sidecar era, 11 earlier passes become failures and 6 earlier failures become passes. The recent passing history was held inside the band by dilution from about 40 to 130 `weekly_swing` admits. Six sidecar-era scans are left out of that row because PEAD-only counts were not recorded. Two scans in the first row ran before the 9:30 ET breakout-confirmation start time and had no confirmation.

## Reconstruction from local bars

`validation_artifacts/omega2/stage2b_reconstruction.json` is a **reconstruction** from `D:\TradingBot\data\eodhd\compact\eod`.

- It does **not** reproduce 231/1142, because local bars end on 2026-12-24. The stored `feature_store` rows reproduce 231/1142 exactly.
- On the morning scan, all 58 stored buffers match exactly and Stage 2 membership agrees on 1,490 of 1,499 tickers.
- Replay buffers match on 99.5% of overlapping rows. 72.4% of replay rows fall inside the reconstructed Stage 2 mask, so the historical panel is approximate.

| Reconstructed population | Pooled | Daily p10 | Daily p50 | Daily p95 | Days above 90% |
|---|---:|---:|---:|---:|---:|
| Offline eras, all Stage 2 | 86.7% | 70.5% | 91.1% | 98.6% | 54.8% |
| Offline eras, Stage 2 + breakout confirmed | 59.0% | 44.4% | 65.4% | 87.0% | 2.3% |
| 2026-06-30 to 12-24, all Stage 2 | 85.9% | 73.7% | 88.1% | 97.6% | 39.2% |
| 2026-06-30 to 12-24, Stage 2 + breakout confirmed | 52.3% | 39.6% | 53.3% | 70.2% | 0.0% |

Adding breakout confirmation back to the same bars recovers the offline 58% level. For the morning scan, the breakout-confirmed subset of its Stage 2 names was 108 blocked out of 126 (85.7%), inside the band.

## Side findings

- **`profile=off` in the validator.** An earlier session set `$env:ENTRY_TIMING_SHADOW_MODE='off'` for a debugging command and then ran `validate_all.py` four times in that shell (20:11, 20:18, 20:40, 20:48 UTC). The comparator reads the mode stored on the scan, so the verdict was unaffected. The check passes now.
- **Overwritten compare artifact.** The 20:56 UTC `post_scan` row (watchlist 200, 2 signals, no mode) matches `FAKE_DIAGNOSTICS` in `tests/test_scan_to_execute.py`. That test isolates SQLite, but `webapp/main.py` `_scan_worker` still writes the real compare artifact and evidence log.
- **Later blocks.** Names rejected by `pts_52w_cap` after passing entry timing are missing from the denominator. Including them gives 231/239 = 96.7%. I left this as is.

## Code change

There is no `entry_timing_shadow.py`. I treated `core/entry_timing_live_compare.py` as the entry-timing shadow module because it owns the measurement.

- `core/entry_timing_live_compare.py`: in live mode the denominator is now `entry_timing_blocked + stage_a_candidates - exempt admits`. Exempt admits are `horizon_admitted + horizon_cross_section_trimmed` and `pead_primary_admitted - overlap_with_stage2`. The old rate is kept as `legacy_would_filter_pct` and `legacy_compare_denominator`. Shadow-mode scans with research admits get a warning. New evidence rows store the blocked count, denominator, exempt count, legacy rate and breakout-arm flag. `attribute_stage_a_observations` builds per-ticker rows.
- `scripts/compare_live_entry_shadow_to_offline.py`: prints the exempt count and legacy rate, and accepts `--attribution-out PATH` to write per-ticker JSONL.
- `tests/test_omega2_stage2b.py`: 10 tests.

Before: 231/1142 = 20.2%, fail. After: 231/237 = 97.5%, fail.

## Proposed patches outside my ownership

**`signal_scanner.py`, explicit counters.** After `diagnostics["stage_a_candidates"] = len(stage_a_candidates)`:

```python
    _enforced = [c for c in stage_a_candidates if not _is_research_entry_family(c.get("entry_family"))]
    diagnostics["stage_a_enforceable_candidates"] = len(_enforced)
    diagnostics["entry_shadow_enforceable_would_filter"] = sum(
        1 for c in _enforced if isinstance(c.get("entry_timing_shadow"), dict) and c["entry_timing_shadow"].get("would_filter")
    )
    diagnostics["breakout_confirm_applied"] = int(bool(breakout_enabled) and bool(scan_arms.get("want_breakout_quotes")))
```

The comparator can then use these counters directly, including in shadow mode.

**`signal_scanner.py`, breakout confirmation (operator decision).** If the live book should match the offline book, restore confirmation for the Stage 2 arm:

```python
        apply_breakout = bool(breakout_enabled) and not shadow_only_admit and bool(want_stage2)
```

This changes which names are tradable and adds one quote request per Stage 2 name, so it needs operator approval.

**`feature_store.py`.** In `log_stage_a_result`, store `result.get("entry_timing_at_stage2")` when `ok` is false, and store `entry_family` for admitted rows.

**`webapp/main.py` or the test fixture.** Stub `write_live_entry_shadow_compare_report` and `_harvest_experiment_scan` in `tests/test_scan_to_execute.py`, or skip the write when `PYTEST_CURRENT_TEST` is set.

## Verification

- `python -m ruff check core/entry_timing_live_compare.py scripts/compare_live_entry_shadow_to_offline.py tests/test_omega2_stage2b.py`: passed.
- `python -m pytest -q --override-ini addopts= tests/test_omega2_stage2b.py tests/test_entry_timing_live_compare.py tests/test_entry_timing_shadow.py tests/test_plugin_shadow_evidence.py`: 37 passed.
- `python scripts/compare_live_entry_shadow_to_offline.py --attribution-out <temp>`: 231/237, 97.5%, fail, exit 1. I did not pass `--write-artifact`, so the stored compare artifact and evidence log were not modified.
- `validate_all.py` was not run because it rewrites the compare artifact.

## Evidence

- `validation_artifacts/omega2/stage2b_observations.jsonl`
- `validation_artifacts/omega2/stage2b_summary.json`
- `validation_artifacts/omega2/stage2b_corrected_compare.json`
- `validation_artifacts/omega2/stage2b_history.json`
- `validation_artifacts/omega2/stage2b_reconstruction.json`
- `validation_artifacts/omega2/stage2b_scan_snapshot.json`, `stage2b_prev_scan_snapshot.json`
- `validation_artifacts/omega2/stage2b_evidence/` (copies of the source artifacts)
- `validation_artifacts/entry_timing_replay_cache_control_legacy_aug.json`
- `validation_artifacts/plugin_shadow_evidence/shadow_scans.jsonl`

## Limitations

- Buffer values for the 231 blocked names are unavailable, so the breakout-confirmed share of the 19:59 scan cannot be measured.
- The running dashboard keeps the old comparator until it restarts.
- Existing evidence-log verdicts were not rewritten.
- If `scan_primary_provider_mode=hard` removes names, `horizon_admitted` is counted after that removal. It was `allow` here.
- The reconstruction uses today's universe and split-adjusted EODHD bars.

## Required next action

The operator needs to choose which population Stage 2b should police. Either restore breakout confirmation on the live Stage 2 arm, or approve a separately derived reference for the unconfirmed Stage 2 universe. Until then the gate will usually fail on ordinary scans.
