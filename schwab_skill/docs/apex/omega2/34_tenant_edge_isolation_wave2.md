# 34 - Tenant Edge isolation wave 2

Date: 2026-12-29. Status: **IMPLEMENTED / UX-20 FAIL-CLOSED / NO PROMOTION**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No checkout, commit, stash, reset, or push.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

## Overlap check

Owned files only:

- `webapp/routes/tenant_research_desk.py`
- `tests/test_tenant_research_isolation.py`
- `docs/apex/omega2/34_tenant_edge_isolation_wave2.md`

Before overwrite, the two existing owned files were copied byte-for-byte to `%TEMP%\omega2_wave2_tenant_edge_ddbtf1vz` and SHA-256 matched:

- `tenant_research_desk.py` `84a9f734001c287533cb4137f5f3551f5e40037aba652a86c46198978402f00c`
- `test_tenant_research_isolation.py` `08769c4f4e3d29b14a43bddf51d7a4e44c436eec42525943fec84b7fe5c1fe83`

Preserved dirty hunks already on the tenant route and isolation test: filing-scope isolation, `_cached_tenant_health`, decision-inbox health wiring, JWT/`get_current_user`, tenant dashboard scan-status assertions. `core/prospective_evidence.py`, local operator `webapp/routes/research_desk.py`, shared UI, scanner, scoring, exits, and quality gates were not edited.

## UX-20 fix

Report 29 recorded that JWT-authenticated `GET /api/research-desk/prospective-evidence` called `load_prospective_evidence(SKILL_DIR)` and therefore read the operator-global `research/out/prospective` ledger.

The tenant route now returns a fail-closed gap payload and does not import or call the operator loader. JWT verification is unchanged: `Depends(get_current_user)` remains on the same route name and `ApiResponse` model. Access was not loosened. Private tenant accounts are not read.

Tenant payload contract:

- `status`: `unavailable`
- `authorized`: `false`
- `authorization`: `not_authorized`
- `capture_authorized`: `null` (not a false authorized claim)
- `ledger_available`: `false`
- `enrollment`, clocks, amendment, cycle-4 diagnostic, operator request, fixture protocol, primary endpoint, and confidence: `null`
- `provenance.source` and artifact clocks: `null`
- `source_gaps`: `prospective_scope` with an explicit not-authorized reason
- `promotion`: `false`
- `plugin_live`: `regime_v2_only` as the locked policy constant, not a ledger read

No operator snapshot counts, receipt counts, ticker rows, or local artifact paths are returned.

The local operator route still calls `load_prospective_evidence(SKILL_DIR)`.

## Sibling Edge dossier review

`GET /api/research-desk/edge` still calls `load_edge_dossier(SKILL_DIR)`. That loader reads the operator-global stored study file, then emits aggregate historical fields only.

Read-only inspection of the current sanitized payload:

- `status=loaded`, `verdict=no_survivor`, `plugin_live=regime_v2_only`
- `experiment_ledger` is `{verdict, survivors, hypothesis_count}`
- `book_diagnosis` highlights omit the raw `D:\...` source path
- universe classification and limitations are copied; `membership_path` is not
- no absolute `D:\TradingBot` path remained in the serialized payload

The raw dossier file contains local absolute paths. Those paths are stripped by `load_edge_dossier` before the route returns. The remaining payload is treated as public aggregate historical study semantics and was left unchanged. Provenance still names the relative stored path `research/out/edge_discovery_dossier.json`, which is the existing historical desk contract.

## Verification

From `schwab_skill/`:

- `python -m ruff check webapp/routes/tenant_research_desk.py tests/test_tenant_research_isolation.py` — pass
- `python -m ruff format --check webapp/routes/tenant_research_desk.py tests/test_tenant_research_isolation.py` — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_tenant_research_isolation.py` — **3 passed**

The prior source assertion that required `load_prospective_evidence(SKILL_DIR)` on the tenant route was replaced. The new tests use a throwaway FastAPI app, mocked synthetic principals `synth-tenant-a` and `synth-tenant-b`, and a monkeypatch that fails if `core.prospective_evidence.load_prospective_evidence` is called. No live database, broker, or HTTP request to 8182 was used.

Protected SHA-256 after this pass:

- preregistration `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- amendment `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- evidence ledger `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`
- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, full `validate_all`, or promotion.

## Remaining blockers

- Running HTTPS 8182 and any SaaS process were not restarted. Disk routes and a live process can differ until an operator restart.
- Shared Edge UI still requests `/api/research-desk/prospective-evidence`. On a tenant process it will now render the unavailable headline and Unknown counts. That UI was not edited.
- Live JWT rejection was not exercised; isolation tests override `get_current_user` with synthetic principals and keep the source dependency assertion.
- Tenant Edge still serves the sanitized operator-global historical dossier. Wiki `tenant-dashboard-endpoints.md` still describes that shared study file and was not in this assignment.
- Prospective capture remains unmeasured: stored ledger still has no verified prospective conclusion. This isolation fix is not evidence of edge.

## Required next action

Keep these files uncommitted. After an operator-controlled restart, confirm the tenant prospective route returns the gap payload and the local operator route still reads the stored ledger. Do not promote. `plugin_live` stays `regime_v2_only`.
