# 36 - Filing clock and evidence re-verification (wave 2)

Date: 2026-12-29. Status: **DEVELOPMENT / NO PROMOTION**. Isolated local work on `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No checkout, commit, stash, reset, or push.

## Overlap check

- Branch was already `dot/cio-evidence-readiness-20261229`.
- Owned files already contained the earlier `coerce_severity` hunks in `core/filing_intel/changes.py`, `core/filing_intel/llm.py`, and `tests/test_filing_intel_llm.py`. Those hunks were kept.
- Before overwrite, the three dirty owned files were copied byte-for-byte to `C:\Users\SAMTHO~1\AppData\Local\Temp\filing_clock_wave2_20261230T002745Z_aa0oogqr` and SHA-256 matched:
  - `changes.py` `42ca78803c62520577646c2b2091bc307a690d8efa8532dde4aca7df4fd12454`
  - `llm.py` `481cdcc40532fd9147b0d1a354f255fc7e178b9cc219df32edcb5b6763581438`
  - `test_filing_intel_llm.py` `65e0095327c65cc69d078cfa1db2460c9e868eae1975620df75bb889bb73f269`
- `tests/test_filing_asof_wave2.py` and this report were absent before writing.
- Shared inbox, routes, UI, scanner, scoring, exits, quality gates, `threeMindsPaper.js`, `agentMonitor.js`, ledger, gate, preregistration, and amendment files were not edited.

## Implemented

Report 31 defects 7 and 8, plus the evidence-labeling part of defects 5 and 6, without changing severity defaults, magnitude thresholds, keyword-to-direction maps, or trade behavior.

`core/filing_intel/changes.py`:

- Canonicalize as-of and filing clocks. Naive, malformed, and missing clocks fail closed.
- Date-only `filing_date` / `accepted_at` is calendar availability only. It is not treated as a precise timestamp.
- A precise as-of timestamp admits a date-only filing only when the filing calendar day is strictly before the as-of New York date.
- Missing filing date is unavailable, not in-window.
- Malformed supplied `as_of` returns `processed=0`, `as_of_valid=false`, `reason=malformed_as_of` and writes no diffs.
- Available original 10-K/10-Q rows are filtered by that cutoff **before** latest-periodic selection. Later filings and `/A` amendments cannot displace the as-of original.
- Diff events no longer substitute the first passage when LLM evidence is empty. Unverified or inference rows are tagged in `tags_json`.
- `coerce_severity(..., 2)` is unchanged.

`core/filing_intel/llm.py`:

- Cache hits re-run evidence checks against the **current** supplied passages before any verified label.
- Unverified quotes keep the stored text, set `evidence_verified=false`, and add `evidence_unverified`. Empty evidence is not filled from a passage.
- Deterministic fallback remains available, copies the first actual passage as an excerpt, and is labeled `statement_kind=inference` with `evidence_verified=false`. Existing `floor_impact="none"` and `temporary_vs_structural="unclear"` stay inference placeholders; no new impact estimate is written.
- Keyword type/direction guesses are unchanged and travel only as inference.

No database migration. `FiEvent` still has no `evidence_verified` column. Labels persist through existing `tags_json` and the in-memory LLM payload.

## Verification

From `schwab_skill/`:

- `python -m ruff check core/filing_intel/changes.py core/filing_intel/llm.py tests/test_filing_intel_llm.py tests/test_filing_asof_wave2.py` — pass
- `python -m ruff format --check` on those four files — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_filing_intel_llm.py tests/test_filing_asof_wave2.py tests/test_filing_intel_changes.py` — **19 passed**
- Related filing-intel brief/eval/api/cli: **22 passed**, **1 failed**. The failure is `tests/test_filing_intel_brief.py::test_empty_brief_posts_nothing_and_discord_is_mocked`. That test plants `event_date` from `datetime.now(timezone.utc)` while `as_of="2026-12-29"`. At run time UTC was `2026-12-30T00:40:03Z`, so the planted event date `2026-12-30` is after the brief date. Brief filtering was not edited in this pass.

Synthetic coverage added here: naive/malformed clocks, missing filing date, date-only versus precise as-of, precise `accepted_at` boundary, future 10-K not becoming latest, malformed `as_of` fail-closed, cache re-verification against current passages, empty LLM evidence not fabricated, deterministic fallback labeled inference.

Protected SHA-256 unchanged:

- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` (`plugin_live`: `regime_v2_only`)
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` (`control_legacy` PF mean 1.089 / worst era 0.903)
- `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`

Quoted, not recomputed: plugin LIVE stays `regime_v2_only`. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00. Empty books are not a profit factor.

No orders, Schwab calls, `.env` reads, paid APIs, LLM/network calls, dashboard restart, notification send, commit, or promotion. Full `validate_all` was not run.

## Remaining blockers

- Persist `evidence_verified` on `FiEvent` still needs a schema migration. This pass stopped at `tags_json` plus payload labels.
- `PROCESSING_VERSION` was not bumped. Filings already marked processed keep previously stored events until a later `full=True` reprocess.
- Inbox as-of attachment, canned theses, and quote-clock freshness remain in `core/decision_inbox.py`, which this assignment did not own.
- `_section_events` still defaults missing direction to `neutral`. Changing that default was left alone because it would alter stored event direction.
- Keyword type/direction inference in `_guess_change_type` is labeled inference and was not remapped.
- Already-cached LLM payloads are rechecked on read; the cache row itself is not rewritten.
- Live HTTPS 8182 was not restarted. Runtime consumers still see the previous process until an operator restart.
- Report 31 inbox and desk historical reconstruction remain unwired.

## Required next action

Keep these files uncommitted. Do not promote. A later owner can add a nullable `evidence_verified` column and bump processing version if stored events must be rebuilt. Plugin LIVE stays `regime_v2_only`.
