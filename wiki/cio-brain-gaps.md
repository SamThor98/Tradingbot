---
source: live 8182 probe 2026-12-29T19:24Z; disk follow-up after swarm validators
created: 2026-12-29
updated: 2026-12-29
tags: [research, gaps, dashboard, cio]
---

# CIO brain gaps

> Unverified or blocked items for the Research desk / CIO brain work. Unknown stays unknown. See [[cio-brain-evidence]] for what disk and the live probe actually showed.

## Live versus disk

Live backend verification of new Python is **not claimed**. The dashboard was not restarted.

Live `GET /api/health` at 2026-12-29T19:24:12Z returned revision `231b85d`, backend tree `cb3593daaeb7`, started `2026-12-29T18:07:14.669945+00:00`, assets tree `94d50131a265`. Static JS/CSS can be current while Python routes stay old.

Live `GET /api/decision-inbox` returned **404**. Live Brief had `cache: null`, `stale: true`, `as_of: null`. Live `/api/status?view=summary` still used `stale_after_sec` **129600** and `stale: false`. Disk TestClient uses the 3600s scan budget.

A 404 from the inbox loader is the documented UI path when the running process lacks `/api/decision-inbox`.

Post-restart checks still needed: runtime identity versus disk, inbox GET/POST, Brief/Map `cache` fields, and `/api/status?view=summary` 3600s clock.

## Gap register

| ID | Item | Status |
|----|------|--------|
| G1 | Live 8182 Python serving disk desk, summary, and inbox routes | Open. Live tree `cb3593daaeb7` started 18:07:14Z. Restart not done. |
| G2 | Live `GET /api/decision-inbox` on 8182 | Probed. **404**. Not live-verified. |
| G3 | Heatmap `cache` fields on live Brief/Map/Sectors | Live Brief `cache` was null. Disk contract exists. |
| G4 | Tenant filing fail-closed | Disk and isolation test exist. Hosted tenant runtime unverified. |
| G5 | Inbox `places_order` false | Disk and unit/HTTP tests exist. Live record POST unverified because the live route is 404. |
| G6 | Inbox health feed | Disk GET now peeks the health-deep cache. Live process does not serve the inbox route. |
| G7 | Tenant `GET /api/scan/status?view=summary` | Disk handler now accepts `view=summary`. Hosted tenant runtime unverified. |
| G8 | `app.js` still polls full `/api/status` | Default stays full. Summary proposal remains unapplied. Protected file. |
| G9 | Unsigned `QUALITY_GATES_MODE=soft` and `PTS_52W_CAP_MODE=live` | `inspect_effective_config.py --strict` exit 1. Release blocked. |
| G10 | `plugin_live` | Quoted `regime_v2_only`. Promotion stays blocked. |
| G11 | Phase-1 `control_legacy` | Quoted PF mean 1.089 / worst era 0.903. Below floors 1.20 / 1.00. |
| G12 | `python scripts/validate_backtest.py` | Not run. |
| G13 | Playwright / visual | Visual matrix measurement: 160 combos, overflow 0. Route-contract e2e still failing on live 8182 after an auth-seed attempt. Browser audit of every viewport was not completed in this pass. |
| G14 | Stage 2b remeasure | Not done. |
| G15 | Tenant map theme Stage 2 | Disk `_tenant_theme_stage2` returns `{}`. |
| G16 | Typecheck | `validate_typecheck_ratchet.py` printed PASS because mypy DLL was blocked by Application Control. Real mypy is blocked. |
| G17 | `validate_all --strict` tail | Stopped at `inspect_effective_config`. Later local-profile steps did not run. |
| G18 | Dedicated `/api/theme-stage2` | Still live-fetches daily history. Research list/map theme path uses `fetch=False`. |

## Authority gates that stay operator decisions

- Sign or reject unsigned quality-gate and 52-week cap modes.
- Keep plugin LIVE at `regime_v2_only` until a signed ledger change.
- Do not treat Research desk or inbox records as trade instructions.
- Restart the local dashboard only with operator authorization, then re-probe identity.

## December 29 integration checkpoint (18:55 CT)

The current development branch has closed the scoped test-only typecheck blocker (G16: ratchet zero current errors vs zero baseline), read-only inbox count/time/provenance presentation, guide linkage, operator/tenant evidence isolation and explicit session-clock readiness. 666 integration tests passed; 103 targeted Python tests reran after test-only corrections. Final visual fixture and cross-component review remain pending. This does not supersede the older live-runtime G13/G17 findings or authorize deployment.

Still external or operator-dependent: signed release authority, dashboard restart and live identity/visual verification, matched runtime measurements, complete vendor-certified PIT membership/sector/delisting data, independently verified issuer/consensus receipts and exchange session clocks, and prospective sample/outcomes. No full validate_all or backtest release validator was run. Existing telemetry and unmeasured evidence are not a trading signal; plugin LIVE remains regime_v2_only.

## December 29 wave-six closure checkpoint

Wave 5 actual offline synthetic visual measurements reproduced and resolved the 390px Research rail overlap. All four measured fixture variants had zero overflow, overlap and sampled contrast failures, enforced by the regression. Wave 6 addressed five independent red-team findings, plus explicit fixture flags and unknown aggregate fallback. Both tenant Edge sources now fail closed; operator research remains local. True prospective evidence absence, partial PIT, schema availability persistence, release authority, full strict validator and live process validation remain genuine blockers. No promotion.

## Related Pages

- [[research-desk]] — Desk architecture and journeys
- [[cio-brain-evidence]] — Disk evidence manifest
- [[signal-edge-ledger]] — Signed LIVE verdict
- [[quality-gates]] — Quality gate modes
- [[plugin-modes]] — Plugin LIVE lock
- [[frontend-route-contract]] — Deep links that still need visual confirmation
- [[validation]] — Validator pipeline

---

*Last compiled: 2026-12-29*
