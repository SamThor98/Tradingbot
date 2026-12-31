# 49 - Decision inbox renderer safety follow-through

Date: 2026-12-29. **DEVELOPMENT / NOT DEPLOYED / NO PROMOTION**. On `dot/cio-evidence-readiness-20261229`, uncommitted. Original source and test files copied byte-for-byte and SHA-256 checked before changes.

After report 45, direct local integration review found rendered company/pending hrefs merely escaped, not navigation-validated. The read-only renderer now accepts only the existing exact same-origin company route matching a bounded ticker and existing exact pending route; unsafe schemes, protocol-relative destinations and mismatched symbols render unavailable text. Malformed input rows are filtered; unknown review status is labeled unknown. ISO timestamp validation rejects impossible dates and time components; scan clock uses aware timestamps; filing availability is shown verified only if it is aware, not later than the known as-of, and supplied by the backend verified clock field. An explicitly invalid evidence assessment clock is not preferred.

No decision form, POST, action, rank, execution, broker/order logic, configuration, .env, scheduler or ledger changes. No network requests. `node --test tests/js/decisionInbox.test.mjs tests/js/decisionInboxEvidenceWave4.test.mjs`: **16 passed** including two additive synthetic safety regressions.

Live dashboard not restarted or validated; existing source and as-of limitations remain.
