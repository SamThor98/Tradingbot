# 31 - CIO decision-evidence swarm

Date: 2026-12-29. Status: **DEVELOPMENT / NO PROMOTION**. Isolated local research on `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. Shared inbox, filing-intel, wiki, ledger, and gate files were read and left unmodified.

## Overlap check
- Branch was already `dot/cio-evidence-readiness-20261229`. No checkout, commit, stash, reset, or push.
- `research/cio_decision_evidence_swarm.py`, `tests/test_cio_decision_evidence_swarm.py`, and this report were absent before writing.
- Dirty shared files already present, including `core/decision_inbox.py`, `core/filing_intel/changes.py`, and `core/filing_intel/llm.py`, were not edited.
- Prospective filing-receipt and UI work from reports 23-27 was left untouched.

## Implemented
New files only:
- `research/cio_decision_evidence_swarm.py`
- `tests/test_cio_decision_evidence_swarm.py`
- `docs/apex/omega2/31_decision_evidence_swarm.md`

The module is a pure completeness/readiness checker over synthetic thesis claims. Each claim must carry, without inference:
- source identity and availability
- timezone-aware `source_available_at`
- time horizon
- measurable change or catalyst
- falsifier
- contrasting interpretation
- explicit `missing_inputs` list
- fact versus inference labeling (`statement_kind`, `facts`, `inference`)
- provenance status

Historical as-of cutoff rejects naive or date-only clocks and any source available after `as_of`. Stale or unverified provenance fails closed. Duplicate and contradictory claims are flagged. The checker does not rank conviction or alpha, send decisions, or place orders. Inbox and filing-event projectors copy present runtime fields only.

## Verification
- `python -m ruff check research/cio_decision_evidence_swarm.py tests/test_cio_decision_evidence_swarm.py`: pass
- `python -m ruff format --check` on those two files: pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_cio_decision_evidence_swarm.py`: **13 passed**
- Full `validate_all`, live requests, LLM calls, broker calls, and dashboard restart: not run
- Protected SHA-256 unchanged:
  - preregistration `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
  - amendment `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
  - evidence ledger `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`
  - `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` (`plugin_live=regime_v2_only`)
  - `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` (`control_legacy` PF mean 1.089 / worst era 0.903)

Quoted, not recomputed: plugin LIVE stays `regime_v2_only`. Phase-1 `control_legacy` remains below floors 1.20 / 1.00. Empty books are not a profit factor.

## Integration boundaries
This pass does not wire the checker into `build_decision_inbox`, filing processing, desk routes, or the UI. Runtime integration would require a later operator-owned change to shared files. Until then:
- Inbox items remain canned thesis/evidence/risk strings from `core/decision_inbox.py`.
- Filing events remain `FiEvent` rows (`webapp/models.py`) produced by `core/filing_intel/changes.py` and `llm.py`.
- `project_inbox_item` and `project_filing_event` are offline adapters for synthetic copies of those shapes. They do not import or call the runtime modules.

## Top specific defects
These are disk-read defects in current shared sources. They were not patched in this pass.

1. **Inbox theses are templates, not evidence-complete claims.** Candidate rows set `thesis="Last-scan candidate. Rank is not a trade instruction."` and concatenate score plus filing summary into `evidence` (`core/decision_inbox.py` `_item` / candidate loop). Holding rows do the same with book/scan membership. No field exists for source identity, time horizon, measurable catalyst, falsifier, contrasting interpretation, missing inputs, or fact-versus-inference. A synthetic copy of that shape fails the checker with those fields missing.

2. **Inbox filing attachment is first-row, not as-of attested.** `event_by_ticker` keeps the first event per ticker (`core/decision_inbox.py`). The local route feeds `_events()`, which returns the latest 80 `FiEvent` rows by `event_date` with no as-of cutoff (`webapp/routes/research_desk.py`). Historical inbox reconstruction can therefore attach a later filing summary.

3. **Quote freshness is inferred and wall-clock based.** `quote_clock_stale` treats missing `quote_health.as_of` plus `quote_ok is True` as not stale, assumes UTC for naive timestamps, defaults the stale budget to 600 seconds, and ages against `datetime.now` rather than an evaluation as-of (`core/decision_inbox.py`). That is a live quote clock, not a historical evidence clock.

4. **Decision recency uses string comparison and last-write wins.** `_review_due` compares `scan_at > decided` and `event_date > decided[:10]` as strings. `_latest_by_ticker` keeps the last record in list order, not the latest `created_at`. `review_due_count` counts unsliced items while `items` is capped at 24.

5. **Filing diffs infer missing evidence and severity.** `_section_events` substitutes the first added/removed passage when `evidence` is empty, defaults direction to `neutral`, and `coerce_severity(..., 2)` invents severity 2 when the value is missing or invalid (`core/filing_intel/changes.py`, `core/filing_intel/llm.py`). `FiEvent` also defaults `direction="neutral"` and `severity=1` (`webapp/models.py`).

6. **Deterministic filing summaries infer type, direction, and impact.** `_guess_change_type` maps keywords to `buyback`/`bullish`, `going_concern`/`bearish`, and similar. `deterministic_change_summary` copies the first passage as both summary and evidence and writes `temporary_vs_structural="unclear"` and `floor_impact="none"` without measurement (`core/filing_intel/llm.py`). Those labels are inference presented beside filing text.

7. **Unverified LLM evidence is still stored, and cache hits skip re-verification.** `complete_json` tags unverified evidence but still returns the change. `changes.py` persists `evidence` and `tags_json` and does not persist `evidence_verified`. A cache hit returns the stored payload without re-running `evidence_verified` against current passages (`core/filing_intel/llm.py`).

8. **Historical filing processing can miss the as-of latest periodic and fail open on missing dates.** `process_changes` computes `_latest_periodic(filings)` on the unfiltered filing list, then skips diffs for non-latest 10-K/10-Q rows. A later filing after `as_of` can make the true as-of latest periodic look historical. `_in_event_window` returns True when `filing_date` is missing, uses `date.today()` when `as_of` is absent, and returns True on an unparsable cutoff (`core/filing_intel/changes.py`).

## Priorities
1. Keep this checker offline until inbox and filing schemas can store the required claim fields without inferred defaults.
2. Stop treating canned inbox thesis/evidence strings as CIO-ready claims.
3. Bind inbox filing attachment to an explicit as-of and source identity before any historical review.
4. Persist filing `evidence_verified`, refuse unverified evidence as a fact claim, and re-verify cache hits.
5. Make `process_changes` compute latest periodic filings inside the as-of set; fail closed on missing filing dates.
6. Do not promote, rank, or send decisions from incomplete, duplicate, contradictory, stale, or lookahead claims.

## Limitations
- Synthetic fixtures only. No live inbox records, filing database, or 8182 process were read for scoring.
- The checker flags missing epistemic fields; it does not repair runtime producers.
- Contradiction detection uses explicit polarity, measurable change, and falsifier equality. It does not parse natural-language negation.
- Date-only filing `event_date` values are not treated as availability timestamps.
- Wiki pages `wiki/cio-brain-evidence.md` and `wiki/cio-brain-gaps.md` still describe live 8182 inbox 404 / no-restart state from earlier probes. This pass did not re-probe 8182.
- No scanner, backtest, scoring, exit, quality-gate, plugin-mode, `.env`, or promotion change.

Next required action: keep the new files uncommitted; any runtime wiring belongs to a later shared-file owner after the claim schema exists. Do not treat a complete synthetic claim as live CIO evidence.
