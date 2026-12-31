# 56 - Tenant historical Edge isolation wave 6

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / RT5-04 FAIL-CLOSED / NO PROMOTION / LIVE UI UNVERIFIED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No checkout, commit, stash, reset, or push.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

## Overlap check

Owned files only:

- `webapp/routes/tenant_research_desk.py`
- `tests/test_tenant_research_isolation.py`
- `tests/test_tenant_edge_isolation_wave6.py` (new)
- `wiki/tenant-dashboard-endpoints.md`
- this report

Before overwrite, the three existing owned files were copied byte-for-byte to `%TEMP%\omega2_wave6_tenant_edge_oofw029r` and SHA-256 matched:

- `tenant_research_desk.py` `75e9e934ff3c21f655b33d25996f79def84f77833ebd46dde8fabf31f60bf66c`
- `test_tenant_research_isolation.py` `c5148c76146c5388c92c36296040905d6aa0791992957317a977c6359dc1c41d`
- `tenant-dashboard-endpoints.md` `8d88d0703d717866b909bdbbc21008a1fd68d4bfcea0ef610758d77222cf67f0`

Preserved dirty hunks already on the tenant route and isolation test: filing-scope isolation, `_cached_tenant_health`, decision-inbox as-of wiring, JWT/`get_current_user`, report 34 prospective fail-closed payload, tenant dashboard scan-status assertions. Local operator `webapp/routes/research_desk.py` hash remained `ba411be00ea17ddb784440005aa3d7c865958153380d71ad197cfb83754085f8`. Scanner, scoring, exits, quality gates, `threeMindsPaper.js`, and `agentMonitor.js` were not edited.

Reports 26–37 and 51 were read. Report 51 RT5-04 recorded that tenant `GET /api/research-desk/edge` still called `load_edge_dossier(SKILL_DIR)` and that the isolation test required that operator-global read. No evidence was found that the operator dossier is authorized to all tenants.

## RT5-04 fix

The tenant historical Edge GET now fail-closes. JWT verification is unchanged: `Depends(get_current_user)` remains on the same route name and `ApiResponse` model. The route no longer imports or calls `load_edge_dossier`. Access was not loosened. Private tenant accounts are not read.

Tenant payload contract, mirrored from the prospective not-authorized gap:

- `status`: `unavailable`
- `authorized`: `false`
- `authorization`: `not_authorized`
- `promotion`: `false`
- `plugin_live`: `regime_v2_only` as the locked policy constant, not a dossier read
- `verdict`, `strongest_candidate`, `candidate_evidence`, `book_diagnosis`, `coverage`, `floors`, `experiment_ledger`, `study_id`, `generated_at`, `universe_classification`, and `preregistration_sha256`: `null`
- `hypothesis_rows`: empty list
- `provenance.kind`: `unavailable`; `provenance.source` and `provenance.as_of`: `null`
- `source_gaps`: `historical_scope` with an explicit not-authorized reason
- `holdout_note`: `UNMEASURED is not a pass.`

No operator provenance path, artifact clock, coverage counts, book-diagnosis rows, or hypothesis rows are returned.

The local operator route still calls `load_edge_dossier(SKILL_DIR)`. Tenant prospective evidence and decision-inbox contracts were left unchanged.

The prior isolation assertion `load_edge_dossier(SKILL_DIR)` on the tenant source was the explicitly superseded global-read lock. It now asserts that `load_edge_dossier` is absent from the tenant route and still present on the local operator route. All other prior isolation tests were preserved.

## Verification

From `schwab_skill/`:

- `python -m ruff check webapp/routes/tenant_research_desk.py tests/test_tenant_research_isolation.py tests/test_tenant_edge_isolation_wave6.py` — pass
- `python -m ruff format --check` on those three files — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_tenant_research_isolation.py tests/test_tenant_edge_isolation_wave6.py tests/test_tenant_decision_inbox_asof_wave4.py` — **17 passed**
- After format, `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_tenant_research_isolation.py tests/test_tenant_edge_isolation_wave6.py` — **7 passed**

The new tests use a throwaway FastAPI app, mocked synthetic principals `synth-tenant-a` and `synth-tenant-b`, and a monkeypatch that fails if `core.research_desk.load_edge_dossier` is called. Both tenants receive the same unavailable payload. No live database, broker, actual account, or HTTP request to 8182 was used.

Protected SHA-256 after this pass:

- preregistration `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- amendment `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- evidence ledger `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`
- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, full `validate_all`, or promotion.

## Remaining blockers

- Running HTTPS 8182 and any SaaS process were not restarted. Disk routes and a live process can differ until an operator restart.
- Shared Edge UI still requests `/api/research-desk/edge`. On a tenant process it will now receive the unavailable gap. `edgeHtml()` was not edited, so the historical renderer still labels Status as stored-dossier status and prints empty coverage/hypothesis copy rather than a dedicated tenant-scope headline.
- Live JWT rejection was not exercised; isolation tests override `get_current_user` with synthetic principals and keep the source dependency assertion.
- Wiki pages other than `wiki/tenant-dashboard-endpoints.md` still describe a shared historical study file. Those pages were outside this assignment.
- Prospective capture remains unmeasured. This isolation fix is not evidence of edge.

## Required next action

Keep these files uncommitted. After an operator-controlled restart, confirm the tenant historical Edge route returns the gap payload and the local operator route still reads the stored dossier. Do not promote. `plugin_live` stays `regime_v2_only`.
