# 44 - Combined wave-two verification and regression repair

Date: 2026-12-29. Status: **DEVELOPMENT / NO PROMOTION / NOT DEPLOYED**. Branch `dot/cio-evidence-readiness-20261229`.

Five completed wave-two workstreams independently passed 179 focused Python tests and 318 pure JS tests before wave-three edits. The sixth (filing clock) reported 19 focused tests passed, with one related regression due to a wall-clock fixture crossing UTC midnight.

## Integration repairs

- `tests/test_filing_intel_brief.py`: anchor test event and baseline to the same fixed Dec 29 as-of date rather than UTC wall-clock time. Sender is injected/mock, no actual notification. Test passed.
- `tests/js/cioDeskSwarmAudit.test.mjs`: assert exact new historical and prospective evidence aria-label and idle copy from report 38; retain exact route checks. 20 passed.
- Both overwritten test files were backed up to a unique temp directory and verified byte-for-byte before changes; no production code changed by this integration step.
- Independently ran filing LLM-cache and as-of tests with socket connections disabled: 16 passed. Existing shared fixture cache-writing tests not independently rerun by this step.

## Limitations

Wave three was submitted before filing finished, on explicitly disjoint files. Reports 38–43 still in progress or awaiting combined verification; no claim that the current source tree as a whole is ready. No order placement, execution, configuration change, restart, live request, payment or promotion occurred. Existing protected hashes had been checked unchanged at 18:35 CT; verify again after wave three.

After report 45 landed, updated one outdated wave-3 test boundary assertion to require the inbox renderer to own its actual evidence_readiness field, while still asserting the Research Desk renderers do not. Backups verified. Wave-3 Python 47 passed.
