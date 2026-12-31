# Calendar driver final — staged combined release candidate

Date: 2026-12-30. Status: **STAGED ONLY**. Independent acceptance required before any swap.

Sibling: `D:/TradingBot_cio_calendar_driver_final_20261230`.

Base backend final `D:/TradingBot_cio_earnings_calendar_backend_final_20261230` was read only. Its `RELEASE_REPORT.md` remains `7ad004dcab10a9f991fdfa4a676579cfa24aa91fe2c5cd23017e02875bda5973` / 3644. Manifest remains `4039d8c9b9c3fdfe53aa6c233bd9d8b173d754b26bc9197be53d07406cc7b550` / 5228.

Approved calendar UI final `D:/TradingBot_cio_earnings_calendar_ui_final_20261230` remains `c1abb60660b083925d360e412ec39cd9b2c35a4e0152b4a9a9238f470206e711` / 6276, manifest `404f38d73336a6d3adb9a3046642419a2b78c9605b6ec45fbb7a4ff13f37d7af` / 4089.

Approved driver gap stage `D:/TradingBot_cio_driver_coverage_expansion_20261230` remains `044e6018d7d8f4765bc401e8ae144d51a40df8aa38cb3b6667a575c7076c1fa0` / 4755, manifest `9146c276cd536c88097e18514f29b6bb846690ab54366f6bdd2753bf84314b7c` / 3738.

Rollback is current final count serving `D:/TradingBot_cio_evidence_clock_combined_final_20261230` `RELEASE_REPORT.md` `6317f51b517117de0ec614cafbc87c3b7f0c12f10cb1f0dc7bb0be596b2de281` / 4752, manifest `ed1027597c4de88b8d6a800e3c4c49a8a7c6f845f5f5237e98a9ad2adc284b38` / 8039.

No live 8182/8183/8000. No repo, serving, `.env`, Schwab, provider, capture, orders, scheduler, git, or spend.

## Merge

Exact UI final `preview.js` and `researchOperatorNavigation.js`. Count-final Brief labels kept, plus `data-ob-focus="earnings-calendar"`. Driver GET overlay and preview-root `driverStudies.js` allowlist. Calendar route preserved.

Combined-candidate labels:

- driver matrix is latest inventory cutoff **2026-12-29**, current descriptive only, not historical PIT, not study-as-of
- missing allowlist counts stay Unknown when absent
- inaccessible stores are distinct from absent files
- upcoming-only calendar has no “Show stored dates before as-of” option

Backend HOLD: `_event_receipt_ok` requires a hash-verified normalized vendor row whose `symbol` equals ticker, `year`/`quarter` equal `fiscal_period`, and finite non-null `epsActual` equals event `actual_eps`. Bool is prohibited. Empty, wrong ticker, wrong period, or wrong actual fail closed even when rehashed. `fixture=False` remains required.

## Actual routes

Direct ASGI, no live ports:

- Source coverage: expected session **2026-12-29**, stale **5** / partial **9** / ok **2**.
- Prospective: **136** / **80** / **56** / **0** events.
- Earnings calendar: **136** / **80** / **56** / upcoming unique **80** / events **0**. Ledger SHA `79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780`. Actual **80** rows.
- Driver coverage: **22/28**. Missing **USO, GLD, SLV, TLT, HYG, UUP**. `filled_from_new_source` **0**. No invented bars.
- Historical distinct receipts, not substitutes: FRED `DCOILWTICO` last obs **2026-12-22** sha `1b4db0c0625f92c0de1962c032c6eb731e10eaf769d8448a936f136dbb9c77ff`; `DGS10` last obs **2026-12-28** sha `015e86dde480d11c47e969556da4707e626f0f81b47e75a96b80008bc17b6531`; `DTWEXBGS` last obs **2026-12-24** sha `ad8ee2432a4d5b1c81def1b571d2d7707114e5469ac6ec082214f98d9067fff1`.
- 26-route differential versus backend final: no mismatches on unchanged routes or calendar. Driver studies now include the measured gap matrix.

## Tests

`python test_earnings_calendar.py`: PASS, including rehashed empty/wrong ticker/period/actual event receipts.

`python verify_calendar_driver_final.py`: PASS. 26 endpoints. Semicap AMAT/LRCX/KLAC/ACMR/AEHR. Memo CAT/WMT/AVGO exact.

`node test_calendar_driver_final_smoke.mjs`: PASS 6. Ephemeral loopback. Actual 80 calendar rows, filters, keyboard Escape/return focus and URL, Brief/command/Foundations, 11 tabs, driver 22/28 six gaps, 390/768/1440 both themes, no overflow. Dark Research-only chip `rgb(92, 61, 12)`.

## Pins

| File | SHA-256 | Bytes |
|---|---|---|
| `earnings_calendar.py` | `f20ef237f175542785a5180981247cde5a0a5a61fbb97935b3d172ad12310591` | 21526 |
| `test_earnings_calendar.py` | `22e6294f9e85653bb2ddcf425b243a1cc2b78fd1ad6dd1ed5297d6abfdea5604` | 21855 |
| `preview_app.py` | `d1915e5f992b1f74f0bc86a3fe1b7baafd7015ae4b4015ab83144c36b169b9dd` | 33319 |
| `preview.js` | `3566ef9e9c0e2ea2ee090e86ebafb2bd0c5587eb65bf26f1a9f18e086b8330f3` | 145497 |
| `preview.css` | `357fd7ac58a54688643c80ec032fb70046b8d07e7356ce2a0ba87ebcc7b11ec5` | 26567 |
| `operatorBrief.js` | `6b9f44d0a96f1aef33917738ad877370bf1b7a98345129f2253b98b97d140391` | 40090 |
| `researchEarningsCalendar.js` | `46cb48f1379212bd7bd86b281ff137164f91d06d6abb5df977428d899641cdc6` | 23776 |
| `driverStudies.js` | `61b7c7ec2ec5d34a4ef9ebb7a0cb19774e75d7dba90b7e49893653284d9ab68a` | 60264 |
| `driver_coverage_gaps.py` | `d79d67fae13238a0d94174d3a5c4ee3378af4a68a4597e02a04acc730a0751c7` | 11298 |
| `MERGE_PATCH.diff` | `edfe93b7ce7f951ebb02d57c60bc2b703d395b89ef7b9da9cfdade4ab862ef30` | 102259 |
| verify | `ad79339b431cc06ec37652cd47e7497fc232eecf113f8625e186b1b3d6052485` | 555 |
| smoke | `6f200883974f1e4ac77d49bf234d90475b875043f60235741e46673c4e21ed13` | 16012 |
| `PARENT_CONFLICT_MAP.md` | `bd5b028033054b4837a65f6845b09277895ee68bef6927814cebde0c19380fb1` | 2834 |
| `index.html` unchanged | `78cae85e6616434743d0a77cbdebeee94ab6794f33a5df8f57318043dae0ff8c` | 19898 |
| `researchSourceCoverage.js` unchanged | `b533296c1730db1147dd0fbf3de440eab258d96a385141ff37eef548f5224aad` | 22477 |

## Ledger / gate (quoted from disk)

- Prospective evidence ledger SHA `79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780`
- `signal_edge_ledger.json` SHA `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` SHA `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`, `control_legacy` PF mean **1.089** / worst era **0.903**

## Next

Independent review of this staged sibling. No swap.
