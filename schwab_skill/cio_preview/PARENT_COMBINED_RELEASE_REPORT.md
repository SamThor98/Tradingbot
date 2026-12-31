# Evidence clock combined — clock final plus prospective count integrity

Date: 2026-12-30. Status: **STAGED ONLY**. Both parents remain pending independent review. No activation.

Sibling: `D:/TradingBot_cio_evidence_clock_combined_20261230`.

Parents were read only:
- clock final `D:/TradingBot_cio_source_session_clock_final_20261230` `RELEASE_REPORT.md` `5f627e36e95368df241123b5c87efab65de2d2b5bcff58a0853203f4906dd3c0` / 3876, manifest `f03e7cfe473ba88b00bb368c3a74e151ace74ad574f6bfef7dbc5e8cdf46492a` / 5450
- prospective count integrity `D:/TradingBot_cio_prospective_count_integrity_20261230` `RELEASE_REPORT.md` `65095f77abb8ba3fab4452a93949bb096188672be122f3b945655af2240191ac` / 4638, manifest `6f2591efdf06a1349db4d1ddf6fbd56d52baf1667da12cc307e106d1984894f1` / 3102

Rollback remains current mobile final `D:/TradingBot_cio_operator_brief_mobile_final_20261230` `RELEASE_REPORT.md` `f4790e3fa9101771edff55f98d59ca1cfaf85a5668514c4dcac7c8c7b4bfb636` / 4568.

No live 8182/8183/8000. No repo, serving, `.env`, Schwab, provider, capture, orders, scheduler, git, or spend.

## Conflict map

Exact map: `PARENT_CONFLICT_MAP.md`.

Common immutable parent is mobile final. Overlapping files `preview_app.py` and `operatorBrief.js` keep both parent deltas. Neither overlapping file was replaced wholesale.

- Clock delta: session source-coverage overlay and expected-session labels.
- Count delta: prospective count adapter and receipt-verified / total / provisional labels.

Exact dark CSS remains `27d1fb3f22b90965351e2b032ace36e135d9a38fe1b534c73d52c8678d79008f` / 26137. Calendar pin remains `7c274411714d4e448908d3200e4d0ccf429eb27946003166accf4f96bbebe9de` / 1977. Count module remains `a33956c5018c844c6d3fe04120f361e2f697ba15c50c3c79747bb2f625abfa45` / 7026.

## Actual routes

Direct ASGI, no live ports:

- Source coverage: expected session **2026-12-29**, stale **5** / partial **9** / ok **2**. Promotion false.
- Prospective: **136** total / **80** receipt-verified / **56** provisional unverified / **0** legacy / **0** malformed / **0** events. Status **UNMEASURED**. `promotion` false. `qualification` false.
- Ledger SHA `79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780` is stored evidence, not qualification.

## Tests

`python verify_combined_merge.py`: PASS. 100 inherited clock files byte-identical. Count overlays exact. 25 endpoints (20 GET + 5 semicap) match after dropping only intended coverage, count fields, and current legitimate capture clocks. Five company histories exact. Three memo warms exact report149.

`python test_prospective_count_integrity.py`: PASS. Isolated ASGI 136 / 80 / 56 / 0.

`python -m pytest -q test_nyse_session_clock.py test_session_clock_hold.py`: **14 passed**.

`node test_combined_smoke.mjs`: PASS. Brief, Sources, Foundations, and Screener at 390/1440 light/dark. Overflow false. Brief async ready. Dark screener badges `rgb(239,234,224)` on `rgb(34,40,36)`. No 136 legacy label.

## Pins

| File | SHA-256 | Bytes |
|---|---|---|
| `preview.css` | `27d1fb3f22b90965351e2b032ace36e135d9a38fe1b534c73d52c8678d79008f` | 26137 |
| `preview.js` | `e4e828233df73ba28b884ef6749c4d6662a702469da9c77f9b87e617127b1bfd` | 139444 |
| `index.html` | `35c085d1844403d5d275757aac8f2884e800224af6fce2144e8e83654c4dd51b` | 19142 |
| `preview_app.py` | `75f33357c4a4d2120bad87615cbfb65bf7c79388ee5fc2e503ebd8dd67014de9` | 32137 |
| `operatorBrief.js` | `6eb46b1da7b3b2d23604191f579162e18d47ac033889216eb59668b78202cee5` | 39782 |
| `researchSourceCoverage.js` | `1a6ae34e0e822949dd208f84115143f89a8ab30884f9c0f34e654e714847d57b` | 22417 |
| `researchEvidenceAuditCards.js` | `7ca382a39f7e91bdfc15fbfb56dbdbca218252043073d0e62b8701ede4088e48` | 27577 |
| `prospective_count_integrity.py` | `a33956c5018c844c6d3fe04120f361e2f697ba15c50c3c79747bb2f625abfa45` | 7026 |
| `nyse_session_clock.py` | `8b156144b29cfffd79fd8995d14869074fa6855e68bd23058a8945aff989bdc5` | 11331 |
| `MERGE_PATCH.diff` | `e70ccd239cf7d4121b8ef107cb31001757efc91dda56e2789eb1ff2e2c1deafd` | 98052 |
| verify | `ad6bf677d5b6ebbffc3569cbc963a9df9b60bd56ce75005ccb66e8998f2ae341` | 3139 |
| UI report | `d95207980b2b5055ee6efde33e362c46130224563473fe56582856b4549f2846` | 6772 |

## Ledger / gate (quoted from disk)

- Prospective evidence ledger SHA `79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780`
- `signal_edge_ledger.json` SHA `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` SHA `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`, `control_legacy` PF mean **1.089** / worst era **0.903**

## Next

Independent review of this staged merge. No swap. If a HOLD arrives, fix narrowly.
