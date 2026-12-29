# Project Apex — Wave III status

Updated: 2026-12-28. Workstream: security and integrity landed; visual/performance gates still open.

## Current workstream

Evidence and remaining closure. Do not label the desk production-ready.

## Completed

- Issue register and status documents created.
- Local operator auth fail-closed for private reads and writes.
- Discord typed-ticker modal and helper tests.
- Tab-agent manual approve sample/eligibility gate.
- Typecheck ratchet now 0 errors.
- PIT membership discovery, validation, per-date entry filter, honest labels.
- Gap-through stop fills at the open in base backtest replay.
- Independent financial reference tests.
- Health-deep first response is non-blocking and unverified until the probe finishes.
- Today after operator unlock showed Scan blocked and Schwab connected.

## Remaining

- XSS remainder, full workspace reconstruction, complete dark theme, viewport matrix.
- Backtest-hub payload still ~423 KB.
- Government-news and retest first probes still multi-second.
- `validate_all --strict --skip-backtest` failed on stale entry-timing Stage 2b evidence.
- Live Discord and live scan verification.
- Multi-era backtest after membership/exit-fill changes.

## Modified files

See Wave III evidence package. Operator-owned agent monitor, three-minds panel, and weekly last-scan preference were not overwritten.

## Decisions

- Did not write `WEB_API_KEY` into `.env`.
- Local operator key file is gitignored.
- Strategy thresholds, plugin modes, promotion floors, locked paper-book rules unchanged.
- December 9 ablation remains labeled not-edge.

## Tests

See `docs/apex/WAVE_III_EVIDENCE.md`.

## Blockers

- Operator must enter the local operator key after dashboard restart.
- Delisted price history incomplete.
- Stage 2b validator needs a fresh live scan.

## Next actions

1. Finish dark-theme contrast and workspace reconstruction.
2. Shrink backtest-hub payload without dropping history.
3. Move government-news/retest first compute off the request path without breaking fixture tests.
4. Re-run validate_all after a fresh scan.
5. Independent review of the Wave III diff.
