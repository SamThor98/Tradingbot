# Exact delta versus sealed calendar UI `0202C34B…` / 4205

Parent sibling left unchanged: `D:/TradingBot_cio_earnings_calendar_ui_20261230`.

## Classifier

`researchEarningsCalendar.js` now fail-closes unless:

- `ok`/`partial` rows have Gregorian `as_of`, canonical `Z` `capture_at`, and 64-hex `ledger_sha256`
- impossible dates such as `2027-02-30` are rejected
- noncanonical or invalid ISO timestamps are rejected
- receipts after `now` or after `capture_at` are rejected
- counts are present integers and partition as `total = verified + provisional + malformed`
- `receipt_verified <= total_snapshots`
- `rows.length === upcoming_unique <= receipt_verified`
- `ticker + fiscal_period` identities are unique
- `total_snapshots=0` / `receipt_verified=1` is rejected
- null clocks with a 2099 receipt are rejected

`receipt_verified` is no longer required to equal `rows.length`. Historical snapshot totals stay distinct from unique upcoming rows.

## Keyboard / nav

- `preview.js` keeps the previous tab at `tabIndex=0` while the non-tab panel is open
- Escape and Return restore previous tab, URL, and invoker focus
- Brief button gained `data-ob-focus="earnings-calendar"` so Brief remount restores that control
- `researchOperatorNavigation.js` documents Escape return from the calendar panel

## Fixtures / tests

- Representative fixture lists 3 unique upcoming rows with historical verified total 4
- Contract tests cover Gregorian dates, clocks, SHA, partition, duplicates, and the total0/verified1 and null-clock/2099 cases
- New `test_earnings_calendar_nav.mjs` covers Brief, command palette, Foundations, Escape, Return, focus, and URL
