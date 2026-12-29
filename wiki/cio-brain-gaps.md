---
source: disk read 2026-12-29; unreviewed handoffs 20261229T180545Z and 20261229T182038Z
created: 2026-12-29
updated: 2026-12-29
tags: [research, gaps, dashboard, cio]
---

# CIO brain gaps

> Unverified or blocked items for the Research desk / CIO brain work. Unknown stays unknown. See [[cio-brain-evidence]] for what disk actually showed.

## Live versus disk

Live backend verification of new Python is **not claimed**. This pass did not restart the dashboard and did not probe `/api/decision-inbox` on https://127.0.0.1:8182.

Unreviewed handoff `20261229T180545Z` says live dashboard Python is still tree `4a98702b4640` until an operator restart. Static JS/CSS can be current while Python routes stay old. A 404 from the inbox loader is the documented UI path when the running process lacks `/api/decision-inbox`.

Post-restart checks still needed: runtime identity versus disk, `/api/status?view=summary` size, warm Research Brief latency, CIO briefing load, and inbox GET/POST.

## Gap register

| ID | Item | Status |
|----|------|--------|
| G1 | Live 8182 Python serving disk desk, summary, and inbox routes | Unverified. Restart not done. |
| G2 | Live `GET /api/decision-inbox` on 8182 | Not probed. Do not treat as live-verified. |
| G3 | Heatmap `cache` fields on live Brief/Map/Sectors | Disk contract exists. Live payload unverified. |
| G4 | Tenant filing fail-closed | Disk and isolation test exist. Hosted tenant runtime unverified. |
| G5 | Inbox `places_order` false | Disk and unit test exist. Live record POST unverified. |
| G6 | Inbox health feed | Disk GET does not pass `health` into `build_decision_inbox`. Risk text falls back to Unknown. |
| G7 | Tenant `GET /api/scan/status?view=summary` | CIO briefing requests summary. Tenant scan-status handler on disk has no `view` argument. |
| G8 | `app.js` still polls full `/api/status` | Default stays full. Summary proposal remains unapplied. |
| G9 | Unsigned `QUALITY_GATES_MODE=soft` and `PTS_52W_CAP_MODE=live` | Unreviewed handoff records `inspect_effective_config.py --strict` exit 1. This pass did not rerun it. |
| G10 | `plugin_live` | Quoted `regime_v2_only`. Promotion stays blocked. |
| G11 | Phase-1 `control_legacy` | Quoted PF mean 1.089 / worst era 0.903. Below floors 1.20 / 1.00. |
| G12 | `python scripts/validate_backtest.py` | Not run in the unreviewed notes. This pass did not run it. |
| G13 | Playwright / visual | `tests/e2e/test_route_contract.py` exists and does not cover CIO briefing, inbox, or `?ticker=`. This pass did not run Playwright or capture screenshots. Visual status: unknown. |
| G14 | Stage 2b remeasure | Not done in this pass. |
| G15 | Tenant map theme Stage 2 | Disk `_tenant_theme_stage2` returns `{}`. |
| G16 | Code still moving | Another agent may still be changing files. Re-read disk before treating this register as current. |

## Authority gates that stay operator decisions

- Sign or reject unsigned quality-gate and 52-week cap modes.
- Keep plugin LIVE at `regime_v2_only` until a signed ledger change.
- Do not treat Research desk or inbox records as trade instructions.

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
