# WAVE 6 nav — Cursor report

Branch: `tb/w6-nav`  
Commit: `72228cc` (`feat(nav): unify grouped dashboard navigation with WCAG coverage`)

## What was built

The dashboard chrome is now one grouped research-platform nav: Home, Ticker, Research Desk, Ideas, Journal, Data, Intel, Lab, and System. The five existing screen modes (`operations` / `research` / `intel` / `diagnostics` / `backtest`) still drive visibility. Frozen `?screen=` and `?section=` aliases stay valid. New aliases `home`, `ideas`, `journal`, `ticker`, `data`, and `lab` map onto those modes.

Each group has a landing section plus a destination strip, so every listed panel is reachable in two clicks. Global ticker search opens the Research company file. Phone layout uses a five-tab dock plus a More sheet that includes Intel.

Redundant parked panels stay in the DOM. Old routes now land on the kept panel:

| Old route / section | Lands on |
|---|---|
| `?section=sectors` | `#researchSectorsSection` |
| `?section=movers` | `#researchScreenerSection` |

No user data was deleted. Trading logic, order placement, and Schwab execution were not changed.

Every major panel gets a one-line thesis help tooltip. Empty / error / loading states continue to use the existing `asyncState` and status-strip helpers. WCAG 2.2 AA coverage includes skip link, landmarks, visible focus, reduced motion, and axe-core over every primary screen at desktop and 390px.

## Files

Created:

- `schwab_skill/webapp/static/modules/platformNav.js`
- `schwab_skill/webapp/static/platformNav.css`
- `schwab_skill/tests/test_platform_nav.py`
- `schwab_skill/tests/js/platformNav.test.mjs`
- `schwab_skill/tests/a11y/test_platform_nav_a11y.py`

Modified:

- `schwab_skill/webapp/static/index.html`
- `schwab_skill/webapp/static/app.js`
- `schwab_skill/webapp/static/modules/router.js`
- `schwab_skill/webapp/static/modules/commandPalette.js`
- `schwab_skill/webapp/static/modules/shortcuts.js`
- `schwab_skill/webapp/static/modules/systemLanes.js`
- `schwab_skill/webapp/static/modules/researchEvidenceAuditCards.js`
- `schwab_skill/tests/test_static_router.py`
- `schwab_skill/tests/js/driverStudiesNavigation.test.mjs`
- `wiki/frontend-route-contract.md`

## Tests and results

From `schwab_skill/`:

- `python -m ruff check tests/test_platform_nav.py tests/a11y/test_platform_nav_a11y.py tests/test_static_router.py` — passed
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_platform_nav.py tests/test_static_router.py tests/test_research_tabs_contract.py tests/test_operator_status_contract.py` — 41 passed
- `node --test tests/js/platformNav.test.mjs tests/js/driverStudiesNavigation.test.mjs tests/js/researchColdDeepLinks.test.mjs` — 22 passed
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider -m a11y tests/a11y/test_platform_nav_a11y.py --tb=short` — 18 passed (9 desktop screens + 9 phone screens)

Axe fails the suite on serious or critical WCAG 2 A/AA / 2.1 AA / 2.2 AA violations. The harness serves the worktree dashboard on an ephemeral port and does not use 8000, 8182, 8183, or 8765.

## Gate status (quoted, not recomputed)

`schwab_skill/signal_edge_ledger.json`: `plugin_live` is `regime_v2_only`. Plugin LIVE stays blocked until a capped-replay re-audit is signed.

`schwab_skill/phase1_progress_signal_gate.json` is not present at the skill root. The only copy found is `schwab_skill/tests/fixtures/phase1_progress_signal_gate.json`, which ranks `control_legacy` as measured (`pf_mean_treatment` 1.1) and leaves the other listed configs unranked for insufficient sample. That fixture is not a live promotion verdict.

## Open issues

- The sibling ticker-hub slice is not on this branch. Ticker search currently opens the Research company file.
- Parked `#sectorsSection` and `#moversSection` remain in the DOM so old hash links still resolve; query aliases redirect to the kept boards.
- Intel stays a visible group so frozen `?screen=intel` and the unique `data-screen-mode="intel"` locator keep working.
- `python scripts/validate_all.py --profile local --strict --skip-backtest` was not run in this close-out.
- Live dashboard `https://127.0.0.1:8182` was not opened, per WAVE 6 isolation rules.
