# Unapplied proposal — `app.js` status poll

Status: **UNAPPLIED**. `webapp/static/app.js` is operator-owned and was not edited.

## Why

Live `GET /api/status` measured ~961 KB because the default payload still carries the full stored `last_scan`, including signal blobs and diagnostics. `app.js` hydrates the scan table from that payload (`hydrateScanTableFromStatus`). Changing the default would break that restore path.

The tree now serves `GET /api/status?view=summary`, which keeps connection clocks and slims `last_scan`. `panels/cockpit.js` already requests the summary view. `app.js` still polls the full default.

## Proposed change (not applied)

In `refreshHealthAndStatus` / the `/api/status` poll:

1. Request `/api/status?view=summary` for connection flags, token health, last-scan clock, and `signals_found`.
2. Restore the scan table from `/api/scan/status?view=summary` or the existing scan-lifecycle summary path, then fetch the full scan payload only when the operator opens scan detail.

Do not change the default `/api/status` contract until that client path is signed.

## Rollback

No `app.js` hunk exists for this proposal. Revert is unnecessary unless a later operator applies it.
