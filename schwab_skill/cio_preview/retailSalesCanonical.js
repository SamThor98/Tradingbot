/** Hard-pinned previously verified Census retail-sales frontend object. */
export const RETAIL_SALES_CANONICAL = Object.freeze({
  "schema_id": "research_retail_sales_v1",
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
  "publication_revision": "unknown",
  "raw_header_states_sa_or_units": false,
  "parent_table_semantics_verified": true,
  "seasonal_adjustment": "seasonally_adjusted_holiday_trading_day",
  "nominal_not_real": true,
  "real_inflation_adjusted": false,
  "raw_table_unit": "millions_usd",
  "display_unit": "USD billions",
  "change_unit": "percent",
  "forward_fill": false,
  "seasonal_factors_used": false,
  "network": false,
  "http_status": 200,
  "method": "GET",
  "source_url": "https://www.census.gov/retail/marts/www/adv44X72.txt",
  "parent_table_url": "https://www.census.gov/retail/marts/www/timeseries.html",
  "marts_url": "https://www.census.gov/retail/index.html",
  "retrieval_utc": "2026-12-30T19:27:18.433Z",
  "attempt_started_utc": "2026-12-30T19:27:18.008Z",
  "observation_cutoff": "2026-12-29",
  "observation_period_latest": "2026-11",
  "window_start": "2024-01",
  "matched_months": 35,
  "december_2026_present": false,
  "full_transfer_test_bundle_verified": false,
  "omitted_synthetic_fixtures": [
    "fixtures/synthetic_ambiguous.txt",
    "fixtures/synthetic_dup_year.txt",
    "fixtures/synthetic_interior_gap.txt",
    "fixtures/synthetic_ok.txt",
    "fixtures/synthetic_seasonal_only.txt"
  ],
  "source_pins": {
    "zip": {
      "sha256": "ee8d5ae30c1294fb5d5b48b6e89d07cf800be3d8055763b43892599ac818a17d",
      "bytes": 16524
    },
    "raw": {
      "sha256": "99d36a31d52401e0da311bdf780155db0680f11228031b1552673ae90f596eec",
      "bytes": 9345
    },
    "attempt": {
      "sha256": "3a23a3c4212dc9e39295a2ee91e3e4a12a16d5856b7bda68bd6b2c929e4946c0",
      "bytes": 444
    },
    "receipt": {
      "sha256": "d8219a541245875eb9dfda9be57e605266bf6206e0a4897d12443cdd5df41816",
      "bytes": 635
    }
  },
  "latest": {
    "period": "2026-11",
    "sales_millions_usd": 748738,
    "sales_billions_usd": "748.738",
    "prior_period": "2026-10",
    "prior_sales_millions_usd": 748693,
    "prior_sales_billions_usd": "748.693",
    "year_ago_period": "2025-11",
    "year_ago_sales_millions_usd": 704706,
    "year_ago_sales_billions_usd": "704.706",
    "mom_pct": "+0.00601047",
    "yoy_pct": "+6.24827942",
    "mom_denominator_period": "2026-10",
    "yoy_denominator_period": "2025-11",
    "mom_denominator_billions_usd": "748.693",
    "yoy_denominator_billions_usd": "704.706"
  },
  "coverage": {
    "window_months_expected": 35,
    "window_months_present": 35,
    "mom_denominator_coverage": "2026-10 present",
    "yoy_denominator_coverage": "2025-11 present",
    "december_2026": "absent"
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
    "y_min_billions_usd": "660.602",
    "y_max_billions_usd": "748.738",
    "y_unit": "USD billions",
    "x_unit": "month"
  },
  "months": [
    {
      "period": "2024-01",
      "year": "2024",
      "month": "JAN",
      "sales_millions_usd": 660602,
      "sales_billions_usd": "660.602",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2024-02",
      "year": "2024",
      "month": "FEB",
      "sales_millions_usd": 664621,
      "sales_billions_usd": "664.621",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2024-03",
      "year": "2024",
      "month": "MAR",
      "sales_millions_usd": 664328,
      "sales_billions_usd": "664.328",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2024-04",
      "year": "2024",
      "month": "APR",
      "sales_millions_usd": 664858,
      "sales_billions_usd": "664.858",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2024-05",
      "year": "2024",
      "month": "MAY",
      "sales_millions_usd": 667659,
      "sales_billions_usd": "667.659",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2024-06",
      "year": "2024",
      "month": "JUN",
      "sales_millions_usd": 666040,
      "sales_billions_usd": "666.040",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2024-07",
      "year": "2024",
      "month": "JUL",
      "sales_millions_usd": 673662,
      "sales_billions_usd": "673.662",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2024-08",
      "year": "2024",
      "month": "AUG",
      "sales_millions_usd": 670668,
      "sales_billions_usd": "670.668",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2024-09",
      "year": "2024",
      "month": "SEP",
      "sales_millions_usd": 676005,
      "sales_billions_usd": "676.005",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2024-10",
      "year": "2024",
      "month": "OCT",
      "sales_millions_usd": 681808,
      "sales_billions_usd": "681.808",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2024-11",
      "year": "2024",
      "month": "NOV",
      "sales_millions_usd": 685709,
      "sales_billions_usd": "685.709",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2024-12",
      "year": "2024",
      "month": "DEC",
      "sales_millions_usd": 691794,
      "sales_billions_usd": "691.794",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2025-01",
      "year": "2025",
      "month": "JAN",
      "sales_millions_usd": 687058,
      "sales_billions_usd": "687.058",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2025-02",
      "year": "2025",
      "month": "FEB",
      "sales_millions_usd": 683772,
      "sales_billions_usd": "683.772",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2025-03",
      "year": "2025",
      "month": "MAR",
      "sales_millions_usd": 694750,
      "sales_billions_usd": "694.750",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2025-04",
      "year": "2025",
      "month": "APR",
      "sales_millions_usd": 695464,
      "sales_billions_usd": "695.464",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2025-05",
      "year": "2025",
      "month": "MAY",
      "sales_millions_usd": 685488,
      "sales_billions_usd": "685.488",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2025-06",
      "year": "2025",
      "month": "JUN",
      "sales_millions_usd": 691883,
      "sales_billions_usd": "691.883",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2025-07",
      "year": "2025",
      "month": "JUL",
      "sales_millions_usd": 698280,
      "sales_billions_usd": "698.280",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2025-08",
      "year": "2025",
      "month": "AUG",
      "sales_millions_usd": 700407,
      "sales_billions_usd": "700.407",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2025-09",
      "year": "2025",
      "month": "SEP",
      "sales_millions_usd": 700614,
      "sales_billions_usd": "700.614",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2025-10",
      "year": "2025",
      "month": "OCT",
      "sales_millions_usd": 700408,
      "sales_billions_usd": "700.408",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2025-11",
      "year": "2025",
      "month": "NOV",
      "sales_millions_usd": 704706,
      "sales_billions_usd": "704.706",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2025-12",
      "year": "2025",
      "month": "DEC",
      "sales_millions_usd": 706264,
      "sales_billions_usd": "706.264",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2026-01",
      "year": "2026",
      "month": "JAN",
      "sales_millions_usd": 701860,
      "sales_billions_usd": "701.860",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2026-02",
      "year": "2026",
      "month": "FEB",
      "sales_millions_usd": 707959,
      "sales_billions_usd": "707.959",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2026-03",
      "year": "2026",
      "month": "MAR",
      "sales_millions_usd": 719700,
      "sales_billions_usd": "719.700",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2026-04",
      "year": "2026",
      "month": "APR",
      "sales_millions_usd": 723921,
      "sales_billions_usd": "723.921",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2026-05",
      "year": "2026",
      "month": "MAY",
      "sales_millions_usd": 731415,
      "sales_billions_usd": "731.415",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2026-06",
      "year": "2026",
      "month": "JUN",
      "sales_millions_usd": 732898,
      "sales_billions_usd": "732.898",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2026-07",
      "year": "2026",
      "month": "JUL",
      "sales_millions_usd": 729915,
      "sales_billions_usd": "729.915",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2026-08",
      "year": "2026",
      "month": "AUG",
      "sales_millions_usd": 740502,
      "sales_billions_usd": "740.502",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2026-09",
      "year": "2026",
      "month": "SEP",
      "sales_millions_usd": 746553,
      "sales_billions_usd": "746.553",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2026-10",
      "year": "2026",
      "month": "OCT",
      "sales_millions_usd": 748693,
      "sales_billions_usd": "748.693",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    },
    {
      "period": "2026-11",
      "year": "2026",
      "month": "NOV",
      "sales_millions_usd": 748738,
      "sales_billions_usd": "748.738",
      "unit_raw": "millions_usd",
      "unit_display": "USD billions"
    }
  ],
  "label": "Descriptive Census retail and food services sales",
  "caveats": [
    "Raw MARTS header does not itself state seasonal adjustment or units.",
    "Official Census parent-table semantics: seasonally adjusted, including holiday and trading-day adjustment; millions of dollars; nominal, not real sales.",
    "Latest vintage retrieved after cutoff 2026-12-29; not PIT or as-known-at-cutoff.",
    "Publication and revision clocks are unknown.",
    "December 2026 is absent from the pinned vintage.",
    "Seasonal-factor section was not parsed.",
    "Transfer manifest lists five synthetic fixtures omitted from the ZIP; full test-bundle verification is not claimed.",
    "Not a promotion, causal, predictive, or alpha claim."
  ],
  "abspath_omitted": true,
  "payload_digest": "a0f73e95bbc0694275670a8e36ecff9b9faf364f7884f1cce204a3ab32e9b505"
});
