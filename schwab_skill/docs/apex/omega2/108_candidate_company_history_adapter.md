# 108 — Isolated candidate company operating-history adapter

Date: 2026-12-29 Central / 2026-12-30 UTC. Status: **ISOLATED ADAPTER HARDENED / FIVE REVIEWED NAMES SERVED READ-ONLY / NOT MOUNTED / NOT PIT / NOT ALPHA**.

Canonical report and artifacts: `D:/TradingBot_cio_company_expansion_20261229/report108_candidate_company_history_adapter.md`.

Priority: P0 isolated adapter after independent raw review of report106 and the later report108 security review. Current company core, routes, UI, modules, and preview were not edited. Current serving still uses the frozen 3-name adapter. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not called or restarted. No `.env` read, Schwab/order/scanner/scoring/gate/ledger/mode change, or git action. Uncommitted work was preserved.

Backup before the security edit: `C:\Users\Sam Thoresen\AppData\Local\Temp\report108_security_backup_20261230T054632Z`.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Operating history remains limited descriptive research. It is not alpha. Plugin LIVE stays blocked.

## Result

The isolated adapter serves only MSFT, CAT, AMZN, AVGO, and AMD from hash-pinned quarantine artifacts at cutoff `2026-12-29`. MSFT and AMZN are `ok`. CAT, AVGO, and AMD are `partial`. CAT/AVGO net income stays unknown on all 12 quarters. AMD OCF alias conflicts on 2025-12-27, 2025-09-27, and 2025-06-28 stay unknown. WMT, META, GOOGL, GOOG, and ASML fail closed. Report109 META/GOOGL/WMT verification is not integrated here. Production `assemble_company_operating_history("MSFT")` still returns `ticker_not_reviewed`. Frozen core sha256 remains `a8c35fc54d75b0927051ffb8f4764d58f2e8388d9c11ae1b4d4d235c32bbf153`.

Security hardening: report93-style containment/reparse checks, size-before-read caps, duplicate ZIP rejection, exact-byte hashes, OSError fail-closed, and invalid-query non-echo.

## Commands

From `D:/TradingBot_cio_company_expansion_20261229`:

- `python -m ruff check research_candidate_company_operating_history.py tests/test_candidate_company_history_adapter.py` — pass
- `python -m pytest -q tests/test_candidate_company_history_adapter.py` — 28 passed

## Hashes

| File | SHA-256 |
|---|---|
| `research_candidate_company_operating_history.py` | `00dd5aa2dc52a709d5ddabc0f3f03681628a46c4151c174b8886cb4ff104815f` |
| `tests/test_candidate_company_history_adapter.py` | `7b511fcbc860518498edbe68e840755facaab09519f362d571f7f81ed555b55d` |

## Required next action

Keep this adapter unmounted. A later signed integration must preserve current 3-name serving, the five-name allowlist, partial status for CAT/AVGO/AMD, and unknown-metric display. Do not add META/GOOGL/WMT until separate pins and review.
