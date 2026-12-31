# 43 - Decision inbox route wave 3

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / NO PROMOTION / LIVE UI UNVERIFIED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No checkout, commit, stash, reset, or push.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

## Overlap check

Owned files only:

- `webapp/routes/research_desk.py`
- `tests/test_decision_inbox_route_wave3.py` (new)
- this report

Before overwrite, the dirty operator route was copied byte-for-byte to `%TEMP%\omega2_inbox_route_wave3_20261229T184140Z_6cd59241` and SHA-256 matched:

- `research_desk.py` `D8AF6A3D4A73A99128E14E2F0EF344ADEB7E7F5F096AF216D5B1D73C05EBAB81`

Prior dirty hunks on that route were kept: `load_prospective_evidence` / `GET /api/research-desk/prospective-evidence`, and `_cached_health_deep()` on the inbox GET. `core/decision_inbox.py`, filing intel, tenant route, UI, and existing shared tests were not edited. Concurrent reports 38–40 were left untouched. Reports 26–37 were read.

## Auth and tenant boundary, inspected not loosened

Local `GET /api/decision-inbox` lives in `webapp/routes/research_desk.py`. The router still uses `dependencies=[Depends(_require_api_key_if_set)]`. The GET handler itself has no extra `Depends` and no tenant JWT. That matches the existing local operator contract.

Tenant `GET /api/decision-inbox` remains in `webapp/routes/tenant_research_desk.py` with `Depends(get_current_user)`. This pass did not edit that file. Tenant inbox still omits `as_of` and still passes `events=[]`.

`POST /api/decision-inbox` is unchanged and still writes a human record through `save_decision_record`. It does not place an order.

## Implemented

Report 37 left the live local GET omitting `as_of`, so quote aging used wall clock and filing attachment could not use the assembler's historical cutoff.

The read-only GET now:

- Creates one timezone-aware UTC `as_of` per request and passes that same clock into `build_decision_inbox(..., as_of=as_of)`.
- Copies `_events()` rows and keeps a verified filing claim only when `availability_verified is True` or `provenance_status == "verified"` **and** a timezone-aware `source_available_at` / `available_at` / `availability_at` exists at or before that `as_of`.
- Treats date-only clocks, naive clocks, `event_date`, and `created_at` as unverified. Those values are not rewritten into availability timestamps.
- Leaves unverified rows in the assembler input so missing availability stays labeled `Filing availability is Unknown. Stored filing date is not a verified release clock.`
- Appends an explicit limitation when stored filing rows exist and none have a verified historical availability clock.
- Keeps the public GET path, `ApiResponse` envelope, `cache` attachment, and existing heatmap/portfolio/scan/pending/health-cache loaders.

No database migration, new table, filing-intel write, Schwab call, LLM call, or live quote probe was added. `_events()` still reads the existing latest-80 `FiEvent` rows. Other desk routes still call `_events()` unchanged.

## Verification

From `schwab_skill/`:

- `python -m ruff check webapp/routes/research_desk.py tests/test_decision_inbox_route_wave3.py` — pass
- `python -m ruff format` then `--check` on those two files — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_decision_inbox_route_wave3.py` — **7 passed**

The new tests mount a throwaway FastAPI app, override the local API-key dependency with a synthetic operator, and mock heatmap, portfolio, scan, pending, events, health cache, and decision records. They fail if `_fetch_heatmap` is called. They do not import `webapp.main`, do not call Schwab, and do not hit `https://127.0.0.1:8182/`.

Covered cases: router auth preserved; GET has no tenant JWT; one aware `as_of` is passed; public payload still has `places_order: false`; date-only `event_date` / `created_at` / date-only `available_at` do not attach; verified historical `source_available_at` attaches; future, naive, and unverified clocks fail closed; POST still uses `save_decision_record`.

Existing shared tests, including `tests/test_decision_inbox.py`, were not edited and were not rerun in this pass.

Protected SHA-256 unchanged:

- `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`
- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, full `validate_all`, commit, or promotion.

## Remaining schema blockers

Live `FiEvent` (`webapp/models.py`) stores `event_date` as `String(10)` and `created_at` as ingest time. It has no `available_at`, `source_available_at`, `availability_verified`, or `evidence_verified` column. `model_to_dict` therefore cannot emit a verified availability clock. Until a later schema owner persists those fields, live inbox GET will keep filing summaries unattached and labeled Unknown.

`FiFiling.accepted_at` exists on a different table and may itself be a date-only fallback from `filingDate`. This pass did not join that table, because that would add I/O and still would not prove a verified release timestamp.

Other remaining gaps, outside this ownership:

- Tenant inbox GET still omits `as_of`.
- Inbox theses remain canned templates. `evidence_readiness` stays unknown.
- Dashboard renderer was not edited, so the UI still may not show the new limitation or `filing_available_at`.
- The local GET still uses the existing heatmap and portfolio loaders. Those loaders were mocked in tests and were not rewired.
- Running HTTPS 8182 was not restarted. Disk source and the live process can differ until an operator restart.

## Offline validation

From `schwab_skill/`, with no dashboard, broker, or network:

```powershell
python -m ruff check webapp/routes/research_desk.py tests/test_decision_inbox_route_wave3.py
python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_decision_inbox_route_wave3.py
```

Do not use port 8000. Do not treat a synthetic verified fixture clock as live filing evidence.

## Required next action

Keep these files uncommitted. A later schema owner may persist verified filing availability clocks. A later tenant-route owner may pass an aware `as_of` on the SaaS inbox GET. Do not promote. `plugin_live` stays `regime_v2_only`.
