# 51 — Wave 5 final red team

Date: 2026-12-29. Status: **DEFECTS OPEN / SAFE ACTIONABLE BACKLOG NOT CLOSED / NO PROMOTION / NOT DEPLOYED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. This pass owned only this report. No other file was edited. No branch switch, commit, push, stash, reset, deletion, or force push. `pre-lab-merge-backup`, locked preregistration, prospective amendment, live evidence ledger, signal ledger, phase-1 gate, and `plugin_live=regime_v2_only` were preserved. No order placement, Schwab call, `.env` read, OAuth, live data/LLM/API, payment, restart, scheduler, `validate_all`, or trade-control change.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.
- `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`

Stored prospective evidence, local read only: 56 consensus snapshots, 0 verified receipts, 56 provisional, 0 candidate/eligible events, `real_events=0`, `matured_events=null`, `fixture_events=0`, readiness `UNMEASURED`, `promotion=false`.

## Method

Read `AGENTS.md`, `00_brief.md`, and reports 26–49. Independently inspected current tenant routes, CIO/Research/inbox renderers, prospective loader/adapter, and the tests that lock those surfaces. Reproduction used offline Node renderer calls and local Python loaders only. No `https://127.0.0.1:8182/` request, no TestClient against a live process, no Schwab.

This is not a deployment, alpha, or promotion verdict.

## Held contracts

These current-disk contracts reproduced as fail-closed or bounded:

- Tenant `GET /api/research-desk/prospective-evidence` returns the not-authorized gap payload and does not import `load_prospective_evidence`.
- Tenant and Today renderers hide operator ledger counts when `status=unavailable`, `authorization=not_authorized`, or `prospective_scope` is present. A leaked tenant fixture with `consensus_snapshots: 56` still printed Unknown on Today.
- Decision inbox renderer accepts only the exact same-origin company route for a bounded ticker and the exact pending route. `javascript:` and `//evil.example/pending` render unavailable.
- Inbox scan/as-of clocks reject naive timestamps. Probe `scan_at=2026-12-29T21:10:27` and naive as-of printed Unknown.
- Research Desk filing `sec_url` values go through `safeHttpUrl`. Guide Edge links render only for the exact href `/?screen=research&section=edge`.
- Current CIO opportunity href includes the encoded lead ticker on first paint: `/?screen=research&section=company&ticker=UFPT`.

## Open defects

### RT5-01 — P1 — CIO hrefs are escaped, not navigation-validated

**Paths:** `webapp/static/modules/cioBriefing.js` lines 270 and 563. Contrast: `webapp/static/modules/decisionInbox.js` `inboxLink()` lines 88–97; `webapp/static/modules/researchDesk.js` `guideHtml()` lines 553–559.

**Reproduction:**

```javascript
cioBriefingHtml({ items: [{ id: "x", question: "Q", answer: "A", href: "javascript:alert(1)", hrefLabel: "Go" }] })
cioProspectiveReadinessHtml({ href: "javascript:alert(1)", hrefLabel: "Open Edge", copy: "x", state: "ready" })
cioBriefingHtml({ items: [{ id: "x", question: "Q", answer: "A", href: "//evil.example/x", hrefLabel: "Go" }] })
```

**Observed:** rendered HTML contains `href="javascript:alert(1)"` and `href="//evil.example/x"`. `escapeHtml` does not reject schemes or protocol-relative destinations.

**Why it matters:** Report 49 closed this class of defect on the inbox renderer. Today still interpolates `item.href` and readiness `href` into anchors. Live `buildCioBriefing()` currently emits same-origin paths, so the default panel path is narrower than the public renderer contract. Any later caller, test fixture, or patched summary can still emit an unsafe href.

**Safe fix:** Allow only the existing same-origin CIO destinations (`/?screen=...` aliases already used by the seven answers and `CIO_EDGE_HREF`). Reject `javascript:`, `data:`, protocol-relative, and off-origin values as unavailable text. Add a synthetic renderer test beside the inbox href lock.

**External blocker:** none. Live 8182 visual confirmation remains unverified until an operator restart.

### RT5-02 — P1 — Fixture maturity and peer counts render as readiness

**Paths:**

- `core/prospective_readiness_adapter.py` lines 574–616: fixture rows can increment `measurable_events` / `matured_events`; `status` stays `UNMEASURED`.
- `webapp/static/modules/researchDesk.js` `readinessHtml()` lines 756–785 and `peerReadinessValue()` lines 726–740.
- `webapp/static/modules/cioBriefing.js` `summarizeCioProspectiveReadiness()` lines 132–140 and 240–258. The CIO module contains no `fixture` string.

**Reproduction:** synthetic payload with `real_events: 0`, `fixture_events: 2`, `measurable_events: 2`, `matured_events: 1`, `maturity_deferred: false`, and one `fixture: true` event.

**Observed:**

- Edge: `Maturity readiness` = `1`; hint `Matured events; measurable 2; maturity not deferred`; `Peer readiness` = `1 feasible / 1 assessed`. A fixture note is present, but the maturity KPI itself is a measured-looking integer.
- Today: `Real events 0. Measurable events 2. Matured events 1.` Copy contains no fixture/synthetic label.

**Test boundary:** `tests/js/cioEvidenceReadinessWave3.test.mjs` `provisional snapshots stay distinct from real and fixture evidence` requires `Peer readiness` `1 feasible / 1 assessed` from a fixture row. That lock currently treats fixture peer assessment as displayable readiness.

**Why it matters:** Adapter tests correctly keep fixture maturity synthetic (`test_verified_clocks_can_assess_fixture_maturity_without_scoring` expects `matured_events == 1` and `real_events == 0`). The UI then presents those synthetic counts as maturity/peer readiness. Stored live evidence currently has `fixture_events=0` and `matured_events=null`, so this is a contract leak, not a live measured result.

**Safe fix:** Maturity, measurable, and peer indicators must count only non-fixture events, or print Unknown / a separate synthetic line. Today copy must name fixture counts when they are present. Update the Wave-3 peer assertion so fixture rows cannot satisfy real peer readiness.

**External blocker:** none for the renderer/adapter contract. Genuine prospective events remain absent; that does not excuse fixture counts printing as readiness.

### RT5-03 — P1 — Edge and Today age naive or date-only clocks; inbox rejects them

**Paths:**

- `webapp/static/modules/researchDesk.js` `measuredTimestampMs()` lines 30–34 uses `Date.parse`. `prospectiveHtml()` / `readinessHtml()` age capture, ledger, audit, and readiness as-of through that helper. `provenanceHtml()` does the same.
- `webapp/static/modules/cioBriefing.js` `asOfLabel()` lines 91–94 prints any non-empty string.
- Contrast: `webapp/static/modules/decisionInbox.js` `awareClockLabel()` lines 28–40.

**Reproduction:**

- Edge payload clocks `last_capture_at=2026-12-29T21:10:26`, `ledger_updated_at=2026-12-29`, readiness `as_of=2026-12-29`.
- Today payload `readiness.as_of=2026-12-29T21:10:27`.

**Observed:**

- Naive capture clock printed `Age 0s`.
- Date-only ledger and readiness clocks printed `Age 89849s`.
- Today printed `As-of 2026-12-29T21:10:27` with no timezone.
- The same naive clocks print Unknown on the inbox renderer.

**Why it matters:** Wave 2–4 inbox work made timezone-aware clocks the evidence boundary. Edge and Today still compute age, or display as-of, from clocks the inbox would refuse. `Date.parse` also interprets a timezone-less datetime as local time.

**Safe fix:** Reuse the inbox aware-clock rule on Edge and Today. Date-only, naive, impossible, and malformed clocks stay Unknown. Age is computed only from a timezone-aware timestamp.

**External blocker:** none.

### RT5-04 — P1 — Tenant Edge still reads the operator-global dossier; isolation test requires that read

**Paths:**

- `webapp/routes/tenant_research_desk.py` `tenant_research_edge()` lines 601–605: JWT, then `load_edge_dossier(SKILL_DIR)`.
- `tests/test_tenant_research_isolation.py` line 42: `assert "load_edge_dossier(SKILL_DIR)" in source`.
- Contrast: same tenant file `tenant_research_prospective_evidence()` lines 653–658 fail closed and do not load the operator ledger.
- Wiki `wiki/tenant-dashboard-endpoints.md` documents Edge as a shared sanitized historical aggregate.

**Reproduction:** source read of the tenant route plus local `load_edge_dossier(Path('.'))`. Payload `status=loaded`, `verdict=no_survivor`, 18 `hypothesis_rows`, book-diagnosis/floors/coverage fields, provenance `research/out/edge_discovery_dossier.json`. Absolute `D:\TradingBot` paths and prospective ledger markers were absent from that sanitized payload.

**Why it matters:** Prospective tenant isolation is fail-closed. Historical Edge is not. Any authenticated tenant receives the operator study aggregate. Report 34 left this as remaining shared-study semantics. The isolation test currently **requires** the operator-global loader, so a fail-closed tenant Edge change would fail that test until the lock is updated.

**Safe fix:** Return a tenant Edge gap payload analogous to prospective evidence, or otherwise prove the dossier is intentionally public and tenant-authorized. If fail-closed, change the isolation assertion so it no longer requires `load_edge_dossier(SKILL_DIR)` on the tenant route. Keep JWT. Do not read `.env` or private tenant accounts.

**External blocker:** none for the source contract. Live SaaS/JWT confirmation was not run.

### RT5-05 — P2 — Today lead ticker is not bounded to `TICKER_RE`

**Paths:** `webapp/static/modules/cioBriefing.js` `firstTicker()` lines 38–46 and opportunity href line 483. Contrast: `core/research_desk.py` `TICKER_RE = ^[A-Z][A-Z0-9.\-]{0,9}$` and inbox `_ticker()`.

**Reproduction:** `buildCioBriefing({ scan: { signals: [{ ticker: "javascript:alert(1)" }] } })`.

**Observed:** lead `JAVASCRIPT:ALERT(1)`; href `/?screen=research&section=company&ticker=JAVASCRIPT%3AALERT(1)`. The destination stays same-origin because the value is encoded into the query. It is still not a valid company ticker.

**Safe fix:** Accept a lead ticker only when it matches `TICKER_RE`. Otherwise keep opportunity href on the scan alias and print Unknown.

**External blocker:** none.

## Safe actionable backlog

**Not closed.** RT5-01 through RT5-04 are reproducible local defects with safe source/test fixes. RT5-05 is a smaller same-origin bound. None of these items requires Schwab, live data, payment, plugin-mode change, or promotion.

Out of this safe backlog, still external or later-schema:

- Running `https://127.0.0.1:8182/` was not restarted; disk source and the live process can differ.
- Live `FiEvent` rows still lack verified availability clocks.
- Zero genuine prospective events; stored snapshots remain provisional.
- PIT master remains unrepaired (`partial_pit_spell_filtered`).
- Plugin LIVE stays `regime_v2_only`.

## Limitations

- No live dashboard, SaaS JWT, or two-tenant HTTP exercise.
- Tenant Edge finding is source-plus-local-loader evidence, not a hosted response capture.
- Fixture-maturity UI leak was reproduced with a synthetic payload matching the adapter fixture contract. The stored live ledger currently has zero fixture events.
- Concurrent dirty hunks, including later CIO ticker-in-href changes, were preserved and re-read. This pass did not edit them.
- Full `validate_all` was not run.

## Required next action

Keep this report uncommitted. Close RT5-01 through RT5-04 in a later owned edit, including the isolation-test and Wave-3 peer-test locks that currently contradict the fail-closed contracts. Do not treat fixture maturity, naive clocks, or tenant Edge aggregates as measured evidence. Do not promote. `plugin_live` stays `regime_v2_only`.
