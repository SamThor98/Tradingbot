# 105 — CIO research ticker context

Date: 2026-12-29 Central / 2026-12-30 UTC. Status: **STANDALONE MODULE / OFFLINE FIXTURE / NOT MOUNTED / DESCRIPTIVE / FAIL-CLOSED**.

Branch `dot/cio-evidence-readiness-20261229`. Uncommitted. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted and were not requested. No `.env` read, Schwab/order call, paid API, scheduler, plugin mode, scanner, scoring, route, `index.html`, `app.js`, `researchDesk.js`, or existing static module edit. Accepted preview `D:\TradingBot_cio_preview_company_20261229` and risk sibling `D:\TradingBot_cio_preview_risk_20261229` were inspected read-only and left unchanged.

This pass does not score a return. Cached closes, filings, and workbook sources stay descriptive. Plugin LIVE was not changed.

## Redteam close (P0, before host mount)

Independent redteam of the first-pass module found fail-open acceptance. Owned files were copied before overwrite to:

`C:\Users\Sam Thoresen\AppData\Local\Temp\omega2_cio_research_context_redteam_backup_20261230T051533Z`

| Backup file | SHA-256 | Bytes |
|---|---|---:|
| `researchTickerContext.js` | `b06988f79b0a710dd91dfcfda6ac3329afda3f03d51e04921426dc14a722f2ae` | 23719 |
| `researchTickerContext.test.mjs` | `808bc6d02e4a5032e091cc0f057c37f732b66fc0cd2f982966efadc2d1060b96` | 14118 |
| `105_cio_research_context.md` | `afba5e3a9e10c631dd5fb633106c004daea121cc42e5d82b97ede2dd680b496f` | 8555 |
| `fixture.js` | `d0a0b9a2fee5b3d4039796992983f6b81cd376246f258de6ebc46520713d0717` | 8044 |
| `diagnose_context.mjs` | `fae805e233e5452213fee21934a52c25057537c833216c184f2e9e65920d677e` | 16341 |

Reproduced first-pass defects:

1. `acceptDestinationPayload` accepted unavailable / missing / wrong schema / audience / auth / qualification payloads when ticker and as-of matched.
2. `expectedTicker` / `expectedAsOf` could override the session identity. An NVDA payload was accepted while context was AAPL.
3. Changing destination and `returnToOrigin` left the previous token current. Acceptance succeeded with no active destination.
4. Missing cutoff defaulted to `2026-12-29`. Missing source defaulted. A selected ticker absent from the rendered envelope still started context.

Fixes now in the unmounted module:

1. Destination-specific classifiers. Company History uses `classifyCompanyOperatingHistoryPayload` and requires measured `ok`/`partial` plus `qualification: false`. Watchlists use `verifyWatchlistMarketPayload` plus operator authorization and `ok`/`partial`. Valuation requires `valuation_workbook_sources_v1`, `authorization: injected_scope`, `ok`/`partial`, and `host_apply.automatic_workbook_write: false`. Ticker/as-of alone is not enough.
2. `expectedTicker` / `expectedAsOf` never replace session identity. A mismatch returns `expected_identity_override`.
3. `navigate` and `returnToOrigin` bump generation. Tokens bind ticker, as-of, source, destination, and generation. Acceptance with no active destination returns `no_active_destination`. A stale token returns `stale_generation`.
4. Start requires an explicit source, the fixed cutoff from the rendered envelope, and the selected ticker/member present in that authorized envelope. Holdings/portfolio keys fail closed. Missing envelope, source, cutoff, or membership fail closed.

Host mount remains blocked until a later independent review.

## Second independent review (P0, origin authorization)

A second review confirmed the destination and token fixes, then found one remaining source-authorization bypass. A rejected `beginIntent` kept a syntactically valid ticker, cutoff, and source. `navigate` called `classifyCurrent`, which checked syntax only. HTML still enabled destination actions. Company History and Valuation were also accepted as origins.

Owned files were copied before overwrite to:

`C:\Users\Sam Thoresen\AppData\Local\Temp\omega2_cio_research_context_review2_backup_20261230T052125Z`

| Backup file | SHA-256 | Bytes |
|---|---|---:|
| `researchTickerContext.js` | `86f4b29a82fbfb1fecbd217a37933b4cad8ca53b7dfddde87b1b464de4d795e1` | 35114 |
| `researchTickerContext.test.mjs` | `4eb015b6e28659ac82616c9cf2381fd4d59b419284a09deab9cfcb6a16ec6289` | 19893 |
| `105_cio_research_context.md` | `c46d0b7c70def451aacd3a4b30903c79f7c8122c855368f3d6609a487d2188e8` | 14637 |
| `fixture.js` | `f7c85d07a21bc4b69d85b02a16b0634eeb5938da980449e0a3f2df006b890944` | 8432 |
| `diagnose_context.mjs` | `fae805e233e5452213fee21934a52c25057537c833216c184f2e9e65920d677e` | 16341 |

Reproduced bypass on the pre-fix module: unauthorized AAPL begin kept `AAPL` / `2026-12-29` / `screener`; `navigate("valuation")` then succeeded; HTML destination buttons stayed enabled. `source: "company-history"` also started a session.

Fixes now in the unmounted module:

1. Every failed `beginIntent` persists `originAuthorized: false`. Success sets `originAuthorized: true` only after an authorized exact origin envelope and selected ticker/member proof.
2. `classifyResearchTickerContext`, `navigate`, `acceptDestinationPayload`, HTML render, and binder actions require `originAuthorized === true`. Failure or reset clears authorization. Destination actions stay disabled.
3. Origins are only `screener` and `watchlists`. `company-history` and `valuation` remain destinations until independently supported.

## Inspected gap

Accepted company preview still opens Company History with `_companyHistoryTicker = "AAPL"` and `selectCompanyHistoryTicker(_companyHistoryTicker || "AAPL")`. Screener selection does not carry into Company History, Watchlists, or Valuation. Preview company-file links stay disabled. Risk sibling adds a Risk tab and keeps the same AAPL company-history default. This module supplies the missing continuity contract without mounting it.

Read-only hashes at close:

| File | SHA-256 | Bytes |
|---|---|---:|
| company `preview.js` | `e442fa976d193c02ce9a751e77ec0f61b2af9b83f6ddc639cf56ccb671e46446` | 90433 |
| company `index.html` | `77abdb207f5f2ea903c5b6236f4c8e49735e415d452883e84a157f90dffcabe8` | 12911 |
| company `preview_app.py` | `3c905e83fa1408f22052b81ab2b9feaa05c7bf7cae76bbb4df223d063ca95f0c` | 17757 |
| risk `preview.js` | `b75a5b2efbd6a87951a0a858c0a803fdd9b09c53b0e1f7da6bb95f2e804d9fa9` | 95616 |
| risk `index.html` | `33c907c2e305c110a322c4491d7379fa8a4751156ccc4d0feda88deef369096a` | 14570 |
| risk `preview_app.py` | `49e674d26132ea6ce950e2249aaf4b940c50473288bbfb28ee3b1aaa60491a9b` | 18665 |

## Integration contract

Host later imports `researchTickerContext.js`. This pass does not edit hosts.

```js
import {
  createResearchTickerContextSession,
  researchTickerContextHtml,
  bindResearchTickerContext,
  classifyDestinationPayload,
} from "./modules/researchTickerContext.js";
```

Required host behavior:

1. Read the exact screener `selectedTicker` or watchlist `selectedMemberKey`. Empty stays empty. Never default to AAPL.
2. Start context only from explicit user intent, with the rendered authorized envelope. Carry that ticker, source, and cutoff `2026-12-29`. Do not default source or cutoff. Origins are screener and watchlists only.
3. Destination buttons are Company History, Watchlists, and Valuation. Opening a destination does not fetch, add a watchlist name, prefill, or apply workbook fields.
4. Company History is available only for AAPL, NVDA, and CVX. MSFT, CAT, and every other name stay unavailable. AAPL quarters are not substituted.
5. Reject stale generations, destination mismatches, ticker mismatches, cutoff mismatches, expected-identity overrides, query-injected tickers, holdings/portfolio keys, and payloads that fail the destination classifier.
6. Preserve existing watchlist and workbook state across navigation.
7. Escape or Return restores focus to the origin ticker control and bumps generation.
8. Company-history path builder returns `""` unless the ticker is reviewed and the cutoff is exact. Hosts must not request a fallback ticker.
9. Accept a destination payload only with the current destination-bound token.
10. Treat `originAuthorized` as durable. Navigate, render, bind, and accept payloads only while it is true. A failed begin clears it until a later verified origin.

Watchlist → Company History / Valuation uses the selected member ticker. Screener → Watchlists labels the carried ticker and leaves membership unchanged.

## Actual guarded envelopes

Captured with the accepted company preview ASGI helper. No 8182/8183 sockets. Written only under `D:\TradingBot_cio_context_20261229\envelopes`. Envelope files were not recaptured in the redteam pass.

| Artifact | SHA-256 | Bytes |
|---|---|---:|
| `cached_screener_actual.json` | `90e245ba36eceb65752388a8caa0e1c5fc8a903c36d7c7f0beb439e5c08ad8b0` | 1772618 |
| `company_history_aapl.json` | `f85b316e8fc4d54f1c45e0882f4699e1519883db010246ec6ec2c0205cc9aa07` | 166796 |
| `company_history_nvda.json` | `6f9052f7059dbf4cdc63e754e6e172fd8c6cb203c6673503bb3e29f413fe8b38` | 168135 |
| `company_history_cvx.json` | `88babf4ae16b6fe7b15e1d8cedff1f218edc12f0b6467d4af5d64fb07a68ae50` | 110381 |
| `company_history_msft_rejected.json` | `f19d1edb61b72d9805f1108edd62ec4a3df8ac2c0f6e5fe40150130c469571d4` | 957 |
| `company_history_cat_rejected.json` | `f19d1edb61b72d9805f1108edd62ec4a3df8ac2c0f6e5fe40150130c469571d4` | 957 |
| `company_history_wrong_cutoff.json` | `f4fbd26d5dc3fa1d8a5b877352207fb2db9d138183b2318417861a9278ecfd4c` | 972 |
| `company_history_extra_query.json` | `0099448505148d9c3ae3cc01fe352cbf8e15c166cef51602d1f2924b1749d579` | 962 |
| `valuation_prefill_aapl.json` | `4c4e0a0bda1a55dfa5aa4e2fc824e51a7521717987f063ab2e6cc7a0be284bb5` | 19558 |
| `valuation_prefill_msft.json` | `09cc6a08198f28d9d271690823be9ce018e4bc4b820c82a9d7548da3e3df0bd0` | 18545 |
| `watchlist_market_aapl_nvda.json` | `0aca365f1f3fc6a50535b3561237cc6ce5d29ebf43d3094a2727b0ca3dc83ffc` | 5607 |
| `watchlist_market_msft.json` | `d2b5981f5d4fcfd6f0003f5c6cfc96f2ffb311f8b77bbe392f7bc70e56034916` | 3552 |
| `watchlist_market_wrong_cutoff.json` | `d8346c670af71054eeb93b9dd2adfd239466a19f701291b5849444f96febbb31` | 3550 |
| `valuation_prefill_wrong_cutoff.json` | `7fbf64a98aad064fa17606d97e4b35ae7b8a02a5cb1291e07e74d18f6904b594` | 19560 |
| `cached_screener_wrong_cutoff.json` | `7480a8d7f33b1a888f851982d7f2a14b197511bda6c627ae4e18f6a1d9c672fa` | 584 |
| `manifest.json` | `fc4d4c48276b60fb7d95e6eee0b3f9300c057d1b148989071cfd9de433b3a37a` | 5154 |

Actual envelope identities used by the classifiers:

| Envelope | schema_id | audience / authorization | status | qualification | identity |
|---|---|---|---|---|---|
| screener actual | `research_cached_screener_v1` | operator / operator | `partial` | `false`; `historical_qualification: false` | cutoff `2026-12-29`; 1469 rows |
| screener wrong cutoff | `research_cached_screener_v1` | operator / operator | `invalid` | `false` | `as_of_must_be_fixed_cutoff`; empty rows |
| AAPL history | `research_company_operating_history_v1` | operator / operator | `ok` | `false` | ticker `AAPL`; 12 quarters; latest revenue `114477000000` |
| NVDA history | `research_company_operating_history_v1` | operator / operator | `ok` | `false` | ticker `NVDA`; 71 receipts |
| CVX history | `research_company_operating_history_v1` | operator / operator | `partial` | `false` | ticker `CVX`; latest revenue unknown |
| MSFT / CAT history | `research_company_operating_history_v1` | operator / operator | `rejected` | `false` | `ticker_not_reviewed`; `ticker: null` |
| history wrong cutoff | `research_company_operating_history_v1` | operator / operator | `invalid` | `false` | `as_of_must_be_fixed_cutoff` |
| history extra query | `research_company_operating_history_v1` | operator / operator | `invalid` | `false` | `unexpected_query_parameter` |
| watchlist AAPL,NVDA | `research_watchlist_market_data_v1` | operator / operator | `ok` | `false` | closes AAPL `343.4`, NVDA `140.11` |
| watchlist MSFT | `research_watchlist_market_data_v1` | operator / operator | `ok` | `false` | close MSFT `461.84` |
| watchlist wrong cutoff | `research_watchlist_market_data_v1` | operator / operator | `ok` | `false` | actual `as_of` `2026-12-28`; ticker `AAPL`; refused as `fixed_cutoff_required` |
| valuation AAPL | `valuation_workbook_sources_v1` | operator / `injected_scope` | `partial` | field absent; `ok: true` | ticker `AAPL`; `automatic_workbook_write: false` |
| valuation MSFT | `valuation_workbook_sources_v1` | operator / `injected_scope` | `partial` | field absent; `ok: true` | ticker `MSFT`; `automatic_workbook_write: false` |
| valuation wrong cutoff | `valuation_workbook_sources_v1` | operator / `injected_scope` | `partial` | field absent; `ok: true` | actual `as_of` `2026-12-28`; ticker `AAPL`; refused as `fixed_cutoff_required` |

Screener closes at the fixed cutoff: AAPL `343.4`, NVDA `140.11`, CVX `215.13`, MSFT `461.84`. Valuation prefill envelopes remain unused by navigation; the fixture left prefill ticker and as-of blank. Captured valuation-prefill and watchlist-market routes still returned measured `ok`/`partial` payloads for `2026-12-28`. The context module refuses any cutoff other than `2026-12-29`.

## Owned files

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/modules/researchTickerContext.js` | `b0bcfa63739fc1ae8a28c716dc685949658fdd0b499e71e589fcccc67296a19e` | 35574 |
| `tests/js/researchTickerContext.test.mjs` | `be74db0bad1e4fa6115cac11f00cafac3be809ae6d851f98fd1a5bf283cee255` | 24443 |
| `D:\TradingBot_cio_context_20261229\fixture.js` | `f7c85d07a21bc4b69d85b02a16b0634eeb5938da980449e0a3f2df006b890944` | 8432 |
| `D:\TradingBot_cio_context_20261229\diagnose_context.mjs` | `fae805e233e5452213fee21934a52c25057537c833216c184f2e9e65920d677e` | 16341 |
| `D:\TradingBot_cio_context_20261229\index.html` | `679ba3b11720375ed4343037bd08038728a6801551ad446a369f595d9036d1c5` | 2479 |
| `D:\TradingBot_cio_context_20261229\fixture.css` | `1bf93bfedb969e0f297fb42f960ebbf322144a9d0419f99a33de97416bb4d993` | 1715 |
| `D:\TradingBot_cio_context_20261229\qa_context\diagnose_report.json` | `fdbedafca90c502c0de240b09e187159c8fa0ac5d5841fe102591ea407dcf62d` | 214792 |
| `qa_context\1440_light.png` | `d9d795b3b0eced743bf53ab93ac740a05f1d2f69ce7499e9792f1675b186ea5b` | 73117 |
| `qa_context\1440_dark.png` | `09731de16e88c37c151b98babda99268d5a549163d2f3849ba50f13044ebd98c` | 73330 |
| `qa_context\390_light.png` | `7a2ba1621d8e4ba705889efbd487bd0de9723baaa80bf8826e1fdbe60956951b` | 38201 |
| `qa_context\390_dark.png` | `24edb4fb4266c41dca4d8127c21649a3738065fa361c18c06028a9555ddba663` | 37880 |

## Validation

From `schwab_skill/`:

- `node --test tests/js/researchTickerContext.test.mjs` — **17 passed**

Adversarial coverage added in this pass:

- no active destination
- unavailable / wrong schema / unauthorized / `qualification: true` / missing measured status
- stale company token after valuation
- stale valuation token after return
- injected `expectedTicker` / `expectedAsOf` override
- missing envelope, source, cutoff
- selected ticker/member absent from the rendered envelope
- actual AAPL/NVDA/CVX history, MSFT watchlist, AAPL/MSFT valuation envelopes, and actual `2026-12-28` watchlist/valuation payloads refused
- unauthorized or missing-row envelope with syntactically valid AAPL, then navigate and HTML disable
- unsupported `company-history` and `valuation` origins
- prior successful origin, then rejected begin, then recovery only after a verified origin

From `D:\TradingBot_cio_context_20261229`:

- `node diagnose_context.mjs qa_context` — 1440/390 light/dark, **0 defects**, fixture port `57384`

Measured fixture results:

- MSFT Company History showed unavailable / not yet verified. Status copy stayed unavailable. AAPL `114477` was absent.
- Watchlist membership stayed `NVDA` after carrying MSFT.
- Valuation workbook ticker and prefill ticker stayed blank.
- AAPL Company History showed `114477`.
- Watchlist NVDA → Valuation carried `NVDA` and cutoff `2026-12-29`.
- Escape returned focus to the AAPL screener control and cleared the destination.
- 390 width: client/scroll `390/390`, tap target `44`.
- 1440 width: client/scroll `1440/1440`.
- Light and dark themes both completed the same flow.

`validate_all` was not run. Preview was not mounted. Production was not deployed.

## Limitations

- The module is not wired into preview, research desk, or 8182.
- Latest-vintage filings and split-adjusted closes are not PIT or alpha.
- Company History coverage remains AAPL, NVDA, and CVX.
- Valuation actual envelopes omit a `qualification` field; the classifier still rejects `qualification: true` and any true promotion/PIT/order flag.
- Independent host mount still needs a later review.
- Company History and Valuation are not origins in this module.

## Required next action

Keep this module unmounted until a host integration review. Do not substitute AAPL. Do not auto-add watchlist names. Do not auto-prefill valuation.
