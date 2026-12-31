# 94 — Cached S&P 1500 screener snapshot

Date: 2026-12-29 Central. Status: **IMPLEMENTED LOCALLY / NOT WIRED / DESCRIPTIVE / NO PROMOTION**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. Owned files were backed up before review edits at `C:\Users\Sam Thoresen\AppData\Local\Temp\cio_screener_review_backup_20261230T035529Z` and again before snapshot-hash pins at `C:\Users\Sam Thoresen\AppData\Local\Temp\cio_screener_pin_backup_20261230T035820Z`. No checkout, commit, stash, reset, or push. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted. No `.env` read, Schwab/OAuth/order/execution/scheduler call, paid API, plugin mode, ledger, phase-gate, scanner, scoring, backtest, exits, quality-gate, route, or existing `/screener` edit. Compact cache was read only.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Cached price fields are not alpha.

## Why this exists

The existing Research `/screener` depends on operator `last_scan` and about 40 cached bars. That path cannot be mounted safely in an isolated preview. This pass builds a separate read-only contemporary snapshot on the fixed 2026-12-29 cutoff.

## Owned files

- `core/research_cached_screener.py` (new) sha256 `170d66f87967ac01a0eacffacf62153a96d48eb9393887ed9841c44710259f8e`
- `webapp/static/modules/researchCachedScreener.js` (new) sha256 `b6f9a665e3c808bb906de4f23b76cc6959d33654688c11d93005c3a07fe0e227`
- `tests/report94/test_cached_screener.py` (new) sha256 `3958f7f0bf8608300cfce4b8662db951d076698caa3b0b73b8c5c2104df592c7`
- `tests/report94/researchCachedScreener.test.mjs` (new) sha256 `ecf87a2c3378339fd4cadc7f5e60f8e3afe2921346dfddae0690c2df6b36ea4d`
- this report
- `validation_artifacts/omega2/report94_cached_screener.json`

`researchScreener.js`, routes, panels, `index.html`, scanner, scoring, backtest, exits, gates, config, modes, ledgers, `.env`, holdings, and Schwab/order paths were not edited.

## Snapshot

Canonical root: `D:/TradingBot_cio_screener_20261229`

| File | SHA-256 | Bytes |
|---|---|---:|
| `snapshot.json` | `bd070c052af052b51b5543fd99bf8e6d8fbab8f6bede18329c3a6c3f0f765e4f` | 1,261,532 |
| `metadata.json` | `22a57c8285ff70d2ca8253e8c9493106f474ed3bfaa44be4723a787bbe2a6e20` | 2,146 |

Pinned compact receipts:

| Source | SHA-256 | Bytes |
|---|---|---:|
| `membership_sp1500.csv` | `a1f0ea81d274f5deca30ba7ccc439ee85172b9935db987a6501a1426bf9bd80f` | 98,831 |
| `price_jump_flagged.txt` | `f743bdee9a8f4ac13b4775e98e2ca621779a9f9ebfc43e47776337655eb200b9` | 277 |
| `cik_map.csv` | `737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953` | 246,697 |
| `eod_extra/SPY.parquet` | `f3cdcf26655d606bbe4dd1c5e1c9834e861f95d4cd2de9227e16e429d02efd94` | 184,996 |

SPY close date is 2026-12-29. Benchmark is not stale versus the cutoff and is not flagged.

## Coverage, as-of 2026-12-29

Descriptive current membership, not historical qualification and not present-certified membership. Partial PIT: **173** current tickers have unknown starts.

| Measure | Count |
|---|---:|
| Membership spell rows | 3,723 |
| Current unique tickers | 1,497 |
| Accepted rows | 1,469 |
| Rejected rows | 28 |
| Unknown starts | 173 |
| Historical `_old` spellings skipped | 64 tickers / 68 spells |
| Inverted end-before-start spells skipped | 15 |
| Flagged historical aliases kept | 2 (`ICON_old`, `SFD_old`) |
| Exact current flags excluded | 1 (`VRRM`) |
| Partial metric rows | 8 |

Rejection counts, none silent:

| Reason | Count | Tickers |
|---|---:|---|
| `flagged_price_jump` | 1 | VRRM |
| `identity_ambiguous` | 2 | DCOM, JPM |
| `identity_cik_row_missing` | 1 | DD |
| `identity_unresolved` | 2 | OZK, PFBC |
| `identity_weak_mapping` | 5 | CMCSA, FNB, GE, GOOG, NWSA |
| `identity_master_contradiction` | 1 | INSP |
| `identity_master_inactive` | 13 | ADAM, AGNT, AMSF, CCOI, FBRT, FMC, KOP, MATW, NABL, NAVI, NXRT, QDEL, SHEN |
| `stale_versus_cached_spy` | 3 | IRDM 2026-12-16, MKTX 2026-12-17, OGN 2026-12-10 |

Strong identity is limited to `symbol+name` and `name_exact`. Weak best-of-N and `symbol_weakname` are quarantined. CIK `active_now` / `delisted` flags can be stale versus current membership.

Unknown accepted metrics: 52-week / 252-session **8**, 30-week **6**, 60-session **1**. Missing sessions were not filled.

## Spot check

| Ticker | Close | Date | 5s | 20s | 60s | 252s | vs SPY 20s | 52w high dist | 30w SMA dist |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| AAPL | 343.40 | 2026-12-29 | +0.40642086% | −2.99435028% | +2.90988642% | +25.60351134% | −3.45142609 pp | −4.83052961% | +5.47683972% |
| NVDA | 140.11 | 2026-12-29 | −0.96000441% | −8.15470338% | −40.11113486% | −26.46302420% | −8.61177918 pp | −42.42922299% | −27.57370340% |
| CVX | 215.13 | 2026-12-29 | +5.30618239% | +1.48120194% | +4.08340994% | +43.40087988% | +1.02412614 pp | −9.02824763% | +3.81097259% |

30-week distance is last completed-week close versus the 30-week SMA. Weekly closes use the last actual SPY session of each completed week. A missing Friday session is not replaced by Thursday.

## Contract

```text
build_cached_screener_snapshot(as_of, scope, audience="tenant")
load_cached_screener_snapshot(scope, audience="tenant", as_of="2026-12-29")
evaluateCachedScreener / renderCachedScreener / exportCachedScreener
```

Tenant audience fail-closes and reads no disk. Operator mode requires injected absolute `compact_dir` and/or `snapshot_dir`. The reader does not rescan bars. Loader status stays `partial` when rows are rejected, metrics are partial, or the benchmark is stale. Native AND/OR filters treat missing fields as unknown. Table pagination does not shrink export. CSV cells that start with `=`, `+`, `-`, or `@` are quoted as text.

## Validation

- `python -m ruff format` and `python -m ruff check` on owned Python files: pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/report94/test_cached_screener.py`: **9 passed**
- `node --test tests/report94/researchCachedScreener.test.mjs`: **6 passed**
- One offline compact pass after the review repairs wrote the pinned snapshot above

## Limitations

- Compact `close` is split-adjusted price, not certified total return.
- Membership is descriptive current coverage with partial PIT, not a qualification universe.
- CIK master flags are not a live identity certificate.
- No route or dashboard mount. Root later integrates.
- No live 8182 visual check.

## Required next action

Root may later mount the bounded reader and pure renderer. Keep plugin LIVE at `regime_v2_only`. Do not restart 8182 from this pass. Do not treat this snapshot as Stage 2, PEAD, a scan score, or a trade list.
