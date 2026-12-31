# 95 — CIO relationship study from local compact closes

Date: 2026-12-29 Central. Status: **IMPLEMENTED LOCALLY / NOT WIRED / DESCRIPTIVE / NO PROMOTION**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. No checkout, commit, stash, reset, or push. Dashboard `https://127.0.0.1:8182/` was not restarted. No `.env` read, Schwab/OAuth/order/execution/scheduler call, paid API, plugin mode, ledger, phase-gate, scanner, scoring, backtest, exits, quality-gate, route, shared panel, or preview edit. Compact cache was read only.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Pairwise correlations are not alpha.

## Why this exists

Audit 58 listed Relationships as raw, residual, and down-market correlation with matched coverage, and required an absent matrix to be labelled rather than fabricated. Same-sector tags are not measured correlations. This pass builds a standalone research-only backend, then a standalone renderer. Routes, shared panel, and preview stay untouched until root coordinates after independent review.

## Owned files

Backend:

- `core/research_relationship_study.py` sha256 `198e0b5bf96efceaaf48914c3addc11a3d94ce1660e344cd588c2a83ba6bc3c5`
- `tests/report95/__init__.py` sha256 `1c58755102f24fe4bd5fae4dbf92073f0408311955b60af9413271b28f2f7f8a`
- `tests/report95/test_relationship_study.py` sha256 `3e74e34ba133fa69c5964b489e5b038859e23f751f5857c1e3a55157360b5bbf`
- `tests/report95/fixtures/five_name_payload.json` sha256 `3bd5740cd2a47f9c175dd752cbe97ba114ac26c263e57cdffbcfa36846ec6c0a`

Renderer:

- `webapp/static/modules/researchRelationshipStudy.js` sha256 `dbae958c643f13e96f06b1f886fd795cb55624c1348a3d1714a1f2d088f0834f`
- `webapp/static/researchRelationshipStudy.css` sha256 `d86b228b4b23f0fb4ca44d28428ce824c17f1fec13b8fcbc88b0fa5e390020a2`
- `tests/report95/researchRelationshipStudy.test.mjs` sha256 `2e2464970194fa9a905806459096f3f840ce0cb68fa6081735552cdc196c398e`
- `tests/report95/render_offline_fixture.mjs` sha256 `387ff8979ddd0e7b7ac20cf81d30aa96c00113e41a79400741269423e56f9720`
- `tests/report95/fixtures/six_name_payload.json` sha256 `d7dfc4c050d96a51e273a565562cb77eff82f10ce8d08b66fde32990894730ee`
- `tests/report95/offline/six_name_light.html` and `six_name_dark.html` (offline fixtures only)

Backend hash stayed `198e0b5bf96efceaaf48914c3addc11a3d94ce1660e344cd588c2a83ba6bc3c5` before and after the six-name payload read. No backend file was edited in the renderer pass.

This report is rewritten after those hashes were taken.

## Contract

```text
assemble_relationship_study(tickers, as_of, scope, audience="tenant")
relationship_study_renderer_view(payload)
research_relationship_study_contract()
```

Tenant audience fail-closes with `tenant_local_reads_forbidden` and reads no disk. Operator mode requires an injected absolute `compact_dir` that resolves to the trusted compact root. `as_of` is pinned to `2026-12-29` before any scope read. Accepted names are only `AAPL`, `NVDA`, `CVX`, `CAT`, `WMT`, and `SPY`. Other liquid-issuer names, including weak or ambiguous identities such as GE, stay outside the accepted universe.

Identity requires reviewed CIK/master confidence and a clear flag-file/quarantine check. Reviewed hashes are pinned for the flag file, CIK map, five compact series, and SPY. Price field is compact `close`, basis `split_adjusted_close`. `adjusted_close` is ignored. Missing `close` fail-closes even if `adjusted_close` is present. Bars after `as_of` are excluded. Missing sessions are not forward-filled. Daily return uses consecutive SPY sessions only. A stale or missing series cannot leave payload status `ok`. Complete/`ok` requires raw, residual, and down-market cells all measured.

Window is the last 252 SPY return slots ending on or before `as_of` (253 closes). Floors: raw n ≥ 60, residual n ≥ 60, down-market n ≥ 20. Constant series fail closed. Missing correlation is `null`, not zero. Measured zero and signed negatives are kept. Pearson and OLS use `VARIANCE_SUMSQ_TOL = 1e-16`. SPY residual versus itself is near-constant and marked unavailable with reason `near_constant_residual`; float noise is not correlated.

Residual OLS is contemporaneous: each name is residualized against the same-session SPY return on the pairwise matched sample. It is not a prediction. Down-market uses SPY daily return strictly less than zero.

Renderer statuses: `measured`, `unmeasured`, `insufficient_sample`, `constant_series`, `unavailable`, plus payload `ok` / `partial` / `unavailable` / `invalid` / `rejected`. Display rules keep null distinct from measured zero and keep negative signs.

## Live five-name measurement, as-of 2026-12-29

Injected compact root: `D:/TradingBot/data/eodhd/compact`. Status `ok`. SPY close date 2026-12-29, not stale. Window `2025-12-26` through `2026-12-29`. SPY sessions available 4020; sessions in window 253; return slots 252; SPY returns measured 252. All five names had 252 consecutive returns and 0 missing slots. Pair count 10; raw, residual, and down-market measured 10.

| Source | SHA-256 | Bytes |
|---|---|---:|
| `price_jump_flagged.txt` | `f743bdee9a8f4ac13b4775e98e2ca621779a9f9ebfc43e47776337655eb200b9` | 277 |
| `cik_map.csv` | `737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953` | 246,697 |
| `eod/AAPL.parquet` | `314922553aa73c3bc084f4342b89ba8724b08ff634d6d092586c791b1c527f93` | 248,554 |
| `eod/NVDA.parquet` | `8b2f2c10db9651d4e7f20621cb6bd7ed7f2bf825d9e472180572d2cd2291d4d7` | 231,807 |
| `eod/CVX.parquet` | `e1a734e06668c323ec7d6ad64752633d630a955d846b8966743df37e77c40cb7` | 174,602 |
| `eod/CAT.parquet` | `c9ccbb878df2b90307e639df36fff903357505de39c18540d0e07c5a346ceaa8` | 188,439 |
| `eod/WMT.parquet` | `c853356e138cb868644aa8ec2a33c897f314da5ee0ce1a56506afa3e3159c01f` | 231,606 |
| `eod_extra/SPY.parquet` | `f3cdcf26655d606bbe4dd1c5e1c9834e861f95d4cd2de9227e16e429d02efd94` | 184,996 |

Each pair used n=252 matched returns, n=252 residual sample, and n=127 SPY<0 sessions.

| Pair | Raw Pearson | Residual Pearson | Down-market Pearson |
|---|---:|---:|---:|
| AAPL / NVDA | 0.11528998101267472 | −0.22303898026054242 | 0.09063378838920826 |
| AAPL / CVX | −0.11701177051518452 | −0.04155238149978943 | 0.18322845843851773 |
| AAPL / CAT | 0.060383388661323784 | −0.24244211261484094 | −0.10248083456605135 |
| AAPL / WMT | 0.1819068546975327 | 0.18391782468432563 | 0.15397806495377483 |
| NVDA / CVX | −0.13209233283571933 | 0.03750527103845526 | −0.020838892182324376 |
| NVDA / CAT | 0.46442216861206254 | 0.0014640004932324421 | 0.40917970135588766 |
| NVDA / WMT | −0.08246215475545135 | −0.14872057911616077 | −0.14976463088865677 |
| CVX / CAT | −0.10440994192282348 | 0.04951932972793622 | 0.05289971031937294 |
| CVX / WMT | 0.06841293519883201 | 0.07667176130879678 | 0.17660277617200346 |
| CAT / WMT | 0.01686535334977207 | −0.002440719162814855 | −0.05011747138959187 |

These figures are descriptive contemporaneous correlations on split-adjusted closes. They are not a ranking, hedge ratio recommendation, or causal claim. NVDA/CAT residual correlation near zero means the raw co-movement in this window is largely shared SPY exposure, not a residual pair identity.

## Live six-name measurement, as-of 2026-12-29

The unchanged backend assembled `AAPL NVDA CVX CAT WMT SPY`. Status `partial` / `partial_coverage_or_unmeasured_pairs` because every SPY residual cell is null. Pair count 15. Raw measured 15. Residual measured 10. SPY-down measured 15. The original 10 stock pairs and n=252 / n=127 coverage are unchanged.

| Pair | Raw Pearson | Residual | SPY-down Pearson |
|---|---:|---|---:|
| AAPL / SPY | 0.3614694691860339 | null / `near_constant_residual` | 0.3253427897108928 |
| NVDA / SPY | 0.7188721959842713 | null / `near_constant_residual` | 0.6695642037479929 |
| CVX / SPY | −0.21913512914770297 | null / `near_constant_residual` | 0.13137275808260568 |
| CAT / SPY | 0.6449608674370052 | null / `near_constant_residual` | 0.4473173250031317 |
| WMT / SPY | 0.029040215111438335 | null / `near_constant_residual` | 0.010410849734291582 |
| SPY / SPY residual diagonal | — | null / `near_constant_residual` | — |

Stock residual diagonals remain measured `+1`. SPY residual versus itself and versus each stock stays unlabeled as zero.

## Renderer

`researchRelationshipStudy.js` is a pure module. It validates `research_relationship_study_v1`, pins as-of `2026-12-29`, and accepts only the reviewed names AAPL, NVDA, CVX, CAT, WMT, and SPY. Further names fail closed as `names_unavailable`. Matrix cells require a recognized status, measured raw/residual n ≥ 60, measured down n ≥ 20, n no larger than available SPY return slots, transpose value/status/n equality, and measured self-correlation of exactly `1` only for a valid nonconstant metric. SPY residual rows and columns must stay `constant_series` with a null value. `payload.pairs` must contain exactly one record per unordered off-diagonal pair, and every pair metric must agree with the validated matrix. Detail reads coefficient, n, pairwise matched returns, SPY matches, and down-market matches from those matrices. Provenance relpath basename must match the ticker; SPY must be `eod_extra/SPY.parquet`. Malformed `accepted_universe`, fresh close-date mismatch, invalid schema, unauthorized/tenant envelopes, forged dates, duplicates, and nonfinite cells fail closed.

It renders Raw Pearson, OLS residual, and SPY-down tabs, a symmetric signed matrix, an accessible signed scale, coverage, source freshness, exact SHA and relative names, and a source-scope legend. Theme follows `data-rrs-theme`, app `data-color-theme`, or `data-theme`. Arrow keys call `preventDefault`; Home/End move to the first/last tab. Cell selection keeps horizontal scroll and brings pair detail into view. HTML is escaped. Absolute and local paths are rejected.

Scoped CSS supports light and dark contrast. At 390px the page does not overflow; the matrix scrolls inside `.rrs-scroll`.

## Offline rendered evidence

Offline fixtures used the actual six-name payload. No live endpoint was mounted.

- Light and dark, 1440px: page `scrollWidth=1425`, raw/down table `scrollWidth=1359` inside client width `1359`.
- Light and dark, 390px: `window.innerWidth=390`, page `scrollWidth=390`, down-market table `scrollWidth=672` inside client width `336`.
- Dark surface `rgb(27, 33, 43)` with text `rgb(243, 245, 248)`. Body `data-color-theme=dark` propagated.
- Signed heatmap kept `+`/`−` labels. Scale listed signed bands from `−1.00` through `+1.00` plus null states.
- SPY/SPY SPY-down detail: coefficient `+1.000000`, sample n `127`, pairwise matched `252`, matched with SPY `252`, down-market matched `127`.
- NVDA/CAT SPY-down detail: `+0.409180`, n `127`, pairwise `252`, matched SPY `252`, down `127`.
- At 390px, horizontal scroll stayed `120` after selecting NVDA/CAT.
- Keyboard End on the focused raw tab selected SPY-down Pearson.

## Validation

From `schwab_skill/`:

- `node --test tests/report95/researchRelationshipStudy.test.mjs`: **9 passed**
- Backend hash unchanged: `198e0b5bf96efceaaf48914c3addc11a3d94ce1660e344cd588c2a83ba6bc3c5`

Renderer tests cover the actual five-name and six-name payloads, measured n=0, unknown status, forged diagonal, SPY residual `+1`, asymmetry, floors, slot overflow, missing/duplicate/mismatched pairs, malformed universe, basename/SPY path, fresh-date mismatch, zero vs null, SPY-down diagonal coverage, keyboard Home/End, and CSS theme/scale/overflow. Backend pytest was not re-run in this renderer-only pass.

## Limitations

- Compact `close` is split-adjusted price, not certified total return.
- Accepted universe is the reviewed five names plus SPY, latest-known identity, not a PIT qualification universe.
- One 252-session window. Other windows were not scored.
- No route, shared panel, preview, or dashboard mount. Root later integrates after independent review.
- No live 8182 visual check.

## Required next action

Root will hand the route to the backend owner after SEC. Keep plugin LIVE at `regime_v2_only`. Do not treat this matrix as a trade list, residual alpha, or promotion evidence.
