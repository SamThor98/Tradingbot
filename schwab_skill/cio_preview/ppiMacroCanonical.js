/** Hard-pinned previously verified BLS PPI frontend object. Deep-frozen even if a root freeze is already present. */
function deepFreeze(value) {
  if (value === null || typeof value !== "object") return value;
  for (const key of Object.keys(value)) deepFreeze(value[key]);
  return Object.freeze(value);
}

export const PPI_MACRO_CANONICAL = deepFreeze({
  "schema_id": "research_ppi_macro_v1",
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
  "historical_point_publication_revision": "unknown",
  "retries_reconstructed_from_sanitized_receipt": false,
  "original_receipt_transferred": false,
  "opaque_original_receipt_sha256": "6cfbd627d802721b07525ed0c0efba3b9abef4e1137700567da27b7b9fd34815",
  "opaque_original_receipt_bytes": 2293,
  "seasonal_adjustment": "seasonally_adjusted",
  "unit": "index",
  "bases_differ": true,
  "level_spread_comparable": false,
  "computed_sa_yoy_not_published_nsa_yoy": true,
  "forward_fill": false,
  "network": false,
  "http_status": 200,
  "method": "POST",
  "endpoint": "https://api.bls.gov/publicAPI/v2/timeseries/data/",
  "retrieval_utc": "2026-12-30T19:52:55.719Z",
  "official_release_observed_utc": "2026-12-15T13:30:00Z",
  "observation_cutoff": "2026-12-29",
  "observation_period_latest": "2026-11",
  "request_body_sha256": "a3e44ea9c720c5bf278a4445fd116e23ac19637696881c37e4097a4390b10e90",
  "series": [
    {
      "id": "WPSFD4",
      "label": "PPI final demand",
      "seasonal_adjustment": "seasonally_adjusted",
      "base": "Nov 2009=100",
      "unit": "index"
    },
    {
      "id": "WPSFD49116",
      "label": "PPI final demand less foods, energy, and trade services",
      "seasonal_adjustment": "seasonally_adjusted",
      "base": "Aug 2013=100",
      "unit": "index"
    }
  ],
  "matched_months": 35,
  "preliminary_periods": [
    "2026-08",
    "2026-09",
    "2026-10",
    "2026-11"
  ],
  "official_links": [
    "https://www.bls.gov/ppi/",
    "https://www.bls.gov/web/ppi/ppi-fdidsf.htm",
    "https://data.bls.gov/timeseries/WPSFD4",
    "https://data.bls.gov/timeseries/WPSFD49116"
  ],
  "source_pins": {
    "zip": {
      "sha256": "5c64a3932feaffeb069031b16e5acac0065b48354504d33dae39cf3d25327597",
      "bytes": 2034
    },
    "raw": {
      "sha256": "6aa9b8091356283cdfab60666bd9ac6639e2273be8eebbf17949312a64c47879",
      "bytes": 7338
    },
    "sanitized_receipt": {
      "sha256": "ca1184e6b682374c340044f174f3517d0d3a74c0183593b0a776f8412a0513a6",
      "bytes": 1634
    }
  },
  "latest": {
    "period": "2026-11",
    "final_demand_index": "159.731",
    "core_index": "145.355",
    "final_demand_preliminary": true,
    "core_preliminary": true,
    "prior_period": "2026-10",
    "prior_final_demand_index": "159.931",
    "prior_core_index": "144.839",
    "year_ago_period": "2025-11",
    "year_ago_final_demand_index": "151.054",
    "year_ago_core_index": "138.574",
    "final_demand_mom_pct": "-0.12505393",
    "core_mom_pct": "+0.35625764",
    "final_demand_sa_yoy_pct": "+5.74430336",
    "core_sa_yoy_pct": "+4.89341435",
    "mom_denominator_period": "2026-10",
    "yoy_denominator_period": "2025-11",
    "unit": "index",
    "change_unit": "percent"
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
    "final_demand_y_min": "142.576",
    "final_demand_y_max": "159.931",
    "core_y_min": "130.175",
    "core_y_max": "145.355",
    "y_unit": "index",
    "final_demand_base": "Nov 2009=100",
    "core_base": "Aug 2013=100"
  },
  "months": [
    {
      "period": "2024-01",
      "final_demand_index": "142.576",
      "core_index": "130.175",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2024-02",
      "final_demand_index": "143.356",
      "core_index": "130.666",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2024-03",
      "final_demand_index": "143.521",
      "core_index": "130.980",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2024-04",
      "final_demand_index": "144.197",
      "core_index": "131.634",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2024-05",
      "final_demand_index": "144.224",
      "core_index": "131.911",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2024-06",
      "final_demand_index": "144.869",
      "core_index": "132.210",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2024-07",
      "final_demand_index": "144.922",
      "core_index": "132.712",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2024-08",
      "final_demand_index": "145.409",
      "core_index": "133.040",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2024-09",
      "final_demand_index": "145.803",
      "core_index": "133.296",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2024-10",
      "final_demand_index": "146.294",
      "core_index": "133.598",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2024-11",
      "final_demand_index": "146.447",
      "core_index": "133.767",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2024-12",
      "final_demand_index": "147.052",
      "core_index": "134.190",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2025-01",
      "final_demand_index": "147.975",
      "core_index": "134.752",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2025-02",
      "final_demand_index": "148.233",
      "core_index": "135.318",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2025-03",
      "final_demand_index": "148.055",
      "core_index": "135.487",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2025-04",
      "final_demand_index": "147.655",
      "core_index": "135.243",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2025-05",
      "final_demand_index": "148.153",
      "core_index": "135.432",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2025-06",
      "final_demand_index": "148.393",
      "core_index": "135.631",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2025-07",
      "final_demand_index": "149.597",
      "core_index": "136.554",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2025-08",
      "final_demand_index": "149.327",
      "core_index": "137.021",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2025-09",
      "final_demand_index": "150.245",
      "core_index": "137.328",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2025-10",
      "final_demand_index": "150.439",
      "core_index": "138.201",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2025-11",
      "final_demand_index": "151.054",
      "core_index": "138.574",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2025-12",
      "final_demand_index": "151.592",
      "core_index": "138.768",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2026-01",
      "final_demand_index": "152.468",
      "core_index": "139.457",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2026-02",
      "final_demand_index": "153.204",
      "core_index": "140.095",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2026-03",
      "final_demand_index": "154.393",
      "core_index": "140.419",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2026-04",
      "final_demand_index": "156.061",
      "core_index": "141.152",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2026-05",
      "final_demand_index": "156.874",
      "core_index": "142.242",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2026-06",
      "final_demand_index": "156.675",
      "core_index": "142.522",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2026-07",
      "final_demand_index": "156.915",
      "core_index": "143.182",
      "final_demand_preliminary": false,
      "core_preliminary": false,
      "unit": "index"
    },
    {
      "period": "2026-08",
      "final_demand_index": "157.550",
      "core_index": "143.631",
      "final_demand_preliminary": true,
      "core_preliminary": true,
      "unit": "index"
    },
    {
      "period": "2026-09",
      "final_demand_index": "159.792",
      "core_index": "144.312",
      "final_demand_preliminary": true,
      "core_preliminary": true,
      "unit": "index"
    },
    {
      "period": "2026-10",
      "final_demand_index": "159.931",
      "core_index": "144.839",
      "final_demand_preliminary": true,
      "core_preliminary": true,
      "unit": "index"
    },
    {
      "period": "2026-11",
      "final_demand_index": "159.731",
      "core_index": "145.355",
      "final_demand_preliminary": true,
      "core_preliminary": true,
      "unit": "index"
    }
  ],
  "label": "Descriptive BLS PPI final-demand seasonally adjusted index prints",
  "caveats": [
    "WPSFD4 base Nov 2009=100 and WPSFD49116 base Aug 2013=100; never compare level spread.",
    "Computed SA YoY is not published NSA YoY.",
    "August-November 2026 prints are preliminary.",
    "Official release separately observed 2026-12-15T13:30:00Z; API retrieval is latest vintage after cutoff.",
    "Publication and revision of each historical point are unknown; not PIT.",
    "Sanitized receipt does not reconstruct original retries.",
    "Not a promotion, causal, predictive, or alpha claim."
  ],
  "abspath_omitted": true,
  "payload_digest": "0c48610f218e5c12965687a3114c1e5eabdc3655065c47ed6ca6810a531ffffe"
});
