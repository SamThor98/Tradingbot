# 18 — Stabilization and delivery

Date: 2026-12-28. Status: **DEVELOPMENT / NO PROMOTION**.

The dashboard at `https://127.0.0.1:8182/` was not restarted. No plugin mode, `.env` value, ledger, phase-1 gate, or canonical `.backtest_results.json` was changed. No live order was placed. Operator-owned dirty files were preserved. `webapp/static/panels/threeMindsPaper.js` and `webapp/static/panels/agentMonitor.js` were not edited.

Ledger quotes, unchanged (`signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`):

- `plugin_live`: `regime_v2_only`
- floors: PF mean ≥ 1.20 and worst-era PF ≥ 1.00
- signed capped replay: PF mean 1.2137 / worst era 1.1054
- `phase1_note`: phase-1 ranks only measured samples

`phase1_progress_signal_gate.json` (sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`) still ranks `control_legacy` at PF mean **1.089** / worst era **0.903**. `breakout_vol_120` remains in `unranked_insufficient_sample`. Empty books are not a profit factor.

HEAD is `bc9f3473ebcd5eac5a2d209f8476f99791601f82`. Disk identity after this cycle: revision `bc9f3473ebcd`, backend tree `35f6c444b64f`, methodology backtest `8a5de089a85e`, `repo_uncommitted: true`. Live process identity is still tree `1cf92a7ec323`, revision `39c02b8`, started `2026-12-29T03:24:19.987113+00:00`. CSS/JS on 8182 are current because static files are served no-cache. Python routes on the live process are not.

## Verdict

Engineering defects NR-01, NR-03, NR-04, and NR-05 are closed on the current tree with regression tests. NR-02 remains a recorded limitation: replay cannot model the pre-report window without schedule vintages. Stage 2b still **fails** at 225/229 = 98.3%. Authority still **blocks** release on unsigned `QUALITY_GATES_MODE=soft` and unsigned `PTS_52W_CAP_MODE=live`. None of the four operator 2x2 cells clears the numeric floors. Plugin LIVE stays blocked. `plugin_live` stays `regime_v2_only`.

## Evidence inventory

Later JSON overrides earlier markdown. Historical packs are not current release truth.

| Artifact | mtime UTC | sha256 | Scope |
|---|---|---|---|
| `docs/apex/omega2/00_brief.md` | 2026-12-28T21:36:06Z | `885eaae8…cf9ab` | brief |
| `docs/apex/omega2/02_multi_era.md` | 2026-12-28T23:31:50Z | `d8f43cae…b306d` | first campaign; superseded by v2 JSON |
| `validation_artifacts/omega2/experiments_v2/summary.json` | 2026-12-29T02:58:08Z | `f3fe9022…54bc32` | operator 2x2 cells |
| `validation_artifacts/omega2/experiments_v2/analysis.json` | 2026-12-29T03:33:56Z | `83024d27…0f257f` | full-precision 2x2 |
| `docs/apex/omega2/15_redteam_research_fixes.md` | 2026-12-29T02:59:06Z | `5744b1d6…65877e` | v2 rerun narrative |
| `docs/apex/omega2/17_red_team_recheck.md` | 2026-12-29T02:41:04Z | `a930655b…0b74` | NR-01..05 open at that time |
| `validation_artifacts/omega2/runtime_bench_stabilization_current.json` | 2026-12-29T04:24:44Z | `7b58beba…df54b` | live tree `1cf92a7ec323`, 221/221 HTTP 200 |
| `validation_artifacts/omega2/artifact_registry_pre_stabilization.json` | 2026-12-29T00:00:36Z | `fee7ca39…f758` | preserved old registry |
| `validation_artifacts/omega2/artifact_registry_stabilization.json` | 2026-12-29T04:49:08Z | `829a563f…be4093` | rebuilt; ranking/promotion eligible 0 |

The before/after bench pair (`runtime_bench_stabilization_before.json`, `runtime_bench_stabilization_after.json`) is an older identity (`after` tree `10b8abd137b1`) and is not compared with the current tree as proof of improvement.

## Quantitative baseline

Full precision from `analysis.json`. Sample: preregistered 1,201 tickers. Primary cell `op_pit_next_open`: 5,643 trades, event-risk live blocks 555. No cell clears both floors. The 2x2 was **not** rerun after this cycle's TIVO / event-risk diagnostic patches. Current methodology id is `8a5de089a85e`.

| Cell | PF mean | Worst-era PF | Trades |
|---|---:|---:|---:|
| fixed + same close | 1.0360 | 0.8903 | 5825 |
| PIT + same close | 0.9738 | 0.7734 | 5726 |
| fixed + next open | 1.0014 | 0.8577 | 5740 |
| PIT + next open | 0.9551 | 0.7838 | 5643 |

PF mean effects: membership −0.0622 (same close) / −0.0463 (next open); execution −0.0346 (fixed) / −0.0187 (PIT); interaction +0.0159. Membership remains confounded by 93/689 fixed names with no verified bars in `late_bull`. Independent ten-position books inside 120-ticker chunks are not one portfolio. These figures are not promotion evidence.

## NR / RT status

| ID | Status | Evidence |
|---|---|---|
| NR-01 Discord lease | Closed | `place_discord_approved_order` enters `order_env_lease`. Tests: `tests/test_omega2_interlock.py`, `tests/test_wave3_discord_approval.py`. Broker stubbed. |
| NR-02 pre-report replay | Open limitation, now recorded | Replay still cannot see future schedule vintages. Diagnostics now set `event_risk_pre_report_unmodelled` and `event_risk_window: post_report_only`. Test: `test_future_announcement_does_not_leak_into_distance`. |
| NR-03 TIVO prior spell | Closed | `_publish_resolved_membership` keys eligibility to each spell. Test: `test_tivo_prior_spell_eligibility_is_prefix_invariant`. |
| NR-04 stale registry | Closed on a new path | Old registry copied. New registry methodology `8a5de089a85e`, 1,830 artifacts, ranking eligible 0, promotion-consideration eligible 0. |
| NR-05 unmeasured PF | Closed | `_metrics` nulls mean/worst when any traded era PF is null/non-finite. Fixtures cover inf, invalid, null, no-loss, zero-trade, mixed. |
| RT-12 visual | Remeasured | See P1. Live Python identity still pre-restart. |
| RT-13 regression | Updated | Full pytest 2,858 passed / 2 failed / 2 skipped. Failures are the price-cache pair below. |
| Stage 2b | Still failed | 225/229 = 98.3% outside 29.9–90.0%. Legacy diluted rate 225/1143 = 19.7%. Band unchanged. |
| Authority | Still blocked | `inspect_effective_config --strict` exit 1. |

Read-only signal-edge pass on the three quantitative files: `backtest.py` and `backtest_intelligence.py` add the pre-report unmodelled flag and post-report-only window; `research/price_source.py` makes spell membership prefix-invariant. Scanner filters, ranking, exits, and plugin modes were not changed. No PF was recomputed or claimed.

## Stage 2b

Command: `python scripts/compare_live_entry_shadow_to_offline.py --attribution-out validation_artifacts/omega2/stage2b_attribution_stabilization.jsonl`  
Exit 1. Attribution rows: 1,501. Exempt research admits removed from the denominator: 914.

Keep the gate failed. Operator options, not applied:

1. Restore live breakout confirmation so the live population matches the offline breakout-confirmed book.
2. Derive a new unconfirmed Stage 2 reference band. That is a policy change.
3. Leave the current band and keep Stage 2b failed.

## Data integrity and caches

| Check | Result |
|---|---|
| Implicit window, anchored 2025-11-03..2026-12-28 | Pass. History 20/20. PM 382/840 = 45.4762%. Bundle end = latest completed session 2026-12-28. Artifact: `validation_artifacts/omega2/data_integrity_stabilization_implicit_20261229T051018Z.json` |
| Explicit 2025-12-28..2026-12-28 | Fail-closed. History 0/20, PM 0. Artifact: `validation_artifacts/omega2/data_integrity_stabilization_explicit_20261229T051045Z.json` |
| Compact `data/eodhd/compact` AAPL/MSFT/SPY last bar | 2026-12-28 |
| `D:\TradingBot\price_cache` AAPL/MSFT/SPY last bar | 2026-12-24 (stale versus compact) |
| `us_all` compact AAPL/MSFT last bar | 2026-12-18 |

`validate_all` implicit integrity also passed and wrote `validation_artifacts/data_integrity_local_20261229T051544Z.json`. Skip was not treated as pass.

## P1 dashboard

Live CSS/JS remeasure: `validation_artifacts/omega2/visual_matrix_stabilization_after_contrast.json`. 100 combinations, widths 390/768/1024/1440/3840, light/dark, compact/comfortable, five screens. Document/body/main overflow 0. Offscreen 0. Provenance truncation 0. Light contrast failures 0. Dark contrast failures 0. Loading probes settled at 1440 and 390, including Backtest 390. Today stale probe: `stale_count` 3 with `#scanProvenance > p.stale-data-warning`. Research hint: `Recorded 0s ago`, value `Loaded`. Provenance badge still reports Unknown when the portfolio payload has no `as_of`; that remains honest.

Screenshots: `validation_artifacts/omega2/visual/stab_ac_*.png`.

Holdings: 20/20 loaded, first row starts above the fold in 20/20, fully visible in 16/20. The four 390 research combos have `first_row_top` 741.6–759.5 against fold 783, so the first row is not fully on screen. Same measurement as the pre-contrast matrix.

Isolated TestClient on current code (not the live process):

| Route | Decoded bytes |
|---|---:|
| `/api/scan/status` | 2,495,890 |
| `/api/scan/status?view=summary` | 55,396 |
| `/api/scan-lifecycle` | 2,496,836 |
| `/api/scan-lifecycle?view=summary` | 56,342 |

Live unre-started process still returns 1,241,296 decoded bytes for `/api/scan/status`, and `?view=summary` is ignored until restart. Current bench (`runtime_bench_stabilization_current.json`): 221/221 HTTP 200, hub summary 54,823 decoded, Intel completion 22.297 s, scan/status 1,241,296 decoded. A same-profile after-bench was not run because the process was not restarted.

## Tests and validators

| Command | Result |
|---|---|
| `python -m pytest -q --override-ini addopts= -p no:cacheprovider --tb=line` | 2 failed, 2,858 passed, 2 skipped, 530.14 s |
| Targeted NR/P1 modules listed in inventory | 179 passed |
| `node --test tests/js/*.test.mjs` | 234 passed |
| `python -m pytest -q --override-ini addopts= tests/e2e` | 30 passed |
| `python -m ruff check .` | pass |
| `python scripts/validate_typecheck_ratchet.py` | PASS, `current_errors=0 baseline_max=0`, 338 files |
| `python scripts/inspect_effective_config.py --strict` | exit 1 |
| `python scripts/validate_all.py --profile local --strict --skip-backtest` | exit 1 at `inspect_effective_config`. Summary: `validation_artifacts/validate_all_20261229T051505Z_local.json` |
| `python scripts/validate_backtest.py` | **not run**. It writes canonical `.backtest_results.json`. |
| Multi-era 2x2 | **not rerun** after this cycle's correctness patches |

Price-cache failures, reproduced:

```
AttributeError: module 'refresh_backtest_bars' has no attribute 'run_refresh'
```

`scripts/refresh_backtest_bars.py` is operator-owned. It was not edited.

## Changes this cycle

P0: Discord order lease; registry unmeasured PF; TIVO prefix-invariant spells; event-risk replay flags; new registry artifact.

P1: opt-in scan summary views; lifecycle provenance stamp; wrap instead of clamp; WCAG contrast on remaining light/dark tokens; tooltip overflow; Research recorded-at clock from `fetched_at`; Today stale warning from scan provenance; poll `?view=summary` then fetch full lifecycle on completion.

Operator dirty files left intact: `tests/js/landingTrust.test.mjs`, `morningNote.test.mjs`, `test_catalyst_scorecard.py`, `test_retest_status.py`, `test_theme_stage2.py`, `test_weekly_holdings.py`, `webapp/static/app.js` (also received additive P1 edits), `landingTrust.js`, `morningNote.js`.

## Remaining blockers and operator decisions

1. Sign or revert `QUALITY_GATES_MODE=soft` versus the latest signed shadow entry (seq 13).
2. Sign or revert `PTS_52W_CAP_MODE=live`. It has no promotion-ledger entry.
3. Stage 2b: restore breakout confirmation, or authorize a new unconfirmed reference. Do not switch automatically.
4. Decide whether to add `run_refresh` to operator-owned `refresh_backtest_bars.py`.
5. Refresh stale `D:\TradingBot\price_cache` bars (last 2026-12-24) against compact 2026-12-28.
6. Controlled dashboard restart, then remeasure live `/api/scan/status?view=summary` and runtime identity. Not done here.
7. After the correctness tree is frozen, rerun the preregistered 2x2 if a current-methodology measurement is required. Do not treat that rerun as promotion evidence without independent qualification and sign-off.

Plugin LIVE remains blocked. Existing `regime_v2_only` is unchanged.
