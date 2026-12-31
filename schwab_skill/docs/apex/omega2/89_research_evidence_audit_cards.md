# 89 — Research evidence audit cards

Date: 2026-12-29. Status: **UI INTEGRATION / FAIL-CLOSED / NOT QUALIFICATION / NOT PROMOTION / NOT ALPHA**.

Branch `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted. No `.env` read, Schwab/order call, paid API, scheduler, plugin mode, ledger, phase-gate, scanner, route, `index.html`, `app.js`, or watchlist edit.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor.

## Backup before edits

Owned existing bytes were copied to `%TEMP%\omega2_research_evidence_audit_cards_backup_20261230T033646Z` and SHA-256 verified before any edit:

| File | Pre-edit SHA-256 | Bytes |
|---|---|---|
| `webapp/static/panels/researchDesk.js` | `574BC1DA55C8A96D10D5879E8BDC64B0FE369149A00D30B16B4EBBDED9020679` | 67604 |

New files had no prior bytes.

## Owned files

- `webapp/static/panels/researchDesk.js` sha256 `39695b762e8207111a6b61b4ed27d215a203e12afaa614eb70854c6fa1fddad4`
- `webapp/static/modules/researchEvidenceAuditCards.js` sha256 `55015e9ca59d5bae8d445d7eb0eadc111870b25e232ffc8e0fcf7dd126f6c147`
- `webapp/static/researchEvidenceAuditCards.css` sha256 `f259defa3c6ae5e02cc29eee6170e45313951ebde340b82403e1c4bdac2ab716`
- `tests/js/researchEvidenceAuditCards.test.mjs` sha256 `8b17a874a6ace21d4b27e46e06337d7d64f83907c8ce7bdc06fdcd6ad24b14d0`
- `tests/js/fixtures/researchEvidenceAuditCards.fixture.html` sha256 `d8fd2bf3123e564e2d966e83d0815479f6dfa7d45b144f7fd4a6878ce5d208b8`
- this report
- `validation_artifacts/omega2/report89_research_evidence_audit/`

Watchlist, route, index, and preview files were left to their owners. Dirty `webapp/routes/research_desk.py` and `webapp/static/index.html` were observed and not edited.

## What mounted

The renderer module is pure HTML. The panel owns lazy authenticated GETs and remounts cards after existing host renders.

| Surface | Host | GET | Independent of |
|---|---|---|---|
| Industry locked comparison | `#driverStudiesPanelIndustry` | `/api/research-desk/industry-total-return-evidence` | current industry query |
| Data Sources acceptance matrix | `#researchSourceCoverageBody` | `/api/research-desk/data-repair-readiness` | source-coverage filters |
| Edge prospective snapshot/readiness | `#researchEdgeBody` | `/api/research-desk/prospective-readiness-audit` | existing edge + prospective-evidence pair |

Prospective readiness is on **Edge**, because that tab already hosts prospective evidence. Foundations was left unchanged.

Cards unwrap `ApiResponse.data`. Missing, tenant, 401/403/404, schema mismatch, promotion flags, and raw estimate fields fail closed. Absolute paths are redacted. Text is escaped. Bounded retries skip 401/403/404. Stale generations are dropped. Existing tab refresh, full-summary exports, and stream refresh were not retargeted.

## Actual payload evidence

Quoted from stored artifacts, not invented:

- Industry `validation_artifacts/omega2/industry_total_return_evidence.json` sha256 `2180c7133c12add9b5f04765577d5aa84a84464bc918256392b7ce63faabc442`: **34** ordered ranked-book list changes, **29** membership or weight changes, **5** order-only months. Failed matched diagnostic. Not promotion.
- Data repair compact diagnostic sha256 `906a143616c8a0bdfbf649104bf65f228316f789cbdc6995d42227d41fef81f7`: `NOT_QUALIFIED`, `NOT_CERTIFIED`, `can_promote: false`. Frozen blank starts **1087**, candidate V2 blank starts **1086**, candidate V2 rows **3705**.
- Prospective report 82 diagnostic sha256 `f2136861eb0ed727493d6935db239714718e076c7eda5e4f4afff9235af58ad7`: **56** snapshots / **0** receipt-verified / **0** events. `event_observations` **null**. Completed horizons **null**. Earliest stored earnings date **2027-01-05**. Status **UNMEASURED**.

## Integration contract for isolated preview

Machine-readable contract: `validation_artifacts/omega2/report89_research_evidence_audit/integration_contract.json` sha256 `b2e38a9b96e48aa3e1f08f78d8ddb6bc6f77c8cdd9b79dc43c5c6534e3de2134`.

Preview host needs:

1. Existing hosts `#researchDriverStudiesBody`, `#researchSourceCoverageBody`, `#researchEdgeBody`.
2. Stylesheet `/static/researchEvidenceAuditCards.css` (panel injects it if missing).
3. Authenticated GET routes returning `ApiResponse.data` with the three schema ids above.
4. Until those routes exist, the cards fail closed and show retry. They do not invent metrics.

## Validation

From `schwab_skill/`, offline Node only. No 8182/8183 request.

```text
node --test tests/js/researchEvidenceAuditCards.test.mjs tests/js/industryTotalReturnEvidence.test.mjs tests/js/driverStudyIntegration.test.mjs tests/js/researchEvidenceToolsIntegration.test.mjs tests/js/researchDesk.test.mjs tests/js/cioEvidenceReadinessWave3.test.mjs
```

**91 passed**. Live visual QA on 8182 was not performed.

## Limitations

- Backend routes may still be landing in a colleague pass. This UI fail-closes until `ApiResponse.data` is present.
- Isolated preview was not started in this pass.
- Watchlist integration is deferred.
- Candidate repairs and 56 hashed snapshots remain unqualified.

## Required next action

Root or preview can serve the three GET routes and, later, add the CSS link to `index.html` if injection is not desired. Do not label 34 list changes as 34 membership changes. Do not treat 56 snapshots as measured E1/M1 evidence. Do not promote.
