# 23-registry five-mount candidate (HOLD, not activation)

Created `D:/TradingBot_cio_registry23_five_mount_candidate_20261230` from the sealed five-mount foundation. Replaced only the approved 23-registry runtime assets and wired the trusted host route plus five fixed anchors. This is a candidate for joint nav merge and independent review. Root only activates after full approval.

## Sources

Five-mount foundation: `D:/TradingBot_cio_five_mounts_on18_20261230` report `PROVISIONAL_FIVE_MOUNTS.md` `8be952811543ec9cc2425f9e2a55d2077914ea34e8fd37cbf77c94fa1976d8ee` / 6134, manifest `c36dbe31e5dc76a6e66b85a2a12d98b8acde187e64684a28610c5f674ee6077a` / 17582. Independent foundation review is underway. All five source hosts are independently approved individually.

Standalone registry: `D:/TradingBot_cio_registry_23_final_20261230` report `f3f16ada9a1606433b01126850959cd6fc1eff6d43f6040b3ad80a9f0cd1342c` / 5135, manifest `8d9ac1a2cfb08858683f00f789e10c25be04bdd4e0be12abff944e4c5e2739ae` / 11011. All 43 pins verified. Canonical payload `0404fe77cac9b67f5823eb3c3d57673d4c6698372825096c48a2b579fc13ca2d` / 31630, digest `6fe795ac8ab0267bcb280e01e02c98a10da64f22576ac95d6c2792f5872ce491`.

## Intended delta

Exact registry runtime replacements from the approved standalone:

- `out/source_registry.json`
- `researchSourceRegistry.js`
- `sourceRegistryCanonical.js`
- `source_registry_route.py`
- `source_registry_static.py`

`researchSourceRegistry.css` was already exact and stayed unchanged. Prior 18 row objects and catalog 16 are preserved. Catalog checked-at remains `2026-12-30T18:52:58Z`. Source clocks and Unknowns stay as sealed.

Host wiring only:

- `preview_app.py` derives `operator_authorized`, `all_four_hosts_verified`, and `all_five_hosts_verified` from loopback plus immutable on-disk pins of the five mounted sources. Caller flags are ignored. Any query is rejected before disk.
- `preview.js` maps the five fixed source IDs to `researchBeaPceHost`, `researchFedG17Host`, `researchMsftAnnualCashHost`, `researchTreasuryCurveHost`, and `researchJoltsHost`. MSFT uses explicit selected load, not arm. Prior AAPL/NVDA/CVX/GOOGL registry targets still arm. JOLTS keeps the fixed GET `as_of=2026-12-29`.

Patch: `REGISTRY23_FIVE_MOUNT.patch` `34425a3ccf78d4ec363a2c306eddaccdd49645ff4eca9a0ee5f95b9a4d9d0658` / 31974. `index.html`, `preview.css`, `launch_preview.py`, and the five source payloads stay byte-identical to the foundation.

## Navigation HOLD

Known existing navigation focus/return bugs are being repaired separately in `D:/TradingBot_cio_operator_navigation_fixed_20261230`. That folder was not modified. Report154 remains `2c9088da28679e6717829f1877f2bb28425fcddda9196acc3a3d0f049a7cd9d6` / 4067 and is not independently approved.

This candidate does **not** claim navigation focus or return acceptance. Expected known behavior until the approved nav patch is merged: destination anchors and source data can be reached, but keyboard focus transfer, return-to-registry focus, and the separate operator-nav HOLD items remain unaccepted.

Exact next merge: after independent approval of the nav patch, apply only that approved navigation delta onto this candidate, then rerun joint 23-card, five-anchor, focus/return, stale/dispose/forgery, and overflow acceptance. Do not activate from this seal.

## Actual proof

`python -B -m unittest -v test_registry23.py`: PASS 3.

`node test_registry23.mjs`: PASS exact prior18 nav, 5 fixed anchors, 23 cards, 9 coherent forgeries.

`python -m ruff check verify_registry23_five_mount.py`: pass.

`python verify_registry23_five_mount.py`: PASS. Inherited 56 compared: **55** unchanged modulo `audited_at`, `checked_at`, `elapsed_ms`, `elapsed_sec`, `last_check`, `session_clock_now_et`; sole intended expansion is `/api/research-desk/source-registry`. Five exact routes. **59** prior negatives. **23** new registry guards. **13** prior static assets plus **3** registry assets exact.

`node test_registry23_five_mount_ui.mjs`: PASS **6**. Ephemeral port **49712**. Viewports 390/768/1440, light and dark. 23 cards. Five registry targets reach the correct anchors with BEA 4.2, G17 76.7, Treasury 5.07%, JOLTS 7739 and Dec 29 cutoff, MSFT 71.611 / 66.987 and Unknown. AAPL registry target still arms. MSFT registry target loads explicitly and is not armed. Stale tab, overlay, and delayed registry do not carry outdated responses. JOLTS and registry forgery render Unknown/unavailable. Overflow **0** at 390/768 and **-15** at 1440. Console errors **[]**. Screenshots in `out/registry23_five_mount_ui/`. Focus/return acceptance remains HOLD.

## Pins

| File | SHA-256 | Bytes |
|---|---|---|
| `preview.js` | `2e1cfca97fdb90557f3fa8e8aa5d9c739eb113498c60c1be37628aaea4c1a633` | 208537 |
| `preview_app.py` | `0613c84b067218910a3b9c3228b664c673d5727ee6e51bfca5ba7cd7bcea7476` | 55864 |
| `index.html` | `1f0a3805ca77b953b66f60db7953b5edf506e829c48cacef8b50bf18c516b4b9` | 27563 |
| `out/source_registry.json` | `0404fe77cac9b67f5823eb3c3d57673d4c6698372825096c48a2b579fc13ca2d` | 31630 |
| `researchSourceRegistry.js` | `397074adbf4f3668ead7368aa763f750efc9f52fb9ee6340a5ebdbc343c7b42f` | 13156 |
| `sourceRegistryCanonical.js` | `890d103f52842f5e63c6b354df6248eb8b08f087888f00fe6468eaf0606e5114` | 31952 |
| `source_registry_route.py` | `aaa507343b421be395fe1fd5423dbe4647343aecf9b2fe9fe2c2e796ac54c902` | 1087 |
| `source_registry_static.py` | `a2757f399d96fb99c3c97fc66b9a0117192c39cea62c2c83d054847818dfed4c` | 3568 |
| `verify_registry23_five_mount.py` | `c7975ff452e1736e62787f6ea1a2be733314c555ee9e5533ca70902f7a4bb99c` | 16465 |
| `test_registry23_five_mount_ui.mjs` | `7d706fb50fd2a039f4f12118e1c5f36ae351fe62d06e2dc3dfa79e7359a8f055` | 23699 |
| `REGISTRY23_FIVE_MOUNT_ASGI.json` | `412c32dbb65b3fd05e7e41bce4f403adf2d9254cd850d3ff6a3d368d4d64248c` | 12840 |
| `out/registry23_five_mount_ui/ui_report.json` | `eda3bca7e3d9e36a9b55b3b73c0956171c1cd669d2940751fd3c83252f5c4bc8` | 2915 |

## Ledger / gate (quoted from disk)

- Prospective evidence ledger SHA `79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780`
- `signal_edge_ledger.json` SHA `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` SHA `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`, `control_legacy` PF mean **1.089** / worst era **0.903**

Plugin LIVE stays blocked. This candidate does not promote.

## Next

HOLD. No activation. No 8182/8183 bind. No repo, Git, `.env`, Schwab, orders, network, or spend. Independent foundation review, independent candidate review, and approved nav merge are still required. Root only activates after full approval.
