# 47 — Guide contract wave 4

Date: 2026-12-29. Status: **WIKI UPDATED / GUIDE PAYLOAD UNCHANGED / NO PROMOTION / LIVE UI UNVERIFIED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No checkout, commit, stash, reset, or push.

Ledger quote, unchanged from disk: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00. `phase1_progress_signal_gate.json` still ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903** (`sample_status=measured`). Empty books are not a profit factor. This report does not score a new return.

## Overlap check

Owned files only:

- `core/research_desk.py` — inspected; **not edited**
- `wiki/frontend-route-contract.md`
- `wiki/research-desk.md`
- `tests/test_research_guide_wave4.py` (new)
- this report

Before overwrite, the two wiki files were copied byte-for-byte to `%TEMP%\omega2_guide_contract_wave4_20261230T004602Z_2e38a72a` and SHA-256 matched:

- `wiki/frontend-route-contract.md` `01B2B3A8F762C8C1DC76BA9349B9CE950D6DC937807698930930D565F41F1123`
- `wiki/research-desk.md` `3578E1330C4C9B664774C1880FEDC2C2E52F29D5E6D2C0712E857A8E73B53A6A`

`wiki/research-desk.md` already contained concurrent hunks: cycle-2 coverage/sample-scope copy, tenant scan-status summary, inbox health-cache wording, and decision-inbox test notes. Those hunks were kept. `wiki/frontend-route-contract.md` was clean at the start of this pass.

`core/research_desk.py` is dirty with concurrent `load_edge_dossier` coverage and hypothesis-row hunks. It contains no `guide` string and no guide builder. Those hunks were left untouched.

Shared routes, `index.html`, CSS, Research Desk JS, scanner, scoring, exits, quality gates, `threeMindsPaper.js`, `agentMonitor.js`, ledgers, preregistration, amendment, and the prospective evidence ledger were not edited.

Reports 26–38 were read. Report 38 remaining UX-16 items were the route-wiki historical-only note and the missing Guide Edge/prospective step.

## Guide builder location

The live read-only guide is **not** in `core/research_desk.py`.

Precise unowned location:

- `schwab_skill/webapp/routes/research_desk.py` `research_guide()` at `GET /api/research-desk/guide` (disk lines 929–972)
- `schwab_skill/webapp/routes/tenant_research_desk.py` `tenant_research_guide()` reuses that function (disk lines 662–667 at the last read of this pass; a concurrent writer moved those lines)
- Renderer: `webapp/static/modules/researchDesk.js` `guideHtml()` prints `steps[].title` and `steps[].body` only

Assignment fallback: because the builder sits outside `core/research_desk.py`, this pass edited wiki only and did not change shared routes. Adding an unused core helper would not change the live payload.

Disk guide steps remain: `brief`, `map`, `sectors`, `screener`, `company`, `notes`, `inbox`. There is no Edge / prospective step and no `?section=edge` alias in that payload.

## Implemented

Wiki completion of the remaining UX-16 documentation:

| Surface | Change |
|---|---|
| `wiki/frontend-route-contract.md` | `edge` / `research-edge` note is now `historical discovery dossier and prospective evidence`. Aliases still resolve to `#researchEdgeSection`. Added measured-versus-unmeasured Edge guidance, historical `no_survivor` / diagnostic versus prospective data-readiness, zero versus Unknown, operator versus tenant scope, and no promotion. Recorded that disk guide steps still omit Edge. |
| `wiki/research-desk.md` | Edge is documented as two stores. Guide journey names the unowned builder, the missing Edge step, and the frozen alias fallback `?section=edge` / `?section=research-edge`. Concurrent coverage and inbox hunks were preserved. |

Proposed later route step, **not applied** because the builder is unowned:

- `id`: `edge`
- `title`: `Edge`
- `body`: Open Edge (`?section=edge` or `?section=research-edge`). Historical `no_survivor` or diagnostic results are examined evidence, not a holdout. Prospective E1/M1 is data-readiness: stored zeros print `0`, missing or malformed counts stay Unknown, and `UNMEASURED` is not a pass. Operator and tenant prospective scope stay distinct. Nothing here promotes a plugin or places an order.

Route names and aliases were not changed. No new routes.

## Verification

From `schwab_skill/`:

```powershell
python -m ruff check tests/test_research_guide_wave4.py
python -m ruff format --check tests/test_research_guide_wave4.py
python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_research_guide_wave4.py
python scripts/validate_docs_governance.py
```

Results:

- `python -m ruff check tests/test_research_guide_wave4.py` — pass
- `python -m ruff format --check tests/test_research_guide_wave4.py` — already formatted
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_research_guide_wave4.py` — **9 passed**. Two later re-runs after concurrent tenant-route hash changes also **9 passed**.
- `python scripts/validate_docs_governance.py` — **0 errors, 27 warnings**. Warnings are pre-existing unindexed wiki backup pages. This pass did not edit `wiki/index.md`.

Full `validate_all` was not run. No live request was made. No FastAPI app import.

Protected SHA-256 after this pass:

- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` (`plugin_live`: `regime_v2_only`)
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` (`control_legacy` PF mean 1.089 / worst era 0.903, `sample_status=measured`)
- `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`
- `core/research_desk.py` `fb4b1fa6502032f56d1fd5b70428e5fa4c97f6c796752f8ebcbb1aa3d773bb34` (unchanged by this pass)
- `webapp/routes/research_desk.py` `c926ddba01249d980ef3c8c84051c8aaed964cc9bc8a0773565e528656a3987d` (unchanged by this pass)
- `webapp/routes/tenant_research_desk.py` started at `0de6b373b0182120d24250050c1084b885d6fd0c2210d92c91c36dbb57b55db3`, later read `355325f79f1c54bc8932d419c360ac2c4e558624d5fbcba4fbde41f080b5020d`, and last read `75e9e934ff3c21f655b33d25996f79def84f77833ebd46dde8fabf31f60bf66c`. This pass did not edit that file. `tenant_research_guide()` still reuses `research_guide()`.

Post-edit owned hashes:

- `wiki/frontend-route-contract.md` `c3c508ff70c1aa2bf9876496548f13911a29b627aef1cc167ecb2bebad601373`
- `wiki/research-desk.md` `825dbb473a1f8d7ed49f8d5e3bfb1c9f00097ad7afd65cd6f223183e7f6c80c0`
- `tests/test_research_guide_wave4.py` `de3fabc4bf12ef7f5b2eeee0a48d296e807c7172b18462998f68dd31d9edff28`

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, commit, stash, or promotion.

## Limitations

- The Research Guide API still has no Edge / prospective step. UX-16 is complete in wiki copy only. The live Guide tab will keep omitting Edge until a later owner edits `webapp/routes/research_desk.py` `research_guide()`.
- `guideHtml()` does not render links. A later route step can only mention the alias in body text unless a separate renderer owner adds anchors.
- Live `https://127.0.0.1:8182/` was not restarted, reloaded, or visually inspected. Wiki and source tests are not a deployed UI result.
- Tenant `GET /api/research-desk/edge` still serves the sanitized operator-global historical dossier. That route was not edited by this pass. A concurrent writer changed `tenant_research_desk.py` during this pass; the guide reuse contract still holds.
- `wiki/local-dashboard-endpoints.md` and `wiki/tenant-dashboard-endpoints.md` still describe Edge as a stored dossier only. Those pages were outside this ownership.
- Plugin LIVE stays `regime_v2_only`. This pass is not promotion evidence.

## Required next action

Keep these files uncommitted. A later owner of `webapp/routes/research_desk.py` may add the Edge guide step above without renaming aliases. After an operator-controlled 8182 restart, remeasure Guide and Edge copy on disk identity. Do not promote.
