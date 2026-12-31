# Prospective count integrity — isolated adapter on Brief mobile parent

Date: 2026-12-30. Status: **STAGED ONLY**. Independent acceptance required before any swap.

Sibling: `D:/TradingBot_cio_prospective_count_integrity_20261230`.

Parent Brief mobile final `D:/TradingBot_cio_operator_brief_mobile_final_20261230` was read only. Its `RELEASE_REPORT.md` remains `f4790e3fa9101771edff55f98d59ca1cfaf85a5668514c4dcac7c8c7b4bfb636` / 4568. Repo `research_desk.py`, serving folders, and the prospective ledger were not edited. No live 8182/8183/8000. No `.env`, capture, provider, Schwab, scanner, strategy, git, orders, or spend.

## Bug

Authorized daily capture left the live operator compact payload with `n_consensus_snapshots=136`, `n_receipt_verified_snapshots=80`, `n_verified_snapshots=80`, and `n_legacy_snapshots=136`. The last field is wrong. Repo `compact_operator_prospective_readiness_audit` aliases legacy to the consensus total and sets `legacy_unverified=True` always.

Direct ledger receipt `79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780`: **136** total, **80** receipt-verified, **56** original provisional unverified, **0** malformed, **0** events. This SHA change is stored evidence, not qualification.

## Fix

Isolated only.

- `preview_app.py` wraps the existing operator audit with `prospective_count_integrity.py`.
- Canonical total / receipt-verified / malformed / events stay the audit counts when they are strict nonnegative integers. Bools are rejected.
- Provisional **56** is counted from `snapshot_receipt_verified` on the ledger receipt, not inferred by subtraction.
- `n_legacy_snapshots` is the count of rows explicitly marked legacy. Current ledger has **0**. It is no longer aliased to 136.
- Missing ledger fields stay `null`. Malformed rows stay malformed and are not labeled provisional or legacy.
- Foundations card now labels total / receipt-verified / provisional unverified / malformed separately.
- Brief keeps verified/total and adds provisional unverified.

Status remains **UNMEASURED**. `promotion` remains **false**. `qualification` remains **false**. Event observations and completed horizons stay **Unknown**.

## Tests

`python test_prospective_count_integrity.py`: PASS. Isolated ASGI returned 136 / 80 / 56 / 0 / 0. Zero, missing, bool/invalid, mixed, and fully receipt-verified fixtures passed. Ledger SHA unchanged after the read.

`node test_prospective_count_visual.mjs`: PASS. Foundations panel at 390/1440 light/dark shows 136 / 80 / 56. Brief shows `Receipt-verified snapshots 80 / 136 total; provisional unverified 56`. Overflow false. No `136` legacy label.

Foundations library KPI `evidence_snapshots` now recounts **136** total from the same ledger. That is a total, not a legacy claim.

## Pins

| File | SHA-256 | Bytes |
|---|---|---|
| parent `RELEASE_REPORT.md` unchanged | `f4790e3fa9101771edff55f98d59ca1cfaf85a5668514c4dcac7c8c7b4bfb636` | 4568 |
| parent `preview_app.py` unchanged | `f071ed962910b74962a5c23d3993ed56da047f08a903f6e1ddfdcf37092bc596` | 31675 |
| child `preview_app.py` | `83c22b9f0463027a65698035ce220213eab03de20fcfd5ad3c8e9b1d7a873488` | 31862 |
| child `operatorBrief.js` | `78fe60b45459b3cdffbd2cc656956d4605c647721854db84311eee0b2c6c0b5d` | 39039 |
| `prospective_count_integrity.py` | `a33956c5018c844c6d3fe04120f361e2f697ba15c50c3c79747bb2f625abfa45` | 7026 |
| `researchEvidenceAuditCards.js` | `7ca382a39f7e91bdfc15fbfb56dbdbca218252043073d0e62b8701ede4088e48` | 27577 |
| `preview.css` unchanged | `ddd9114ca2ef390ed2d7e7395be5fda298b0835bb16c9c584628cee4db545ff1` | 25657 |
| `preview.js` unchanged | `e4e828233df73ba28b884ef6749c4d6662a702469da9c77f9b87e617127b1bfd` | 139444 |
| `MERGE_PATCH.diff` | `16789f9f56f7c213532ee79ef6a10a48937dff79bf8424a7f4d4f6202e07859a` | 40446 |
| `SOURCE_MANIFEST.json` | `6f2591efdf06a1349db4d1ddf6fbd56d52baf1667da12cc307e106d1984894f1` | 3102 |
| ASGI payload | `b3e8188d41f170777350244b9a75490f7083f58339da6fc5068ecf70989fdd5e` | 14829 |
| visual report | `f2639dabf01b2edbff69a3ac7beaf069c010dbdaf9ba16ed880c011ef50687bc` | 16556 |

## Ledger / gate (quoted from disk)

- Prospective evidence ledger SHA `79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780`
- `signal_edge_ledger.json` SHA `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` SHA `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`, `control_legacy` PF mean **1.089** / worst era **0.903**

## Next

Independent review, then merge with the separate calendar+CSS sibling. No swap from this report.
