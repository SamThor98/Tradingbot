# Report 151 — Isolated semiconductor Company History integration

Status: **STAGED / NOT SWAPPED / INDEPENDENT INTEGRATION ACCEPTANCE REQUIRED / DESCRIPTIVE ONLY / NOT PIT / NO ALPHA / NO PROMOTION**.

New sibling only: D:/TradingBot_cio_preview_semicap_20261230. Based exactly on signed report148 driver-cache preview SHA e70e3378bc7c11055a5ad29556e00b5b2084a630e3a434c48fafafd0e0ca7f28 (31/31 original pins checked). Serving preview, production dashboard, repo, source report150, gates, and trading stack have not been changed. No 8182/8183 live requests/restarts, no env-file reads, no git action or external spend. Report150 source separately independently approved for limited operator-facing descriptive scope per root (23/23 pins + external core and CIK map, 349 fact receipts, 281 monetary fields, 46 margins). This new integration has not received independent integration acceptance or deployment. All 23 original report150 source pins rechecked again at this seal.

## Functional scope

- Existing candidate-company-operating-history GET only, with a separate five-symbol exact server-dispatch branch for AMAT, LRCX, KLAC, ACMR, AEHR; unchanged original eleven name policy/paths and prior data profiles. No additional research API route (20 remain). Unsupported/incorrect cutoff/extra or repeated query parameters fail before source read; no fallback or caller paths. Exact report and manifest SHA, exact loader-source bytes executed rather than unchecked import/pycache, then per-request exact frozen envelope, SEC submissions and Companyfacts member hash/size check and reparse safety. Existing loopback/Origin/GET middleware; no tenant route.
- Separate semicap_candidate_quarantine UI lane, original 3/8/11 allowlists retained. Company tab direct five buttons, existing screener/watchlist carried state policy with explicit Load and no ticker substitution. Existing stale-generation checks preserved. A separate strict whole-payload canonical digest pins every field, receipt, status and source clock. Signed chart shows negative values below zero, unknown as question mark. Receipt scroll region and quarter table keyboard accessible; 12-period exact table and latest measured/12 denominators. Existing CSS and HTML unchanged.
- ACMR NetIncomeLoss is tagged parent-attributable basis (latest $1.544m), not consolidated ProfitLoss. LRCX Capex tagged basis may be PaymentsToAcquireProductiveAssets, not assumed identical PP&E. AEHR May/June 2026 transition interval excluded; KLAC operating-income/margin Unknown. EPS Unknown for every name; no fabrication or annual EPS subtraction. Fixed cutoff 2026-12-29. All PIT/backtest/promotion/production flags false.

## Actual validation

- Direct guarded ASGI: all 20 original GETs HTTP 200/ok/no-store, 5/5 actual semicap responses exact JSON equality to immutable report150; five strict invalid as-of/case/duplicate/extra query cases closed, two static module bytes exact; 20 GET paths unchanged. Test: test_semicap_asgi.py; out/semicap_asgi/results.json.
- Fresh headless Chrome, local ephemeral fixture only (no live ports), using actual guarded ASGI result bytes. All 20 real Company renders (5 names × 390/1440 × light/dark) passed: no document overflow, exact ticker/status, 12 periods, table focus, receipt details, explicit EPS unknown, chart present. Entire-payload mutation and cross-ticker substitution rejected; original eleven roster count 11; real authorized screener context validates exact semicap lane, stale old token rejected; actual UI delayed AMAT response cannot supersede newer LRCX; real AMAT screener selection opens exact Company history, zero implicit API requests on navigation, explicit Load required, exact origin restored. Zero runtime exceptions. Final run test_semicap_visual_retry.mjs, out/semicap_visual_report_retry.json; desktop dark and mobile light screenshot visually inspected. Initial fixture harness clicked static tab before event handlers initialized, retried with actual initialized state and passed. No code change needed to preview after initial visual harness attempt.

## Narrow diff and report149 interaction

Only two base runtime files changed; all other 29 report148 pins byte identical. Three new runtime files: semicap_history_route.py, researchSemicapHistory.js, researchTickerContextCandidatePolicy.js (isolated copy of original policy + narrow separate lane). Existing CSS/index/guards/launch unchanged. New test artifacts and QA receipts are not serving dependencies. See semicap_integration.diff for exact text diff including original policy copy. Backups of two copied base files and policy held in backups/ before overwrite.
Report149 company-cache is a separate sibling, not incorporated. It may touch preview_app.py; do not overwrite either independently reviewed path wholesale. Merge only the verified narrow code branches and rerun all old/new, cache, stale, and visual checks before considering a serving swap.

| Changed base file | Before SHA-256 | After SHA-256 |
|---|---|---|
| preview_app.py | 3f0e31fe71cd0760b6552aef8539345b89bd01d1000ae4d3959dfe493840dda3 | 47d142a76c816b86eb71a6f5c75b5063a29b96965d9691fff423cb364c62baa8 |
| preview.js | f8398aae367d8131aa8dc9327da988085816039ce99b5eb51613a2c0374a41f8 | 41ec4f8af39d7a26f6598e81502a63cc4b8e10d846f04b7081af7cb9fdde9295 |

SOURCE_MANIFEST.json 282068478cb205b0f171ed8d56019d9f8297355ed99d87be97274441c6c45c97 / 12344 bytes, 72 exact pinned artifacts.

| File | SHA-256 | Bytes |
|---|---|---:|
| preview_app.py | 47d142a76c816b86eb71a6f5c75b5063a29b96965d9691fff423cb364c62baa8 | 30851 |
| preview.js | 41ec4f8af39d7a26f6598e81502a63cc4b8e10d846f04b7081af7cb9fdde9295 | 129115 |
| index.html | 51b9308fec3de97126b91bc993916f4504c59a4d3e3f6094fa988ea1b511dc08 | 16381 |
| preview.css | 9d57971aadc99e8b93b4a9bd0cb9d2d918eb8db4348996ee7295c69125133624 | 12632 |
| guards.py | 4ede74bf30ed9d63948abd9e410814ba93d9ad84fcece472e5e512dd0a7f2003 | 6821 |
| launch_preview.py | 29df1e92ca361111d89e0d29b01236723d0db827c0b4365c9af0548dc031bbc4 | 646 |
| researchAlphaDisposition.css | 007a94737896cb800111a213f0da9ce214c8236f892ca6af1ab0d7c1916fa854 | 2813 |
| researchCatAvgoNetIncomeHistory.css | 10baa9ad68051fdf4977dc55808474f8487044c2ac89d7dc95d527f0cebfc9f3 | 4283 |
| researchWmtReconciledHistory.css | 9c4ede47594af4540c88b5f243d3a984074e703e3aabb4c49afb41c824436155 | 4025 |
| researchReconciledHistoryContextHost.css | c472aebdb07001467c7c9c1ef9e0e95661bd1a41dd76ce1696bda8325894641a | 702 |
| alpha_disposition_loader.py | 66da4574adb0ea86de339d4af195d8d8a4313ebe1c9d27f81076a9d4d2301af5 | 9543 |
| alpha_disposition_evidence_route.py | b9c83317abe612c1cffaa2e8b97a4678104353ca42377e180460d36c70f0ad3b | 4497 |
| cat_avgo_net_income_dispatch.py | 94b3fb472a37a5fa7b0f839de0e88b2c28ed73d4aa909246c6267c07afd390da | 14079 |
| reconciled_net_income_operating_history_route.py | 1b30c17132365f1965b506fe20dbaddb0a98d1826f95dfd2c9ca06e5e2c8d930 | 15780 |
| wmt_reconciled_dispatch.py | b680af69c520f07f5019a332e508c5ffebc5d9694bf8c5042962c4f0e6b28f81 | 12943 |
| reconciled_wmt_operating_history_route.py | 71aa07feafaa2eeb2c5a6e9c9fa6aab671aedbed05fb61aea94123ceebf956ad | 14628 |
| original_signed/researchReconciledHistoryContextHost.js | 3e90beeb4e9e0bdd364674fbb19be8c52b67fd17506007d7ee7f991245603438 | 14707 |
| original_signed/researchReconciledHistoryContextPolicy.js | 25575a5c27efb86eb6bc6a0a7452c7dfe6e6a4046a5bbc92bb9d5bdf2df1bca1 | 24036 |
| original_signed/researchWmtReconciledContextPolicy.js | b2ae0583d7fda7012815db762a54790196adb882ef3962e1905c5cdf6eb77d0a | 16218 |
| researchReconciledHistoryContextHost.js | 0b0355f998f18c2c1ac841bd6a53feb544f329d500c429389c49dc7d8341e8be | 14596 |
| researchReconciledHistoryContextPolicy.js | 5d831afc1d03b22a82c75fff983ccfe5ba67006afd043e8732005346e3034cf7 | 23849 |
| researchWmtReconciledContextPolicy.js | f7ff32c3da123ad789f23ac76cefcf9c2afbd0d6d6956a16d8fd64336a37e960 | 16095 |
| researchCatAvgoNetIncomeHistory.js | 454c96225d98737e802b305e49ebaf5758d5ac4221e29b96ec102c8de2824b4f | 55917 |
| researchWmtReconciledHistory.js | a71ff930a843d74e5258366e4a425e9976d573874bfe20cbf863447648756a8d | 48620 |
| researchAlphaDisposition.js | 9910c5df77344fd3dd69cc04548b3b8ba28450c4d289005bb5d14c5bb885ca85 | 41241 |
| alpha_disposition.json | d98cafb9a9334585509e9af5d090fc5362aaa1dc90efbccb98fad05041cfb733 | 70740 |
| alphaDispositionBridgeHost.js | a0a719267eac3a1090d7c1942289d6417181aa70b44bde7361d71f7ec15d48f5 | 5662 |
| alphaDispositionAllowedGetPaths.js | f734277495407242de6e3f2e771aeee416da6d6d6f7d617df20420be564ff164 | 359 |
| test_preview_driver_cache.py | b76510c9fd530920fd8f984d446591cabeee2949502732e7e9e13b02baca310c | 17689 |
| out/driver_summary_timing.json | 0b8070d601c16c6c0f8744502f6dfa3518ade0e7015c4def54e0995eb2c5b86f | 157 |
| out/asgi_twenty_routes.json | 6c735088363b830c68bce8186769b3f8620761f56e8fcb6102a1454abf18f36e | 3164 |
| BASE_RELEASE_REPORT.md | e70e3378bc7c11055a5ad29556e00b5b2084a630e3a434c48fafafd0e0ca7f28 | 8329 |
| BASE_RELEASE_REPORT.md.sha256 | 82168289763639862d0eeedc349c89f67502bf34d755f4170d8388af8eaaf878 | 85 |
| base_manifest.json | e4f091a8e91185a517c39fda487d04d978f39bd3768cb5cc94a984a26130210f | 3286 |
| semicap_history_route.py | d09bef595abb6f1bc94119dd3d07f8de567aaf16cb5570720aba636152050729 | 2934 |
| researchTickerContextCandidatePolicy.js | fdce3069fa976229ec0f6720c2e1fa6dc04095f3f9506ec101c5ec87c9852e20 | 51378 |
| researchSemicapHistory.js | 53211086417577b06a23b4eb302f36ca40001c098058386ef3323bca9eb82b0d | 9413 |
| test_preview.py | f16f4677d7bcd32cc76a6df67f0087d670e1cddaf34cd4654e1bbacfaf2022a0 | 8781 |
| test_semicap_asgi.py | 3f1334f6e4c9abe3e2b911c9c48b73f42002c1c9a07b1e48997bbc1cf7099194 | 2544 |
| test_semicap_visual_retry.mjs | 579134bbf10fae9766d2c4a1ff120374121f991527c5aca986abd56fb18ab9a3 | 12013 |
| semicap_integration.diff | e096b04347a5be463534d4590f1afb4db79e608e156da34e165ca969770ed153 | 13269 |
| out/semicap_visual_report_retry.json | f729d2f0b243ca5c83444e80210a352e208d221fe3e910fa1d82d3c1c05a70ae | 8274 |
| out/semicap_asgi/driver-studies.json | 0b302607328473294e68f4cd06d564ec4d6bd588ea444947a9ef93f6a11828a0 | 306420 |
| out/semicap_asgi/industry-study.json | e27f6bac32cc90e8e34179cbaa242c04abd37d9ecd27908c8f44bcc268e10e5c | 33226 |
| out/semicap_asgi/foundations.json | 8ce33533cb4bbf3ea5d5b6fe89725023659b32bdd9892c5a2864d06d1e0db09e | 96429 |
| out/semicap_asgi/source-coverage.json | 40940356e02130c71bfc8a260b30bcdfc577ecbec97bc1ec45f760fea204e897 | 20521 |
| out/semicap_asgi/market-terrain.json | 6a5e991b5a164d44bc4b3e8e326cfe06abbcca3cb4ffd6238e0d7a0d4cff9c1f | 36205 |
| out/semicap_asgi/valuation-prefill.json | 6701c842a7b8f6b20ad15b261822be7a0a1e0f74b482945bced6d0abb2384591 | 13856 |
| out/semicap_asgi/industry-total-return-evidence.json | d94482909e57e5272bc9cbf64bbbce4f259ccf29ec378c79439966f8a7f74777 | 7207 |
| out/semicap_asgi/data-repair-readiness.json | 640e657a44c92882351ab0be8d81833a1013f292bb2f21a4283f5053df4d3bd8 | 8268 |
| out/semicap_asgi/prospective-readiness-audit.json | 704cbd1d607e4bd8cd40c40dbad71159fafe260f44c31c7e4abd8fd70bad991c | 10339 |
| out/semicap_asgi/watchlist-market-data.json | ebc617da91dcf2b8290f6f38b3a4f956910f5a7a04b023bed744caa1a368729a | 4005 |
| out/semicap_asgi/macro-sources.json | 3baa01fd8a8a313bd8130e98d62c38841c27ab554e8d6af9e4d80a3b9c5dd7c7 | 11386 |
| out/semicap_asgi/cached-screener.json | c2e981954b09fe1d8b0ca411e1f0a511d55ac05ac3f5fc6920ff37675bc236f6 | 1346208 |
| out/semicap_asgi/relationship-study.json | e2f2c71a6328369ed0c496e77138cf3e0e67ce97ff1242979a6f19f0c97741a3 | 41717 |
| out/semicap_asgi/company-operating-history.json | b8d03f81986108eb32c2db353235ce837cfa8e38754ebfa086e8a1cab95d5d82 | 117260 |
| out/semicap_asgi/tail-risk-evidence.json | 9dc856bb0e0730f98043d3dc11acf1ae9f7f2c9b24f39ff92dd067f4b8dd22ee | 81479 |
| out/semicap_asgi/benchmark-qualification-evidence.json | 12f12bbb20daad4005dbc28a8076d1c0926a5baabc618835e07334d8833fa69d | 14578 |
| out/semicap_asgi/candidate-company-operating-history.json | 981cf9dbfafde322be701029d4dad21f638e9f92769977c9560c403f2d94dd76 | 110835 |
| out/semicap_asgi/alpha-disposition-evidence.json | 6c3a61c942ceb1413143bfa731f72047cf5e41e5f910289c333d048efa1e4849 | 59008 |
| out/semicap_asgi/reconciled-net-income-operating-history.json | a4f4ed5be91e89ba1cc692e389514733be949fba5c29c5579f1f318f2e12d65a | 122789 |
| out/semicap_asgi/reconciled-wmt-operating-history.json | 918c9064eb4d37d200fc2621a201283321bbeb6c5f8fce82129b839167123ece | 117401 |
| out/semicap_asgi/AMAT.json | 18817439325084407c5d64f578901bb621d8e4ee6c0415eece3c924a2fcf1e20 | 185497 |
| out/semicap_asgi/LRCX.json | 56caa6c52937e5d84cd1b8d03d222741dd15d0bd4c2c99dcb59b926874b1df93 | 188073 |
| out/semicap_asgi/KLAC.json | acc5f458f4ab8cfa14f6fefc6ebf44e8da65843fe66b47c776ec376aa4718b27 | 155836 |
| out/semicap_asgi/ACMR.json | 44042ff9878ae67b92a9010f3c13986ed6b7f9b5bc02f5c98e9176769ba82fbf | 193657 |
| out/semicap_asgi/AEHR.json | 682a4dbbb31cf310b9f08dda4fad94decf136a7fc464d9e30db822015ffe26bf | 167666 |
| out/semicap_asgi/results.json | ce4f07d1d35826c4ddb17eeeb18b6a4db34692a5146f3d51d0028449c162de85 | 3437 |
| out/semicap_390_light.png | be073c63b9b881cf1c6467ef0fef496a8ee38c973833a42cfc0184f366c99da2 | 52448 |
| out/semicap_390_dark.png | a891b6172182d72fcff39eda88f11cf8c7a8c1127a67078a135bd59005c86116 | 51782 |
| out/semicap_1440_light.png | 83e2b280f011e1d5e34f842bce52a47eb5725d01cd5cab2338122270917565ef | 97535 |
| out/semicap_1440_dark.png | cef56c137e01583803b3710e874131296e845e904bee08e7948d904cfcfffbe4 | 97267 |

**Hold until independent integration acceptance; stage only.** No production activation, no alpha score.
