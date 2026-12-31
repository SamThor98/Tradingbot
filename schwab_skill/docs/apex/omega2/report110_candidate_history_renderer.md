# 110 — Standalone candidate company history renderer

Date: 2026-12-30 UTC. Status: **STANDALONE RENDERER / OFFLINE FIXTURE / CANDIDATE HISTORICAL / NOT MOUNTED / NOT BACKTEST / NOT ALPHA / REDTEAM UPDATED**.

Branch `dot/cio-evidence-readiness-20261229`. Uncommitted. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not requested or restarted. No `.env` read, Schwab/order call, paid API, scanner, scoring, gate, ledger, plugin, route, `index.html`, `app.js`, frozen 3-name Company History module, ticker-context module, or production host edit. No git action.

This pass does not score a return. Candidate operating history is descriptive historical research. It is not a backtest and not alpha. Plugin LIVE stays `regime_v2_only`.

Quoted from disk:

- `signal_edge_ledger.json` SHA-256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` SHA-256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`, `control_legacy` PF mean `1.089` / worst era `0.903`

Owned files were backed up to `%TEMP%\report110_redteam_backup_20261230T061557Z` before this redteam rewrite.

## Scope

Independent redteam of the standalone renderer. Mount stays held. Frozen production 3-name Company History stays AAPL/NVDA/CVX, `reviewed_live`, and `authorization: operator`. This renderer now accepts only:

- schema `research_company_operating_history_v1`
- audience `operator`
- authorization `canonical_quarantine`
- cutoff `2026-12-29`
- first five MSFT/CAT/AMZN/AVGO/AMD from hardened report 108, `source_profile` `candidate_reviewed_quarantine`, `source_id` `candidate_quarantine_reviewed_artifacts`, `report106_review`
- META/GOOGL/WMT from independently approved report 111, `source_profile` `shard_reviewed_quarantine`, `source_id` `shard_quarantine_reviewed_artifacts`, `report109_review`
- exact CIK / SEC name / how pins and identity digest
- signed history, submissions, and companyfacts hashes as provenance pins only
- canonical quarter and receipt digests computed from the recaptured adapter envelopes
- 12 quarters with exact contiguous day adjacency and descending fiscal year/quarter order
- unique receipts; clock/tag/form/period/filed/accepted cutoff crossmatch against field and derivation legs
- USD raw / millions consistency
- PIT / backtest / alpha / promotion / production flags false or null

`candidateCompanyHistoryPath()` returns `""`. `CANDIDATE_COMPANY_HISTORY_INTEGRATION.mounted` is false. There is no auto-fetch and no fallback ticker. Later host work can pass an explicit selected ticker through `expectedTicker`.

Hardened report 108 adapter SHA-256 `00dd5aa2dc52a709d5ddabc0f3f03681628a46c4151c174b8886cb4ff104815f` (38315 bytes). Independently approved report 111 adapter SHA-256 `fd80ed7fe7c685c4c906a6d594d97439812a446ab57b693c7eb35ea86868e565` (40934 bytes). Frozen production core remains `a8c35fc54d75b0927051ffb8f4764d58f2e8388d9c11ae1b4d4d235c32bbf153`.

## Adapter envelopes

Operator envelopes were recaptured from the hardened isolated adapters. Canonical digests use Python `json.dumps(..., sort_keys=True, separators=(',', ':'), ensure_ascii=True)` then SHA-256; the renderer recomputes the same digest in JavaScript. Self-declared source hashes are not treated as row integrity.

| Envelope | SHA-256 | Bytes | Status | Quarter digest | Receipt digest |
|---|---|---:|---|---|---|
| `msft_operator.json` | `7b74b8d7bf4900983b3b8dc0ef83e102b38f4c5e6fb14ba0654caabf7765e2db` | 152655 | ok | `35e3ca4e096047113f3dbcfc13a8e36a9316ff4949ca872eb0f406230b0da9f1` | `04d44533f2358efeac28443705fe389f3a4b6f445a7bd272e68791c1f5fa8e25` |
| `cat_operator.json` | `b3d5bb6fbaa2d476fb9d128f9018782c3690e919f5014bd5968d8471695e3c8a` | 146562 | partial | `c5071617027156a341832d0e2dba4b28ccd0727d5f0162077dbddfb934e02043` | `0b40d961accd13d4e5ae4380173107760372f1eb6c42b4bf13b3d7058a02482a` |
| `amzn_operator.json` | `868026e4232f4bbc9ff1e7b925b93daa9286d420979ef74d6738d9d9268bad4a` | 158914 | ok | `a449ce0b858d9dd8f71524fa6f7532b37e975b8bf1ac38b9a327227e9a93d4c6` | `f3ff974c77d52857613b13753bd22f372d49869fde7469f9ed2dbbb1c1288726` |
| `avgo_operator.json` | `42807084ee6976d3c6688a5f61189144826a8265a7ac73d104d345d284aff92a` | 142262 | partial | `09714b5ab9b72809e8b5269fd5f71c6604db83c3c17ca40066fc5d784be68660` | `edd3afa6a500b98710e82d5ba94f88ddb420e73135deccd7054894537b87a79e` |
| `amd_operator.json` | `8d57ea7d700252dcc91946cd2fabad5ca9c5fe3656f81a24be7860178bcec7b9` | 163362 | partial | `fd5ec70befb7e33e7e364cf3152db90c6e864fd7c9274ff6240d72d6d2717741` | `e4533e3a8bafff20ac2a0ff9c77452283c3a391535fc959da4b723ba4a1721a5` |
| `meta_operator.json` | `ae41612b7eb69f19b6053904228aa6447bc015cf2ef8da84844bce5432e93ce2` | 170895 | ok | `ed1cdb16974fb326036f07f357c8a0098971ba6e7af993bf138546eed6b26765` | `8ca80e39372d331b5c072617c62b1ae1a3e14f15ae4fa6cffacc7a51b383e99f` |
| `googl_operator.json` | `2435dffd3f67f4735fddcca00e62672e43f38d8ac035db365a72a0dd6af935f8` | 165986 | partial | `abe6a33d568da0e4039c4cd4cd184ae31d6d802eddd5eaf2ab048870bfc6de5c` | `72e876a146340e50d18c6904cae14b4fad35aceb0a5722bcda0cdaf34ab83946` |
| `wmt_operator.json` | `412f0bcb0b1b219f7548c3a949d2c2f795deace178b654317a50c17c1ac871d5` | 128457 | partial | `50aed42d3cbc08bab410ff199ad43c647a25b651285f500f457938571d541aa9` | `75fec1c53e39c82f8f82b98736dc818002a2c129165dc197007cb3fdae8c9b99` |

Fail-closed copies: tenant MSFT, wrong cutoff MSFT, invalid as-of, first-five META/WMT rejected, AAPL rejected, tenant META, shard MSFT/GOOG rejected, wrong cutoff META.

Display pins from the actual envelopes: MSFT `92,279m`; AMZN `201,944m`; AMD `13,377m`; META `64,601m`. CAT/AVGO net income Unknown all 12. AMD operating cash flow Unknown on `2025-12-27`, `2025-09-27`, `2025-06-28` with `alias_same_period_conflict`. GOOGL `2025-12-31` revenue `q4_derivation_unavailable` and margin `operating_margin_unavailable`. WMT revenue and operating margin Unknown all 12; revenue reason `alias_same_period_conflict`. No guessed fills.

Receipt compatibility with the hardened adapters: uniqueness is the full canonical receipt row; field clocks match accession, tag, filed, and accepted; form is exact or receipt `10-K+10-Q` with field `10-Q`/`10-K`; if a receipt period equals the quarter end, fiscal year/quarter must match; derived YTD and margin fields crossmatch component legs. Accession-only matching is rejected.

## Renderer behavior

The panel labels itself Candidate Company Operating History and states that the quarters are historical, not a backtest. Latest quarter KPIs, a signed revenue / net income chart, a scrollable 12-quarter table, and a scrollable receipt region are included. Table, chart, and receipt regions are keyboard-focusable. Unknown metrics stay `Unknown`. Tampered identity, provenance hash, digest, skipped/overlapping quarters, fiscal order, future accepted receipts, shadow availability, duplicate receipts, forged unknown raw/margin, clock mismatch, audience, or source profile fail closed and do not render quarters. The frozen 3-name classifier rejects the candidate MSFT and shard META envelopes.

## Commands

From `schwab_skill/`:

- `python -m ruff check .` — pass
- `node --test tests/js/researchCandidateCompanyHistory.test.mjs` — 6 passed

Adversarial coverage in that suite: skipped quarter, overlapping quarter, fiscal-order break, future accepted receipt, shadow receipt, duplicate receipt, forged CAT unknown raw, forged WMT measured margin, filed-clock mismatch, digest-only raw mutation with provenance hashes left intact, self-declared history hash, META source-profile swap, and MSFT CIK swap.

## Visual QA

Offline fixture only, served on `127.0.0.1:8766`. No 8182/8183 request.

- 390 light MSFT: overflow false; latest revenue `92,279m`; table/chart/receipt `tabindex=0`
- 390 light CAT: status partial; NI Unknown 12/12; overflow false
- 390 light AMZN: latest revenue `201,944m`; overflow false
- 390 light AVGO: status partial; NI Unknown 12/12; overflow false
- 390 light AMD: latest revenue `13,377m`; OCF Unknown on the three conflict ends; overflow false
- 390 light META: latest revenue `64,601m`; overflow false
- 390 light GOOGL: `2025-12-31` revenue and margin Unknown; overflow false
- 390 light WMT: revenue and margin Unknown 12/12; overflow false
- 390 dark AMZN/META/WMT/GOOGL: host text `rgb(243, 239, 230)` on `rgb(22, 26, 31)`; overflow false
- Headless Chrome 1440 light/dark, all eight names: overflow false; same display pins; dark colors match
- Keyboard focus reached table, chart, and receipt regions

## New files

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/modules/researchCandidateCompanyHistory.js` | `fd1dee2f0d5708479888a9c3052d0a51004d5d61837c820cd2398de3f7fce489` | 58361 |
| `webapp/static/researchCandidateCompanyHistory.css` | `4398c7c1459e95fee7c36600b76b96754d337cc02e99f617e258b78081fd36f2` | 4006 |
| `tests/js/researchCandidateCompanyHistory.test.mjs` | `536223c0dc6bddfc79a2a8835a3fbd284ea8b28c0841e0124f2133a1acd26482` | 11927 |
| `validation_artifacts/omega2/report110_candidate_history_renderer/fixture.html` | `fc01301a6a4a8a499cf2595de356de9251c23b58d975a4875950aeca83ec1999` | 1473 |
| `validation_artifacts/omega2/report110_candidate_history_renderer/fixture.mjs` | `20e14a1342c772a06bc684eb96d281d6746bea4202628a969a906de07b694e84` | 1343 |

## Frozen files, unchanged by this pass

| File | SHA-256 | Bytes |
|---|---|---:|
| `core/research_company_operating_history.py` | `a8c35fc54d75b0927051ffb8f4764d58f2e8388d9c11ae1b4d4d235c32bbf153` | 102663 |
| `webapp/static/modules/researchCompanyOperatingHistory.js` | `fcbc88c8818d6c0d1f0aeb9e7ed747c6a1575f35c20ed09872810a64effb6b9d` | 36718 |
| `webapp/static/researchCompanyOperatingHistory.css` | `cb46e2d33be565b1c9f43b2767c6177363b7f458ebe105fc440a554e5757e66d` | 4355 |
| `webapp/static/modules/researchTickerContext.js` | `b0bcfa63739fc1ae8a28c716dc685949658fdd0b499e71e589fcccc67296a19e` | 35574 |
| `webapp/static/app.js` | `755b4e518ef8feb129bbe1f826a23879bc49937419a4d85830433814a57e6e50` | 261711 |
| `webapp/static/index.html` | `e525bfe6f5852b525e236c1353309297ba2a8dd152bebfdd27d2f837bf5c5de3` | 222514 |
| `webapp/routes/research_desk.py` | `a4812c79ced391731bce3f1b0c9c079e9ee206facce0014583ada10b8acb7505` | 119782 |

## Remaining gap

This renderer is not mounted on the Research desk. Production Company History still covers AAPL/NVDA/CVX only. Later integration must use explicit context or direct company selection, keep `expectedTicker` exact, and must not auto-fetch or fall back. `https://127.0.0.1:8182/` was not requested, so live serving of these files is unconfirmed.

`webapp/static/panels/researchDesk.js` was left as found at `71dce0e0afb525665381b3975f1348b2c0342afdf53b2f5ea1a6961d53dec1dc` (140468 bytes). This pass did not edit that host.
