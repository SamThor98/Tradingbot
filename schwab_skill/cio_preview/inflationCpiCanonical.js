/** Hard-pinned previously verified BLS CPI frontend object. */
export const INFLATION_CPI_CANONICAL = Object.freeze({
  "schema_id": "research_inflation_cpi_v1",
  "status": "ok",
  "reason": null,
  "as_of": "2026-12-29",
  "authorized": true,
  "promotion": false,
  "qualification": false,
  "causal_claim": false,
  "predictive_claim": false,
  "alpha_claim": false,
  "read_only": true,
  "research_only": true,
  "pit_certified": false,
  "latest_vintage_not_pit": true,
  "vintage": "latest_retrieved_after_cutoff_not_pit",
  "publication_clock_verified": false,
  "revision_clock_verified": false,
  "publication_revision": "unverified",
  "seasonal_adjustment": "seasonally_adjusted",
  "unit": "index",
  "base_period": "unknown",
  "forward_fill": false,
  "normalize_on_load": false,
  "network": false,
  "http_status": 200,
  "method": "POST",
  "endpoint": "https://api.bls.gov/publicAPI/v2/timeseries/data/",
  "retrieval_utc": "2026-12-30T19:05:29.185434Z",
  "attempt_started_utc": "2026-12-30T19:05:28.833198Z",
  "observation_cutoff": "2026-12-29",
  "observation_period_latest": "2026-11",
  "request_body_sha256": "00e1f5bacc2f71a8ec042e47090c9634ea5c0d70e52d5420200b867e927c1034",
  "series_ids": [
    "CUSR0000SA0",
    "CUSR0000SA0L1E"
  ],
  "matched_periods": 35,
  "valid_paired_months": 34,
  "missing_periods": [
    "2025-10"
  ],
  "missing_reason": "Data unavailable due to the 2025 lapse in appropriations",
  "official_links": [
    "https://www.bls.gov/cpi/",
    "https://data.bls.gov/timeseries/CUSR0000SA0",
    "https://data.bls.gov/timeseries/CUSR0000SA0L1E"
  ],
  "source_pins": {
    "zip": {
      "sha256": "b1740db2c0643bc856d4d1454c0465840101e8fcd24c64f11bd9bc54f3e9e498",
      "bytes": 22935
    },
    "recovered_raw": {
      "sha256": "7374f5a7db1b6f3120fa54718b8f43a6cedd7f992c24ca6365264a9c3412a1fa",
      "bytes": 6503
    },
    "recovered_attempt": {
      "sha256": "ac634eb3780bd6b11387ea1ce89492e65e8104b0a172afe7afebca682154c5e1",
      "bytes": 683
    },
    "recovered_receipt": {
      "sha256": "7a1f5067502c4ea4ce1a17ffd2fd3116f0c63d057dd2236e8f8223740f4dc151",
      "bytes": 1276
    },
    "transported_raw": {
      "sha256": "c18174666bc7657d5218fa52ff59f168e6e167c8cf44766ff3e7e7a9f6061682",
      "bytes": 6507
    },
    "transported_attempt": {
      "sha256": "07c30d7036118daa2aa840bb9c4a0af3d5cdcf86b51c4f4b6be1422e779d034c",
      "bytes": 703
    },
    "transported_receipt": {
      "sha256": "cb6a6430e1ffca378188ff41eb47b51036b16f13ba0fb1d402bac1e1b36f9023",
      "bytes": 1312
    },
    "transport_recovery": {
      "sha256": "08ce2f6171d493ebc8074c7020e33b69f97bcf9f4f342513d088def563d63547",
      "bytes": 2656
    }
  },
  "latest": {
    "period": "2026-11",
    "all_items_index": "337.196",
    "core_index": "340.732",
    "prior_period": "2026-10",
    "prior_all_items_index": "337.476",
    "prior_core_index": "339.900",
    "year_ago_period": "2025-11",
    "year_ago_all_items_index": "325.063",
    "year_ago_core_index": "331.043",
    "all_items_mom_pct": "-0.08296886297",
    "core_mom_pct": "+0.24477787585",
    "all_items_yoy_pct": "+3.73250723706",
    "core_yoy_pct": "+2.92681011228",
    "unit": "index",
    "change_unit": "percent"
  },
  "unknown_changes": {
    "oct_2026_all_items_yoy": null,
    "oct_2026_core_yoy": null,
    "nov_2025_all_items_mom": null,
    "nov_2025_core_mom": null,
    "reason": "October 2025 source-missing; no fill"
  },
  "chart": {
    "months": [
      "2024-01",
      "2024-02",
      "2024-03",
      "2024-04",
      "2024-05",
      "2024-06",
      "2024-07",
      "2024-08",
      "2024-09",
      "2024-10",
      "2024-11",
      "2024-12",
      "2025-01",
      "2025-02",
      "2025-03",
      "2025-04",
      "2025-05",
      "2025-06",
      "2025-07",
      "2025-08",
      "2025-09",
      "2025-10",
      "2025-11",
      "2025-12",
      "2026-01",
      "2026-02",
      "2026-03",
      "2026-04",
      "2026-05",
      "2026-06",
      "2026-07",
      "2026-08",
      "2026-09",
      "2026-10",
      "2026-11"
    ],
    "all_items_y_min": "309.698",
    "all_items_y_max": "337.476",
    "core_y_min": "314.319",
    "core_y_max": "340.732",
    "y_unit": "index",
    "gap_period": "2025-10"
  },
  "months": [
    {
      "period": "2024-01",
      "all_items_index": "309.698",
      "core_index": "314.319",
      "all_items_raw": "309.698",
      "core_raw": "314.319",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2024-02",
      "all_items_index": "310.967",
      "core_index": "315.564",
      "all_items_raw": "310.967",
      "core_raw": "315.564",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2024-03",
      "all_items_index": "312.345",
      "core_index": "316.792",
      "all_items_raw": "312.345",
      "core_raw": "316.792",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2024-04",
      "all_items_index": "313.023",
      "core_index": "317.649",
      "all_items_raw": "313.023",
      "core_raw": "317.649",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2024-05",
      "all_items_index": "313.175",
      "core_index": "318.095",
      "all_items_raw": "313.175",
      "core_raw": "318.095",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2024-06",
      "all_items_index": "313.044",
      "core_index": "318.390",
      "all_items_raw": "313.044",
      "core_raw": "318.390",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2024-07",
      "all_items_index": "313.569",
      "core_index": "318.940",
      "all_items_raw": "313.569",
      "core_raw": "318.940",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2024-08",
      "all_items_index": "314.062",
      "core_index": "319.750",
      "all_items_raw": "314.062",
      "core_raw": "319.750",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2024-09",
      "all_items_index": "314.732",
      "core_index": "320.732",
      "all_items_raw": "314.732",
      "core_raw": "320.732",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2024-10",
      "all_items_index": "315.631",
      "core_index": "321.731",
      "all_items_raw": "315.631",
      "core_raw": "321.731",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2024-11",
      "all_items_index": "316.528",
      "core_index": "322.657",
      "all_items_raw": "316.528",
      "core_raw": "322.657",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2024-12",
      "all_items_index": "317.604",
      "core_index": "323.259",
      "all_items_raw": "317.604",
      "core_raw": "323.259",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2025-01",
      "all_items_index": "318.961",
      "core_index": "324.638",
      "all_items_raw": "318.961",
      "core_raw": "324.638",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2025-02",
      "all_items_index": "319.679",
      "core_index": "325.465",
      "all_items_raw": "319.679",
      "core_raw": "325.465",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2025-03",
      "all_items_index": "319.785",
      "core_index": "325.690",
      "all_items_raw": "319.785",
      "core_raw": "325.690",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2025-04",
      "all_items_index": "320.302",
      "core_index": "326.467",
      "all_items_raw": "320.302",
      "core_raw": "326.467",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2025-05",
      "all_items_index": "320.620",
      "core_index": "326.893",
      "all_items_raw": "320.620",
      "core_raw": "326.893",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2025-06",
      "all_items_index": "321.435",
      "core_index": "327.658",
      "all_items_raw": "321.435",
      "core_raw": "327.658",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2025-07",
      "all_items_index": "322.169",
      "core_index": "328.682",
      "all_items_raw": "322.169",
      "core_raw": "328.682",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2025-08",
      "all_items_index": "323.291",
      "core_index": "329.700",
      "all_items_raw": "323.291",
      "core_raw": "329.700",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2025-09",
      "all_items_index": "324.245",
      "core_index": "330.418",
      "all_items_raw": "324.245",
      "core_raw": "330.418",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2025-10",
      "all_items_index": null,
      "core_index": null,
      "all_items_raw": "-",
      "core_raw": "-",
      "missing": true,
      "missing_reason": "Data unavailable due to the 2025 lapse in appropriations",
      "unit": "index"
    },
    {
      "period": "2025-11",
      "all_items_index": "325.063",
      "core_index": "331.043",
      "all_items_raw": "325.063",
      "core_raw": "331.043",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2025-12",
      "all_items_index": "326.031",
      "core_index": "331.814",
      "all_items_raw": "326.031",
      "core_raw": "331.814",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2026-01",
      "all_items_index": "326.588",
      "core_index": "332.793",
      "all_items_raw": "326.588",
      "core_raw": "332.793",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2026-02",
      "all_items_index": "327.460",
      "core_index": "333.512",
      "all_items_raw": "327.460",
      "core_raw": "333.512",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2026-03",
      "all_items_index": "330.293",
      "core_index": "334.165",
      "all_items_raw": "330.293",
      "core_raw": "334.165",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2026-04",
      "all_items_index": "332.407",
      "core_index": "335.423",
      "all_items_raw": "332.407",
      "core_raw": "335.423",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2026-05",
      "all_items_index": "333.979",
      "core_index": "336.121",
      "all_items_raw": "333.979",
      "core_raw": "336.121",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2026-06",
      "all_items_index": "332.568",
      "core_index": "336.065",
      "all_items_raw": "332.568",
      "core_raw": "336.065",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2026-07",
      "all_items_index": "332.813",
      "core_index": "336.789",
      "all_items_raw": "332.813",
      "core_raw": "336.789",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2026-08",
      "all_items_index": "334.131",
      "core_index": "337.765",
      "all_items_raw": "334.131",
      "core_raw": "337.765",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2026-09",
      "all_items_index": "336.298",
      "core_index": "338.896",
      "all_items_raw": "336.298",
      "core_raw": "338.896",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2026-10",
      "all_items_index": "337.476",
      "core_index": "339.900",
      "all_items_raw": "337.476",
      "core_raw": "339.900",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    },
    {
      "period": "2026-11",
      "all_items_index": "337.196",
      "core_index": "340.732",
      "all_items_raw": "337.196",
      "core_raw": "340.732",
      "missing": false,
      "missing_reason": null,
      "unit": "index"
    }
  ],
  "label": "Descriptive BLS CPI-U seasonally adjusted index prints",
  "caveats": [
    "Latest vintage retrieved after cutoff 2026-12-29; not PIT or as-known-at-cutoff.",
    "Publication and revision clocks are unverified.",
    "Index base period is unknown in the pinned payload.",
    "October 2025 is source-missing due to the 2025 lapse in appropriations.",
    "Not a promotion, causal, predictive, or alpha claim."
  ],
  "abspath_omitted": true,
  "payload_digest": "03815e04b771e712bab50c64943995130e288c6cb159973840fa5938bc23d626"
});
