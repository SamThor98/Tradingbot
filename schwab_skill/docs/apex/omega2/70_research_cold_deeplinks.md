# 70 — Research cold deep links

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / NOT PROMOTED / LIVE 8182 UNVERIFIED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty work was preserved. No checkout, commit, stash, reset, or push. Dashboard `https://127.0.0.1:8182/` was not restarted. `webapp/static/app.js` was not edited.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a new return.

## Overlap check

Owned files:

- `webapp/static/modules/router.js`
- `tests/test_static_router.py`
- `tests/js/driverStudiesNavigation.test.mjs`
- `tests/js/researchColdDeepLinks.test.mjs` (new)
- this report

Before overwrite, the three existing owned files were copied byte-for-byte to `%TEMP%\omega2_research_cold_deeplinks_20261230T023515Z` and SHA-256 matched:

| File | Pre-edit SHA-256 | Bytes |
|---|---|---|
| `webapp/static/modules/router.js` | `b18e034bfdda858903a66bc66cad59f3607e73b08c7ca43e1582a28b618f5ac5` | 14708 |
| `tests/test_static_router.py` | `5cff1cbd7122b8bf8469e4f9f857d31e2768385568b7eabb41bc84020a86c51f` | 13979 |
| `tests/js/driverStudiesNavigation.test.mjs` | `77a382cee601c477685bb739c6a38db5320a38d38fa7cfe9e6b67a5b17ab76cf` | 7897 |

`webapp/static/app.js` stayed unread for edit. SHA-256 before and after: `755b4e518ef8feb129bbe1f826a23879bc49937419a4d85830433814a57e6e50`. Trade controls, routes, scanner, scoring, backtest, exits, quality gates, `.env`, plugin modes, and ledgers were not changed.

## Defect

Report 68 left cold Research deep links landing on Today. `app.js` boots `installRouter()` before `applyScreenMode()`. `getScreenModeFromUrl()` honors `?screen=research`, otherwise it infers from `SCREEN_SECTIONS`. Operator-owned `SCREEN_SECTIONS.research` still omits `researchEdgeSection`, `researchDriverStudiesSection`, `researchFoundationsSection`, and `researchSourceCoverageSection`. A cold `#researchDriverStudiesSection` or `?section=foundations` therefore opened Today, where `body.ui-screen-operations .research-surface` hides the host.

The frozen contracts also failed for ownership reasons:

- `tests/test_static_router.py` exact alias map omitted the Driver / Foundations / Data Sources aliases.
- The same file required every alias target to appear in `SCREEN_SECTIONS`, with only a blanket `researchEdgeSection` exemption.
- `tests/js/driverStudiesNavigation.test.mjs` still expected Drivers immediately before Guide.

## Repair

`router.js` now owns an explicit `RESEARCH_CANONICAL_SECTION_IDS` list. Only those ids and their frozen aliases are rewritten. `installRouter()` calls `canonicalizeResearchDeepLink()` before the existing `?section=` rewrite and hash handler, so the URL is `?screen=research#canonicalId` before `app.js` infers the screen.

Preserved:

- OAuth / magic-link hashes
- unrelated `?section=` aliases such as `scan`
- other query parameters such as `ticker` and `lane`
- legacy alias targets

After boot, a Research hash that `app.js` cannot infer still needs the Research screen. `handleRouteHash()` first canonicalizes the URL. If a screen class is already applied and Research is not active, it prefers the existing Ctrl+2 shortcut (`applyScreenMode("research", { updateUrl: true })`, hash kept). If that shortcut is unavailable, it clicks `.screen-switch-btn[data-screen-mode="research"]` and restores the canonical hash, because that button uses `resetHash: true`. A re-entry guard prevents a reset loop. Boot does not click or dispatch, because `applyScreenMode()` has not run yet and the rewritten `?screen=research` is enough.

## Contract updates

`EXPECTED_ALIASES` gained the exact additions already present in `router.js`:

- `drivers`, `driver-studies`, `research-drivers`, `research-driver-studies` → `researchDriverStudiesSection`
- `foundations`, `research-foundations` → `researchFoundationsSection`
- `sources`, `source-coverage`, `data-sources` → `researchSourceCoverageSection`

The screen assertion no longer blanket-exempts `researchEdgeSection`. Edge, Drivers, Foundations, and Data Sources must appear in `RESEARCH_CANONICAL_SECTION_IDS`, and `router.js` must set `?screen=research`. Legacy targets still have to resolve through `SCREEN_SECTIONS` or the existing nested / workspace-intro exemptions.

Tools-rail order is now Drivers, Foundations, Data Sources, Guide.

## Verification

From `schwab_skill/`:

```powershell
python -m pytest -q --override-ini addopts= -p no:cacheprovider -p no:conftest tests/test_static_router.py --tb=short
```

Result: **9 passed**.

```powershell
node --test tests/js/router.test.mjs tests/js/driverStudiesNavigation.test.mjs tests/js/researchColdDeepLinks.test.mjs tests/js/researchEvidenceToolsIntegration.test.mjs
```

Result: **28 passed**.

```powershell
node --test tests/js/*.test.mjs
```

Result: **471 passed, 0 failed, 2 skipped**.

```powershell
python -m ruff check tests/test_static_router.py
python -m ruff format --check tests/test_static_router.py
```

Result: pass.

Post-edit owned hashes:

| File | SHA-256 | Bytes |
|---|---|---|
| `webapp/static/modules/router.js` | `05c177d8424933f4b02f861f54a711ca68014fff023b9ba90501555a2b4ece13` | 20955 |
| `tests/test_static_router.py` | `49f4daad4be644dbb3df3157f3f3e13323b1d326f9d3d91db40d9c74e89cb80e` | 16112 |
| `tests/js/driverStudiesNavigation.test.mjs` | `56fc3b9e808dabcdffb721b4043fa104ac9cf9e6c40abf2a111ac39469664116` | 8223 |
| `tests/js/researchColdDeepLinks.test.mjs` | `c134c44f59a747481969891e055562928c11ddc734e2e1ad35726df4d20ddf19` | 11200 |

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, `validate_all`, commit, or promotion.

## Limitations

- Live `https://127.0.0.1:8182/` was not restarted, reloaded, or visually inspected. Source and Node contract tests are not a deployed UI result.
- `app.js` `SCREEN_SECTIONS` still omits the four Research hosts. Cold links now depend on the router writing `?screen=research` before screen inference.
- After boot, Research screen switching uses the existing Ctrl+2 path or the Research tab button. The command-palette Research action was not invoked.
- Static files on 8182 are served no-cache, but this pass did not open the live dashboard.

## Required next action

1. After an authorized dashboard restart, open `https://127.0.0.1:8182/?section=drivers`, `?section=foundations`, `?section=data-sources`, and `?section=edge` and confirm the Research screen and the matching tab.
2. The `app.js` owner may still add the four hosts to `SCREEN_SECTIONS`. That is no longer required for cold `?screen=` inference.
3. Do not treat cache completeness or literature cards as predictive validity or promotion evidence.
