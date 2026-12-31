# Company financing eight conflict map

Date: 2026-12-30. Status: **STAGED ONLY**. No activation.

First combined parent, review pending and HOLD not released: `D:/TradingBot_cio_financing_combined_20261230` `RELEASE_REPORT.md` `c08b642caa31bb373a8c991c98e2aba551255089aad3aa18e3197b54bfd02e2c` / 5995, manifest `6d681d9071b79a1526c17325ffbf477d5da0b14d3169b2bd30be26fd4a28ab1f` / 3365.

Approved eight backend: `D:/TradingBot_cio_financing_semicap_20261230` `RELEASE_REPORT.md` `5769f82775b496b20883d9ed92a22c36cb17e7a4614415682ba3af029d9c32a1` / 7122, manifest `b1ca7577f1228927433279d903ba5b232b79b92b291f11f5ddb06459f4b836e9` / 5834.

Rollback: nav-final `D:/TradingBot_cio_calendar_driver_nav_final_20261230` `RELEASE_REPORT.md` `edd5e1a59c40f2dd44162820260c6cf98d8abc7dfde72de1e52f35c1527220b1` / 3444, manifest `4083bbdfc383ceccb8382a44c446fe4530e93ed9ee337fe9c0279d3c8f413b37` / 5745.

Parents were read only.

## Overlap

| File | Combined | Semicap backend | Eight |
|---|---|---|---|
| `preview_app.py` | financing route plus static | nav-final, no financing UI | combined host unchanged |
| `preview.js` | financing host, 3 names | nav-final | combined host; financing blurb names eight reviewed tickers |
| `company_financing.py` | original 3 | approved 8 | exact approved 8 |
| `test_company_financing.py` | original 3 | approved 8 | exact approved 8 |
| `researchCompanyFinancing.js` | 3 names; synthetic pin bypass | none | 8 names; exact pins; no synthetic bypass |

## HOLD closed in this sibling

Production classifier always requires exact reviewed source pins, CIK, and member. Untrusted `reason`, `SYNTHETIC_` members, and CIK `0000000000` reject. Receipts must use the backend concept maps. `period_end` must be `<= filed` and `<= accepted_at` on the row and receipts. Fixtures use the reviewed pinned envelope. Actual mutated probes run on all eight dumps.
