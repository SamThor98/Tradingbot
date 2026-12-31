# 96 — Historical tail-risk evidence from local compact bars

Date: 2026-12-29 Central. Status: **IMPLEMENTED LOCALLY / NOT WIRED / DESCRIPTIVE / NO PROMOTION / STRICT FINAL UI REVIEW READY**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. This pass backed up owned renderer files to `C:\Users\SAMTHO~1\AppData\Local\Temp\tail_risk_report96_ui_failclosed_backup_20261230T043343Z` before overwrite. No checkout, commit, stash, reset, or push. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted. No `.env` read, Schwab/OAuth/order/execution/scheduler call, paid API, plugin mode, ledger, phase-gate, scanner, scoring, backtest, exits, quality-gate, shared route, shared panel, or live preview edit. Compact cache was not reread. No network. Core adapter files were not edited.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Historic close-price tails are not VaR, not a forecast, not alpha, not risk capacity, and not order size.

## Owned files

Backend, unchanged this pass:

- `core/research_tail_risk_evidence.py` sha256 `f0b09e570616c180625d385c20c0d75601b3c5076c64e30cf63b65a09e11bdda`
- `tests/report96/__init__.py` sha256 `d1bccd73d0a8683bb7f12469f053aa5e0a62008930fe4567bc4dafa4063fb7f0`
- `tests/report96/test_tail_risk_evidence.py` sha256 `c6df256b8f3ece702c465567fac778a31f35709eaaa99234f0f678bbb581a0fc`
- `tests/report96/fixtures/five_name_payload.json` sha256 `26c8cdb26c6e6cb4933bcd2af78a1f940e8620d1989d494857056832bf39110e`

Standalone renderer, unmounted:

- `webapp/static/modules/researchTailRiskEvidence.js` sha256 `e8e0208b07d4f67b66e6c954778a722c109bb161a0065aa4c7560f125df0019b`
- `webapp/static/researchTailRiskEvidence.css` sha256 `b1aa673d34db90ceac253159a023ca6bf321c4aa342cc2b79c3cdaa18044d81d`
- `tests/report96/researchTailRiskEvidence.test.mjs` sha256 `8d78baa8494d3bb6a338e831ba345ab9cf04faff7f6f94475cd398f3a5d31a97`
- `tests/report96/render_offline_fixture.mjs` sha256 `9204f0291ac3f97925a22c9c7adc261a23028b311de31d8bfdee33665cbfed22`
- `tests/report96/offline/five_name_light.html` sha256 `2563b248b6b26097905bfd0c819ad7638e3fe3e5b53b6bc3643fc25208247cc2`
- `tests/report96/offline/five_name_dark.html` sha256 `d215792cfeeed4b7e39e027343128715cf48b195e83901b9c1c32d6a1c6b6ee7`

This report is rewritten after those hashes were taken. Routes, panels, `index.html`, scanner, scoring, backtest, exits, gates, config, modes, ledgers, `.env`, holdings, and Schwab/order paths were not edited. Wiring waits for independent UI review. Root will assign a route after the relationship backend finishes.

## Contract

```text
assemble_tail_risk_evidence(tickers=None, as_of, scope, audience="tenant", windows=None)
research_tail_risk_evidence_contract()
parse_iso_as_of(value)  # exact YYYY-MM-DD only
tail_risk_renderer_view(payload)
researchTailRiskEvidenceHtml(payload, { theme })
```

Default audience is `tenant` and fail-closes with `tenant_local_reads_forbidden` and no file reads. Operator callers must inject an absolute `compact_dir`. Extra scope keys, relative paths, `..`, forbidden tokens, and reparse/symlink roots fail closed. Allowlist is `AAPL`, `NVDA`, `CVX`, `CAT`, `WMT`, plus `SPY` as the session calendar and benchmark only. Alias guessing is off. Unsupported `as_of` other than `2026-12-29` is rejected before disk.

Trusted production scope ignores any `price_basis.json` sidecar and grants overnight/low basis only from pinned `README.md` plus `build_summary.json`. Injected non-trusted test roots may still use an explicit sidecar.

Identity for the fixed five uses the pinned CIK map and requires reviewed CIK, strong `symbol+name` or `name_exact` mapping, `active_now=True`, and `delisted=False`. SPY uses a separate benchmark session-calendar basis and is not given an issuer CIK. The universe is not expanded.

Declared retrospective windows, as-of `2026-12-29`:

| Window | Label | Closes | Adjacent returns | Min pairs | Min coverage |
|---|---|---:|---:|---:|---:|
| `full_matched` | all matched SPY closes / adjacent returns | 4020 | 4019 | 252 | 0.98 |
| `sessions_252` | 252 closes / 251 adjacent returns | 252 | 251 | 200 | 0.98 |
| `sessions_60` | 60 closes / 59 adjacent returns | 60 | 59 | 50 | 0.98 |

Fixed calendar: start `2010-12-31`, end `2026-12-29`, holes `2011-08-02` and `2012-02-08`. `sessions_252` is `2025-12-29`..`2026-12-29`. `sessions_60` is `2026-10-05`..`2026-12-29`.

Rules now enforced:

- Exact as-of `2026-12-29`. Invalid, datetime, or other calendar cutoffs are rejected before disk.
- Matched consecutive SPY sessions only. Missing bars are not filled.
- Calendar holes come from the fixed vetted five-name universe. Live holes: `2011-08-02` and `2012-02-08`.
- Flagged or identity-rejected names are excluded before tail inference. A flagged SPY fails the whole payload.
- Trusted compact reads pin reviewed hashes for README, `build_summary.json`, flagged file, CIK map, five study series, and SPY.
- Overnight and downside-low each have their own sample and coverage floors.
- Tail means use `floor(0.05 * n)` worst order statistics and are labeled `worst k of n`. `sessions_60` is `worst 2 of 59`. `sessions_252` is `worst 12 of 251`.
- Max drawdown is the longest continuous matched segment, labeled `longest_contiguous_segment`.
- Historic close-price tails are labeled as such. `forward_var` stays false.

## Overnight basis verification

Trusted compact `README.md` sha256 `0d572187ccce545c74ce456843af5f261403c48e27a4f1e52c4dc06b45a8be4a` (1438 bytes) and `build_summary.json` sha256 `7c0b40a3f63b1b5c0907a4d99690af0bbe2d3885ad5c6946583b0232baef0c7d` (7293 bytes) remain the exclusive trusted basis sources. Live smoke set `overnight_usable: true`, `hashes_pinned: true`, and `verified_from: pinned_readme_and_build_summary`. A copied trusted tree with a later unpinned sidecar claiming raw unadjusted OHLC still ignored the sidecar and kept overnight usable from the pinned metadata.

## Identity receipts

| Ticker | Reviewed CIK | How | Active | Delisted |
|---|---|---|---|---|
| AAPL | `0000320193` | symbol+name | True | False |
| NVDA | `0001045810` | symbol+name | True | False |
| CVX | `0000093410` | symbol+name | True | False |
| CAT | `0000018230` | symbol+name | True | False |
| WMT | `0000104169` | symbol+name | True | False |
| SPY | n/a | benchmark session calendar | n/a | n/a |

`cik_map.csv` sha256 `737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953` (246697 bytes).

## Source receipts, as-of 2026-12-29

| Source | Relpath | SHA-256 | Bytes | Last session |
|---|---|---|---:|---|
| SPY | `eod_extra/SPY.parquet` | `f3cdcf26655d606bbe4dd1c5e1c9834e861f95d4cd2de9227e16e429d02efd94` | 184996 | 2026-12-29 |
| AAPL | `eod/AAPL.parquet` | `314922553aa73c3bc084f4342b89ba8724b08ff634d6d092586c791b1c527f93` | 248554 | 2026-12-29 |
| NVDA | `eod/NVDA.parquet` | `8b2f2c10db9651d4e7f20621cb6bd7ed7f2bf825d9e472180572d2cd2291d4d7` | 231807 | 2026-12-29 |
| CVX | `eod/CVX.parquet` | `e1a734e06668c323ec7d6ad64752633d630a955d846b8966743df37e77c40cb7` | 174602 | 2026-12-29 |
| CAT | `eod/CAT.parquet` | `c9ccbb878df2b90307e639df36fff903357505de39c18540d0e07c5a346ceaa8` | 188439 | 2026-12-29 |
| WMT | `eod/WMT.parquet` | `c853356e138cb868644aa8ec2a33c897f314da5ee0ce1a56506afa3e3159c01f` | 231606 | 2026-12-29 |
| flagged | `price_jump_flagged.txt` | `f743bdee9a8f4ac13b4775e98e2ca621779a9f9ebfc43e47776337655eb200b9` | 277 | n/a |
| identity | `cik_map.csv` | `737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953` | 246697 | n/a |
| README | `README.md` | `0d572187ccce545c74ce456843af5f261403c48e27a4f1e52c4dc06b45a8be4a` | 1438 | n/a |
| build summary | `build_summary.json` | `7c0b40a3f63b1b5c0907a4d99690af0bbe2d3885ad5c6946583b0232baef0c7d` | 7293 | n/a |

Live five-name tail values are unchanged from the approved core measurement. Payload status remains `partial` because `full_matched` excludes the two SPY calendar holes and the 2010-12-31 SPY session that the equities do not share. Equity `full_matched` n=4016. `sessions_60` AAPL worst close-to-close `-3.0772`, worst 2 of 59 mean `-2.4907`. NVDA 60-session max drawdown remains `-50.1848`.

## Renderer

The standalone renderer validates operator audience, `authorized === true`, allowed statuses, false claim flags, `price_only === true`, top-level `abspath_omitted === true`, pinned README/build_summary basis, exact flagged hash `f743bdee9a8f4ac13b4775e98e2ca621779a9f9ebfc43e47776337655eb200b9`, reviewed hashes/relpaths/dates, unique five rows plus SPY, and cutoff `2026-12-29`.

`validateWindow` does not trust payload `min_pairs` or `min_coverage`. Floors, declared closes/adjacent slots, dates, and hole spans are the fixed contract above. Observed n is an integer in `0..declared adjacent slots`. Coverage is in `0..1` and must match the window denominators. Shock counts are integers in `0..n`. Drawdown requires `longest_contiguous_segment`, a nonpositive percent no worse than `-100`, and segment dates inside the window. Unavailable, invalid, or rejected statuses never display measured rows. No numeric coercion.

The table renders downside worst low versus tail mean, relative tail with actual n, shock counts, relative shock pp, separate n/coverage and sample floors, longest continuous matched-segment dates/count, and source provenance. The section clips overflow; the table scrolls inside a focusable region with visible focus. Light/dark themes use `data-rtr-theme`. Offline fixtures were checked at 390 and 1440. Actual rendered values remain AAPL 60-session worst 2 of 59 mean `-2.4907`, AAPL full-matched drawdown `-44.3769`, and NVDA 60-session drawdown `-50.1848`.

## Commands

From `schwab_skill/`:

- `node --test tests/report96/researchTailRiskEvidence.test.mjs` — **4 passed**
- `node tests/report96/render_offline_fixture.mjs` — wrote light/dark offline fixtures
- Offline fixture QA at `http://127.0.0.1:8916/five_name_light.html` and `five_name_dark.html`, viewports 390 and 1440

Covered cases include fake floors, forged window counts, coverage math, shock bounds, out-of-window segments, closed statuses, malformed authorization/hashes, and actual five-name mobile/desktop offline renders.

## Limitations

- Compact OHLC is split-adjusted price, not certified dividend total return.
- SPY is the local session calendar, not an independently certified exchange calendar.
- Floor-order-statistic tail means, shock counts, and drawdowns are retrospective sample descriptions. They are not a forecast, VaR, capacity limit, or order size.
- The standalone renderer is unmounted. Independent UI review is still pending. Root later integrates only after that review.

## Required next action

Keep this adapter and renderer unwired until independent UI review passes. Do not treat these historic close-price tails as VaR, a forecast, trading capacity, or a recommendation. Plugin LIVE stays `regime_v2_only`.
