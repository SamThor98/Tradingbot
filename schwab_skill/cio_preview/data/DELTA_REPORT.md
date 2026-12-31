# Corrected offline additive clock-matrix delta

Corrected public additive delta only. Prior sealed candidate files were not rewritten. No network, no source fetch, no raw HTML content transfer, no private headers, and no rewrite of the sealed ten-row matrix.

## Original ten-row pins

| Artifact | Bytes | SHA-256 |
| --- | --- | --- |
| Local sealed `CLOCK_MATRIX.json` | 32448 | `c7ac14109aa17d810dd364153c3bdd1591adc6dfa068d3492e0df374fc2fda11` |
| Public `CLOCK_MATRIX_PUBLIC.json` | 32451 | `7bec1466ccf5382862fde6aa76337cbcbf3f90e9831a276901424e31c9f49b4b` |

Original rows are referenced by those pins. They are not copied into this delta. Original caveats remain flagged, not repaired, including the GDP public/local retrieval-end string difference.

## New source rows

Exactly two separately typed rows.

| Row | Type | Official URL | Latest period | Publication / release | Modified | Retrieval | Coverage |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ECI | BLS Employment Cost Index summary | `https://www.bls.gov/news.release/eci.nr0.htm` | 2026-Q3 | printed 2026-10-30 8:30 a.m. ET; printed UTC null; derived UTC `2026-10-30T12:30:00Z` only from independent receipt | page last modified 2026-12-11 | 2026-12-30T21:51:21.657Z to 21:51:21.852Z | 75/80 Table A cells; 5 dashes unknown not zero |
| G.19 | Federal Reserve consumer credit | `https://www.federalreserve.gov/releases/g19/current/` | 2026-10 preliminary | date 2026-12-07; time null; UTC null | last update 2026-12-07 | 2026-12-30T21:57:34.943Z to 21:57:35.205Z | 283/299 cells; 16 n.a. unknown not zero |

ECI units are percent change. Three-month changes are seasonally adjusted. Twelve-month changes are not seasonally adjusted. SA and NSA are not compared.

G.19 October is preliminary. 2026-Q2, 2026-Q3, August, and September are revised. SA outstanding/flow/growth and NSA outstanding/flow remain separate measures.

## Raw metadata pins

`raw_content_transferred` is false. `raw_hash_metadata_included` is true. Desktop raw is null. Disposition is local-only HTML not transferred.

| Source | Bytes | SHA-256 |
| --- | --- | --- |
| ECI public receipt pin | 66262 | `280a59779855621b7dd154df5afee538f659ed99a87be567da2cc9b573b9dd4d` |
| G.19 public receipt pin | 135048 | `d764a97927c93ce47b4b1276cc88237acc8285a84a08aa869258735daf3cc8aa` |

## Blocked access evidence

NVIDIA IR GET returned HTTP 403, access denied. This is separate evidence. It is not a valid source and not a third dataset row. No guidance observation, enrollment, or scoring. Published date and clock remain unknown. Retrieval UTC `2026-12-30T22:01:57.770Z` is not used as publication time. Denial-body metadata from the sanitized failure receipt: 5444 bytes, SHA-256 `0c8bef3ab5cbf8529571317ab78b275dd0fbfdcb965b48d552e636091b936661`. The denial body was not read. Desktop raw is null.

## Claims

No active dashboard assertion. No PIT or latest-vintage claim beyond the retrieved pins. Unknown values stay null.
