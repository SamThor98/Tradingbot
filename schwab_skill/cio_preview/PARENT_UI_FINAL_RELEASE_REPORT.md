# Earnings calendar UI HOLD correction — isolated CIO Brain panel

Date: 2026-12-30. Status: **STAGED ONLY**. Independent review required before any swap.

Sibling: `D:/TradingBot_cio_earnings_calendar_ui_final_20261230`.

Parent sealed calendar UI `D:/TradingBot_cio_earnings_calendar_ui_20261230` was read only. Its `RELEASE_REPORT.md` remains `0202c34bb8e4bc8e2014e318f99b4e3d3b2e1a2268cde88c7b97b565de770ec7` / 4205. Source clock parent remains `eb8b1d84eb34487588d11b48fd2a80ca45778954d6d7beb17aea918a9efa42a9` / 2799. Repo, other siblings including `D:/TradingBot_cio_earnings_calendar_combined_20261230`, and live 8182/8183/8000 were not edited or started. No `.env`, provider, capture, Schwab, orders, scanner, scoring, gates, scheduler, git, or spend.

## Scope

HOLD correction of dedicated read-only Earnings Calendar panel, version `cio_earnings_calendar_ui_v2`.

The existing rail already has 11 tabs. This sibling does **not** add a 12th tab. The panel is reachable from Brief, the command palette, Foundations, and the operator nav action.

Backend `/api/research-desk/earnings-calendar` is owned by a separate worker and is not implemented here. Until that endpoint lands, the staged host fails closed.

## HOLD fixes

Classifier fail-closes unless `ok`/`partial` rows have valid Gregorian `as_of`, canonical `Z` `capture_at`, and 64-hex `ledger_sha256`. Impossible dates such as `2027-02-30`, noncanonical timestamps, future receipts versus now and `capture_at`, receipts after capture, missing/invalid counts, broken partitions including malformed, `receipt_verified > total`, `rows.length !== upcoming_unique`, `upcoming_unique > receipt_verified`, and duplicate `ticker + fiscal_period` identities are rejected. Historical snapshot totals stay distinct from unique upcoming rows. `receipt_verified` is not required to equal row count. Payloads with total 0 / verified 1, or null clocks with a 2099 receipt, fail closed. Multiple stored snapshots with newest unique upcoming rows remain valid.

Keyboard: while the non-tab panel is open, the previous tab stays selected with `tabIndex=0`. Escape and Return restore previous tab, URL, and invoker focus. Brief, command palette, and Foundations keyboard open/return were tested.

## UI

- Date-grouped receipt-verified unique upcoming rows only.
- Estimated vendor dates labeled as not verified issuer clocks.
- Vendor hour, estimated date, and receipt capture stay separate.
- EPS as USD/share and revenue as USD. Negative, zero, and Unknown are labeled in text.
- Vendor EPS basis is not issuer reconciliation.
- Provisional snapshots stay aggregate counts and are not listed as rows.
- KPIs distinguish receipt-verified historical snapshots, upcoming unique identities, and total stored snapshots.
- Invalid, missing, unverified, empty, unavailable, and future receipts fail closed.
- Stale request races keep the latest response only.
- Filters for ticker and date window are visible buttons, not hover-only.
- Table region is keyboard-focusable. Narrow viewports use stacked cards.

Fixtures under `fixtures/earnings_calendar/` are synthetic (`SYNA`/`SYNB`/`SYND`). Representative counts: total 6, verified 4, provisional 2, upcoming unique 3, rows 3. They are not stored ledger evidence.

Exact file delta: `EARNINGS_CALENDAR_DELTA.md`. Mount instructions: `EARNINGS_CALENDAR_INTEGRATION.md`.

## Tests

`node test_earnings_calendar_contract.mjs`: PASS.

`node test_earnings_calendar_nav.mjs`: PASS. Ephemeral loopback, not 8182/8183/8000. Brief Enter/Escape, Return button, Ctrl+K palette Enter/Escape, Foundations Enter/Escape. Previous tab remained `tabIndex=0`. Focus and URL restored. Nav report `32affee9d3949c9ace56e4a03afac3369426564b48031fa44425ad0bc8a7a50f`.

`node test_earnings_calendar_ui.mjs`: PASS. Ephemeral loopback, not 8182/8183/8000. 390/768/1440 light/dark. Overflow false. Representative, empty, unavailable, malformed, future receipt, filter, and stale-race cases passed.

`python check_earnings_calendar_contrast.py`: PASS. Minimum token contrast **7.43**.

## Pins

| File | SHA-256 | Bytes |
|---|---|---|
| parent calendar `RELEASE_REPORT.md` unchanged | `0202c34bb8e4bc8e2014e318f99b4e3d3b2e1a2268cde88c7b97b565de770ec7` | 4205 |
| `researchEarningsCalendar.js` | `c744a9bd8a80334f5757142a804010635ad12e15b18be0deeaffc2cb209a3fa3` | 24132 |
| `researchEarningsCalendar.css` unchanged | `2075a806965e44273b6cd3baf15895c1ad5e8147a0558a53bd1ec8bb55ef9dac` | 5026 |
| `index.html` unchanged | `78cae85e6616434743d0a77cbdebeee94ab6794f33a5df8f57318043dae0ff8c` | 19898 |
| `preview.js` | `3566ef9e9c0e2ea2ee090e86ebafb2bd0c5587eb65bf26f1a9f18e086b8330f3` | 145497 |
| `preview_app.py` unchanged | `8394ac0775ec08595f0c2cc302b4671e0f43ae85767ab3ff6c470d511a85a6d2` | 32118 |
| `operatorBrief.js` | `e8bdc899a7767933e1408590bf0765a8e6de323fcb206813216619b71c08afa1` | 39378 |
| `researchOperatorNavigation.js` | `cc1ae602e201b68dbcc776431cea007608c6feb90bc2d078e8107f3241130b55` | 19446 |
| `preview.css` unchanged | `27d1fb3f22b90965351e2b032ace36e135d9a38fe1b534c73d52c8678d79008f` | 26137 |
| `researchSourceCoverage.js` unchanged | `b533296c1730db1147dd0fbf3de440eab258d96a385141ff37eef548f5224aad` | 22477 |
| `EARNINGS_CALENDAR_INTEGRATION.md` | `c4a393d3f1258472d664ba3197082d7b98708545b7f7bfec44571f967a2e91fe` | 4764 |
| `EARNINGS_CALENDAR_DELTA.md` | `d43a660ba91619e43cbadd1be954fb15fd906239aee313e70e39de08176a9c7a` | 1689 |
| `SOURCE_MANIFEST.json` | `404f38d73336a6d3adb9a3046642419a2b78c9605b6ec45fbb7a4ff13f37d7af` | 4089 |
| UI report | `f98ee1d1c04bce490a7a63b82d0e9f42452fd44c0b5ef61a6933733df3049bd9` | 5711 |
| contrast | `568ae6496a9474ddabb9df011ff084f2cb9ec58fa4c5a1f5b4021e4de632a5be` | 2173 |
| nav report | `32affee9d3949c9ace56e4a03afac3369426564b48031fa44425ad0bc8a7a50f` | 4128 |

## Ledger / gate (quoted from disk)

- `signal_edge_ledger.json` SHA `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` SHA `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`, `control_legacy` PF mean **1.089** / worst era **0.903**

## Next

Independent review. Merge with the separate earnings-calendar backend when that endpoint is signed. No swap from this report.
