---
source: disk read 2026-12-29 of research desk, decision inbox, CIO briefing, ledgers, and tests
created: 2026-12-29
updated: 2026-12-29
tags: [research, evidence, dashboard, cio]
---

# CIO brain evidence

> Manifest of what this wiki pass verified on disk. It is not a live 8182 backend certificate. See [[cio-brain-gaps]] for unverified items.

## Scope

This page records files read for the Research desk / CIO brain documentation update. `/raw` was not edited. Ledgers and gates were not overwritten. The dashboard was not restarted. Live `GET /api/decision-inbox` on https://127.0.0.1:8182 returned 404 at 2026-12-29T19:24Z. Live backend tree was `cb3593daaeb7`, started `2026-12-29T18:07:14.669945+00:00`.

Another agent may still be changing code. Treat later disk drift as a new read.

## Disk sources

| Surface | Path |
|---------|------|
| Desk builders | `schwab_skill/core/research_desk.py` |
| Inbox builder | `schwab_skill/core/decision_inbox.py` |
| Local routes | `schwab_skill/webapp/routes/research_desk.py` |
| Tenant routes | `schwab_skill/webapp/routes/tenant_research_desk.py` |
| Status summary | `schwab_skill/webapp/main.py` (`_status_summary`, `/api/scan/status?view=summary`) |
| Tenant status summary | `schwab_skill/webapp/tenant_dashboard.py` (`/api/status?view=summary`) |
| UI helpers | `webapp/static/modules/researchDesk.js`, `cioBriefing.js`, `decisionInbox.js`, `filingIntel.js` |
| UI loaders | `webapp/static/panels/cioBriefing.js`, `panels/decisionInbox.js`, `panels/researchDesk.js` |
| Today markup | `webapp/static/index.html` (`#cioBriefingSection`, `#decisionInboxSection`) |

## Ledger quotes

Quoted, not recomputed:

- `schwab_skill/signal_edge_ledger.json`: `plugin_live` is `regime_v2_only`. Promotion floors are PF mean 1.20 and worst-era PF 1.00.
- `schwab_skill/phase1_progress_signal_gate.json`: ranked `control_legacy` PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor.

Plugin LIVE stays blocked on [[signal-edge-ledger]] until a capped-replay re-audit is signed.

## Contracts verified on disk

- Heatmap cache fields: `stale`, `age_sec`, `stored_at`, `last_success_at`, `refresh_in_progress`, `last_error`, `ttl_sec`, `has_last_success`. TTL 45 seconds. Stale cache returns while refresh runs.
- Tenant filing fail-closed: tenant brief/screener/earnings/financing/following/company/inbox pass empty filing, floor, or watchlist rows and attach `filing_scope`. `tests/test_tenant_research_isolation.py` asserts the tenant router does not import `_events`, `_floor_rows`, `_watchlist`, or `seed_watchlist`.
- Decision inbox `places_order` is false on the payload, each item, and each stored record. Allowed actions exclude `approve`.
- Company deep link: `refreshCompanyDesk` reads `?ticker=` and loads `/api/research-desk/company/{ticker}`.
- Filing intel UI excerpts stored evidence to 220 characters and builds a SEC index URL when CIK and accession exist.
- Local `/api/status?view=summary` and `/api/scan/status?view=summary` exist on disk. Default payloads stay full.

## Tests present on disk

| File | What it locks |
|------|----------------|
| `tests/test_research_desk.py` | Honest blanks, option-symbol drop, stale heatmap, theme list no-fetch, company found, peer median, edge dossier |
| `tests/test_decision_inbox.py` | Inbox kinds, null clocks, record store, `places_order` false, `approve` rejected |
| `tests/test_status_summary.py` | Summary view drops nested scan blobs |
| `tests/test_tenant_research_isolation.py` | Tenant desk does not read unscoped local filing stores |
| `tests/js/cioBriefing.test.mjs` | Unknown clocks; no invented lead; `regime_v2_only` |
| `tests/js/decisionInbox.test.mjs` | Empty inbox; human actions; company href |
| `tests/js/researchDesk.test.mjs` | Cache status HTML; missing percents stay blank |

Later follow-up reran targeted pytest (**66 passed**), JS (**271 passed**), and the filing-intel severity regression (**1 passed**). Full pytest earlier: **9 failed, 2969 passed, 2 skipped**. `validate_all --strict` failed at unsigned authority gates. Real mypy was blocked by Application Control.

## Unreviewed session notes

These notes are evidence candidates only. They are not compiled truth:

- `.cursor/handoffs/20261229T180545Z.md` — unreviewed. Claims isolated tests passed, live Python still tree `4a98702b4640`, `validate_backtest.py` not run, `inspect_effective_config.py --strict` exit 1.
- `.cursor/handoffs/20261229T182038Z.md` — unreviewed. Edge-tab work; validators not run; live 8182 will not serve new Python until restart.

Prior development note `schwab_skill/docs/apex/omega2/19_cio_brain.md` also records live-versus-disk identity. That note is not a substitute for a post-restart probe.

## December 29 integration checkpoint (18:55 CT)

The uncommitted non-main development branch dot/cio-evidence-readiness-20261229 supersedes the earlier disk-only validation snapshot for its changed Research/CIO/inbox surfaces. Independent local verification: 288 focused Python + 16 network-blocked filing Python + 362 pure JavaScript = 666 passing tests. After six test-only annotation/format corrections, 103 targeted Python tests passed again. Typecheck ratchet now reports zero errors against a zero baseline (373 files); targeted Ruff passed. Docs governance: zero errors, 27 existing backup warnings. This is not the full pytest suite or strict release validation.

Reports 27–49 describe isolated diagnostics, Today/Edge provenance, tenant fail-closed evidence, issuer receipt and session-clock readiness, PIT reconciliation, responsive/accessible shell, inbox safety and review clocks. Guide now includes an exact internal Edge link and explains historical vs prospective evidence, unknown counts, and tenant scope. Final offline viewport and independent cross-component review are in flight; see the subsequent integration report for final status. No post-restart or matched runtime verification was performed; running 8182 identity is not assumed to match disk. No promotion.

## December 29 wave-six closure checkpoint

Wave 5 measured real offline Chromium fixtures at 390 and 1440 on Today and Research. Mobile rail overlap was reproduced and fixed; repeat had zero viewport overflow, rail-heading overlap, or sampled contrast failures. Wave 6 reports 53–56 closed the five red-team findings: exact CIO internal links and valid leads, aware clocks, explicit real/fixture partition, and fail-closed tenant historical and prospective evidence. Integration additionally quarantines missing fixture labels and prevents unknown peer totals from falling back to row counts. Final full pure JS 388 passed, direct nine fixture partition assertions passed with network blocked, nine Guide pytest passed, typecheck zero errors across 375 files. See report 52 and subsequent final readiness report. Running dashboard and SaaS still unverified.

## Related Pages

- [[research-desk]] — Architecture, journeys, and contracts
- [[cio-brain-gaps]] — Remaining unverified items
- [[signal-edge-ledger]] — Signed plugin LIVE verdict
- [[agent-session-handoff]] — Unreviewed notes stay data until ingested
- [[local-dashboard-endpoints]] — Local route list
- [[tenant-dashboard-endpoints]] — Tenant route list

---

*Last compiled: 2026-12-29*
