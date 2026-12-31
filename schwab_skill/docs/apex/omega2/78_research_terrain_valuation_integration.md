# 78 — Research terrain and valuation integration

Date: 2026-12-29 Central / 2026-12-30 UTC. Status: **INTEGRATED LOCALLY / PREFILL TARGET GUARD REPAIRED / RESEARCH-ONLY / NO PROMOTION**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Dashboard `https://127.0.0.1:8182/` was not restarted.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a trading book and does not compute a tradable valuation.

## Owned files

- `webapp/static/modules/researchTabs.js`
- `webapp/static/modules/router.js`
- `webapp/static/index.html`
- `webapp/static/panels/researchDesk.js`
- `webapp/routes/research_desk.py`
- `webapp/routes/tenant_research_desk.py`
- `tests/js/researchTerrainValuationIntegration.test.mjs`
- `tests/test_research_terrain_valuation_integration.py`
- frozen nav/alias expectations in `tests/test_static_router.py`, `tests/js/driverStudiesNavigation.test.mjs`, `tests/js/researchColdDeepLinks.test.mjs`
- this report

`webapp/static/app.js` sha256 remains `755b4e518ef8feb129bbe1f826a23879bc49937419a4d85830433814a57e6e50`. Shared `valuationWorkbook.js` was not edited; the concurrent UI owner remains active.

Backup before the first integration:

`%TEMP%\omega2_research_terrain_valuation_integration_20261230T025259Z`

Backup before the prefill target-guard repair:

`%TEMP%\omega2_valuation_prefill_target_guard_20261230T025726Z`

| File | Pre-repair SHA-256 | Bytes |
|---|---|---|
| `researchDesk.js` | `4db36faa9aab11aa52d7b78735f8d8b4f4aec62f04a0441a256ed492df73c43b` | 58855 |
| `researchTerrainValuationIntegration.test.mjs` | `d195ff3a8532bab5e5d28df51e157a7f252da946891554a4571aabeb9437f718` | 11973 |
| `test_research_terrain_valuation_integration.py` | `d9918879c431125900e89b4a793f05922fcfaae859dbf638e049e6fb3839250d` | 9649 |

## Integration

First-class Research tabs `terrain` and `valuation` sit after Guide. Aliases `market-sandbox`, `research-terrain`, `valuation-workbooks`, and `research-valuation` canonicalize before app boot. Hosts are `researchMarketTerrainSection/Body` and `researchValuationWorkbookSection/Body`. Original Quick Check pricing remains.

Operator `GET /api/research-desk/market-terrain` injects only the fixed compact dir, accepts horizon 1|5|20, and allowlists `selected`. Tenant JWT returns explicit unavailable with no operator artifacts. Operator `GET /api/research-desk/valuation-prefill` injects only `compact_dir` and `data/sec/companyfacts.zip`. Tenant prefill fail-closes with `tenant_local_reads_forbidden`.

Valuation workbook state stays in the browser. Blank is the default. Demo loads only after an explicit click. Prefill candidates are preview-only until the operator applies selected empty fields.

## Prefill target defect

Independent audit found that a prefill request captured generation but not the selected company id, and Apply ignored `event.companyId`. A delayed response or leftover preview could be applied to another blank company.

Host repair in `researchDesk.js`:

1. Record target `selectedId`, ticker, exact `asOf`, and request generation.
2. Clear the old payload on request and set loading.
3. Invalid request also invalidates the prior generation.
4. Changing selected company, add, remove, load, replace, or cancel invalidates generation and clears the preview.
5. Accept a response only when generation, target, current `selectedId`, and returned ticker/as-of all match.
6. Explicit Apply requires `event.companyId`, current `selectedId`, and payload ticker/as-of to match the request target. Stale mismatch is rejected.
7. Existing actuals are kept. Cover shares and diluted weighted-average shares are not auto-filled while share/price basis is uncertified.
8. Candidate provenance stays visible only for the matching target.

The host stamps `data-vw-selected` on `researchValuationWorkbookBody` so the existing bind contract can pass the current company id without editing the shared UI module.

## Actual bounded sample, as_of 2026-12-29

Operator terrain, cached compact data: 11 sectors and 7 themes measured. Encoded payload stayed inside the 30–45 KB bound used by the integration test.

Operator NVDA prefill, one ZIP member, no extract:

- tag `Revenues`
- period end **2026-01-25**, filed **2026-02-25**, accession **0001045810-26-000021**, `fy` **2026**
- raw **215,938,000,000**
- `host_apply.automatic_workbook_write` false, `share_auto_apply` false, cover shares `auto_apply` false, share/price mismatch true

The earlier 2022 NVDA revenue tag is not the selected annual fact on this cutoff.

## Validation

From `schwab_skill/`:

```text
python -m ruff check webapp/routes/research_desk.py webapp/routes/tenant_research_desk.py tests/test_research_terrain_valuation_integration.py tests/test_static_router.py
python -m pytest -q --noconftest tests/test_research_terrain_valuation_integration.py tests/test_static_router.py tests/test_research_evidence_tools_integration.py tests/test_valuation_workbook_sources.py
node --test tests/js/researchTerrainValuationIntegration.test.mjs tests/js/driverStudiesNavigation.test.mjs tests/js/researchColdDeepLinks.test.mjs
node --test tests/js/*.test.mjs
```

Results: ruff clean. Pytest **44 passed**. Targeted Node **26 passed**. Full Node, after the concurrent valuation UI owner landed additional tests, **560 tests, 555 passed, 5 skipped, 0 failed**. Tests blocked dotenv and network. No dashboard restart, no live orders, no plugin-mode change.

## Required next action

Independent root/visual acceptance on `https://127.0.0.1:8182/` after an authorized restart. Do not promote plugins. Plugin LIVE remains `regime_v2_only`.
