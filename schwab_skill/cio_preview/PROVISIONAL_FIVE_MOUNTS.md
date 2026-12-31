# PROVISIONAL five-mount consolidation foundation (not final release)

Created `D:/TradingBot_cio_five_mounts_on18_20261230` from the independently approved four-mount provisional foundation. Combined the newly sealed JOLTS three-file host delta against the common exact active18 parent. This is a provisional five-mount foundation for independent review. No final release. No activation.

## Sources

Four-mount foundation: `D:/TradingBot_cio_five_mount_union_20261230` report `PROVISIONAL_FOUR_MOUNTS.md` `e46dc5d83b5d01a80d59aa120535392c147ac7aaa1c58043e9f6188da4a26106` / 2132, manifest `PROVISIONAL_FOUR_MOUNTS_MANIFEST.json` `c47d586a764d7bed0799a7bd4636173f22c72137407bd9bdc113af8500271448` / 10037. BEA PCE, G17, MSFT, and Treasury mounts remain independently approved.

JOLTS host: `D:/TradingBot_cio_jolts_host_20261230` report `8bbf1b6b89df68beabefda54d5bd03156574e6f4909f490b7c7111b1ae800175` / 5130, manifest `f73acf9b6f3e513630bf6f162976ee9c1d991927176e28ac38e8400e354bed06` / 5954. Independent host review is still pending. Corrected standalone `D:/TradingBot_cio_jolts_guarded_fixed_20261230` is independently approved.

Common active18 parent: `D:/TradingBot_cio_four_mount_registry_combined_20261230` report `2066cbd1005292bd4c5099dafacd9d9b29f471635deb28b975c3c7bbf6e1dbd1` / 3294, manifest `52a16960ecab529b13da776fac0d008bb9d8cd006ba3e41d79f63438d8c1f35b` / 23497.

## Merge

Copied the four-mount union, then applied only the JOLTS host delta versus the common parent onto the union `index.html`, `preview.js`, and `preview_app.py`. The JOLTS host files were not copied whole, so BEA, G17, MSFT, and Treasury stay present. Exact JOLTS namespace bytes were copied from the sealed host into `jolts/`. Patch: `FIVE_MOUNT_JOLTS_DELTA.patch` `4a1684585d9cf7e636acbc61f1d4f1550acab27f28d9cdd05fa611cbf895a12b` / 8430. Versus the union, the three host files changed in 1 / 9 / 6 hunks.

Registry stays 18 rows, exact bytes `dfeccfae84151cc195227933977ab79f61c896a39d1e5044be4508aaa789807b` / 21070. `preview.css` and `launch_preview.py` stay byte-identical to the union. Six public parent raw receipts stay exact. No 23-registry or nav-repair folders were edited.

Five independent trusted routes remain:

- `/api/research-desk/bea-pce-release`
- `/api/research-desk/fed-g17-table11`
- `/api/research-desk/msft-annual-cash?ticker=MSFT&as_of=2026-12-29`
- `/api/research-desk/treasury-curve?as_of=2026-12-29`
- `/api/research-desk/jolts?as_of=2026-12-29`

HOLD current18 active. No bind of 8182/8183/8000. No repo, Git, `.env`, Schwab, orders, network, or provider spend.

## Actual proof

`python -m ruff check verify_five_mounts.py`: pass.

`python verify_five_mounts.py`: PASS. Inherited **56** semantic cases exact against `parent56_semantic.json`, same six volatile keys only: `audited_at`, `checked_at`, `elapsed_ms`, `elapsed_sec`, `last_check`, `session_clock_now_et`. Five exact payloads: BEA `5f530874f58ab6bc19c88116a7eb29e98ef417d1bb7f6f16c722281d4fda7676` / 2520, G17 `946742de59d89b8c493cab8e6a38b5a3966afe628fb436b0331ce75f29ffa011` / 13506, MSFT `f1c1f336f3373336fb73ce2e5ec11bc343c2468777cb62d8f86a8f281420a05b` / 14148, Treasury raw `9e2fff24977e81f61a94916aa3aac5ef00e5244a85e0a72cdc3d8842097cd45f` / 5304, JOLTS `8f13840728ade394626c4706c5805d89f1d73fc7de93315201a62d601ee49215` / 89421 digest `30485e45326c7583fe03f843f42989960e38a5a3d26fb047a48bc59553583779`. **55** negative/guard probes. **13** exact static assets. Direct ASGI only.

`node test_five_mounts_ui.mjs`: PASS **6**. Ephemeral port **58164**. Viewports 390/768/1440, light and dark. All five mounts individually focused after layout settle: BEA seven-row / 4.2, G17 35-row / 76.7, Treasury 5.07%, JOLTS 7739 / 4.6% / 5365 / 3.4% / 3300 / 2.1%, MSFT two annual cards 71.611 / 66.987 and Unknown. Stale tab and stale Earnings Calendar overlay carry no outdated JOLTS response. Tamper renders Unknown. Registry 18. Overflow **0** at 390/768 and **-15** at 1440. Console errors **[]**. Thirty focused screenshots in `out/five_mounts_ui/`.

## Pins

| File | SHA-256 | Bytes |
|---|---|---|
| `index.html` | `1f0a3805ca77b953b66f60db7953b5edf506e829c48cacef8b50bf18c516b4b9` | 27563 |
| `preview.js` | `405be34387ecdab3676093ae3be8f148c336818de39e909bf534f42453444c08` | 206308 |
| `preview_app.py` | `90d027de6b5ed510bb4205014a13bdacc1ff1d462a6c7b063bf517b0378eb0fb` | 54561 |
| `jolts/researchJolts.js` | `51b5abd0c6a2250775d5f979f3bbf342ec75cc19f82f986fa73f761452420f4a` | 6315 |
| `jolts/joltsCanonical.js` | `1bd918f6f95a0d550a90b0da2fef55942c8f9dd9f066149fea620d9be4c88928` | 89661 |
| `jolts/researchJolts.css` | `3356ab6657ccbef45fdac82eeac115e2c3b75c62a0faa526d421221ee659902f` | 979 |
| `jolts/jolts_static.py` | `053e15474b65d5fcaae6a3b2cb012b1a84577a8781ba301fee8df5b369992cef` | 5220 |
| `jolts/jolts_route.py` | `808707547fa1911fe6f047abb9a32675f5c6e0a8c9b2b0d4643ec8ed2222244a` | 1777 |
| `verify_five_mounts.py` | `2fcf4620c03645b706c852d711993dedda40aee4cde90b654f0fc9adbb70be04` | 14735 |
| `test_five_mounts_ui.mjs` | `e4497467a96fe15d51a494b0804f5024595d8bedca5ddaa5da10d40909dbbdd7` | 20723 |
| `PROVISIONAL_FIVE_MOUNTS_ASGI.json` | `073fabd54ba561aa5c586146efd11ed51d4e2bce361f8b089778a6241e39f39b` | 12696 |
| `out/five_mounts_ui/ui_report.json` | `d579ff6fb7897da7d5229394a7c84089640bcdbdfb1b0f1ad1e2c11c04cedf66` | 2845 |

## Ledger / gate (quoted from disk)

- Prospective evidence ledger SHA `79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780`
- `signal_edge_ledger.json` SHA `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` SHA `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`, `control_legacy` PF mean **1.089** / worst era **0.903**

Plugin LIVE stays blocked. This sibling does not promote.

## Next

HOLD until independent review of this five-mount foundation. Independent JOLTS host review is still pending. Do not repair the 23-source registry or nav from this seal. Do not mount onto the active preview, deploy, or swap.
