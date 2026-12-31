# Evidence clock combined final — label JS, exclusive receipts, HOLD order

Date: 2026-12-30. Status: **STAGED ONLY**. Independent acceptance required before any swap.

Sibling: `D:/TradingBot_cio_evidence_clock_combined_final_20261230`.

Base staged combined `D:/TradingBot_cio_evidence_clock_combined_20261230` was read only. Its `RELEASE_REPORT.md` remains `f500c6ba922b8ebaa5d5cc6f6c91653d32fc3bbaeb007513f0fbe0e3ad4d8d3e` / 4744. Manifest remains `b48f8f8a0f51c0e3127cc06d2ce6c35b780a897796aaf67b34d4e543979ea493` / 9626.

Rollback is current source clock label serving `D:/TradingBot_cio_source_clock_label_final_20261230` `RELEASE_REPORT.md` `eb8b1d84eb34487588d11b48fd2a80ca45778954d6d7beb17aea918a9efa42a9` / 2799, manifest `db70697d778873fb39271d39c475d291c990f32fe7f06f2d7b759ec5a95bac86` / 3575.

Pending prospective final `D:/TradingBot_cio_prospective_count_integrity_final_20261230` was read only. Report `49fdbd1f1a6afa3e77539d57e558662974f2cc022ff3f8693536f0b84a51cd94` / 5994, manifest `42745af636ab30272f6ade3d6c11b124fa9e9d931bbe2bba5c40bb67dd0a08ff` / 3757, adapter `d486cf032496f5f74db8c5e3a6d0e0965056f93ef3019ab56da32c8b6505ceee` / 11520.

No live 8182/8183/8000. No repo, serving, `.env`, Schwab, provider, capture, orders, scheduler, git, or spend.

## Merge

Exact map: `PARENT_CONFLICT_MAP.md`.

- `researchSourceCoverage.js` is the exact approved label bytes `b533296c1730db1147dd0fbf3de440eab258d96a385141ff37eef548f5224aad` / 22477.
- Prospective adapter started from pending final `d486cf03…` / 11520.
- `preview_app.py` remains `75f33357c4a4d2120bad87615cbfb65bf7c79388ee5fc2e503ebd8dd67014de9` / 32137.
- `operatorBrief.js` remains `6eb46b1da7b3b2d23604191f579162e18d47ac033889216eb59668b78202cee5` / 39782.
- Dark CSS remains `27d1fb3f22b90965351e2b032ace36e135d9a38fe1b534c73d52c8678d79008f` / 26137.

## HOLD

Independent review held the pending adapter: a broken receipt marked explicit legacy returned `legacy` because `_explicit_legacy` ran before receipt validation.

Combined final only: `if _receipt_fields_present(row) and not snapshot_receipt_verified(row): return "malformed"` now runs before explicit legacy. Valid verified+legacy still classifies as legacy. Adversarial rehashed broken calendar digest plus legacy is malformed.

HOLD-fixed adapter `dfffea0eeddca98aa2d0b156c42226238988bd9e9b35fb85cc0f455b4f45ff9f` / 11559.

## Actual routes

Direct ASGI, no live ports:

- Source coverage: expected session **2026-12-29**, stale **5** / partial **9** / ok **2**. Sources stale hint is **source-specific age policies**.
- Prospective: **136** total / **80** receipt-verified / **56** provisional unverified / **0** legacy / **0** malformed / **0** events. Status **UNMEASURED**. `promotion` false. `qualification` false.
- Ledger SHA `79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780`.

## Tests

`python test_prospective_count_integrity.py`: PASS, including the new broken-receipt+legacy case. Isolated ASGI 136 / 80 / 56 / 0.

`python verify_combined_merge.py`: PASS. 25 endpoints except intended candidate count fields. Five semicap histories exact. Three memo warms exact. `preview_app.py` and `operatorBrief.js` unchanged from staged combined.

`node test_combined_smoke.mjs`: PASS. Brief, Sources, Foundations, and Screener at 390/1440 light/dark. Overflow false. Dark screener badges intact.

## Pins

| File | SHA-256 | Bytes |
|---|---|---|
| `researchSourceCoverage.js` | `b533296c1730db1147dd0fbf3de440eab258d96a385141ff37eef548f5224aad` | 22477 |
| `prospective_count_integrity.py` | `dfffea0eeddca98aa2d0b156c42226238988bd9e9b35fb85cc0f455b4f45ff9f` | 11559 |
| `test_prospective_count_integrity.py` | `23b43db933bb2a25899201f1e14e791a7b2af86c8e94d8f397d89da662f25351` | 17241 |
| `preview_app.py` unchanged | `75f33357c4a4d2120bad87615cbfb65bf7c79388ee5fc2e503ebd8dd67014de9` | 32137 |
| `operatorBrief.js` unchanged | `6eb46b1da7b3b2d23604191f579162e18d47ac033889216eb59668b78202cee5` | 39782 |
| `MERGE_PATCH.diff` | `184496770a812c88c347c38484508ed752180220964788dad22f5d72e166a47e` | 35783 |
| verify | `51bce53057a5ce35e197df4603858849f53a93f6d744a627cde6c86647823e43` | 3559 |
| UI report | `a8a629fe2c45e93944243ba3f6feb8c3187d73715688574cf7200c32b3ad7255` | 6740 |

## Ledger / gate (quoted from disk)

- Prospective evidence ledger SHA `79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780`
- `signal_edge_ledger.json` SHA `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` SHA `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`, `control_legacy` PF mean **1.089** / worst era **0.903**

## Next

Independent review of this staged sibling. No swap.
