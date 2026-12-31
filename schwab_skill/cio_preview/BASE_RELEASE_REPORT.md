# 148 — Isolated preview driver-summary memo sibling

Date: 2026-12-30 Central. Status: **STAGED / NOT SWAPPED / NOT DEPLOYABLE UNTIL INDEPENDENT ACCEPTANCE / NOT PIT / NOT ALPHA / NO PROMOTION**.

Priority: P1. Sibling only: `D:/TradingBot_cio_preview_driver_cache_20261230`. Copied from signed serving verified release `D:/TradingBot_cio_preview_consolidated_verified_20261230` `RELEASE_REPORT.md` SHA-256 `6ebe4a6a8e9713de779f8712eb259821f349643c20872ff2b7e44848b9590dfe`. Serving sibling, repo, ledger, and phase1 gate were not edited. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not requested, restarted, or reset. No `.env` read, Schwab/order/scanner/scoring/gate/plugin change, git action, or deployment.

This report does **not** claim deploy or serving swap. Independent acceptance is required before any swap. Root swaps only after independent approved review.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Plugin LIVE stays blocked. CAT/WMT payload caches remain HOLD and were not integrated.

## Hash diff versus signed serving verified

Only runtime file changed: `preview_app.py`.

| File | Signed serving verified | This sibling |
|---|---|---|
| `preview_app.py` | `19de4dfab0c58d003abb3769991aeb7612304cb822c3d775fd8a5bc0b1f11a9e` | `3f0e31fe71cd0760b6552aef8539345b89bd01d1000ae4d3959dfe493840dda3` |

JS, CSS, HTML, guards, launch, route/dispatcher, host, policy, and data pins stayed byte-identical to the signed serving verified sibling.

## Change

`preview_driver_studies` still delegates invalid and `view=full` requests to the original `research_driver_studies`. Valid summary requests use existing `core.driver_study_cache.BoundedStudyMemo` with:

- original `build_driver_study_payload` then `deliver_driver_study_payload(view='summary')`
- same `_as_of_date`, normalized daily/weekly, fixed `operator_data_scope(SKILL_DIR)`
- exact `compact_source_identity(compact_dir, driver_source_tickers())` on every request
- key `preview-driver-summary`, frequency, cutoff, identity
- stable store-key callback
- existing `_driver_fail_closed`
- request-local `full_cacheable` derived from the original full payload, then `cacheable_fn=lambda compact: full_cacheable and _preview_driver_summary_is_compact(compact)`

Independent review HOLD on `preview_app.py` `2c1319bf3e15db16ee6e0c0845c9a2fb5bbfa814c1734b378f1749bef9ef0cbc`: `_PREVIEW_DRIVER_SUMMARY_FULL` `threading.local` retained the ~5 MB full payload per worker. That state was removed. No thread-local, global, or full-payload retention remains. `BoundedStudyMemo` still runs compute/cacheable synchronously on the leader; hits and waiters never invoke cacheable.

## Commands

Direct ASGI only. Fixture compact copies stayed inside this sibling. No live 8182/8183 sockets.

`python -m pytest -q test_preview_driver_cache.py` — **7 passed** in 47.78s.

Covered:

- serving and unchanged pins
- invalid/full requests unchanged
- actual daily/weekly summary equality
- 20-route allowlist, HTTP 200, `Cache-Control: no-store`
- warm summary timing
- fixture identity / missing / tamper / midbuild fail-closed
- concurrency single-flight, LRU eviction at 8, no invalid cache
- no retained full payload or thread-local state

## Measured improvement

Isolated ASGI, actual loaded compact source:

| Path | Elapsed |
|---|---:|
| first daily summary | 7012.871 ms |
| warm daily summary | **34.749 ms** |
| existing full-memo plus compact delivery | 973.401 ms |

Warm summary **34.749 ms** is a real measured improvement versus the uncached compact path and versus report146 live warm driver summary **1368.9 ms**. This is isolated ASGI evidence, not a live 8183 timing.

## Serving hashes, unchanged

| File | SHA-256 | Bytes |
|---|---|---:|
| serving `RELEASE_REPORT.md` | `6ebe4a6a8e9713de779f8712eb259821f349643c20872ff2b7e44848b9590dfe` | 9961 |
| serving `preview_app.py` | `19de4dfab0c58d003abb3769991aeb7612304cb822c3d775fd8a5bc0b1f11a9e` | 25623 |
| serving `preview.js` | `f8398aae367d8131aa8dc9327da988085816039ce99b5eb51613a2c0374a41f8` | 127923 |

## Sibling release pins

| File | SHA-256 | Bytes |
|---|---|---:|
| `preview_app.py` | `3f0e31fe71cd0760b6552aef8539345b89bd01d1000ae4d3959dfe493840dda3` | 30365 |
| `preview.js` | `f8398aae367d8131aa8dc9327da988085816039ce99b5eb51613a2c0374a41f8` | 127923 |
| `index.html` | `51b9308fec3de97126b91bc993916f4504c59a4d3e3f6094fa988ea1b511dc08` | 16381 |
| `preview.css` | `9d57971aadc99e8b93b4a9bd0cb9d2d918eb8db4348996ee7295c69125133624` | 12632 |
| `guards.py` | `4ede74bf30ed9d63948abd9e410814ba93d9ad84fcece472e5e512dd0a7f2003` | 6821 |
| `launch_preview.py` | `29df1e92ca361111d89e0d29b01236723d0db827c0b4365c9af0548dc031bbc4` | 646 |
| `researchAlphaDisposition.css` | `007a94737896cb800111a213f0da9ce214c8236f892ca6af1ab0d7c1916fa854` | 2813 |
| `researchCatAvgoNetIncomeHistory.css` | `10baa9ad68051fdf4977dc55808474f8487044c2ac89d7dc95d527f0cebfc9f3` | 4283 |
| `researchWmtReconciledHistory.css` | `9c4ede47594af4540c88b5f243d3a984074e703e3aabb4c49afb41c824436155` | 4025 |
| `researchReconciledHistoryContextHost.css` | `c472aebdb07001467c7c9c1ef9e0e95661bd1a41dd76ce1696bda8325894641a` | 702 |
| `alpha_disposition_loader.py` | `66da4574adb0ea86de339d4af195d8d8a4313ebe1c9d27f81076a9d4d2301af5` | 9543 |
| `alpha_disposition_evidence_route.py` | `b9c83317abe612c1cffaa2e8b97a4678104353ca42377e180460d36c70f0ad3b` | 4497 |
| `cat_avgo_net_income_dispatch.py` | `94b3fb472a37a5fa7b0f839de0e88b2c28ed73d4aa909246c6267c07afd390da` | 14079 |
| `reconciled_net_income_operating_history_route.py` | `1b30c17132365f1965b506fe20dbaddb0a98d1826f95dfd2c9ca06e5e2c8d930` | 15780 |
| `wmt_reconciled_dispatch.py` | `b680af69c520f07f5019a332e508c5ffebc5d9694bf8c5042962c4f0e6b28f81` | 12943 |
| `reconciled_wmt_operating_history_route.py` | `71aa07feafaa2eeb2c5a6e9c9fa6aab671aedbed05fb61aea94123ceebf956ad` | 14628 |
| `original_signed/researchReconciledHistoryContextHost.js` | `3e90beeb4e9e0bdd364674fbb19be8c52b67fd17506007d7ee7f991245603438` | 14707 |
| `original_signed/researchReconciledHistoryContextPolicy.js` | `25575a5c27efb86eb6bc6a0a7452c7dfe6e6a4046a5bbc92bb9d5bdf2df1bca1` | 24036 |
| `original_signed/researchWmtReconciledContextPolicy.js` | `b2ae0583d7fda7012815db762a54790196adb882ef3962e1905c5cdf6eb77d0a` | 16218 |
| `researchReconciledHistoryContextHost.js` | `0b0355f998f18c2c1ac841bd6a53feb544f329d500c429389c49dc7d8341e8be` | 14596 |
| `researchReconciledHistoryContextPolicy.js` | `5d831afc1d03b22a82c75fff983ccfe5ba67006afd043e8732005346e3034cf7` | 23849 |
| `researchWmtReconciledContextPolicy.js` | `f7ff32c3da123ad789f23ac76cefcf9c2afbd0d6d6956a16d8fd64336a37e960` | 16095 |
| `researchCatAvgoNetIncomeHistory.js` | `454c96225d98737e802b305e49ebaf5758d5ac4221e29b96ec102c8de2824b4f` | 55917 |
| `researchWmtReconciledHistory.js` | `a71ff930a843d74e5258366e4a425e9976d573874bfe20cbf863447648756a8d` | 48620 |
| `researchAlphaDisposition.js` | `9910c5df77344fd3dd69cc04548b3b8ba28450c4d289005bb5d14c5bb885ca85` | 41241 |
| `alpha_disposition.json` | `d98cafb9a9334585509e9af5d090fc5362aaa1dc90efbccb98fad05041cfb733` | 70740 |
| `alphaDispositionBridgeHost.js` | `a0a719267eac3a1090d7c1942289d6417181aa70b44bde7361d71f7ec15d48f5` | 5662 |
| `alphaDispositionAllowedGetPaths.js` | `f734277495407242de6e3f2e771aeee416da6d6d6f7d617df20420be564ff164` | 359 |
| `test_preview_driver_cache.py` | `b76510c9fd530920fd8f984d446591cabeee2949502732e7e9e13b02baca310c` | 17689 |
| `out/driver_summary_timing.json` | `0b8070d601c16c6c0f8744502f6dfa3518ade0e7015c4def54e0995eb2c5b86f` | 157 |
| `out/asgi_twenty_routes.json` | `6c735088363b830c68bce8186769b3f8620761f56e8fcb6102a1454abf18f36e` | 3164 |

## Next step

Independent review of this sealed sibling. No serving swap from this report.
