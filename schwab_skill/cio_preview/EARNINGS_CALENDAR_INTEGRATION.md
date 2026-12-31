# Earnings calendar UI integration

Version: `cio_earnings_calendar_ui_v2`

Sibling: `D:/TradingBot_cio_earnings_calendar_ui_final_20261230`

Parent sealed calendar UI: `D:/TradingBot_cio_earnings_calendar_ui_20261230`
`RELEASE_REPORT.md` `0202c34bb8e4bc8e2014e318f99b4e3d3b2e1a2268cde88c7b97b565de770ec7` / 4205

This sibling does not implement `/api/research-desk/earnings-calendar`. The backend worker owns that endpoint. Until it lands, the staged panel fails closed to Unknown.

Do not copy these files into `D:/TradingBot_cio_earnings_calendar_combined_20261230` from this report. The merge worker owns that sibling.

## Mount decision

The existing rail already has 11 tabs. This sibling does **not** add a 12th tab. The dedicated panel is reachable from:

- Brief: `Earnings Calendar` button (`data-ob-earnings-calendar`, `data-ob-focus="earnings-calendar"`)
- Command palette: `Open Earnings Calendar` (`Ctrl+K`)
- Foundations: `Open Earnings Calendar`
- Operator nav action: `Earnings Calendar`

`OPERATOR_NAV_TABS` stays the original 11 names. `?tab=` still rejects unknown tabs. Opening the panel does not write `earnings-calendar` into the URL.

## Keyboard return

The panel is not a tab. While it is open:

- The previous tab stays `aria-selected` and keeps `tabIndex=0`. Other tabs keep the normal roving `tabIndex=-1`. The host does not set every tab button to `-1`.
- `Escape` closes the panel, restores the previous tab, URL, and invoker focus.
- `Return to previous section` does the same.
- Palette overlay Escape still closes the palette first.

## Files to copy on merge

New:

- `researchEarningsCalendar.js`
- `researchEarningsCalendar.css`

Staged host deltas in this sibling only:

- `index.html` — CSS link, nav button, Foundations button, `#researchEarningsCalendarSection`
- `preview.js` — import, allowlisted GET path, open/load/filter, Escape/return, focus and URL restore
- `operatorBrief.js` — Brief button, `data-ob-focus`, and `cio_earnings_calendar_open` event
- `researchOperatorNavigation.js` — palette command `Open Earnings Calendar`
- `preview_app.py` — static allowlist for the new JS/CSS only

Do not copy fixture JSON into serving evidence. Fixtures are synthetic and live only under `fixtures/earnings_calendar/`.

## Host contract

```js
import {
  bindEarningsCalendar,
  createEarningsCalendarSession,
} from "/researchEarningsCalendar.js";
```

Load `/researchEarningsCalendar.css`.

Expected GET payload:

```json
{
  "read_only": true,
  "research_only": true,
  "promotion": false,
  "qualification": false,
  "status": "ok|partial|unavailable|invalid",
  "as_of": "YYYY-MM-DD|null",
  "capture_at": "ISO-8601 Z|null",
  "ledger_sha256": "64-hex|null",
  "counts": {
    "total_snapshots": "int|null",
    "receipt_verified": "int|null",
    "provisional": "int|null",
    "malformed": "int|null",
    "upcoming_unique": "int|null",
    "events": "int|null"
  },
  "rows": [
    {
      "ticker": "string",
      "fiscal_period": "string",
      "earnings_date": "YYYY-MM-DD",
      "vendor_hour": "string|null",
      "estimate_eps": "number|null",
      "estimate_revenue": "number|null",
      "receipt_at": "ISO-8601 Z",
      "receipt_verified": true,
      "eps_basis": "string",
      "calendar_date_only": true
    }
  ],
  "reason": "string|null"
}
```

`ApiResponse` wrappers are accepted.

Classifier rules for `ok`/`partial`:

- Dates must be real Gregorian `YYYY-MM-DD`. `2027-02-30` fails closed.
- Timestamps must be canonical UTC with `Z`. Offsets fail closed.
- Rows require valid `as_of`, `capture_at`, and 64-hex `ledger_sha256`.
- Counts must be non-null integers. `total_snapshots = receipt_verified + provisional + malformed`.
- `receipt_verified <= total_snapshots`.
- `rows.length === upcoming_unique <= receipt_verified`.
- `receipt_verified` is the historical stored verified total and may exceed the unique upcoming row count.
- Duplicate `ticker + fiscal_period` identities fail closed.
- Receipts after `now` or after `capture_at` fail closed.
- `total_snapshots=0` with `receipt_verified=1` fails closed.
- Null clocks with a 2099 receipt fail closed.

Invalid, missing, unverified, or future receipts fail closed. Provisional counts stay aggregate. Rows are receipt-verified unique upcoming identities only.

## Local fixture harness

Open `earnings_calendar_harness.html` only through the isolated test server in `test_earnings_calendar_ui.mjs`. Do not bind 8182/8183/8000.

```text
node test_earnings_calendar_contract.mjs
node test_earnings_calendar_nav.mjs
node test_earnings_calendar_ui.mjs
python check_earnings_calendar_contrast.py
```
