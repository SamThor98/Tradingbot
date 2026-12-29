# 06 Research artifact governance

Date: 2026-12-28

## Status

Implemented. The methodology registry classifies 1,830 stored research artifacts in a sidecar keyed by SHA-256 content hash. No original artifact was modified and no backtest was rerun. `signal_edge_ledger.json` still reports `plugin_live: regime_v2_only`. No artifact is eligible for ranking or promotion consideration.

## Counts by class

| Class | Count |
|---|---:|
| verified_same_close | 1,124 |
| verified_next_open_pending | 0 |
| legacy_next_open | 0 |
| clock_unstamped | 331 |
| methodology_unknown | 2 |
| superseded | 13 |
| research_only | 360 |

| Source | Entries |
|---|---|
| Dashboard `backtest_runs` | 1,366 unique (1,377 rows): 1,099 verified_same_close, 267 clock_unstamped |
| `validation_artifacts` | 21 verified_same_close, 63 clock_unstamped, 1 methodology_unknown, 13 superseded, 320 research_only |
| Phase-1 gate and progress rows | 1 verified_same_close, 1 clock_unstamped, 16 research_only |
| Ledger books | 3 verified_same_close, 3 research_only |
| `research/out` | 21 research_only |
| `.backtest_results.json` | 1 methodology_unknown |

All 55 dashboard books listed outside the pending-clock podium are verified_same_close from recorded trade fills. Of the 267 clock_unstamped dashboard entries, 259 have no trades. The only stamped next_open_pending artifact is `next_open_clock_corrected_sample.json`, which is research_only because it is a diagnostic sample.

## Registry contents

Each entry records execution clock and its evidence, universe methodology, effective configuration, strategy version, data version, known limitations, comparable research family, ranking eligibility, and promotion-consideration eligibility. `promote` is always false.

Clock evidence is accepted in this order:

1. A recorded `execution_clock` on the result, diagnostics, methodology stamp, eras, or trades. Conflicting values become methodology_unknown.
2. A recorded `entry_fill`. `next_open` without the pending stamp is legacy_next_open.
3. Trade fill evidence. At least three trades must agree and none may disagree. Same-close requires `entry_price` to equal the signal close `entry_price_ref`, and the entry bar close when `ohlc_path` is stored.
4. One pinned documentation statement for the phase-1 `control_legacy` row at PF mean 1.089 / worst era 0.903.
5. Inheritance from a multi-era book only when the derived artifact names that `run_id` and records the same trade count.

Results and artifact age are never used.

A family is `engine|class|universe methodology|strategy version|data source`. Only verified_same_close and verified_next_open_pending families can be aggregated. Ranking requires verified_next_open_pending with at least 35 trades. Promotion consideration also requires at least three eras, no failed eras, point-in-time membership, and a recorded strategy version.

## Findings

- Ledger books `bare_pre_cap`, `bare_pts52w_cap37`, and `capped_replay` inherit same-close from their multi-era sources, whose eras share a fixed watchlist.
- `sort_shadow` has an unknown clock because `cap37_unsorted_vs_live.json` was regenerated after the ledger quote.
- The stored `multi_era_backtest_schwab_only_control_legacy.json` and `phase1_results/control_legacy.json` hold a different measurement (PF mean 1.1556, worst era 1.015) than the phase-1 gate row, so they stay clock_unstamped.
- `signal_edge_shadow_counterfactual_control_legacy_aug.json` names `control_legacy_aug` with 759 trades, which does not match the stored 16,433-trade book.
- No historical artifact records a full effective configuration or a price-data vintage.

## Revalidation

```powershell
python scripts/artifact_registry.py build
python scripts/artifact_registry.py list --class clock_unstamped
python scripts/artifact_registry.py revalidate control_legacy_aug
python scripts/artifact_registry.py revalidate control_legacy_aug --execute
```

`revalidate` prints a plan by default. `--execute` runs a stamped rerun into a new directory under `validation_artifacts/omega2/revalidations/`, checks that the result carries the target clock, and confirms the original hash is unchanged. The next build links the rerun and marks the original superseded. Writes inside the repository are limited to `validation_artifacts/omega2/`.

## Aggregation fixes

- Leaderboard clusters, robustness, horizon siblings, and ranks are scoped to one family. Off-podium rows carry no rank, and unverified families get no cluster range or robustness score.
- The previous-run comparison uses the prior run of the same family and withholds deltas when the family is unverified or different.
- Campaign PF is summarized per family in the hub payload and in `backtestHub.js`. The chart shows one verified family.
- The best-and-worst trade tape and the recent-run comparison use one family.
- Related evidence cards show their artifact class. A stored result without `entry_fill` is disclosed as unknown.
- The compact hub payload grew from 62,600 to 64,073 bytes on the current database.

### Study, monitor, and decision dashboard

- `core/backtest_study.py` stops a study whose anchor is unverified or superseded, or whose trials change clock, code version, data source, or membership methodology on the same index. Factor effects and dead directions are withheld in that case. A widen onto another index may use that index's membership methodology, and effects are then computed only within the new family. Each factor effect carries its methodology class.
- `backtestMonitor.js` owns the family helpers. `summarizeMonitor` reports a pooled mean PF only for one verified family and otherwise returns per-family figures. `finishedTradeTape` pools only one family.
- `webapp/decision_dashboard_service.py` labels each stored evidence artifact with its registry class, clock class, and source book. Scenarios, book-width arms, and ablation variants that record a different clock are withheld.
- `decisionDashboard.js` and `decisionCharts.js` show those labels beside stored figures. The gate summary excludes evidence from a different source book, and a fallback PF is no longer paired with the stack's worst-era PF.
- On the current artifacts, the stack, early-stop, entry-timing, rank-filter, and book-width figures are research_only with a verified_same_close clock from one source book. The shadow counterfactual that supplies the rank-filter recommendation is clock_unstamped and is labeled as a different source book.

## Changed files

- `core/artifact_registry.py` (new)
- `scripts/artifact_registry.py` (new)
- `tests/test_omega2_artifact_registry.py` (new)
- `webapp/backtest_leaderboard.py`
- `webapp/backtest_hub.py`
- `webapp/backtest_outcomes.py`
- `webapp/static/panels/backtestHub.js`
- `core/backtest_study.py`
- `webapp/backtest_study_store.py`
- `webapp/static/panels/backtestMonitor.js`
- `webapp/decision_dashboard_service.py`
- `webapp/static/panels/decisionDashboard.js`
- `webapp/static/panels/decisionCharts.js`
- `tests/test_backtest_study.py`, `tests/test_backtest_hub_api.py`, and `tests/js/backtestMonitor.test.mjs`, where fixtures now carry `execution_clock: next_open_pending`

## Evidence

- Registry: `validation_artifacts/omega2/artifact_registry.json`. Lookup index: `validation_artifacts/omega2/artifact_registry_index.json`.
- 206 tests passed across the registry, study, leaderboard, outcomes, hub API, compact hub, decision dashboard API and contract, operator status, cap37 shadow, trade tape, labels, campaign, clock, lookahead, and cache-versioning suites. Log: `validation_artifacts/omega2/06_artifact_registry_pytest.log`.
- `python -m ruff check` passed on the changed Python files. `python -m mypy core/artifact_registry.py scripts/artifact_registry.py` reported no issues. `core/backtest_study.py` keeps its existing mypy errors in untouched code.
- `python scripts/validate_decision_dashboard_contract.py` passed.
- The four changed panels passed a Node syntax check. The monitor and decision-chart guards were exercised directly against the current evidence payload. `tests/js/backtestMonitor.test.mjs` and `backtestLabels.test.mjs` passed.

## Limitations

- Trade-fill reconstruction relies on `entry_price_ref` being the signal close, which holds in `backtest.py` since that field was added.
- Families do not split on parameter variants, so a within-family mean can mix settings of the same methodology.
- Dashboard books stamped next_open_pending without a methodology stamp remain on the podium in an unversioned family.
- The decision dashboard's `signal_edge.state` and rank-filter recommendation still read the mismatched shadow counterfactual, because scan preflight depends on that state. The dashboard labels it.
- Studies whose trials lack a verified clock now stop and need a new study.
- The registry is a snapshot and must be rebuilt after new runs. An unregistered or rewritten artifact is labeled from its own metadata.
- The dashboard was not restarted, so the panel changes were not checked in the browser.
- `validate_all.py` was not run because it rewrites shared artifacts.

## Required next action

1. Restart the dashboard and confirm the Backtest hub groups and the decision dashboard methodology labels.
2. Run `python scripts/artifact_registry.py revalidate control_legacy_aug --execute` when a multi-era rerun is authorized.
3. Regenerate `signal_edge_shadow_counterfactual_control_legacy_aug.json` from the current source book.
4. Record a full effective configuration and data vintage on new replays.
