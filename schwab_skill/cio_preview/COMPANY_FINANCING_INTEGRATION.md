# Company financing eight integration

Version: `cio_company_financing_ui_v2`

Sibling: `D:/TradingBot_cio_financing_eight_20261230`

Parents, read only:

- First combined `D:/TradingBot_cio_financing_combined_20261230` `RELEASE_REPORT.md` `c08b642caa31bb373a8c991c98e2aba551255089aad3aa18e3197b54bfd02e2c` / 5995, manifest `6d681d9071b79a1526c17325ffbf477d5da0b14d3169b2bd30be26fd4a28ab1f` / 3365
- Approved eight backend `D:/TradingBot_cio_financing_semicap_20261230` `RELEASE_REPORT.md` `5769f82775b496b20883d9ed92a22c36cb17e7a4614415682ba3af029d9c32a1` / 7122, manifest `b1ca7577f1228927433279d903ba5b232b79b92b291f11f5ddb06459f4b836e9` / 5834
- Rollback nav-final `D:/TradingBot_cio_calendar_driver_nav_final_20261230` `RELEASE_REPORT.md` `edd5e1a59c40f2dd44162820260c6cf98d8abc7dfde72de1e52f35c1527220b1` / 3444, manifest `4083bbdfc383ceccb8382a44c446fe4530e93ed9ee337fe9c0279d3c8f413b37` / 5745

This sibling copies the first combined host, overlays the approved eight-name adapter, and closes the source-validation HOLD. Independent acceptance is required before any swap. The first three-name combined stage remains HOLD.

## Merge

Keep combined `preview_app.py` route and static allowlist. Overlay exact approved `company_financing.py`, `company_financing_route.py`, and `test_company_financing.py`. Extend the UI allowlist and source-pin map to AMAT, LRCX, KLAC, ACMR, and AEHR only.

The rail stays 11 tabs. Financing remains a non-tab panel. Company History opens financing for the selected reviewed ticker.

## UI contract

The panel accepts actual `research_company_financing_v1` payloads:

- `pit_eligible` false, research-only, promotion and qualification false
- fixed `as_of` `2026-12-29`
- exact reviewed source pins, CIK, and member for all eight names
- untrusted synthetic reason, member, or CIK rejected
- exact backend concept maps per base metric
- `YYYYQn` or exact `YYYYFY`
- newest-first backend rows sorted by unique `period_end`; latest is the max date
- canonical accession and clocks; `period_end <= filed` and `period_end <= accepted_at`
- USD finite receipts
- debt identity matching the approved backend, including AMAT current+noncurrent+STB and KLAC `LongTermDebt` only
- signed net debt = debt − cash; D/E only when equity > 0; FCF = OCF − source-positive capex
- no fabricated derived receipts
- FY cash-flow stays null

LRCX and AEHR latest debt stay Unknown. ACMR latest signed net debt is **-541791000**, displayed as net cash **541.791 USD m**.

## Tests

Actual ASGI dumps for eight names, adversarial synthetic reason/member/CIK, invented cash concept, and 2020 clocks on a 2026 period, fixture UI 390/768/1440 both themes, actual host and viewport checks, and nav restore after focus wait.
