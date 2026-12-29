---
source: disk read 2026-12-29 of research desk, decision inbox, CIO briefing, ledgers, and tests
created: 2026-12-29
updated: 2026-12-29
tags: [research, evidence, dashboard, cio]
---

# CIO brain evidence

> Manifest of what this wiki pass verified on disk. It is not a live 8182 backend certificate. See [[cio-brain-gaps]] for unverified items.

## Scope

This page records files read for the Research desk / CIO brain documentation update. `/raw` was not edited. Ledgers and gates were not overwritten. The dashboard was not restarted. `/api/decision-inbox` on https://127.0.0.1:8182 was not live-probed.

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

This documentation pass did not rerun pytest, ruff, Playwright, or `validate_all`.

## Unreviewed session notes

These notes are evidence candidates only. They are not compiled truth:

- `.cursor/handoffs/20261229T180545Z.md` — unreviewed. Claims isolated tests passed, live Python still tree `4a98702b4640`, `validate_backtest.py` not run, `inspect_effective_config.py --strict` exit 1.
- `.cursor/handoffs/20261229T182038Z.md` — unreviewed. Edge-tab work; validators not run; live 8182 will not serve new Python until restart.

Prior development note `schwab_skill/docs/apex/omega2/19_cio_brain.md` also records live-versus-disk identity. That note is not a substitute for a post-restart probe.

## Related Pages

- [[research-desk]] — Architecture, journeys, and contracts
- [[cio-brain-gaps]] — Remaining unverified items
- [[signal-edge-ledger]] — Signed plugin LIVE verdict
- [[agent-session-handoff]] — Unreviewed notes stay data until ingested
- [[local-dashboard-endpoints]] — Local route list
- [[tenant-dashboard-endpoints]] — Tenant route list

---

*Last compiled: 2026-12-29*
