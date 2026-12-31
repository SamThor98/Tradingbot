# Earnings calendar data — isolated read-only GET

Date: 2026-12-30. Status: **STAGED ONLY**. Independent review required before any swap.

Sibling: `D:/TradingBot_cio_earnings_calendar_data_20261230`.

Parent sealed clock-label sibling `D:/TradingBot_cio_source_clock_label_final_20261230` was read only. Its `RELEASE_REPORT.md` remains `eb8b1d84eb34487588d11b48fd2a80ca45778954d6d7beb17aea918a9efa42a9` / 2799. No live 8182/8183/8000. No repo, `.env`, broker, orders, scanner, scoring, exits, gates, plugin, git, provider, SEC request, capture, or spend changes. UI modules were not edited.

## Feature

Operator-only local `GET /api/research-desk/earnings-calendar` reads the stored prospective ledger only:

`D:/TradingBot/schwab_skill/research/out/prospective/evidence_ledger.json`

SHA-256 `79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780`.

The handler uses the durable ledger contract for schema, consensus hash/vintage, and receipt verification, including explicit-null actual. Only receipt-verified rows are returned. Provisional snapshots stay aggregate counts. Latest receipt wins per ticker/fiscal period. Conflict, malformed receipt, or past Eastern date fails closed. `as_of` is the current America/New_York calendar day and is kept separate from the known cutoff `2026-12-29`. Vendor hour and EPS basis are not issuer event time or reconciliation.

## Live counts

Direct ASGI, no ports:

- status **partial** (`provisional_snapshots_aggregate_only`)
- as_of **2026-12-30**
- capture_at **2026-12-30T13:16:56Z**
- total_snapshots **136**
- receipt_verified **80**
- provisional **56**
- malformed **0**
- upcoming_unique **80**
- events **0**

Empty ledger returns measured zeros. Missing ledger returns unavailable with null counts.

## Tests and timing

`python test_earnings_calendar.py`: PASS. Covers live ledger, GET-only/405, unexpected query, empty, missing, malformed hash, exact duplicate, same-timestamp conflict, non-null actual, past date, and latest-receipt dedup.

Offline ASGI timing: cold **20.555 ms**, warm **7.584 ms**.

## Pins

| File | SHA-256 | Bytes |
|---|---|---|
| parent `RELEASE_REPORT.md` unchanged | `eb8b1d84eb34487588d11b48fd2a80ca45778954d6d7beb17aea918a9efa42a9` | 2799 |
| `preview_app.py` | `4b672f1b68f1b888c38cd46e0c0364ceaf5fe916703c13cd38e6bff5c639bee9` | 32287 |
| `earnings_calendar.py` | `9fde5ff635805d357756e6e4841fac09068f7ff9bcb8f1ce242510831b5b3701` | 14415 |
| `earnings_calendar_route.py` | `3e786b15c94c43fbb438510bde0be80cebb3f232464d678dc4b6d94166ec1d54` | 1416 |
| `MERGE_PATCH.diff` | `c01c00f67a7cfbb3340205acfdb92376a779b4e995de713e5f84d643b3c3c060` | 17490 |
| `preview.js` unchanged | `e4e828233df73ba28b884ef6749c4d6662a702469da9c77f9b87e617127b1bfd` | 139444 |
| `researchSourceCoverage.js` unchanged | `b533296c1730db1147dd0fbf3de440eab258d96a385141ff37eef548f5224aad` | 22477 |

## Ledger / gate (quoted from disk)

- `signal_edge_ledger.json` SHA `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` SHA `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`, `control_legacy` PF mean **1.089** / worst era **0.903**

## Next

Independent review of this sibling. UI worker owns the contract module. No swap.
