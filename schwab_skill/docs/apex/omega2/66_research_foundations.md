# 66 — Research Foundations + evidence library

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / NOT WIRED / NO PROMOTION**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty work was preserved. Owned files were new, so no overwrite backup was required.

This pass created only:

- `core/research_foundations.py`
- `webapp/static/modules/researchFoundations.js`
- `webapp/static/researchFoundations.css`
- `tests/test_research_foundations.py`
- `tests/js/researchFoundations.test.mjs`
- `docs/apex/omega2/66_research_foundations.md`

Driver Studies, Research desk, nav, routes, `index.html`, `readability.css`, scanner, scoring, backtest, exits, quality gates, ledgers, `.env`, and Schwab/order paths were not edited. The dashboard at `https://127.0.0.1:8182/` was not restarted.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

## Reference observed

The assigned CIO reference is a searchable categorized evidence library: annotated study cards with primary title/link/authors/date, mechanism, limits, proposed experiment, and a read-depth label; plus counts for annotated sources, planned experiments, baseline runs including failures, and explicit falsification conditions. This pass copied that information architecture only. It did not copy proprietary site text, branding, datasets, or unsupported metrics.

Local cards are original annotations of sources already cited in this repository (`core/scan_catalog.py`, `docs/INVENTED_EDGE_SWARM.md`, `docs/THREE_MINDS.md`, horizon-strategy notes) plus locked edge-discovery artifacts. Publisher DOI/SSRN/OUP/NY Fed pages were checked on 2026-12-29 for bibliographic identity and abstract text. No card is labeled `full_read`. Practitioner books stay `citation_only` with no URL. Paper performance figures were not imported as local results.

## What the assembler does

`core.research_foundations.assemble_research_foundations` is a pure payload builder.

1. Default `audience="tenant"` fail-closes with `tenant_scope_required` and reads no files.
2. Operator mode requires injected `skill_dir` and reads only the static allowlist below.
3. Tests inject `fixtures` keyed by allowlisted source ids. Unknown fixture keys are ignored.
4. Callers cannot pass an arbitrary path. Absolute paths are omitted from the payload.
5. Evidence-ledger output is counts only. Snapshot tickers and estimates are dropped.
6. Unknown numbers stay `null`. A stored `0` stays `0`. Placeholder phase-1 PF `0.0` on insufficient samples is ignored.
7. `promotion` is always false. The assembler does not place orders or call Schwab.

### Allowlisted sources

| Id | Relpath |
|---|---|
| `preregistration` | `research/edge_preregistration.json` |
| `cycle4_preregistration` | `research/edge_preregistration_cycle4.json` |
| `e1_amendment` | `research/edge_amendment_e1_m1_prospective.json` |
| `experiment_ledger` | `research/out/edge_discovery_experiment_ledger.json` |
| `dossier` | `research/out/edge_discovery_dossier.json` |
| `cio_verdict` | `research/out/edge_discovery_cio_verdict.md` |
| `cycle3_audit` | `research/out/edge_discovery_cycle3_audit.json` |
| `cycle4_ledger` | `research/out/cycle4/cycle4_experiment_ledger.json` |
| `cycle4_verdict` | `research/out/cycle4/cycle4_cio_verdict.md` |
| `evidence_ledger` | `research/out/prospective/evidence_ledger.json` |
| `data_readiness` | `research/out/prospective/data_readiness_audit.json` |
| `invented_edge` | `research/out/invented_edge_swarm.json` |
| `three_minds` | `research/out/three_minds.json` |
| `signal_edge_ledger` | `signal_edge_ledger.json` |
| `phase1_gate` | `phase1_progress_signal_gate.json` |
| `experiments_v2_analysis` | `validation_artifacts/omega2/experiments_v2/analysis.json` |

`research_foundations_contract()` returns this allowlist plus UI host suggestions.

## Disk smoke, operator audience, 2026-12-29

Read-only assemble against the current checkout. No network.

| Count | Value |
|---|---:|
| Annotated sources | 15 |
| Planned experiments | 8 |
| Baseline runs | 32 |
| Baseline failures | 30 |
| Falsification conditions | 15 |
| Evidence snapshots | 56 |
| Evidence events | 0 |

Read depths on disk: `abstract` and `citation_only`. Cycle-2 verdict `no_survivor`. Strongest candidate none. `C_dur_8_12` remains quarantined: examined 15 bps excess vs SPY −0.030123, development matched-peer excess −0.014272. Cycle-4 planned E/R/O/M hypotheses stay `UNMEASURED`. Evidence ledger status `capturing`, 56 snapshots, 0 events. Two baseline rows are not marked failed: quoted ledger books that cleared numeric floors. Those quotes still have `promotion: false`. Plugin LIVE stays `regime_v2_only`.

## UI contract

`researchFoundationsHtml(payload, uiState)` is pure. `bindResearchFoundations(root, handlers)` listens to native search/select controls and calls `onFilterChange({query, category, readDepth})` only.

`uiState`: `query`, `category` (`all` or a category id), `readDepth` (`all` / `full_read` / `abstract` / `citation_only`).

Native controls: `#researchFoundationsQuery` (`type="search"`), `#researchFoundationsCategory`, `#researchFoundationsDepth`. Links are HTTPS-only with `rel="noopener noreferrer"`. Unsafe schemes are dropped. Missing counts print `Unknown`. Stored zero prints `0`.

## Integration for root next wave

1. Add a Research host node, for example `#researchFoundationsSection` / `#researchFoundationsBody`.
2. Load `/static/researchFoundations.css` after `readability.css`.
3. Operator route may call `assemble_research_foundations(audience="operator", skill_dir=...)`. Tenant route must keep the default fail-closed audience and must not inject the operator skill root.
4. Render with `researchFoundationsHtml`. Re-render on `onFilterChange`. Do not invent PF, promotion, or full-read labels.
5. Keep nav/router wiring in root-owned files. Suggested aliases: `foundations`, `research-foundations`, `evidence-library`.
6. Do not expose snapshot rows, `.env`, credentials, or `validation_artifacts` paths beyond the allowlisted 2x2 analysis file.

## Validation

From `schwab_skill/`:

- `python -m ruff check core/research_foundations.py tests/test_research_foundations.py` — pass
- `python -m ruff format --check core/research_foundations.py tests/test_research_foundations.py` — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_research_foundations.py` — **8 passed**
- `node --test tests/js/researchFoundations.test.mjs` — **7 passed**

Covered: tenant fail-closed, operator skill-dir requirement, unknown vs zero, snapshot leak block, non-allowlisted fixture keys, search/filter/read-depth, C_dur quarantine, E1 UNMEASURED, escaped XSS, HTTPS-only links, native controls.

`validate_all.py` was not run. Live 8182 was not restarted, so the surface is unwired.

## Limitations

- No card is a full-paper review. Abstract labels mean the publisher abstract was checked, not the tables.
- Practitioner Weinstein / Minervini / O'Neil cards are citation-only.
- The catalog groups Bogousslavsky 2021 with the NY Fed overnight-drift post; the library keeps them as distinct sources.
- Three-minds 2020+ windows were labeled holdout at run time; later notes treat overlapping history as examined.
- Baseline-run count includes quoted historical ledger books and is not a new backtest.
- Tenant routes and Research nav were not wired in this pass.

## Required next action

Root integration may add the host, stylesheet, and a fail-closed tenant route. Keep Unknown as Unknown, keep `C_dur_8_12` quarantined, keep E1/M1 UNMEASURED, and do not promote. Plugin LIVE stays `regime_v2_only`.
