# Report 154 — Operator navigation HOLD fixes

Date: 2026-12-30 UTC. Status: **STAGED / NOT DEPLOYED / INDEPENDENT ACCEPTANCE REQUIRED / READ-ONLY / NOT PIT / NO ALPHA / NO PROMOTION**.

Priority: P1. New sibling `D:/TradingBot_cio_operator_navigation_fixed_20261230`. Sealed report153 sibling `D:/TradingBot_cio_operator_navigation_20261230` was not edited. Report153 sha256 remains `2f0270d686c86945e16b307b1327f344c5b936fef7afddf29762e800e981c716`. No live 8182/8183 bind, restart, or request. No `.env`, Schwab, orders, scanner, scoring, exits, gates, ledger, plugin modes, git, source retrieval, or backend/cache pin changes.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor.

This pass does not score a return.

## HOLD fixes

- `resetOperatorNavigation` now calls `_companyHistoryGate.invalidate()` before clearing ticker state, so a delayed AAPL load cannot repaint after Reset.
- URL rejection keeps the explicit notice. `applyOperatorNavUrl` no longer lets `syncOperatorNavUrl` / `renderChrome` overwrite it.
- Palette → Help keeps the original visible invoker. Help traps Tab. Escape restores that invoker.
- Palette search is a combobox with `aria-activedescendant` and a visible active option.
- Provenance shows generic lane separately from the exact approved `source_profile`: AAPL `reviewed_live`, MSFT `candidate_reviewed_quarantine`, WMT `shard_reviewed_quarantine`, AMAT `semicap_candidate_quarantine`.
- Only Company History carries a ticker in the URL. `?tab=risk&ticker=AMAT` is rejected. Tab-only `?tab=risk` stays tab-only.
- Direct Company selection, successful load, and missing load sync the address bar. Leaving Company for Drivers or Risk drops the retained ticker.

Backend pins unchanged: `company_recompute_memo.py` `7038f664b6cd8dc6d4db522db988072f451b69e258f867dacf40d38d1711a764`, `semicap_history_route.py` `d09bef595abb6f1bc94119dd3d07f8de567aaf16cb5570720aba636152050729`.

## Targeted validation

- `node --test tests/researchOperatorNavigation.test.mjs` — 6/6 passed
- `node test_operator_navigation_hold.mjs` — 8/8 HOLD checks passed on an ephemeral fixture port, not 8182/8183/8000:
  - delayed AAPL → Reset
  - URL rejection notice preserved
  - non-company tab+ticker rejected
  - direct AMAT → LRCX URL sync and reload restores LRCX
  - Drivers then Risk after Company drop ticker
  - missing direct NVDA load still syncs URL
  - combobox active descendant and exact source profiles
  - palette → help keeps original invoker and traps Tab

The earlier 20-render report153 visual suite was not repeated.

## Pins

`OPERATOR_NAV_FIXED_MANIFEST.json` sha256 `e45e6f661a735243cc2919e8f6dc669375d00d74c3dbeaa23f252c1171e8481b` (2232 bytes).

| File | SHA-256 | Bytes |
|---|---|---:|
| `preview.js` | `e80b7da828df1b39799d0cc3137f662e3d83b4331fc495c5fbcd99e7c6d562b0` | 135406 |
| `researchOperatorNavigation.js` | `7e510249c6d274ea62c197b3b908c63de666b2be1455483b525e3d9b5c9e6388` | 19048 |
| `researchOperatorNavigation.css` | `5db1c0b028e8f96f78642fa7f26e2d600b02cd4238544d205de08fe71f919962` | 3377 |
| `tests/researchOperatorNavigation.test.mjs` | `27800a39e394fb98bcd1a6544b50258e096599a18f7eeef30a28845c327beaf0` | 4241 |
| `test_operator_navigation_hold.mjs` | `3574c7763a2c5316d68d5dd17cceb3407fa56482f703dfdcb584248166256278` | 15363 |
| `out/operator_navigation_hold_report_v4.json` | `577ca34e58fc0d75901fa45c1219d3522a9303d8f0e1e73158333a153aea704c` | 2306 |

## Could not verify

- This sibling was not swapped onto isolated 8183.
- Production 8182 was not opened.
- Independent reviewer acceptance is still required.

## Required next action

Independent review of report154. Do not deploy.
