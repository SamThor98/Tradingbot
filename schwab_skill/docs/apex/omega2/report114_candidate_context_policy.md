# 114 — Candidate-aware ticker context policy

Date: 2026-12-29 Central / 2026-12-30 UTC. Status: **STANDALONE POLICY MODULE / OFFLINE FIXTURE / 11-NAME SCOPE PREPARED / NOT MOUNTED / DESCRIPTIVE QUARANTINE / NOT PIT / NOT ALPHA**.

Branch `dot/cio-evidence-readiness-20261229`. Uncommitted. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not requested or restarted. No `.env` read, Schwab/order call, paid API, scanner, scoring, gate, ledger, plugin, route, `index.html`, `app.js`, production host, stage, or serving-file edit. Frozen `researchTickerContext.js` SHA-256 `b0bcfa63739fc1ae8a28c716dc685949658fdd0b499e71e589fcccc67296a19e` was not edited. Legacy `tests/js/researchTickerContext.test.mjs` was not edited. No git action. No duplicate envelope capture.

This pass does not score a return. Candidate operating history is descriptive historical quarantine. It is not a backtest and not alpha. Plugin LIVE stays `regime_v2_only`.

Quoted from disk:

- `signal_edge_ledger.json` SHA-256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` SHA-256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`, `control_legacy` PF mean `1.089` / worst era `0.903`

## Scope

New uniquely named policy module for a later 11-name Company History context. The frozen approved 3-name module remains the `context_fix` mount. This policy is unmounted.

Fixed explicit history scope:

| Lane | Tickers | Path |
|---|---|---|
| Original | AAPL, NVDA, CVX | `/api/research-desk/company-operating-history?ticker=…&as_of=2026-12-29` |
| Candidate | MSFT, CAT, AMZN, AVGO, AMD, META, GOOGL, WMT | `/api/research-desk/candidate-company-operating-history?ticker=…&as_of=2026-12-29` |
| Unavailable | every other ticker, including GOOG and ASML | `""` |

GOOG is not replaced with GOOGL. ASML is not substituted. AAPL is not substituted.

Preserved from the frozen module:

- durable `originAuthorized`
- exact screener row or watchlist member plus the rendered authorized envelope
- token / generation / destination binding
- rejected navigation: `origin_unauthorized` does not write a destination; `preserved_state_changed` stays fail-closed
- no automatic fetch, watchlist add, valuation prefill, or workbook apply

Candidate Company History is explicit Load only. Opening the destination returns the planned candidate path and `explicitLoadRequired: true`. The module itself never fetches.

## Response classifiers

Original payloads stay on the frozen 3-name classifier plus `authorization: operator` and `source_profile: reviewed_live`.

Candidate payloads require a separate classifier:

- schema `research_company_operating_history_v1`
- audience `operator`
- authorization `canonical_quarantine`
- first-five `source_profile: candidate_reviewed_quarantine`
- META/GOOGL/WMT `source_profile: shard_reviewed_quarantine`
- exact ticker, CIK, SEC name, `symbol+name`
- signed history / submissions / companyfacts hashes
- exact receipt counts
- 12 contiguous quarters
- reviewed unknown/conflict pins
- PIT / backtest / promotion / production / alpha flags false or null

A candidate payload is not accepted unless a validated renderer callback also returns ok. Tests pass `classifyCandidateCompanyHistoryPayload` from the current eight-name renderer. Missing callback returns `validated_renderer_required`. A failing callback returns `validated_renderer_rejected`.

## Actual offline envelopes

Original 3-name and screener envelopes reused from `D:/TradingBot_cio_context_20261229/envelopes`. Candidate envelopes reused from `validation_artifacts/omega2/report110_candidate_history_renderer`, assembled earlier from the hardened report108 adapter and the approved report111 shard adapter. This pass did not recapture or rewrite those files.

| Envelope | SHA-256 | Bytes | Identity |
|---|---|---:|---|
| `cached_screener_actual.json` | `90e245ba36eceb65752388a8caa0e1c5fc8a903c36d7c7f0beb439e5c08ad8b0` | 1772618 | cutoff `2026-12-29`; MSFT `461.84`; META `722.07`; GOOGL `285.55`; WMT `124.61` |
| `company_history_aapl.json` | `f85b316e8fc4d54f1c45e0882f4699e1519883db010246ec6ec2c0205cc9aa07` | 166796 | AAPL `reviewed_live`; latest revenue `114477000000` |
| `company_history_nvda.json` | `6f9052f7059dbf4cdc63e754e6e172fd8c6cb203c6673503bb3e29f413fe8b38` | 168135 | NVDA; 71 receipts |
| `company_history_cvx.json` | `88babf4ae16b6fe7b15e1d8cedff1f218edc12f0b6467d4af5d64fb07a68ae50` | 110381 | CVX `partial` |
| `msft_operator.json` | `7b74b8d7bf4900983b3b8dc0ef83e102b38f4c5e6fb14ba0654caabf7765e2db` | 152655 | MSFT; 65 receipts; latest revenue `92279000000` |
| `cat_operator.json` | `b3d5bb6fbaa2d476fb9d128f9018782c3690e919f5014bd5968d8471695e3c8a` | 146562 | CAT `partial`; 60 receipts |
| `amzn_operator.json` | `868026e4232f4bbc9ff1e7b925b93daa9286d420979ef74d6738d9d9268bad4a` | 158914 | AMZN; 75 receipts |
| `avgo_operator.json` | `42807084ee6976d3c6688a5f61189144826a8265a7ac73d104d345d284aff92a` | 142262 | AVGO `partial`; 48 receipts |
| `amd_operator.json` | `8d57ea7d700252dcc91946cd2fabad5ca9c5fe3656f81a24be7860178bcec7b9` | 163362 | AMD `partial`; 72 receipts |
| `meta_operator.json` | `ae41612b7eb69f19b6053904228aa6447bc015cf2ef8da84844bce5432e93ce2` | 170895 | META; 75 receipts; latest revenue `64601000000` |
| `googl_operator.json` | `2435dffd3f67f4735fddcca00e62672e43f38d8ac035db365a72a0dd6af935f8` | 165986 | GOOGL `partial`; 74 receipts; 2025-12-31 revenue unknown |
| `wmt_operator.json` | `412f0bcb0b1b219f7548c3a949d2c2f795deace178b654317a50c17c1ac871d5` | 128457 | WMT `partial`; 60 receipts; revenue unknown on 12/12 |

Fail-closed copies reused: tenant MSFT/META, wrong-cutoff MSFT/META, GOOG shard reject, META/WMT first-five reject, AAPL candidate reject, original MSFT `ticker_not_reviewed`.

## Host integration contract

Later host work may import this module only after a signed integration. This pass does not edit hosts, routes, or stages.

```js
import {
  createResearchTickerContextCandidatePolicySession,
  researchTickerContextCandidatePolicyHtml,
  bindResearchTickerContextCandidatePolicy,
  classifyCandidatePolicyDestinationPayload,
  researchTickerContextCandidatePolicyCompanyHistoryPath,
} from "./modules/researchTickerContextCandidatePolicy.js";
```

Required later host behavior:

1. Keep the frozen 3-name `researchTickerContext.js` mount until this policy is independently signed.
2. Start only from the rendered authorized screener row or watchlist member. Never default to AAPL. Never forge `originAuthorized`.
3. Original AAPL/NVDA/CVX Company History uses the original endpoint. The eight candidates use the planned candidate endpoint. All other tickers get `""`.
4. Candidate and original Company History wait for explicit Load. Opening the destination does not fetch, add a watchlist name, prefill, or apply workbook fields.
5. Accept a candidate payload only after `classifyCandidatePolicyHistoryPayload` and a validated renderer callback. Pass `validateCandidateRenderer` from the mounted candidate renderer.
6. Keep original and candidate source profile plus authorization separate. Do not accept a candidate envelope on the original classifier, or an original envelope on the candidate classifier.
7. Reject GOOG/ASML substitution, wrong ticker, wrong cutoff, stale generation, tenant payloads, receipt-count tamper, identity tamper, and filled unknown metrics.
8. Direct Company search or a later ticker start must bump generation so a delayed candidate Load cannot overwrite the new identity.
9. `origin_unauthorized` and `preserved_state_changed` remain rejected navigation. Watchlist membership and blank workbook stay unchanged.
10. Treat candidate history as descriptive quarantine. Do not present it as PIT, backtest, order, or alpha.

## Commands

From `schwab_skill/`:

- `python -m ruff check .` — pass
- `node --test tests/js/researchTickerContext.test.mjs` — **17 passed**, frozen hashes unchanged
- `node --test tests/js/researchTickerContextCandidatePolicy.test.mjs` — **14 passed**
- combined frozen + policy — **31 passed**

Adversarial coverage: invalid/tenant, wrong ticker, stale generation after a later direct ticker start, cutoff mismatch, preserved-state mutation, missing renderer callback, mixed source profile/authorization, GOOG/ASML, filled WMT/GOOGL unknowns.

`validate_all` was not run. 8182/8183 were not requested.

## Frozen files, unchanged by this pass

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/modules/researchTickerContext.js` | `b0bcfa63739fc1ae8a28c716dc685949658fdd0b499e71e589fcccc67296a19e` | 35574 |
| `tests/js/researchTickerContext.test.mjs` | `be74db0bad1e4fa6115cac11f00cafac3be809ae6d851f98fd1a5bf283cee255` | 24443 |
| `webapp/static/modules/researchCompanyOperatingHistory.js` | `fcbc88c8818d6c0d1f0aeb9e7ed747c6a1575f35c20ed09872810a64effb6b9d` | 36718 |
| `webapp/static/panels/researchDesk.js` | `71dce0e0afb525665381b3975f1348b2c0342afdf53b2f5ea1a6961d53dec1dc` | 140468 |
| `webapp/routes/research_desk.py` | `a4812c79ced391731bce3f1b0c9c079e9ee206facce0014583ada10b8acb7505` | 119782 |
| `webapp/static/app.js` | `755b4e518ef8feb129bbe1f826a23879bc49937419a4d85830433814a57e6e50` | 261711 |
| `webapp/static/index.html` | `e525bfe6f5852b525e236c1353309297ba2a8dd152bebfdd27d2f837bf5c5de3` | 222514 |

Read-only renderer used as the test callback, not edited here:

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/modules/researchCandidateCompanyHistory.js` | `fd1dee2f0d5708479888a9c3052d0a51004d5d61837c820cd2398de3f7fce489` | 58361 |

## Owned files

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/modules/researchTickerContextCandidatePolicy.js` | `f6a9630f3baa8a2dd07576a380d8a797f68a3f091f2f284375aa46060af8f2dc` | 50250 |
| `tests/js/researchTickerContextCandidatePolicy.test.mjs` | `9108e9111bcf0d969767690cae0927949e9ccb6bf98ac6e65f13c27c75e2b46d` | 27509 |

This report is the close artifact. Its SHA-256 is recorded after the last write in the session summary.

## Remaining gap

This policy is not mounted. Production Company History context remains the frozen 3-name module. The planned candidate endpoint is not served by current routes. Later host work must keep explicit Load, the renderer callback, and the original/candidate classifier split. `https://127.0.0.1:8182/` was not requested, so live serving of these new files is unconfirmed.
