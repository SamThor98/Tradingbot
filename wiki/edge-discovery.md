---
source: schwab_skill/research/edge_preregistration.json, schwab_skill/research/out/edge_discovery_dossier.json, schwab_skill/research/out/edge_discovery_cycle3_audit.json, schwab_skill/research/out/cycle4/cycle4_cio_verdict.md
created: 2026-12-29
updated: 2026-12-29
tags: [research, signal-edge, dashboard, dossier]
---

# Edge discovery

> Isolated research study for a falsifiable Stage 2 / weekly-growth candidate. The Research desk reads the stored cycle-2 dossier. The stored full-universe verdict is `no_survivor`. Cycle 4 diagnostic verdict is `no_credible_alpha`.

## Purpose

`edge_discovery_v1` is a preregistered research harness. Production strategy, plugin modes, and the signed [[signal-edge-ledger]] stay unchanged. The study writes `schwab_skill/research/out/edge_discovery_dossier.json` when a run stores that file.

The Research Edge tab inspects that stored dossier. It does not rerun the harness, invent a winner, or fill missing profit-factor numbers.

## Desk contract

| Surface | Path |
|---------|------|
| Local API | `GET /api/research-desk/edge` |
| Tenant API | `GET /api/research-desk/edge` (JWT) |
| UI | Research → Tools → Edge (`#researchEdgeSection`) |
| Deep links | `?section=edge`, `?section=research-edge` |

Loader: `core.research_desk.load_edge_dossier`. Missing file returns an ok payload with `status=missing`, `verdict=null`, and no invented metrics. A stored `no_survivor` verdict stays `no_survivor` and the strongest candidate is shown as none.

The desk shows stored blockers, invalidation criteria, book-diagnosis highlights, coverage, sample scope, and stored hypothesis scores when those fields exist. If `tickers_requested` is present and less than 2000, the tab says the stored dossier is a partial sample, not the full S&P 1500 measurement. A 50-ticker dossier is also labeled a smoke. 2020-2026 is examined evidence. It is not a holdout.

The live dashboard Python on port 8182 was not restarted in this cycle. Disk routes and the stored dossier are the evidence. Do not treat a live 8182 response as proof that the new Edge payload is being served until an operator restart.

## Stored full-universe measurement

Cycle-2 study process: `python scripts/run_edge_discovery.py --mode study`, started `2026-12-29T18:45:51Z`, finished `2026-12-29T19:02:02Z`, exit 0. Dossier `generated_at` `2026-12-29T19:02:02Z`. Cycle `2`. Amendment `edge_discovery_v1_amend_cycle2`.

Coverage: `tickers_requested` 2744, `tickers_loaded` 2727, `missing_bars` 17, `panel_rows` 666930, `panel_rows_after_embargo` 639478, weeks 612. Universe classification `partial_pit_spell_filtered`. Verdict `no_survivor`. Experiment-ledger verdict `no_credible_alpha`. Strongest candidate none. Promotion false. `plugin_live` remains `regime_v2_only`.

Preregistration sha256 `5430e9b5e09877586eefb37ea09d82ba9edd6312dba64658f311e0b0cb3e6575`. Amendment sha256 `826ffa2820895108ea87236090150a1bca4e4d3dff620a77a31e61525d3731cb`.

Two earlier overlapping full-universe processes started at `2026-12-29T18:27Z` and finished near `18:59Z`. They wrote the same output paths. The Cycle-2 panel was restored from `research/out/preserved_cycle3_full_panel/` after those runs overwrote `edge_discovery_panel.parquet`. Cycle-2 results and dossier timestamps are `19:02:02Z`.

The earlier 50-ticker smoke remains preserved under `research/out/preserved_pre_cycle2_overwrite/` and is not this measurement.

## CIO result

No preregistered hypothesis forecasts 13-week excess return versus SPY better than a simple 12-1 momentum control after costs, with a positive week-block CI, Holm survival, and a positive examined-window mean.

`C_dur_8_12` cleared the frozen development bar: n=2117, mean excess vs SPY +0.0100, CI95 [0.0012, 0.0195], Holm true. Examined-window mean excess was −0.0301 on n=2841. The examined-window rule rejects it. Development matched-peer excess was −0.0143. XLF contributed 87.6% of the development excess sum. These attacks are diagnostics, not new confirmatory tests.

Simple momentum itself had negative development excess vs SPY (−0.0127). Beating that control is not the same as positive alpha versus SPY.

B4 and B5 remain unmeasured. Amendment labels `B1_ttm_proxy`, `B1_q_growth`, and `B1_q_accel` were scored separately and were negative in development. Quarterly B1 is not the TTM proxy.

The single-portfolio trading simulation was not run. Predictive signal validity failed, so portfolio replay was not authorized.

## Cycle 4 diagnostic follow-up

Cycle 4 closed at `2026-12-29T19:20:39Z` with verdict `no_credible_alpha`. It is diagnostic only. Frozen cycle-2 hashes were unchanged. Thresholds were not retuned.

Date-weighted decomposition: development eligible equal-weight versus SPY −0.009208. `C_dur_8_12` development date-weighted excess −0.013226 versus trade-weighted +0.010016. `C_breakout` development selection +0.011939 did not survive the examined window.

PIT defects remain: 1087 blank-start rows, 17 missing-bar names, unmatched CIK 60 / ambiguous 47. Expectations mechanisms are UNMEASURED. Prospective capture is `awaiting_operator_data_authorization` with 0 events stored.

The Edge tab still reads only the cycle-2 dossier. It does not load `research/out/cycle4/`. See `schwab_skill/docs/apex/omega2/21_edge_discovery_cycle4.md`.

## Prospective E1/M1 capture and evidence hardening

The signed $0 capture plan supersedes the earlier awaiting-authorization state. First capture retained 56 consensus snapshots and zero real announced events; no live endpoint has been scored. The study remains UNMEASURED, and the older snapshots are provisional without verified receipt provenance.

Direct operator-checkout work hardened observation clocks, EPS-basis verification, exact fill handling, frozen amendment verification, bounded calendar fetches and atomic ledger writes. 105 selected pytest tests passed; typecheck ratchet is 0/0. The 8182 process has not been restarted. See `schwab_skill/docs/apex/omega2/23_prospective_evidence_hardening.md`. No change to promotion floors, plugin mode, or locked hypotheses.

### Receipt and observation follow-up

Finnhub's [earnings-calendar documentation](https://finnhub.io/docs/api#earnings-calendar) describes the endpoint EPS as non-GAAP; issuer-specific comparability and true release timing still need verification. New receipts retain normalized calendar contents and explicit-null actual evidence. Later fiscal-event observations are append-only and deduplicated; competing capture writers are blocked. 108 focused tests passed and typecheck remains 0/0. The 56 older snapshots are still provisional; zero events have been observed. See `schwab_skill/docs/apex/omega2/24_prospective_receipts_and_observations.md`.

## Artifact locations

| Artifact | Path |
|---|---|
| Preregistration | `schwab_skill/research/edge_preregistration.json` |
| Cycle-2 amendment | `schwab_skill/research/edge_amendment_cycle2.json` |
| Dossier | `schwab_skill/research/out/edge_discovery_dossier.json` |
| Results | `schwab_skill/research/out/edge_discovery_results.json` |
| Panel | `schwab_skill/research/out/edge_discovery_panel.parquet` |
| Experiment ledger | `schwab_skill/research/out/edge_discovery_experiment_ledger.json` |
| Cycle-3 audit | `schwab_skill/research/out/edge_discovery_cycle3_audit.json` |
| Universe audit | `schwab_skill/research/out/edge_discovery_universe_audit.json` |
| Smoke preservation | `schwab_skill/research/out/preserved_pre_cycle2_overwrite/` |
| Cycle-4 CIO verdict | `schwab_skill/research/out/cycle4/cycle4_cio_verdict.md` |
| Cycle-4 artifacts | `schwab_skill/research/out/cycle4/` |

## Prospective capture clock audit

December 29 report 25: candidate releases stay unverified until issuer evidence exists. Eligibility is evaluated using the last observed close before the release, not the capture-day close; the desk distinguishes candidates from verified eligible events. Peer quintiles remain unmeasured. 113 focused tests passed; no locked research or live configuration changes.

## CIO evidence desk readiness

Report 26 separates stored consensus receipts (56 provisional, zero verified) from event candidates, verified eligibility and unmeasured outcomes. Missing ledgers are unknown rather than empty; each evidence endpoint has independent failure and retry handling. Provenance includes recorded capture, ledger and audit timestamps. This is a read-only research view, not a promotion or a running collector. See `schwab_skill/docs/apex/omega2/26_cio_evidence_readiness.md`.

## Honest gaps

If the dossier is absent, unreadable, or records `no_survivor`, the UI says so. Floors in a stored dossier are display-only. Plugin LIVE stays gated by [[signal-edge-ledger]]. Blank membership starts, today's GICS, unmatched CIKs, and missing bars keep the universe at partial PIT. This is an exploratory spell-filtered study, not a PIT qualification study.

## December 29 integration checkpoint (18:55 CT)

Wave 3 reconciled the 2015 membership discrepancy: 924 members with any historical blank-start row vs 838 members whose actual covering spell has a blank start (86 difference). Neither repairs the historical universe or creates an independent holdout. Wave 4 uses explicit verified session clocks only; price-bar presence and a generic close assumption cannot certify event maturity. Stored evidence as of 2026-12-29T21:10:27Z remains 56 provisional consensus snapshots, zero verified receipts, zero candidate/eligible events and zero outcomes. Prospective E1/M1 is UNMEASURED, not zero performance; fixture maturity is synthetic. The locked parent/amendment and evidence ledger remained unchanged during development. Report 48 documents the clock contract. Historical verdict stays no_survivor/no_credible_alpha, phase-1 control legacy PF mean 1.089 / worst 0.903, below 1.20/1.00 floors. No promotion or live scoring.

## December 29 wave-six closure checkpoint

Wave 6 evidence contract separates real-only measurable/matured and peer counts from explicit synthetic fixture counts. Undocumented or malformed fixture flags are quarantined; missing counts, unavailable peer aggregation and unverified clocks remain Unknown. Operator-only historical and prospective evidence is not loaded or displayed for tenants. Stored prospective enrollment remains 56 provisional snapshots, zero verified receipts and zero real events. No forward sample, no return scoring, no promotion. See reports 53–56 and the subsequent final readiness report.

## Related Pages

- [[research-desk]] — Edge tab and `/api/research-desk/edge`
- [[cio-brain-evidence]] — disk evidence for the desk loader
- [[frontend-route-contract]] — `edge` and `research-edge` aliases
- [[local-dashboard-endpoints]] — local route list
- [[tenant-dashboard-endpoints]] — tenant route list
- [[signal-edge-ledger]] — signed promotion scoreboard
- [[webapp-dashboard]] — local operator UI on port 8182
- [[signal-scanner]] — production Stage 2 / VCP path left unchanged by this study

---

*Last compiled: 2026-12-29*
