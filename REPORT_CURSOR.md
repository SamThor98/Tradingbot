# Wave 5b pillarscreen — Cursor report

Branch: `tb/w5b-pillarscreen`  
Worktree: `D:\TradingBot_cio_w5b_pillarscreen`  
Date: 2026-12-31

## Goal

Redefine Pillar 4 from quality-growth to **Business about to inflect**, with the label read from shared config and scoring based on accelerating revenue, expanding margins, narrowing losses, and a Tier 1-2 catalyst. Heavy dilution still fails. Shrinking revenue is allowed only with a pending Tier 1 catalyst. Discord stays disabled by default.

## Files changed

### Core
- `schwab_skill/core/four_pillars_config.py` — config-driven Pillar 4 label lookup (`FOUR_PILLARS_CONFIG_PATH` → `config/four_pillars.json` → `config/catalyst_tiers.json`, fallback `Business about to inflect`)
- `schwab_skill/core/research_brief_pillars.py` — inflection scoring; emits `business_about_to_inflect` and still accepts legacy `quality_growth_business`
- `schwab_skill/core/research_briefs.py` — prior-period fundamentals, Tier 1 shrinking-revenue exception, `pillar_4_label` / `pillar_labels` on briefs
- `schwab_skill/core/four_pillar_screener.py` — dual Pillar 4 ids, shrinking-revenue exception, labels on snapshots

### API
- `schwab_skill/webapp/routes/four_pillar_screener.py` — `GET /api/four-pillar-screener` exposes `pillar_4_label` and `pillar_labels`

### Dashboard
- `schwab_skill/webapp/static/modules/fourPillarScreener.js`
- `schwab_skill/webapp/static/panels/fourPillarScreener.js`
- `schwab_skill/webapp/static/modules/researchBriefs.js`
- `schwab_skill/webapp/static/index.html`

### Tests
- `schwab_skill/tests/test_four_pillar_screener.py`
- `schwab_skill/tests/test_research_briefs.py`
- `schwab_skill/tests/js/fourPillarScreener.test.mjs`

## Tests run

Python: `D:\TradingBot\schwab_skill\.venv\Scripts\python.exe -m pytest -q` from `schwab_skill/`

| Suite | Result |
|---|---|
| `tests/test_four_pillar_screener.py` + `tests/test_research_briefs.py` | 36 passed |
| Combined targeted run (`test_four_pillar_screener.py`, `test_capital_flow_scanner.py`, `test_research_briefs.py`, `test_catalyst_tiers.py`, `test_static_router.py`) | **81 passed**, 2 warnings, 557.98s |
| Re-run of screener + briefs after type-only mypy fixes | 36 passed |

JS: `node --test tests/js/fourPillarScreener.test.mjs` — **5 passed**, 0 failed  
Also ran `tests/js/researchBriefs.test.mjs` after the brief renderer label change — 8 passed

Lint: `python -m ruff check` on touched Python files — **All checks passed**

Types: `python -m mypy` on `core/four_pillars_config.py`, `core/four_pillar_screener.py`, `core/research_brief_pillars.py`, `core/research_briefs.py`, `webapp/routes/four_pillar_screener.py`, `tests/test_four_pillar_screener.py`, `tests/test_research_briefs.py` — **Success: no issues found in 7 source files**

## Behavior notes

- Pillar 4 label is never hardcoded as Quality / Quality growth. Lookup order: `FOUR_PILLARS_CONFIG_PATH`, `schwab_skill/config/four_pillars.json`, `schwab_skill/config/catalyst_tiers.json`. Supported keys include `pillars.pillar_4.label`, `pillar_4.label`, `pillar_labels.pillar_4`, and list entries with `id=='pillar_4'` or `number==4`. If no file defines a label, the fallback is `Business about to inflect`.
- Pillar 4 score uses four checks: latest revenue growth > prior growth; gross or operating margin expanding; losses narrowing or already profitable; Tier 1-2 catalyst present in local Filing Intel. Pass remains score >= 4.
- Heavy dilution (`shares_yoy_pct` > 5 or a dilution/offering flag) still instant-passes and fails Pillar 4, including when a Tier 1 catalyst is pending.
- Shrinking revenue instant-passes unless a Tier 1 catalyst is pending. Tier 2 is not enough.
- Legacy pillar id `quality_growth_business` is still accepted on merge; new briefs emit `business_about_to_inflect` with `legacy_id`.
- Snapshot JSON and `GET /api/four-pillar-screener` include `pillar_4_label` and `pillar_labels`. The P4 chip/column renders that label.
- Discord: `FOUR_PILLAR_DISCORD_ENABLED` defaults off. Display/research only. No orders, no paid APIs, `$0` LLM spend.

## Caveats

- Live dashboard on `https://127.0.0.1:8182/` was not restarted. UI wiring is covered by static/JS tests.
- `config/four_pillars.json` is not in this worktree yet. Until the wave-5 shared config lands, the fallback label is used.
- Prior-period growth and margins come from an earlier `fi_fundamentals` row, optional snapshot keys, or cached companyfacts. Missing prior inputs stay unmeasured.
- Local Filing Intel 10-Q/10-K/earnings rows count as Tier 2 catalyst evidence because this slice has no separate pending-calendar feed.
- `phase1_progress_signal_gate.json` is not present at `schwab_skill/` in this worktree; only `tests/fixtures/phase1_progress_signal_gate.json` exists. This slice does not change scanner, backtest, scoring_rank_v2, exits, or quality gates.
- `signal_edge_ledger.json` still quotes `plugin_live: regime_v2_only`. This slice does not promote plugins.
- A full `validate_all.py --profile local --strict --skip-backtest` was not requested; verification followed the prompt's targeted pytest/ruff/mypy/node list.
