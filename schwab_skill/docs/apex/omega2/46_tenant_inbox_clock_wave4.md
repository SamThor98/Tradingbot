# 46 - Tenant decision inbox clock wave 4

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / NO PROMOTION / LIVE UI UNVERIFIED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No checkout, commit, stash, reset, or push.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

## Overlap check

Owned files only:

- `webapp/routes/tenant_research_desk.py`
- `tests/test_tenant_decision_inbox_asof_wave4.py` (new)
- this report

Tenant `GET /api/decision-inbox` is in `webapp/routes/tenant_research_desk.py`. Other modules were not edited.

Before overwrite, the dirty tenant route was copied byte-for-byte to `%TEMP%\omega2_tenant_inbox_clock_wave4_3xdtnd64` and SHA-256 matched:

- `tenant_research_desk.py` `0de6b373b0182120d24250050c1084b885d6fd0c2210d92c91c36dbb57b55db3`

Prior dirty hunks on that route were kept: filing-scope isolation, `_cached_tenant_health`, JWT/`get_current_user`, and the report 34 prospective fail-closed payload. Local `webapp/routes/research_desk.py`, `core/decision_inbox.py`, UI, scanner, scoring, exits, quality gates, `threeMindsPaper.js`, and `agentMonitor.js` were not edited. Reports 26–37 and 43 were read.

## Auth and tenant boundary

`GET /api/decision-inbox` still requires `Depends(get_current_user)`. Access was not loosened. The GET still loads tenant last scan, tenant pending rows filtered by `user_id`, tenant health cache, and decision records from `_desk_dir(user.id)`. It does not call operator `_events`, operator `_last_scan`, operator `_portfolio`, `load_decision_records(SKILL_DIR)`, or `load_prospective_evidence`.

Report 34 isolation is unchanged: tenant `GET /api/research-desk/prospective-evidence` still returns the not-authorized gap payload and does not import the operator ledger loader.

`POST /api/decision-inbox` is unchanged and still writes a human record through `save_decision_record(_desk_dir(user.id), ...)`. It does not place an order.

## Implemented

Report 43 left the tenant GET omitting `as_of` and passing `events=[]` without the local fail-closed filing filter.

The read-only tenant GET now:

- Creates one timezone-aware UTC `as_of` per request and passes that same clock into `build_decision_inbox(..., as_of=as_of)`.
- Keeps production filing rows empty because filing intel tables are not tenant-scoped.
- If filing rows are supplied, copies them and keeps a verified claim only when `availability_verified is True` or `provenance_status == "verified"` **and** a timezone-aware `source_available_at` / `available_at` / `availability_at` exists at or before that `as_of`.
- Treats date-only clocks, naive clocks, `event_date`, and `created_at` as unverified. Those values are not rewritten into availability timestamps.
- Attaches the existing `filing_scope` source gap and limitation. Provenance source names tenant stores only.
- Leaves `item_count`, `review_due_count`, `review_due_count_shown`, and `items_capped` as `null` when scan, book, pending, or records are unknown. A known empty tenant book still reports `0`.
- Treats a missing tenant account session or a failed book/pending/scan/records load as unknown, not as a measured empty book.

Pending rows still expose only `ticker`, `status`, and `side`. No new sensitive record fields were added.

## Verification

From `schwab_skill/`:

- `python -m ruff check webapp/routes/tenant_research_desk.py tests/test_tenant_decision_inbox_asof_wave4.py` — pass
- `python -m ruff format --check` on those two files — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_tenant_decision_inbox_asof_wave4.py tests/test_tenant_research_isolation.py tests/test_decision_inbox_route_wave3.py` — **20 passed**

The new tests mount a throwaway FastAPI app, override `get_current_user` with synthetic principals `synth-tenant-a` and `synth-tenant-b`, and mock tenant scan/book/pending/records/heatmap/health/session loaders. They fail if operator `_events`, operator scan/portfolio loaders, `load_prospective_evidence`, live tenant heatmap fetch, or `load_decision_records` is called. They do not import `webapp.main`, do not call Schwab, and do not hit `https://127.0.0.1:8182/`.

Covered cases: JWT preserved; two tenants see only their own tickers; one aware `as_of` is passed; public payload still has `places_order: false`; production filing rows stay empty; date-only / naive / unverified / future clocks fail closed; verified historical `source_available_at` attaches only in the synthetic helper path; unknown sources null the counts; known empty sources keep `0`; POST still uses tenant `save_decision_record`; prospective route stays fail-closed.

Protected SHA-256 unchanged:

- `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`
- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, full `validate_all`, commit, or promotion.

## Limitations

- Live `FiEvent` still has no verified availability clock. Tenant GET also leaves filing rows empty, so live tenant inbox filing summaries stay unattached.
- A tenant without a linked account session now gets unknown book counts instead of a measured zero. That is fail-closed, not a live portfolio read.
- `_tenant_heatmap` can still refresh from a tenant Schwab session on a cache miss. Tests mocked that path. This pass did not add a live quote probe.
- Running HTTPS 8182 and any SaaS process were not restarted. Disk routes and a live process can differ until an operator restart.
- Dashboard renderer was not edited.
- Inbox theses remain canned templates. This pass is not CIO-ready evidence and not promotion evidence.

## Required next action

Keep these files uncommitted. After an operator-controlled restart, confirm tenant GET `/api/decision-inbox` returns one aware `as_of`, stays JWT-scoped, and still does not read the operator ledger. Do not promote. `plugin_live` stays `regime_v2_only`.
