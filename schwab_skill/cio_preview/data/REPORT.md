# Offline source clock matrix

Bounded local audit of ten existing public receipts. No network, no source fetch, no raw HTML transfer, no private headers, and no reading of the original PPI private receipt.

## Scope

Datasets: housing, BEA PCE, Fed G.17, JOLTS, Treasury curve, BEA GDP, CPI, labor, PPI, retail.

Unknown clocks and missing raw hashes are recorded as `null`. Release times were not inferred. Treasury XML is kept separate from FRED. GDP advance/second/third columns are same-quarter estimate vintages, not three distinct quarters.

## Per-source clocks

| Dataset | Official URL | Latest period | Publication / release | Retrieval | Coverage |
| --- | --- | --- | --- | --- | --- |
| housing | Census/HUD PDF CB26-201 | 2026-11 | 2026-12-17T13:30:00Z | rendered verify 2026-12-30T21:04:55Z; HTTP retrieval null | 13/13 |
| BEA PCE | BEA 26-57 HTML | 2026-11 | 2026-12-23T13:30:00Z | 2026-12-30T21:15:37.878Z to 21:15:38.447Z | 2/2 table months |
| Fed G.17 | Table 11 HTML | 2026-11 | date 2026-12-16; time null | 2026-12-30T21:21:21.035564Z to 21:21:21.287018Z | 35/35 |
| JOLTS | BLS API | 2026-10 | stated 2026-12-01T15:00:00Z | 2026-12-30T21:26:37.385134Z to 21:26:37.560366Z | 34/34 x 6 series |
| Treasury | Treasury 2026 XML | cutoff 2026-12-29 | publication null; feed updated 2026-12-30T20:43:16Z; cutoff entry updated 2026-12-29T20:46:01Z | 2026-12-30T21:31:40.388995Z to 21:31:40.672523Z | 248/249 dates |
| BEA GDP | BEA 26-56 HTML | 2026Q3 third estimate | 2026-12-23T13:30:00Z | 2026-12-30T21:38:18.580639Z to 21:38:18.952510Z | 1 quarter vintage table |
| CPI | BLS API | 2026-11 | null | attempt 2026-12-30T19:05:28.833198Z; retrieval 19:05:29.185434Z | 34/35 paired |
| labor | BLS API | 2026-11 | null | 2026-12-30T18:52:35.912Z to 18:52:36.396Z | 22/23 paired |
| PPI | BLS API | 2026-11 | stated 2026-12-15T13:30:00Z outside PUBLIC_RECEIPT | retrieval 2026-12-30T19:52:55.719Z; start null | 35/35 |
| retail | Census MARTS txt | 2026-11 | null | 2026-12-30T19:27:18.008Z to 19:27:18.433Z | 35/35 |

## Transport and hashes

Local SHA-256 checks matched available receipt and raw pins. Raw content was not printed.

- Housing: rendered-only no raw; raw SHA/bytes null.
- BEA PCE, G.17, BEA GDP: raw laptop-only HTML; hashes verified locally.
- JOLTS, Treasury, CPI recovered original, labor, PPI, retail: public transferable raw; hashes verified locally.
- CPI: CRLF transfer found. Exact raw normalized forensic digest is `7374f5a7db1b6f3120fa54718b8f43a6cedd7f992c24ca6365264a9c3412a1fa` (6503 bytes). Transported CRLF raw digest is `c18174666bc7657d5218fa52ff59f168e6e167c8cf44766ff3e7e7a9f6061682` (6507 bytes). Current on-disk files match the transported variants.
- PPI: public receipt used; original receipt hashed unread.

## Contradictions flagged, not repaired

1. JOLTS original receipt says independent release-page verification unknown; later independent validation reports PASS.
2. BEA PCE public and local receipts have equal field values but different digests.
3. CPI current on-disk hashes are the CRLF transported variants, not the recovered LF originals.
4. BEA GDP allowlisted URL omits `www`; HTML canonical URL includes `www`.
5. PPI release clock is stated in the report/marker and absent from PUBLIC_RECEIPT.
6. Treasury independent validation notes unresolved prior FRED dashboard label swap; Treasury and FRED remain separate.

## Unknowns

Housing raw PDF identity and HTTP retrieval clocks; G.17 release time; Treasury publication clock; CPI/labor/retail publication and revision clocks; JOLTS and PPI API revision clocks; several operator cutoffs; GDP deflator; later-vintage status where receipts leave it unknown.

All ten vintages are non-PIT. Housing is a December 17 rendered snapshot, not latest-vintage verified.
