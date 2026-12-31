# Earnings calendar combined — stored receipts on the final count stage

Date: 2026-12-30. Status: **STAGED ONLY**. Independent acceptance required before any swap. Independent UI review is still pending.

Sibling: `D:/TradingBot_cio_earnings_calendar_combined_20261230`.

Base final evidence count stage `D:/TradingBot_cio_evidence_clock_combined_final_20261230` was read only. Its `RELEASE_REPORT.md` remains `6317f51b517117de0ec614cafbc87c3b7f0c12f10cb1f0dc7bb0be596b2de281` / 4752. Manifest remains `ed1027597c4de88b8d6a800e3c4c49a8a7c6f845f5f5237e98a9ad2adc284b38` / 8039.

Calendar data sibling `D:/TradingBot_cio_earnings_calendar_data_20261230` was read only. Report `7d23ce4347889d8ae4b8be9b80cff5f372770cbb2d99043c19b871c96c2b975b` / 3302. Parent adapter remains `9fde5ff635805d357756e6e4841fac09068f7ff9bcb8f1ce242510831b5b3701` / 14415.

Calendar UI sibling `D:/TradingBot_cio_earnings_calendar_ui_20261230` was read only. Report `0202c34bb8e4bc8e2014e318f99b4e3d3b2e1a2268cde88c7b97b565de770ec7` / 4205. `researchEarningsCalendar.js` remains `38041bf5c86929bf1358e11930af9b0087ef5f9efc62c3ef138bd78cdaf3c345` / 21490.

Rollback is current source clock label serving `D:/TradingBot_cio_source_clock_label_final_20261230` `RELEASE_REPORT.md` `eb8b1d84eb34487588d11b48fd2a80ca45778954d6d7beb17aea918a9efa42a9` / 2799, until the final count stage is activated.

No live 8182/8183/8000. No repo, serving, `.env`, Schwab, provider, capture, orders, scheduler, git, or spend.

## Merge

Exact map: `PARENT_CONFLICT_MAP.md`.

- Count adapter remains `dfffea0eeddca98aa2d0b156c42226238988bd9e9b35fb85cc0f455b4f45ff9f` / 11559.
- Source clock JS remains `b533296c1730db1147dd0fbf3de440eab258d96a385141ff37eef548f5224aad` / 22477.
- Dark CSS / screener chip remains `27d1fb3f22b90965351e2b032ace36e135d9a38fe1b534c73d52c8678d79008f` / 26137.
- UI JS/CSS copied exact from the UI sibling.
- `preview_app.py` and `operatorBrief.js` merged only for the calendar route, static allowlist, and Brief open action.
- Rail stays **11** tabs. Calendar opens from Brief, command palette, Foundations, and the operator action.

## HOLD

Independent backend review held the data sibling adapter. Combined sibling only:

- valid non-future chronology: prereg lock <= snapshot <= recorded <= updated <= now
- exact null/non-null original receipt `revenueEstimate` equality
- distinct announced identities counted once
- already-announced identities excluded from upcoming
- inconsistent event or receipt fails closed

HOLD-fixed calendar adapter `7453bee24514069c4653694f8aacd90dbc5a40c216c83069f3d3d19a17b7d87e` / 18878.

## Actual routes

Direct ASGI, no live ports:

- Source coverage: expected session **2026-12-29**, stale **5** / partial **9** / ok **2**.
- Prospective: **136** total / **80** receipt-verified / **56** provisional unverified / **0** legacy / **0** events. Status **UNMEASURED**. `promotion` false.
- Earnings calendar: **136** / **80** / **56** / upcoming unique **80** / events **0** / malformed **0**. Status **partial**. `as_of` **2026-12-30**. Capture **2026-12-30T13:16:56Z**. Ledger SHA `79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780`.
- Prior 25 routes matched the final count stage after volatile exclusions. New calendar route and static JS/CSS allowlist served.

Synthetic `SYNA` fixtures were not used as actual data.

## Tests

`python test_earnings_calendar.py`: PASS, including HOLD chronology, revenue equality, distinct announced identity, and fail-closed event cases. Live ASGI 136 / 80 / 56 / 80 upcoming / 0 events.

`python test_prospective_count_integrity.py`: PASS. Actual 80 / 136 provisional 56.

`python verify_calendar_combined.py`: PASS. 26 endpoints. Five semicap histories exact. Three memo warms exact.

`node test_earnings_calendar_contract.mjs`: PASS.

`python check_earnings_calendar_contrast.py`: PASS. Minimum token contrast **7.43**.

`node test_calendar_combined_smoke.mjs`: PASS. Actual mounted Brief, Calendar, Sources, Foundations, and Screener at 390/768/1440 light/dark. Filters, keyboard heading focus, palette open, 11 tabs, overflow false. Dark screener badges intact.

## Pins

| File | SHA-256 | Bytes |
|---|---|---|
| `earnings_calendar.py` HOLD-fixed | `7453bee24514069c4653694f8aacd90dbc5a40c216c83069f3d3d19a17b7d87e` | 18878 |
| `researchEarningsCalendar.js` exact UI | `38041bf5c86929bf1358e11930af9b0087ef5f9efc62c3ef138bd78cdaf3c345` | 21490 |
| `researchEarningsCalendar.css` exact UI | `2075a806965e44273b6cd3baf15895c1ad5e8147a0558a53bd1ec8bb55ef9dac` | 5026 |
| `preview_app.py` merged | `be8cf1177bdea50eac579e55c6c62d1728db9a93d966e46c054f3168862e25cb` | 32823 |
| `operatorBrief.js` merged | `0caa7590f121f413e3011d82b739d67767138a466961d693dca48a60c00c7f9d` | 40056 |
| `preview.js` UI host | `8a92026cb0315fa425f6993d2d328ce448095686cca84a38cec46da9778d9f89` | 142759 |
| `index.html` UI host | `78cae85e6616434743d0a77cbdebeee94ab6794f33a5df8f57318043dae0ff8c` | 19898 |
| `prospective_count_integrity.py` unchanged | `dfffea0eeddca98aa2d0b156c42226238988bd9e9b35fb85cc0f455b4f45ff9f` | 11559 |
| `researchSourceCoverage.js` unchanged | `b533296c1730db1147dd0fbf3de440eab258d96a385141ff37eef548f5224aad` | 22477 |
| `MERGE_PATCH.diff` | `8d34a94d5960d397f8df9ced871994037a1ae23be018691bcd782d08a4045f55` | 80708 |
| verify | `6f7bb9713098f52239cafb1dbc0043bc7ca16df1953d3d933933a60ff88a0954` | 2490 |
| UI report | `89ad24e2dea8d967951ae8295b8678b62b7c54b391e1f6d01aefcf13c4bc1bc9` | 8458 |

## Ledger / gate (quoted from disk)

- Prospective evidence ledger SHA `79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780`
- `signal_edge_ledger.json` SHA `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` SHA `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`, `control_legacy` PF mean **1.089** / worst era **0.903**

## Next

Independent review of this staged sibling, including pending UI review. No swap.
