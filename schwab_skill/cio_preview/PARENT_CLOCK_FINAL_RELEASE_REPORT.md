# Source session clock final — HOLD fix plus approved dark chip CSS

Date: 2026-12-30. Status: **STAGED ONLY**. Independent review required before any swap.

Sibling: `D:/TradingBot_cio_source_session_clock_final_20261230`.

Parent staged candidate `D:/TradingBot_cio_source_session_clock_20261230` was read only. Its `RELEASE_REPORT.md` remains `f4fc6574ca84a6297be35727c567eebc09d2accf6aa88bfb540d43a9b6bc630d` / 4867. Rollback target remains current mobile final `D:/TradingBot_cio_operator_brief_mobile_final_20261230` `RELEASE_REPORT.md` `f4790e3fa9101771edff55f98d59ca1cfaf85a5668514c4dcac7c8c7b4bfb636` / 4568. No live 8182/8183/8000. No repo, `.env`, broker, orders, scanner, scoring, exits, gates, ledger, plugin, git, provider, or spend changes.

## HOLD

Independent review found the staged clock trusted calendar JSON receipt hashes, re-read the calendar per row, accepted naive datetimes, rejected bars before preserving missing/unavailable/unchecked, upgraded unknown completeness to OK, and used compact-benchmark aggregate `last_bar` that could mask an older SPY/QQQ/IWM last date.

## Fix

Calendar JSON SHA `7c274411714d4e448908d3200e4d0ccf429eb27946003166accf4f96bbebe9de` / 1977 and the exact three receipt names/hashes/sizes are pinned in `nyse_session_clock.py`. Schema, range, 16:00/13:00 closes, holidays, and early closes are validated against those pins. Tampered calendar bytes, altered receipts, or matching altered calendar+receipts fail closed to unverified. One immutable calendar is loaded per request. Naive datetimes are rejected. Missing/unavailable/unchecked keep original status before bar rejection. Unknown or non-integer counts cannot become OK. Compact benchmarks inspect SPY, QQQ, and IWM last dates, not the aggregate max. Original partial provenance is kept on `original_reason`. Malformed exact-date strings fail closed.

Approved dark chip CSS from `D:/TradingBot_cio_screener_chip_fix_20261230` was merged as CSS only: report `6d608bc8a424476c0e8eb7cdb615d7093637fcc0ff35206287ad37db652f1260` / 5088, `preview.css` `27d1fb3f22b90965351e2b032ace36e135d9a38fe1b534c73d52c8678d79008f` / 26137. `preview.js` and `index.html` remain mobile-final pins.

## Current pre-close evidence

Live sibling source coverage before the 16:00 ET close: expected session **2026-12-29**, counts **stale 5 / partial 9 / ok 2** of 16 after strict checks. Compact remains partial (14 export missing, 1 stale active). Driver remains partial (22/28). Compact benchmarks remain coverage-only OK. Promotion stays false.

## Tests

`python -m pytest -q test_nyse_session_clock.py test_source_session_coverage.py test_session_clock_hold.py test_preview.py` → **29 passed**.

HOLD probes: altered calendar, altered receipt, matching altered calendar+receipts, missing/unavailable/unchecked rows, null counts, mixed benchmark last dates, malformed dates, naive time, outside range.

19 non-coverage routes match the staged parent candidate after dropping `elapsed_ms` / `elapsed_sec` / `audited_at`.

## UI

Ephemeral loopback, not 8182/8183/8000. Brief and Sources at 390/1440 light/dark show expected session 2026-12-29, stale 5 / partial 9 / ok 2, and coverage-only wording. Screener dark badges remain `rgb(239,234,224)` on `rgb(34,40,36)`.

## Rollback

Exact rollback is current mobile final `f4790e3fa9101771edff55f98d59ca1cfaf85a5668514c4dcac7c8c7b4bfb636` / 4568 with `preview.css` `ddd9114ca2ef390ed2d7e7395be5fda298b0835bb16c9c584628cee4db545ff1` / 25657.

## Ledger / gate (quoted from disk)

- `signal_edge_ledger.json` SHA `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` SHA `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`, `control_legacy` PF mean **1.089** / worst era **0.903**

## Next

Independent review of this sibling. No swap.
