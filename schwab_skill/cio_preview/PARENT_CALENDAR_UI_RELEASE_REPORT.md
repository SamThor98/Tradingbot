# Earnings calendar UI — isolated CIO Brain panel

Date: 2026-12-30. Status: **STAGED ONLY**. Independent review required before any swap.

Sibling: `D:/TradingBot_cio_earnings_calendar_ui_20261230`.

Parent serving source clock label `D:/TradingBot_cio_source_clock_label_final_20261230` was read only. Its `RELEASE_REPORT.md` remains `eb8b1d84eb34487588d11b48fd2a80ca45778954d6d7beb17aea918a9efa42a9` / 2799. Repo, other siblings, and live 8182/8183/8000 were not edited or started. No `.env`, provider, capture, Schwab, orders, scanner, scoring, gates, scheduler, git, or spend.

## Scope

Dedicated read-only Earnings Calendar panel, version `cio_earnings_calendar_ui_v1`.

The existing rail already has 11 tabs. This sibling does **not** add a 12th tab. The panel is reachable from Brief, the command palette, Foundations, and the operator nav action.

Backend `/api/research-desk/earnings-calendar` is owned by a separate worker and is not implemented here. Until that endpoint lands, the staged host fails closed.

## UI

- Date-grouped receipt-verified rows only.
- Estimated vendor dates labeled as not verified issuer clocks.
- Vendor hour, estimated date, and receipt capture stay separate.
- EPS as USD/share and revenue as USD. Negative, zero, and Unknown are labeled in text.
- Vendor EPS basis is not issuer reconciliation.
- Provisional snapshots stay aggregate counts and are not listed as rows.
- Invalid, missing, unverified, empty, unavailable, and future receipts fail closed.
- Stale request races keep the latest response only.
- Filters for ticker and date window are visible buttons, not hover-only.
- Table region is keyboard-focusable. Narrow viewports use stacked cards.

Fixtures under `fixtures/earnings_calendar/` are synthetic (`SYNA`/`SYNB`/`SYNC`/`SYND`). They are not stored ledger evidence.

## Tests

`node test_earnings_calendar_contract.mjs`: PASS.

`node test_earnings_calendar_ui.mjs`: PASS. Ephemeral loopback, not 8182/8183/8000. 390/768/1440 light/dark. Overflow false. Representative, empty, unavailable, malformed, future receipt, filter, and stale-race cases passed.

`python check_earnings_calendar_contrast.py`: PASS. Minimum token contrast **7.43**.

## Pins

| File | SHA-256 | Bytes |
|---|---|---|
| parent `RELEASE_REPORT.md` unchanged | `eb8b1d84eb34487588d11b48fd2a80ca45778954d6d7beb17aea918a9efa42a9` | 2799 |
| `researchEarningsCalendar.js` | `38041bf5c86929bf1358e11930af9b0087ef5f9efc62c3ef138bd78cdaf3c345` | 21490 |
| `researchEarningsCalendar.css` | `2075a806965e44273b6cd3baf15895c1ad5e8147a0558a53bd1ec8bb55ef9dac` | 5026 |
| `index.html` | `78cae85e6616434743d0a77cbdebeee94ab6794f33a5df8f57318043dae0ff8c` | 19898 |
| `preview.js` | `8a92026cb0315fa425f6993d2d328ce448095686cca84a38cec46da9778d9f89` | 142759 |
| `preview_app.py` static allowlist only | `8394ac0775ec08595f0c2cc302b4671e0f43ae85767ab3ff6c470d511a85a6d2` | 32118 |
| `operatorBrief.js` | `73cee4a52b3c2ae6ecb40a90b306ba8b069c69305b47ac861bc7a3251235a148` | 39344 |
| `researchOperatorNavigation.js` | `f922bf2591090ce6dde66f1815b9608314a89c0935a5097a1f812295484b8051` | 19420 |
| `preview.css` unchanged | `27d1fb3f22b90965351e2b032ace36e135d9a38fe1b534c73d52c8678d79008f` | 26137 |
| `researchSourceCoverage.js` unchanged | `b533296c1730db1147dd0fbf3de440eab258d96a385141ff37eef548f5224aad` | 22477 |
| `EARNINGS_CALENDAR_INTEGRATION.md` | `07c769389cd20403758d67e4a729067cd37704ae6b72be51059004597d8eeb4c` | 3193 |
| `SOURCE_MANIFEST.json` | `66d7c18a193cb968fcd377c36aa23ac4e3fb23c7e6e5c3fb4f04f26f03cbbbf4` | 3204 |
| UI report | `ac35698146c3e5e7b6a7a8bdf12e07d1361315700f0fc7397c24a3cd35320c55` | 5711 |
| contrast | `568ae6496a9474ddabb9df011ff084f2cb9ec58fa4c5a1f5b4021e4de632a5be` | 2173 |

## Ledger / gate (quoted from disk)

- `signal_edge_ledger.json` SHA `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` SHA `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`, `control_legacy` PF mean **1.089** / worst era **0.903**

## Next

Independent review. Merge with the separate earnings-calendar backend when that endpoint is signed. No swap from this report.
