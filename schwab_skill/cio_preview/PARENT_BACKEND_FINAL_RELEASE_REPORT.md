# Earnings calendar backend final — remaining receipt and event HOLD

Date: 2026-12-30. Status: **STAGED ONLY**. Independent acceptance required before any swap.

Sibling: `D:/TradingBot_cio_earnings_calendar_backend_final_20261230`.

Base combined sibling `D:/TradingBot_cio_earnings_calendar_combined_20261230` was read only. Its `RELEASE_REPORT.md` remains `8431d8a0667abda048dfb16d333c700b97c382e225005b08daf70e3471d1e20c` / 6015. Manifest remains `634e42f5f78892983da90e9280969257d981b65406ab662925996113063a9bdd` / 10479.

Rollback is current final count serving `D:/TradingBot_cio_evidence_clock_combined_final_20261230` `RELEASE_REPORT.md` `6317f51b517117de0ec614cafbc87c3b7f0c12f10cb1f0dc7bb0be596b2de281` / 4752, manifest `ed1027597c4de88b8d6a800e3c4c49a8a7c6f845f5f5237e98a9ad2adc284b38` / 8039.

No live 8182/8183/8000. No repo, serving, `.env`, Schwab, provider, capture, orders, scheduler, git, or spend. UI runtime bytes are unchanged.

## HOLD

Remaining independent backend HOLD, this sibling only:

- verified receipts require explicit `epsActual` key present and null
- verified `source` is exactly `finnhub_calendar_earnings`
- verified `eps_basis` is exactly `finnhub_calendar_non_gaap`
- explicit `revenueEstimate` key with finite number/null parity; bool prohibited
- top-level prereg lock <= created <= updated <= now, including empty ledgers
- naive injected `now` is rejected
- announced exclusion uses durable `eligible_event` rows with `fixture=False` and receipt hash validation
- absent, fixture, or malformed events fail closed and do not produce a measured event count
- unused `KNOWN_CUTOFF` removed

HOLD-fixed adapter `7c70adb9989bce8c56a6e9520eac748c6424a6e02d931373008a31332b4a9f1a` / 20625.

## Actual routes

Direct ASGI, no live ports:

- Source coverage: expected session **2026-12-29**, stale **5** / partial **9** / ok **2**.
- Prospective: **136** / **80** / **56** / **0** events.
- Earnings calendar: **136** / **80** / **56** / upcoming unique **80** / events **0**. Ledger SHA `79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780`.
- 26-route differential versus the combined sibling: no mismatches after volatile exclusions.

## Tests

`python test_earnings_calendar.py`: PASS, including rehashed omissions, wrong basis, wrong source, empty-ledger chronology, naive now, and fixture/absent event cases.

`python verify_backend_final.py`: PASS. 26 endpoints. Unchanged UI/runtime hashes. Memo pins exact.

## Pins

| File | SHA-256 | Bytes |
|---|---|---|
| `earnings_calendar.py` | `7c70adb9989bce8c56a6e9520eac748c6424a6e02d931373008a31332b4a9f1a` | 20625 |
| `test_earnings_calendar.py` | `657fd818ad00fa22071c97cda67a3eaaa4d834e51bad00b198d4786bb1ee028c` | 19997 |
| `MERGE_PATCH.diff` | `aea1dc8fe4edde7f4167d60c8366715cfa931a9a8e0de008a0ba91738096d5c8` | 15972 |
| verify | `b818a611766f526bd168bbbb0a202ad8d63238ed263da59bb246b998edc0192e` | 793 |
| `preview_app.py` unchanged | `be8cf1177bdea50eac579e55c6c62d1728db9a93d966e46c054f3168862e25cb` | 32823 |
| `researchEarningsCalendar.js` unchanged | `38041bf5c86929bf1358e11930af9b0087ef5f9efc62c3ef138bd78cdaf3c345` | 21490 |

## Ledger / gate (quoted from disk)

- Prospective evidence ledger SHA `79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780`
- `signal_edge_ledger.json` SHA `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` SHA `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`, `control_legacy` PF mean **1.089** / worst era **0.903**

## Next

Independent review of this staged sibling. No swap.
