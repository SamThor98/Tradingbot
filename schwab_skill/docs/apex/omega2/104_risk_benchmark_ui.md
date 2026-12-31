# 104 — Risk and Benchmark Qualification panel mount

Date: 2026-12-29 Central / 2026-12-30 UTC. Status: **UI MOUNTED / DESCRIPTIVE / FAIL-CLOSED / BLOCKED_NOT_QUALIFIED / NOT CERTIFICATION / NOT ALPHA**.

Branch `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted and were not requested. No `.env` read, Schwab/order call, paid API, scheduler, plugin mode, ledger, phase-gate, scanner, route, `index.html`, or `app.js` edit. Frozen report 96 tail-risk UI, report 95 relationship renderer, staged company operating-history module, and preview/stage siblings were left unchanged. Preview was not mounted.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Historic close-price tails are not VaR, order size, or a trade rank. Benchmark evidence is not qualification, certification, or alpha.

## P0 red-team fix

Independent red-team found two production Risk UI defects:

1. Selectable subsets requested fewer than five names. The frozen renderer then fail-closed with `five_unique_rows_required`.
2. Empty selection returned before incrementing generation, so a delayed full five-name GET could still paint after zero names were selected.

Fix, owned panel/CSS/test only:

- Risk scope is a fixed five-name pill row: AAPL, NVDA, CVX, CAT, WMT.
- SPY stays a separate benchmark pill and is never sent as a study ticker.
- Copy states that subsets are not supported.
- The change binder and `_tailRiskSelected` were removed.
- Path builders accept only the exact ordered five and the `2026-12-29` cutoff. Subsets, empty lists, reorder, SPY, and unknown names return `""` and are not silently filtered.
- Invalid/error paths increment `_tailRiskGen` and clear loading before paint, so a delayed full GET cannot overwrite the closed state.
- Benchmark Qualification mount was left unchanged.

Backup before this fix: `%TEMP%\omega2_risk_benchmark_ui_redteam_backup_20261230T044741Z`.

| File | Pre-fix SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/panels/researchDesk.js` | `cceb627fb96702b8769d91025ab52d83c6fd1ad880e0d91aaa85445d8fb1bd38` | 122699 |
| `webapp/static/researchRiskBenchmarkPanel.css` | `db8fa56515da589bd74b54ec9632836e6dd2678921df1026493b0932707f4b89` | 1347 |
| `tests/js/researchRiskBenchmarkIntegration.test.mjs` | `dac3d368d97d89b0681380e5af509ed03b2b7d4c6eafc625bfa43e073270aa6e` | 12864 |

## Guarded-route confirmation

Report 103 independent route recheck is still pending. This pass confirmed the landed guarded contract locally, without editing routes:

- Operator GET `/api/research-desk/benchmark-qualification-evidence?as_of=2026-12-29` accepts only `as_of`. Extra `fixture_mode` returns `unexpected_query_parameter`. Wrong cutoff returns `as_of_must_be_fixed_cutoff`.
- Server injects the canonical quarantine root. Tenant GET returns `tenant_local_reads_forbidden` before disk.
- Route hashes still match report 103: `webapp/routes/research_desk.py` `a4812c79ced391731bce3f1b0c9c079e9ee206facce0014583ada10b8acb7505`, `webapp/routes/tenant_research_desk.py` `7821a39a95a2fe8d4e147c19ef03b9c6616a19064284168ddfe72d84af2c96ba`.

## Independently recaptured route envelopes

Isolated FastAPI TestClient, no `webapp.main` import, loopback-only sockets. Payloads were reused from the original report 104 capture; hashes unchanged.

Exact tail-risk path:

`/api/research-desk/tail-risk-evidence?tickers=AAPL,NVDA,CVX,CAT,WMT&as_of=2026-12-29`

| Artifact | SHA-256 | Bytes |
|---|---|---:|
| `five_name_tail_risk.json` | `59894028f91a15256492916300fb52d80018131487d917b045ca242503aca176` | 118293 |
| `subset_tail_risk.json` | `5e0bd9e8ee9a6e1edbde7ac61dbc1258e01fadf1fdfddf3aaa88057777d801e9` | 59636 |
| `spy_rejected_tail_risk.json` | `46f46b7c9359ea2fe19cc4c5db2063e5a909f39ef6e07f24bd76ade0e6d25606` | 810 |
| `wrong_ticker_tail_risk.json` | `46f46b7c9359ea2fe19cc4c5db2063e5a909f39ef6e07f24bd76ade0e6d25606` | 810 |
| `wrong_date_tail_risk.json` | `2d95bf1acb0a9c6e24852b81bd17204104e5d7ddad8a63230cceead5ff0dd94b` | 881 |
| `tenant_closed_tail_risk.json` | `007a5988ecb74cc48b9fbada6f0bb8787ba4e49a5a3aeb249ac933535f5192a5` | 817 |
| `benchmark_qualification.json` | `ee18aac6a3d49198bf9e9ae83ec4b182737780fd2d87e2f8e06712cd31492207` | 17594 |
| `wrong_date_benchmark.json` | `27aba97fce290b4e77bbb22ae4201269f9ad137f999c8f7c3da9bf718c1a4f38` | 1154 |
| `extra_query_benchmark.json` | `070a1218873a95384aea52c00d00145f7781efffad6ae8097044e696fda40c50` | 1146 |
| `tenant_closed_benchmark.json` | `54d8479d04f48d2bd08a015b40532750954eda5a69a6c9c087832295f3dc8755` | 1039 |

Five-name tail-risk: status `partial` / `partial_coverage_or_stale`, count 5, SPY benchmark separate, price basis `split_adjusted` / `pinned_readme_and_build_summary`. AAPL 60-session n=59, coverage 1.0, worst close-to-close **-3.0771851136911943**, floor label `worst 2 of 59`. NVDA 60-session max drawdown **-50.18475171376024**, scope `longest_contiguous_segment`. `forward_var`, `order_size`, and `risk_capacity` are false.

The production panel no longer requests subset paths. A captured subset `AAPL,NVDA` still returns two rows; the frozen renderer requires five unique rows. SPY in the ticker list remains `ticker_not_reviewed`.

Benchmark: `BLOCKED_NOT_QUALIFIED`, hashes **18/18**, NAV **1442/1443**, official market closes **3**, missing sessions **1440**, LEAN **12/25**, FRED `FAILED_NO_BYTES` with `retrieved_at_utc: null` and `sha256: null`. Official HTTPS links stay on the card. Qualification, certification, and alpha stay false.

## UI contract

Risk is a distinct Drivers subsection after CIO Relationships. The five reviewed names are locked pills. SPY stays a separate benchmark pill. Data Sources keeps the Benchmark Qualification host after source coverage, outside `#researchSourceCoverageBody`.

Both loads are lazy, generation-guarded, identity/cutoff checked, and fail closed on 404 with the 8183 preview notice. Tenant, invalid, subset, and empty-scope attempts stay unknown. No fallback table or card.

## Measured tests

`node --test tests/js/researchRiskBenchmarkIntegration.test.mjs` — **11 passed**.

Focused additions:

- Path builders reject subsets, empty lists, reorder, SPY, and unknown names without silent filtering.
- Invalid subset/empty/unknown selection closes loading and issues **0** GETs.
- A delayed five-name GET cannot paint after empty selection; closed copy stays, `worst 2 of 59` does not appear, loading is cleared.

Related regressions, all passed:

- `tests/report96/researchTailRiskEvidence.test.mjs`
- `tests/js/researchBenchmarkQualificationEvidence.test.mjs`
- `tests/js/researchRelationshipStudyIntegration.test.mjs`
- `tests/js/researchCompanyOperatingHistoryIntegration.test.mjs`
- `tests/js/researchDesk.test.mjs`

Combined re-run: **85 passed**, 0 failed.

Offline fixture on `127.0.0.1:8767`, not 8182/8183:

- 1440 light: page overflow false; tail table `scrollWidth` 3663 vs `clientWidth` 1110; table focus and `scrollLeft` 240 worked; five pills plus separate SPY; no checkboxes
- 1440 dark: tail `data-rtr-theme=dark`, background `rgb(27, 33, 43)`; benchmark background `rgb(27, 33, 30)`; AAPL pill focus succeeded
- 390 dark: page width 390, overflow false; tail table 3663 vs 328; benchmark table 512 vs 329; pills wrapped to two columns (`158px 158.016px`); SPY remained a separate benchmark row
- 390 light: same overflow/scroll/focus results; scope copy kept `Subsets are not supported`
- Card text kept `worst 2 of 59`, `1442/1443`, `1440 missing`, `Strict failures 12`, `Verified 18 of 18`, and FRED failed-attempt wording

Port 8767 was closed after capture.

## Frozen files, unchanged

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/modules/researchTailRiskEvidence.js` | `e8e0208b07d4f67b66e6c954778a722c109bb161a0065aa4c7560f125df0019b` | 29752 |
| `webapp/static/researchTailRiskEvidence.css` | `b1aa673d34db90ceac253159a023ca6bf321c4aa342cc2b79c3cdaa18044d81d` | 2275 |
| `webapp/static/modules/researchBenchmarkQualificationEvidence.js` | `de2fbb3dd472179dfe043863094bd065db1e4ce1f6fa4705f72568caabedfa07` | 20007 |
| `webapp/static/researchBenchmarkQualificationEvidence.css` | `483ed00cc93ed1b7e5f9691847f472381c1147b2a6df50010a227ee6fd1b994f` | 3886 |
| `webapp/static/modules/researchRelationshipStudy.js` | `dbae958c643f13e96f06b1f886fd795cb55624c1348a3d1714a1f2d088f0834f` | 31644 |
| `webapp/static/modules/researchCompanyOperatingHistory.js` | `fcbc88c8818d6c0d1f0aeb9e7ed747c6a1575f35c20ed09872810a64effb6b9d` | 36718 |
| `webapp/static/app.js` | `755b4e518ef8feb129bbe1f826a23879bc49937419a4d85830433814a57e6e50` | 261711 |
| `webapp/static/index.html` | `e525bfe6f5852b525e236c1353309297ba2a8dd152bebfdd27d2f837bf5c5de3` | 222514 |

## Owned files after this pass

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/panels/researchDesk.js` | `fc168873973e480361783ca95d99760e6507469241b59cb0d5d7c3f833fa3938` | 123334 |
| `webapp/static/researchRiskBenchmarkPanel.css` | `96d61ff0def64779b665bf673aa8e271fd47e06a1f3f242cb819f67d23fe0f18` | 1560 |
| `tests/js/researchRiskBenchmarkIntegration.test.mjs` | `da559794cf5cd3bbbb0264c916a92e09f73585bf872058314918f3351aac81e2` | 18286 |

Independent report 103 route recheck remains pending. Plugin LIVE stays `regime_v2_only`.
