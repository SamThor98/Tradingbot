/** Hard-pinned company profit-bridge payloads from reviewed ASGI dumps. */
function deepFreeze(value) {
  if (!value || typeof value !== "object") return value;
  Object.freeze(value);
  for (const key of Object.keys(value)) deepFreeze(value[key]);
  return value;
}
export const COMPANY_PROFIT_BRIDGE_CANONICAL = deepFreeze({
  "AAPL": {
    "schema_id": "research_company_profit_bridge_v1",
    "status": "ok",
    "reason": null,
    "ticker": "AAPL",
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
    "cik": "0000320193",
    "identity": {
      "ticker": "AAPL",
      "cik": "0000320193",
      "entity_name": "Apple Inc."
    },
    "source_pins": {
      "asgi": {
        "sha256": "e2d13ec144d92662f1337894b4e211d3d813a4a59b18ad139164a9f75452ec7f",
        "bytes": 171400,
        "receipt_count": 60
      },
      "report93": {
        "source_id": "sec_companyfacts_zip",
        "filed_cutoff": "2026-12-29",
        "companyfacts_sha256": "f085735b4d08fb116ade18d24247ffabe11df8eb52eae6556b165831f15ef1ad",
        "companyfacts_bytes": 3859564,
        "submissions_sha256": "221a81c10669d7a810d5ced67d05a99b87751a0ea497564b2c52ac51786ee0b6",
        "submissions_bytes": 163474,
        "cik_map_sha256": "737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953",
        "cik_map_bytes": 246697
      }
    },
    "rounding": {
      "delta_oi_usd_bn": "half_even_3dp",
      "effect_usd_bn": "half_even_5dp",
      "yoy_pct": "half_even_3dp",
      "margin_bp": "half_even_2dp"
    },
    "identity_formula": "m=OI/R; delta_OI=(R1-R0)*m0+R1*(m1-m0)",
    "net_income_substituted": false,
    "abspath_omitted": true,
    "label": "Company same-quarter YoY operating-income bridge",
    "measured_quarters": 12,
    "pair_count": 8,
    "pairs": [
      {
        "fiscal_period": "FY2026Q4",
        "prior_fiscal_period": "FY2025Q4",
        "current_period_end": "2026-09-26",
        "prior_period_end": "2025-09-27",
        "current_start": "2026-06-28",
        "prior_start": "2025-06-29",
        "current_days": 91,
        "prior_days": 91,
        "cutoff": "2026-12-29",
        "revenue_current_usd": 114477000000,
        "revenue_prior_usd": 102466000000,
        "operating_income_current_usd": 35631000000,
        "operating_income_prior_usd": 32427000000,
        "margin_prior": {
          "numerator": 32427,
          "denominator": 102466
        },
        "margin_current": {
          "numerator": 11877,
          "denominator": 38159
        },
        "delta_operating_income_usd": 3204000000,
        "revenue_effect_usd": {
          "numerator": 194740348500000,
          "denominator": 51233
        },
        "margin_effect_usd": {
          "numerator": -30589816500000,
          "denominator": 51233
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "11.722",
        "yoy_operating_income_pct": "9.881",
        "margin_change_bp": "-52.16",
        "display": {
          "delta_operating_income_usd_bn": "+3.204",
          "revenue_effect_usd_bn": "+3.80107",
          "margin_effect_usd_bn": "-0.59707",
          "yoy_revenue_pct": "+11.722",
          "yoy_operating_income_pct": "+9.881",
          "margin_change_bp": "-52.16"
        },
        "current_revenue_derived": true,
        "current_operating_income_derived": true,
        "prior_revenue_derived": true,
        "prior_operating_income_derived": true,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0000320193-26-000026",
              "accepted_at": "2026-11-03T13:05:15.000Z",
              "filed": "2026-11-03",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 114477000000,
              "form": "10-K+10-Q",
              "derived": true,
              "derivation": "derived_q4_annual_minus_first_three",
              "source": "derived_from_original_filings",
              "start": "2026-06-28",
              "end": "2026-09-26",
              "rounding_residual_raw": 0,
              "alternate_raw": 114477000000,
              "components": [
                {
                  "accession": "0000320193-26-000026",
                  "accepted_at": "2026-11-03T13:05:15.000Z",
                  "filed": "2026-11-03",
                  "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0000320193-26-000006",
                  "accepted_at": "2026-01-30T11:01:32.000Z",
                  "filed": "2026-01-30",
                  "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "unit": "USD",
                  "value": 143756000000
                },
                {
                  "accession": "0000320193-26-000013",
                  "accepted_at": "2026-05-01T10:01:00.000Z",
                  "filed": "2026-05-01",
                  "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "unit": "USD",
                  "value": 111184000000
                },
                {
                  "accession": "0000320193-26-000020",
                  "accepted_at": "2026-07-31T10:01:02.000Z",
                  "filed": "2026-07-31",
                  "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "unit": "USD",
                  "value": 109417000000
                }
              ]
            }
          ],
          "current_operating_income": [
            {
              "accession": "0000320193-26-000026",
              "accepted_at": "2026-11-03T13:05:15.000Z",
              "filed": "2026-11-03",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 35631000000,
              "form": "10-K+10-Q",
              "derived": true,
              "derivation": "derived_q4_annual_minus_first_three",
              "source": "derived_from_original_filings",
              "start": "2026-06-28",
              "end": "2026-09-26",
              "rounding_residual_raw": 0,
              "alternate_raw": 35631000000,
              "components": [
                {
                  "accession": "0000320193-26-000026",
                  "accepted_at": "2026-11-03T13:05:15.000Z",
                  "filed": "2026-11-03",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0000320193-26-000006",
                  "accepted_at": "2026-01-30T11:01:32.000Z",
                  "filed": "2026-01-30",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 50852000000
                },
                {
                  "accession": "0000320193-26-000013",
                  "accepted_at": "2026-05-01T10:01:00.000Z",
                  "filed": "2026-05-01",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 35885000000
                },
                {
                  "accession": "0000320193-26-000020",
                  "accepted_at": "2026-07-31T10:01:02.000Z",
                  "filed": "2026-07-31",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 35695000000
                }
              ]
            }
          ],
          "prior_revenue": [
            {
              "accession": "0000320193-25-000079",
              "accepted_at": "2025-10-31T10:01:26.000Z",
              "filed": "2025-10-31",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 102466000000,
              "form": "10-K+10-Q",
              "derived": true,
              "derivation": "derived_q4_annual_minus_first_three",
              "source": "derived_from_original_filings",
              "start": "2025-06-29",
              "end": "2025-09-27",
              "rounding_residual_raw": 0,
              "alternate_raw": 102466000000,
              "components": [
                {
                  "accession": "0000320193-25-000079",
                  "accepted_at": "2025-10-31T10:01:26.000Z",
                  "filed": "2025-10-31",
                  "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0000320193-25-000008",
                  "accepted_at": "2025-01-31T11:01:27.000Z",
                  "filed": "2025-01-31",
                  "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "unit": "USD",
                  "value": 124300000000
                },
                {
                  "accession": "0000320193-25-000057",
                  "accepted_at": "2025-05-02T10:00:46.000Z",
                  "filed": "2025-05-02",
                  "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "unit": "USD",
                  "value": 95359000000
                },
                {
                  "accession": "0000320193-25-000073",
                  "accepted_at": "2025-08-01T10:00:42.000Z",
                  "filed": "2025-08-01",
                  "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "unit": "USD",
                  "value": 94036000000
                }
              ]
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0000320193-25-000079",
              "accepted_at": "2025-10-31T10:01:26.000Z",
              "filed": "2025-10-31",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 32427000000,
              "form": "10-K+10-Q",
              "derived": true,
              "derivation": "derived_q4_annual_minus_first_three",
              "source": "derived_from_original_filings",
              "start": "2025-06-29",
              "end": "2025-09-27",
              "rounding_residual_raw": 0,
              "alternate_raw": 32427000000,
              "components": [
                {
                  "accession": "0000320193-25-000079",
                  "accepted_at": "2025-10-31T10:01:26.000Z",
                  "filed": "2025-10-31",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0000320193-25-000008",
                  "accepted_at": "2025-01-31T11:01:27.000Z",
                  "filed": "2025-01-31",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 42832000000
                },
                {
                  "accession": "0000320193-25-000057",
                  "accepted_at": "2025-05-02T10:00:46.000Z",
                  "filed": "2025-05-02",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 29589000000
                },
                {
                  "accession": "0000320193-25-000073",
                  "accepted_at": "2025-08-01T10:00:42.000Z",
                  "filed": "2025-08-01",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 28202000000
                }
              ]
            }
          ]
        }
      },
      {
        "fiscal_period": "FY2026Q3",
        "prior_fiscal_period": "FY2025Q3",
        "current_period_end": "2026-06-27",
        "prior_period_end": "2025-06-28",
        "current_start": "2026-03-29",
        "prior_start": "2025-03-30",
        "current_days": 91,
        "prior_days": 91,
        "cutoff": "2026-12-29",
        "revenue_current_usd": 109417000000,
        "revenue_prior_usd": 94036000000,
        "operating_income_current_usd": 35695000000,
        "operating_income_prior_usd": 28202000000,
        "margin_prior": {
          "numerator": 14101,
          "denominator": 47018
        },
        "margin_current": {
          "numerator": 3245,
          "denominator": 9947
        },
        "delta_operating_income_usd": 7493000000,
        "revenue_effect_usd": {
          "numerator": 108443740500000,
          "denominator": 23509
        },
        "margin_effect_usd": {
          "numerator": 67709196500000,
          "denominator": 23509
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "16.357",
        "yoy_operating_income_pct": "26.569",
        "margin_change_bp": "263.23",
        "display": {
          "delta_operating_income_usd_bn": "+7.493",
          "revenue_effect_usd_bn": "+4.61286",
          "margin_effect_usd_bn": "+2.88014",
          "yoy_revenue_pct": "+16.357",
          "yoy_operating_income_pct": "+26.569",
          "margin_change_bp": "+263.23"
        },
        "current_revenue_derived": false,
        "current_operating_income_derived": false,
        "prior_revenue_derived": false,
        "prior_operating_income_derived": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0000320193-26-000020",
              "accepted_at": "2026-07-31T10:01:02.000Z",
              "filed": "2026-07-31",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 109417000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2026-03-29",
              "end": "2026-06-27",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "current_operating_income": [
            {
              "accession": "0000320193-26-000020",
              "accepted_at": "2026-07-31T10:01:02.000Z",
              "filed": "2026-07-31",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 35695000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2026-03-29",
              "end": "2026-06-27",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_revenue": [
            {
              "accession": "0000320193-25-000073",
              "accepted_at": "2025-08-01T10:00:42.000Z",
              "filed": "2025-08-01",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 94036000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-03-30",
              "end": "2025-06-28",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0000320193-25-000073",
              "accepted_at": "2025-08-01T10:00:42.000Z",
              "filed": "2025-08-01",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 28202000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-03-30",
              "end": "2025-06-28",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ]
        }
      },
      {
        "fiscal_period": "FY2026Q2",
        "prior_fiscal_period": "FY2025Q2",
        "current_period_end": "2026-03-28",
        "prior_period_end": "2025-03-29",
        "current_start": "2025-12-28",
        "prior_start": "2024-12-29",
        "current_days": 91,
        "prior_days": 91,
        "cutoff": "2026-12-29",
        "revenue_current_usd": 111184000000,
        "revenue_prior_usd": 95359000000,
        "operating_income_current_usd": 35885000000,
        "operating_income_prior_usd": 29589000000,
        "margin_prior": {
          "numerator": 29589,
          "denominator": 95359
        },
        "margin_current": {
          "numerator": 35885,
          "denominator": 111184
        },
        "delta_operating_income_usd": 6296000000,
        "revenue_effect_usd": {
          "numerator": 468245925000000,
          "denominator": 95359
        },
        "margin_effect_usd": {
          "numerator": 132134339000000,
          "denominator": 95359
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "16.595",
        "yoy_operating_income_pct": "21.278",
        "margin_change_bp": "124.63",
        "display": {
          "delta_operating_income_usd_bn": "+6.296",
          "revenue_effect_usd_bn": "+4.91035",
          "margin_effect_usd_bn": "+1.38565",
          "yoy_revenue_pct": "+16.595",
          "yoy_operating_income_pct": "+21.278",
          "margin_change_bp": "+124.63"
        },
        "current_revenue_derived": false,
        "current_operating_income_derived": false,
        "prior_revenue_derived": false,
        "prior_operating_income_derived": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0000320193-26-000013",
              "accepted_at": "2026-05-01T10:01:00.000Z",
              "filed": "2026-05-01",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 111184000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-12-28",
              "end": "2026-03-28",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "current_operating_income": [
            {
              "accession": "0000320193-26-000013",
              "accepted_at": "2026-05-01T10:01:00.000Z",
              "filed": "2026-05-01",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 35885000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-12-28",
              "end": "2026-03-28",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_revenue": [
            {
              "accession": "0000320193-25-000057",
              "accepted_at": "2025-05-02T10:00:46.000Z",
              "filed": "2025-05-02",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 95359000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2024-12-29",
              "end": "2025-03-29",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0000320193-25-000057",
              "accepted_at": "2025-05-02T10:00:46.000Z",
              "filed": "2025-05-02",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 29589000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2024-12-29",
              "end": "2025-03-29",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ]
        }
      },
      {
        "fiscal_period": "FY2026Q1",
        "prior_fiscal_period": "FY2025Q1",
        "current_period_end": "2025-12-27",
        "prior_period_end": "2024-12-28",
        "current_start": "2025-09-28",
        "prior_start": "2024-09-29",
        "current_days": 91,
        "prior_days": 91,
        "cutoff": "2026-12-29",
        "revenue_current_usd": 143756000000,
        "revenue_prior_usd": 124300000000,
        "operating_income_current_usd": 50852000000,
        "operating_income_prior_usd": 42832000000,
        "margin_prior": {
          "numerator": 10708,
          "denominator": 31075
        },
        "margin_current": {
          "numerator": 12713,
          "denominator": 35939
        },
        "delta_operating_income_usd": 8020000000,
        "revenue_effect_usd": {
          "numerator": 8333393920000,
          "denominator": 1243
        },
        "margin_effect_usd": {
          "numerator": 1635466080000,
          "denominator": 1243
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "15.652",
        "yoy_operating_income_pct": "18.724",
        "margin_change_bp": "91.53",
        "display": {
          "delta_operating_income_usd_bn": "+8.020",
          "revenue_effect_usd_bn": "+6.70426",
          "margin_effect_usd_bn": "+1.31574",
          "yoy_revenue_pct": "+15.652",
          "yoy_operating_income_pct": "+18.724",
          "margin_change_bp": "+91.53"
        },
        "current_revenue_derived": false,
        "current_operating_income_derived": false,
        "prior_revenue_derived": false,
        "prior_operating_income_derived": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0000320193-26-000006",
              "accepted_at": "2026-01-30T11:01:32.000Z",
              "filed": "2026-01-30",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 143756000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-09-28",
              "end": "2025-12-27",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "current_operating_income": [
            {
              "accession": "0000320193-26-000006",
              "accepted_at": "2026-01-30T11:01:32.000Z",
              "filed": "2026-01-30",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 50852000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-09-28",
              "end": "2025-12-27",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_revenue": [
            {
              "accession": "0000320193-25-000008",
              "accepted_at": "2025-01-31T11:01:27.000Z",
              "filed": "2025-01-31",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 124300000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2024-09-29",
              "end": "2024-12-28",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0000320193-25-000008",
              "accepted_at": "2025-01-31T11:01:27.000Z",
              "filed": "2025-01-31",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 42832000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2024-09-29",
              "end": "2024-12-28",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ]
        }
      },
      {
        "fiscal_period": "FY2025Q4",
        "prior_fiscal_period": "FY2024Q4",
        "current_period_end": "2025-09-27",
        "prior_period_end": "2024-09-28",
        "current_start": "2025-06-29",
        "prior_start": "2024-06-30",
        "current_days": 91,
        "prior_days": 91,
        "cutoff": "2026-12-29",
        "revenue_current_usd": 102466000000,
        "revenue_prior_usd": 94930000000,
        "operating_income_current_usd": 32427000000,
        "operating_income_prior_usd": 29591000000,
        "margin_prior": {
          "numerator": 29591,
          "denominator": 94930
        },
        "margin_current": {
          "numerator": 32427,
          "denominator": 102466
        },
        "delta_operating_income_usd": 2836000000,
        "revenue_effect_usd": {
          "numerator": 22299777600000,
          "denominator": 9493
        },
        "margin_effect_usd": {
          "numerator": 4622370400000,
          "denominator": 9493
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "7.938",
        "yoy_operating_income_pct": "9.584",
        "margin_change_bp": "47.52",
        "display": {
          "delta_operating_income_usd_bn": "+2.836",
          "revenue_effect_usd_bn": "+2.34908",
          "margin_effect_usd_bn": "+0.48692",
          "yoy_revenue_pct": "+7.938",
          "yoy_operating_income_pct": "+9.584",
          "margin_change_bp": "+47.52"
        },
        "current_revenue_derived": true,
        "current_operating_income_derived": true,
        "prior_revenue_derived": true,
        "prior_operating_income_derived": true,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0000320193-25-000079",
              "accepted_at": "2025-10-31T10:01:26.000Z",
              "filed": "2025-10-31",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 102466000000,
              "form": "10-K+10-Q",
              "derived": true,
              "derivation": "derived_q4_annual_minus_first_three",
              "source": "derived_from_original_filings",
              "start": "2025-06-29",
              "end": "2025-09-27",
              "rounding_residual_raw": 0,
              "alternate_raw": 102466000000,
              "components": [
                {
                  "accession": "0000320193-25-000079",
                  "accepted_at": "2025-10-31T10:01:26.000Z",
                  "filed": "2025-10-31",
                  "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0000320193-25-000008",
                  "accepted_at": "2025-01-31T11:01:27.000Z",
                  "filed": "2025-01-31",
                  "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "unit": "USD",
                  "value": 124300000000
                },
                {
                  "accession": "0000320193-25-000057",
                  "accepted_at": "2025-05-02T10:00:46.000Z",
                  "filed": "2025-05-02",
                  "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "unit": "USD",
                  "value": 95359000000
                },
                {
                  "accession": "0000320193-25-000073",
                  "accepted_at": "2025-08-01T10:00:42.000Z",
                  "filed": "2025-08-01",
                  "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "unit": "USD",
                  "value": 94036000000
                }
              ]
            }
          ],
          "current_operating_income": [
            {
              "accession": "0000320193-25-000079",
              "accepted_at": "2025-10-31T10:01:26.000Z",
              "filed": "2025-10-31",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 32427000000,
              "form": "10-K+10-Q",
              "derived": true,
              "derivation": "derived_q4_annual_minus_first_three",
              "source": "derived_from_original_filings",
              "start": "2025-06-29",
              "end": "2025-09-27",
              "rounding_residual_raw": 0,
              "alternate_raw": 32427000000,
              "components": [
                {
                  "accession": "0000320193-25-000079",
                  "accepted_at": "2025-10-31T10:01:26.000Z",
                  "filed": "2025-10-31",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0000320193-25-000008",
                  "accepted_at": "2025-01-31T11:01:27.000Z",
                  "filed": "2025-01-31",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 42832000000
                },
                {
                  "accession": "0000320193-25-000057",
                  "accepted_at": "2025-05-02T10:00:46.000Z",
                  "filed": "2025-05-02",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 29589000000
                },
                {
                  "accession": "0000320193-25-000073",
                  "accepted_at": "2025-08-01T10:00:42.000Z",
                  "filed": "2025-08-01",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 28202000000
                }
              ]
            }
          ],
          "prior_revenue": [
            {
              "accession": "0000320193-24-000123",
              "accepted_at": "2024-11-01T10:01:36.000Z",
              "filed": "2024-11-01",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 94930000000,
              "form": "10-K+10-Q",
              "derived": true,
              "derivation": "derived_q4_annual_minus_first_three",
              "source": "derived_from_original_filings",
              "start": "2024-06-30",
              "end": "2024-09-28",
              "rounding_residual_raw": 0,
              "alternate_raw": 94930000000,
              "components": [
                {
                  "accession": "0000320193-24-000123",
                  "accepted_at": "2024-11-01T10:01:36.000Z",
                  "filed": "2024-11-01",
                  "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0000320193-24-000006",
                  "accepted_at": "2024-02-01T23:03:38.000Z",
                  "filed": "2024-02-02",
                  "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "unit": "USD",
                  "value": 119575000000
                },
                {
                  "accession": "0000320193-24-000069",
                  "accepted_at": "2024-05-02T22:04:25.000Z",
                  "filed": "2024-05-03",
                  "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "unit": "USD",
                  "value": 90753000000
                },
                {
                  "accession": "0000320193-24-000081",
                  "accepted_at": "2024-08-01T22:03:34.000Z",
                  "filed": "2024-08-02",
                  "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
                  "unit": "USD",
                  "value": 85777000000
                }
              ]
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0000320193-24-000123",
              "accepted_at": "2024-11-01T10:01:36.000Z",
              "filed": "2024-11-01",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 29591000000,
              "form": "10-K+10-Q",
              "derived": true,
              "derivation": "derived_q4_annual_minus_first_three",
              "source": "derived_from_original_filings",
              "start": "2024-06-30",
              "end": "2024-09-28",
              "rounding_residual_raw": 0,
              "alternate_raw": 29591000000,
              "components": [
                {
                  "accession": "0000320193-24-000123",
                  "accepted_at": "2024-11-01T10:01:36.000Z",
                  "filed": "2024-11-01",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0000320193-24-000006",
                  "accepted_at": "2024-02-01T23:03:38.000Z",
                  "filed": "2024-02-02",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 40373000000
                },
                {
                  "accession": "0000320193-24-000069",
                  "accepted_at": "2024-05-02T22:04:25.000Z",
                  "filed": "2024-05-03",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 27900000000
                },
                {
                  "accession": "0000320193-24-000081",
                  "accepted_at": "2024-08-01T22:03:34.000Z",
                  "filed": "2024-08-02",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 25352000000
                }
              ]
            }
          ]
        }
      },
      {
        "fiscal_period": "FY2025Q3",
        "prior_fiscal_period": "FY2024Q3",
        "current_period_end": "2025-06-28",
        "prior_period_end": "2024-06-29",
        "current_start": "2025-03-30",
        "prior_start": "2024-03-31",
        "current_days": 91,
        "prior_days": 91,
        "cutoff": "2026-12-29",
        "revenue_current_usd": 94036000000,
        "revenue_prior_usd": 85777000000,
        "operating_income_current_usd": 28202000000,
        "operating_income_prior_usd": 25352000000,
        "margin_prior": {
          "numerator": 25352,
          "denominator": 85777
        },
        "margin_current": {
          "numerator": 14101,
          "denominator": 47018
        },
        "delta_operating_income_usd": 2850000000,
        "revenue_effect_usd": {
          "numerator": 209382168000000,
          "denominator": 85777
        },
        "margin_effect_usd": {
          "numerator": 35082282000000,
          "denominator": 85777
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "9.628",
        "yoy_operating_income_pct": "11.242",
        "margin_change_bp": "43.49",
        "display": {
          "delta_operating_income_usd_bn": "+2.850",
          "revenue_effect_usd_bn": "+2.44101",
          "margin_effect_usd_bn": "+0.40899",
          "yoy_revenue_pct": "+9.628",
          "yoy_operating_income_pct": "+11.242",
          "margin_change_bp": "+43.49"
        },
        "current_revenue_derived": false,
        "current_operating_income_derived": false,
        "prior_revenue_derived": false,
        "prior_operating_income_derived": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0000320193-25-000073",
              "accepted_at": "2025-08-01T10:00:42.000Z",
              "filed": "2025-08-01",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 94036000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-03-30",
              "end": "2025-06-28",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "current_operating_income": [
            {
              "accession": "0000320193-25-000073",
              "accepted_at": "2025-08-01T10:00:42.000Z",
              "filed": "2025-08-01",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 28202000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-03-30",
              "end": "2025-06-28",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_revenue": [
            {
              "accession": "0000320193-24-000081",
              "accepted_at": "2024-08-01T22:03:34.000Z",
              "filed": "2024-08-02",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 85777000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2024-03-31",
              "end": "2024-06-29",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0000320193-24-000081",
              "accepted_at": "2024-08-01T22:03:34.000Z",
              "filed": "2024-08-02",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 25352000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2024-03-31",
              "end": "2024-06-29",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ]
        }
      },
      {
        "fiscal_period": "FY2025Q2",
        "prior_fiscal_period": "FY2024Q2",
        "current_period_end": "2025-03-29",
        "prior_period_end": "2024-03-30",
        "current_start": "2024-12-29",
        "prior_start": "2023-12-31",
        "current_days": 91,
        "prior_days": 91,
        "cutoff": "2026-12-29",
        "revenue_current_usd": 95359000000,
        "revenue_prior_usd": 90753000000,
        "operating_income_current_usd": 29589000000,
        "operating_income_prior_usd": 27900000000,
        "margin_prior": {
          "numerator": 9300,
          "denominator": 30251
        },
        "margin_current": {
          "numerator": 29589,
          "denominator": 95359
        },
        "delta_operating_income_usd": 1689000000,
        "revenue_effect_usd": {
          "numerator": 42835800000000,
          "denominator": 30251
        },
        "margin_effect_usd": {
          "numerator": 8258139000000,
          "denominator": 30251
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "5.075",
        "yoy_operating_income_pct": "6.054",
        "margin_change_bp": "28.63",
        "display": {
          "delta_operating_income_usd_bn": "+1.689",
          "revenue_effect_usd_bn": "+1.41601",
          "margin_effect_usd_bn": "+0.27299",
          "yoy_revenue_pct": "+5.075",
          "yoy_operating_income_pct": "+6.054",
          "margin_change_bp": "+28.63"
        },
        "current_revenue_derived": false,
        "current_operating_income_derived": false,
        "prior_revenue_derived": false,
        "prior_operating_income_derived": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0000320193-25-000057",
              "accepted_at": "2025-05-02T10:00:46.000Z",
              "filed": "2025-05-02",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 95359000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2024-12-29",
              "end": "2025-03-29",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "current_operating_income": [
            {
              "accession": "0000320193-25-000057",
              "accepted_at": "2025-05-02T10:00:46.000Z",
              "filed": "2025-05-02",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 29589000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2024-12-29",
              "end": "2025-03-29",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_revenue": [
            {
              "accession": "0000320193-24-000069",
              "accepted_at": "2024-05-02T22:04:25.000Z",
              "filed": "2024-05-03",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 90753000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2023-12-31",
              "end": "2024-03-30",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0000320193-24-000069",
              "accepted_at": "2024-05-02T22:04:25.000Z",
              "filed": "2024-05-03",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 27900000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2023-12-31",
              "end": "2024-03-30",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ]
        }
      },
      {
        "fiscal_period": "FY2025Q1",
        "prior_fiscal_period": "FY2024Q1",
        "current_period_end": "2024-12-28",
        "prior_period_end": "2023-12-30",
        "current_start": "2024-09-29",
        "prior_start": "2023-10-01",
        "current_days": 91,
        "prior_days": 91,
        "cutoff": "2026-12-29",
        "revenue_current_usd": 124300000000,
        "revenue_prior_usd": 119575000000,
        "operating_income_current_usd": 42832000000,
        "operating_income_prior_usd": 40373000000,
        "margin_prior": {
          "numerator": 40373,
          "denominator": 119575
        },
        "margin_current": {
          "numerator": 10708,
          "denominator": 31075
        },
        "delta_operating_income_usd": 2459000000,
        "revenue_effect_usd": {
          "numerator": 7630497000000,
          "denominator": 4783
        },
        "margin_effect_usd": {
          "numerator": 4130900000000,
          "denominator": 4783
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "3.951",
        "yoy_operating_income_pct": "6.091",
        "margin_change_bp": "69.48",
        "display": {
          "delta_operating_income_usd_bn": "+2.459",
          "revenue_effect_usd_bn": "+1.59534",
          "margin_effect_usd_bn": "+0.86366",
          "yoy_revenue_pct": "+3.951",
          "yoy_operating_income_pct": "+6.091",
          "margin_change_bp": "+69.48"
        },
        "current_revenue_derived": false,
        "current_operating_income_derived": false,
        "prior_revenue_derived": false,
        "prior_operating_income_derived": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0000320193-25-000008",
              "accepted_at": "2025-01-31T11:01:27.000Z",
              "filed": "2025-01-31",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 124300000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2024-09-29",
              "end": "2024-12-28",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "current_operating_income": [
            {
              "accession": "0000320193-25-000008",
              "accepted_at": "2025-01-31T11:01:27.000Z",
              "filed": "2025-01-31",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 42832000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2024-09-29",
              "end": "2024-12-28",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_revenue": [
            {
              "accession": "0000320193-24-000006",
              "accepted_at": "2024-02-01T23:03:38.000Z",
              "filed": "2024-02-02",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 119575000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2023-10-01",
              "end": "2023-12-30",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0000320193-24-000006",
              "accepted_at": "2024-02-01T23:03:38.000Z",
              "filed": "2024-02-02",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 40373000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2023-10-01",
              "end": "2023-12-30",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ]
        }
      }
    ],
    "payload_digest": "52c352021b71868b618819e1f4b805fff224cc92622fae02409e56ea948145b8",
    "unknown_quarters": [],
    "caveats": [
      "Same fiscal quarter year-over-year only. No annual or YTD substitution.",
      "Each quarter is 91 days with positive revenue and a consistent concept.",
      "Derived Q4 values keep original component filing clocks.",
      "Arithmetic identity only. Not causal, predictive, valuation, or alpha."
    ]
  },
  "NVDA": {
    "schema_id": "research_company_profit_bridge_v1",
    "status": "ok",
    "reason": null,
    "ticker": "NVDA",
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
    "cik": "0001045810",
    "identity": {
      "ticker": "NVDA",
      "cik": "0001045810",
      "entity_name": "NVIDIA CORP"
    },
    "source_pins": {
      "asgi": {
        "sha256": "4674f96a767daf0da092a6a2be3f09df4962cbeec3f7f1ff9c2de3ff1ddfe21e",
        "bytes": 172887,
        "receipt_count": 71
      },
      "report93": {
        "source_id": "sec_companyfacts_zip",
        "filed_cutoff": "2026-12-29",
        "companyfacts_sha256": "7988499a02062e73c52c5e49154dcd9c69f82a1d0809af3b5432f087e701de66",
        "companyfacts_bytes": 4146627,
        "submissions_sha256": "eb8fee5ad3a03994d7bab7b41140ed84d7a3db7ba2887be2b3d6363b7dccde71",
        "submissions_bytes": 159647,
        "cik_map_sha256": "737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953",
        "cik_map_bytes": 246697
      }
    },
    "rounding": {
      "delta_oi_usd_bn": "half_even_3dp",
      "effect_usd_bn": "half_even_5dp",
      "yoy_pct": "half_even_3dp",
      "margin_bp": "half_even_2dp"
    },
    "identity_formula": "m=OI/R; delta_OI=(R1-R0)*m0+R1*(m1-m0)",
    "net_income_substituted": false,
    "abspath_omitted": true,
    "label": "Company same-quarter YoY operating-income bridge",
    "measured_quarters": 12,
    "pair_count": 8,
    "pairs": [
      {
        "fiscal_period": "FY2027Q3",
        "prior_fiscal_period": "FY2026Q3",
        "current_period_end": "2026-10-25",
        "prior_period_end": "2025-10-26",
        "current_start": "2026-07-27",
        "prior_start": "2025-07-28",
        "current_days": 91,
        "prior_days": 91,
        "cutoff": "2026-12-29",
        "revenue_current_usd": 115844000000,
        "revenue_prior_usd": 57006000000,
        "operating_income_current_usd": 77520000000,
        "operating_income_prior_usd": 36010000000,
        "margin_prior": {
          "numerator": 18005,
          "denominator": 28503
        },
        "margin_current": {
          "numerator": 19380,
          "denominator": 28961
        },
        "delta_operating_income_usd": 41510000000,
        "revenue_effect_usd": {
          "numerator": 1059378190000000,
          "denominator": 28503
        },
        "margin_effect_usd": {
          "numerator": 123781340000000,
          "denominator": 28503
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "103.214",
        "yoy_operating_income_pct": "115.274",
        "margin_change_bp": "374.88",
        "display": {
          "delta_operating_income_usd_bn": "+41.510",
          "revenue_effect_usd_bn": "+37.16725",
          "margin_effect_usd_bn": "+4.34275",
          "yoy_revenue_pct": "+103.214",
          "yoy_operating_income_pct": "+115.274",
          "margin_change_bp": "+374.88"
        },
        "current_revenue_derived": false,
        "current_operating_income_derived": false,
        "prior_revenue_derived": false,
        "prior_operating_income_derived": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001045810-26-000101",
              "accepted_at": "2026-12-09T21:41:29.000Z",
              "filed": "2026-12-09",
              "concept": "Revenues",
              "unit": "USD",
              "value": 115844000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2026-07-27",
              "end": "2026-10-25",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001045810-26-000101",
              "accepted_at": "2026-12-09T21:41:29.000Z",
              "filed": "2026-12-09",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 77520000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2026-07-27",
              "end": "2026-10-25",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001045810-25-000230",
              "accepted_at": "2025-11-19T21:36:17.000Z",
              "filed": "2025-11-19",
              "concept": "Revenues",
              "unit": "USD",
              "value": 57006000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-07-28",
              "end": "2025-10-26",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001045810-25-000230",
              "accepted_at": "2025-11-19T21:36:17.000Z",
              "filed": "2025-11-19",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 36010000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-07-28",
              "end": "2025-10-26",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ]
        }
      },
      {
        "fiscal_period": "FY2027Q2",
        "prior_fiscal_period": "FY2026Q2",
        "current_period_end": "2026-07-26",
        "prior_period_end": "2025-07-27",
        "current_start": "2026-04-27",
        "prior_start": "2025-04-28",
        "current_days": 91,
        "prior_days": 91,
        "cutoff": "2026-12-29",
        "revenue_current_usd": 96221000000,
        "revenue_prior_usd": 46743000000,
        "operating_income_current_usd": 63734000000,
        "operating_income_prior_usd": 28440000000,
        "margin_prior": {
          "numerator": 9480,
          "denominator": 15581
        },
        "margin_current": {
          "numerator": 63734,
          "denominator": 96221
        },
        "delta_operating_income_usd": 35294000000,
        "revenue_effect_usd": {
          "numerator": 469051440000000,
          "denominator": 15581
        },
        "margin_effect_usd": {
          "numerator": 80864374000000,
          "denominator": 15581
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "105.851",
        "yoy_operating_income_pct": "124.100",
        "margin_change_bp": "539.38",
        "display": {
          "delta_operating_income_usd_bn": "+35.294",
          "revenue_effect_usd_bn": "+30.10407",
          "margin_effect_usd_bn": "+5.18993",
          "yoy_revenue_pct": "+105.851",
          "yoy_operating_income_pct": "+124.100",
          "margin_change_bp": "+539.38"
        },
        "current_revenue_derived": false,
        "current_operating_income_derived": false,
        "prior_revenue_derived": false,
        "prior_operating_income_derived": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001045810-26-000075",
              "accepted_at": "2026-08-26T20:36:00.000Z",
              "filed": "2026-08-26",
              "concept": "Revenues",
              "unit": "USD",
              "value": 96221000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2026-04-27",
              "end": "2026-07-26",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001045810-26-000075",
              "accepted_at": "2026-08-26T20:36:00.000Z",
              "filed": "2026-08-26",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 63734000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2026-04-27",
              "end": "2026-07-26",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001045810-25-000209",
              "accepted_at": "2025-08-27T20:52:07.000Z",
              "filed": "2025-08-27",
              "concept": "Revenues",
              "unit": "USD",
              "value": 46743000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-04-28",
              "end": "2025-07-27",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001045810-25-000209",
              "accepted_at": "2025-08-27T20:52:07.000Z",
              "filed": "2025-08-27",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 28440000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-04-28",
              "end": "2025-07-27",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ]
        }
      },
      {
        "fiscal_period": "FY2027Q1",
        "prior_fiscal_period": "FY2026Q1",
        "current_period_end": "2026-04-26",
        "prior_period_end": "2025-04-27",
        "current_start": "2026-01-26",
        "prior_start": "2025-01-27",
        "current_days": 91,
        "prior_days": 91,
        "cutoff": "2026-12-29",
        "revenue_current_usd": 81615000000,
        "revenue_prior_usd": 44062000000,
        "operating_income_current_usd": 53536000000,
        "operating_income_prior_usd": 21638000000,
        "margin_prior": {
          "numerator": 10819,
          "denominator": 22031
        },
        "margin_current": {
          "numerator": 53536,
          "denominator": 81615
        },
        "delta_operating_income_usd": 31898000000,
        "revenue_effect_usd": {
          "numerator": 406285907000000,
          "denominator": 22031
        },
        "margin_effect_usd": {
          "numerator": 296458931000000,
          "denominator": 22031
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "85.228",
        "yoy_operating_income_pct": "147.417",
        "margin_change_bp": "1648.77",
        "display": {
          "delta_operating_income_usd_bn": "+31.898",
          "revenue_effect_usd_bn": "+18.44156",
          "margin_effect_usd_bn": "+13.45644",
          "yoy_revenue_pct": "+85.228",
          "yoy_operating_income_pct": "+147.417",
          "margin_change_bp": "+1648.77"
        },
        "current_revenue_derived": false,
        "current_operating_income_derived": false,
        "prior_revenue_derived": false,
        "prior_operating_income_derived": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001045810-26-000052",
              "accepted_at": "2026-05-20T20:35:52.000Z",
              "filed": "2026-05-20",
              "concept": "Revenues",
              "unit": "USD",
              "value": 81615000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2026-01-26",
              "end": "2026-04-26",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001045810-26-000052",
              "accepted_at": "2026-05-20T20:35:52.000Z",
              "filed": "2026-05-20",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 53536000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2026-01-26",
              "end": "2026-04-26",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001045810-25-000116",
              "accepted_at": "2025-05-28T20:32:57.000Z",
              "filed": "2025-05-28",
              "concept": "Revenues",
              "unit": "USD",
              "value": 44062000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-01-27",
              "end": "2025-04-27",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001045810-25-000116",
              "accepted_at": "2025-05-28T20:32:57.000Z",
              "filed": "2025-05-28",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 21638000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-01-27",
              "end": "2025-04-27",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ]
        }
      },
      {
        "fiscal_period": "FY2026Q4",
        "prior_fiscal_period": "FY2025Q4",
        "current_period_end": "2026-01-25",
        "prior_period_end": "2025-01-26",
        "current_start": "2025-10-27",
        "prior_start": "2024-10-28",
        "current_days": 91,
        "prior_days": 91,
        "cutoff": "2026-12-29",
        "revenue_current_usd": 68127000000,
        "revenue_prior_usd": 39331000000,
        "operating_income_current_usd": 44299000000,
        "operating_income_prior_usd": 24033000000,
        "margin_prior": {
          "numerator": 24033,
          "denominator": 39331
        },
        "margin_current": {
          "numerator": 44299,
          "denominator": 68127
        },
        "delta_operating_income_usd": 20266000000,
        "revenue_effect_usd": {
          "numerator": 692054268000000,
          "denominator": 39331
        },
        "margin_effect_usd": {
          "numerator": 105027778000000,
          "denominator": 39331
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "73.215",
        "yoy_operating_income_pct": "84.326",
        "margin_change_bp": "391.97",
        "display": {
          "delta_operating_income_usd_bn": "+20.266",
          "revenue_effect_usd_bn": "+17.59564",
          "margin_effect_usd_bn": "+2.67036",
          "yoy_revenue_pct": "+73.215",
          "yoy_operating_income_pct": "+84.326",
          "margin_change_bp": "+391.97"
        },
        "current_revenue_derived": true,
        "current_operating_income_derived": true,
        "prior_revenue_derived": true,
        "prior_operating_income_derived": true,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001045810-26-000021",
              "accepted_at": "2026-02-25T21:42:19.000Z",
              "filed": "2026-02-25",
              "concept": "Revenues",
              "unit": "USD",
              "value": 68127000000,
              "form": "10-K+10-Q",
              "derived": true,
              "derivation": "derived_q4_annual_minus_first_three",
              "source": "derived_from_original_filings",
              "start": "2025-10-27",
              "end": "2026-01-25",
              "rounding_residual_raw": 0,
              "alternate_raw": 68127000000,
              "components": [
                {
                  "accession": "0001045810-26-000021",
                  "accepted_at": "2026-02-25T21:42:19.000Z",
                  "filed": "2026-02-25",
                  "concept": "Revenues",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0001045810-25-000116",
                  "accepted_at": "2025-05-28T20:32:57.000Z",
                  "filed": "2025-05-28",
                  "concept": "Revenues",
                  "unit": "USD",
                  "value": 44062000000
                },
                {
                  "accession": "0001045810-25-000209",
                  "accepted_at": "2025-08-27T20:52:07.000Z",
                  "filed": "2025-08-27",
                  "concept": "Revenues",
                  "unit": "USD",
                  "value": 46743000000
                },
                {
                  "accession": "0001045810-25-000230",
                  "accepted_at": "2025-11-19T21:36:17.000Z",
                  "filed": "2025-11-19",
                  "concept": "Revenues",
                  "unit": "USD",
                  "value": 57006000000
                }
              ]
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001045810-26-000021",
              "accepted_at": "2026-02-25T21:42:19.000Z",
              "filed": "2026-02-25",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 44299000000,
              "form": "10-K+10-Q",
              "derived": true,
              "derivation": "derived_q4_annual_minus_first_three",
              "source": "derived_from_original_filings",
              "start": "2025-10-27",
              "end": "2026-01-25",
              "rounding_residual_raw": 0,
              "alternate_raw": 44299000000,
              "components": [
                {
                  "accession": "0001045810-26-000021",
                  "accepted_at": "2026-02-25T21:42:19.000Z",
                  "filed": "2026-02-25",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0001045810-25-000116",
                  "accepted_at": "2025-05-28T20:32:57.000Z",
                  "filed": "2025-05-28",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 21638000000
                },
                {
                  "accession": "0001045810-25-000209",
                  "accepted_at": "2025-08-27T20:52:07.000Z",
                  "filed": "2025-08-27",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 28440000000
                },
                {
                  "accession": "0001045810-25-000230",
                  "accepted_at": "2025-11-19T21:36:17.000Z",
                  "filed": "2025-11-19",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 36010000000
                }
              ]
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001045810-25-000023",
              "accepted_at": "2025-02-26T21:48:33.000Z",
              "filed": "2025-02-26",
              "concept": "Revenues",
              "unit": "USD",
              "value": 39331000000,
              "form": "10-K+10-Q",
              "derived": true,
              "derivation": "derived_q4_annual_minus_first_three",
              "source": "derived_from_original_filings",
              "start": "2024-10-28",
              "end": "2025-01-26",
              "rounding_residual_raw": 0,
              "alternate_raw": 39331000000,
              "components": [
                {
                  "accession": "0001045810-25-000023",
                  "accepted_at": "2025-02-26T21:48:33.000Z",
                  "filed": "2025-02-26",
                  "concept": "Revenues",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0001045810-24-000124",
                  "accepted_at": "2024-05-29T20:36:32.000Z",
                  "filed": "2024-05-29",
                  "concept": "Revenues",
                  "unit": "USD",
                  "value": 26044000000
                },
                {
                  "accession": "0001045810-24-000264",
                  "accepted_at": "2024-08-28T21:05:08.000Z",
                  "filed": "2024-08-28",
                  "concept": "Revenues",
                  "unit": "USD",
                  "value": 30040000000
                },
                {
                  "accession": "0001045810-24-000316",
                  "accepted_at": "2024-11-20T21:31:22.000Z",
                  "filed": "2024-11-20",
                  "concept": "Revenues",
                  "unit": "USD",
                  "value": 35082000000
                }
              ]
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001045810-25-000023",
              "accepted_at": "2025-02-26T21:48:33.000Z",
              "filed": "2025-02-26",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 24033000000,
              "form": "10-K+10-Q",
              "derived": true,
              "derivation": "derived_q4_annual_minus_first_three",
              "source": "derived_from_original_filings",
              "start": "2024-10-28",
              "end": "2025-01-26",
              "rounding_residual_raw": -1000000,
              "alternate_raw": 24034000000,
              "components": [
                {
                  "accession": "0001045810-25-000023",
                  "accepted_at": "2025-02-26T21:48:33.000Z",
                  "filed": "2025-02-26",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0001045810-24-000124",
                  "accepted_at": "2024-05-29T20:36:32.000Z",
                  "filed": "2024-05-29",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 16909000000
                },
                {
                  "accession": "0001045810-24-000264",
                  "accepted_at": "2024-08-28T21:05:08.000Z",
                  "filed": "2024-08-28",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 18642000000
                },
                {
                  "accession": "0001045810-24-000316",
                  "accepted_at": "2024-11-20T21:31:22.000Z",
                  "filed": "2024-11-20",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 21869000000
                }
              ]
            }
          ]
        }
      },
      {
        "fiscal_period": "FY2026Q3",
        "prior_fiscal_period": "FY2025Q3",
        "current_period_end": "2025-10-26",
        "prior_period_end": "2024-10-27",
        "current_start": "2025-07-28",
        "prior_start": "2024-07-29",
        "current_days": 91,
        "prior_days": 91,
        "cutoff": "2026-12-29",
        "revenue_current_usd": 57006000000,
        "revenue_prior_usd": 35082000000,
        "operating_income_current_usd": 36010000000,
        "operating_income_prior_usd": 21869000000,
        "margin_prior": {
          "numerator": 21869,
          "denominator": 35082
        },
        "margin_current": {
          "numerator": 18005,
          "denominator": 28503
        },
        "delta_operating_income_usd": 14141000000,
        "revenue_effect_usd": {
          "numerator": 26636442000000,
          "denominator": 1949
        },
        "margin_effect_usd": {
          "numerator": 924367000000,
          "denominator": 1949
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "62.494",
        "yoy_operating_income_pct": "64.662",
        "margin_change_bp": "83.20",
        "display": {
          "delta_operating_income_usd_bn": "+14.141",
          "revenue_effect_usd_bn": "+13.66672",
          "margin_effect_usd_bn": "+0.47428",
          "yoy_revenue_pct": "+62.494",
          "yoy_operating_income_pct": "+64.662",
          "margin_change_bp": "+83.20"
        },
        "current_revenue_derived": false,
        "current_operating_income_derived": false,
        "prior_revenue_derived": false,
        "prior_operating_income_derived": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001045810-25-000230",
              "accepted_at": "2025-11-19T21:36:17.000Z",
              "filed": "2025-11-19",
              "concept": "Revenues",
              "unit": "USD",
              "value": 57006000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-07-28",
              "end": "2025-10-26",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001045810-25-000230",
              "accepted_at": "2025-11-19T21:36:17.000Z",
              "filed": "2025-11-19",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 36010000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-07-28",
              "end": "2025-10-26",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001045810-24-000316",
              "accepted_at": "2024-11-20T21:31:22.000Z",
              "filed": "2024-11-20",
              "concept": "Revenues",
              "unit": "USD",
              "value": 35082000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2024-07-29",
              "end": "2024-10-27",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001045810-24-000316",
              "accepted_at": "2024-11-20T21:31:22.000Z",
              "filed": "2024-11-20",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 21869000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2024-07-29",
              "end": "2024-10-27",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ]
        }
      },
      {
        "fiscal_period": "FY2026Q2",
        "prior_fiscal_period": "FY2025Q2",
        "current_period_end": "2025-07-27",
        "prior_period_end": "2024-07-28",
        "current_start": "2025-04-28",
        "prior_start": "2024-04-29",
        "current_days": 91,
        "prior_days": 91,
        "cutoff": "2026-12-29",
        "revenue_current_usd": 46743000000,
        "revenue_prior_usd": 30040000000,
        "operating_income_current_usd": 28440000000,
        "operating_income_prior_usd": 18642000000,
        "margin_prior": {
          "numerator": 9321,
          "denominator": 15020
        },
        "margin_current": {
          "numerator": 9480,
          "denominator": 15581
        },
        "delta_operating_income_usd": 9798000000,
        "revenue_effect_usd": {
          "numerator": 7784433150000,
          "denominator": 751
        },
        "margin_effect_usd": {
          "numerator": -426135150000,
          "denominator": 751
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "55.603",
        "yoy_operating_income_pct": "52.559",
        "margin_change_bp": "-121.39",
        "display": {
          "delta_operating_income_usd_bn": "+9.798",
          "revenue_effect_usd_bn": "+10.36542",
          "margin_effect_usd_bn": "-0.56742",
          "yoy_revenue_pct": "+55.603",
          "yoy_operating_income_pct": "+52.559",
          "margin_change_bp": "-121.39"
        },
        "current_revenue_derived": false,
        "current_operating_income_derived": false,
        "prior_revenue_derived": false,
        "prior_operating_income_derived": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001045810-25-000209",
              "accepted_at": "2025-08-27T20:52:07.000Z",
              "filed": "2025-08-27",
              "concept": "Revenues",
              "unit": "USD",
              "value": 46743000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-04-28",
              "end": "2025-07-27",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001045810-25-000209",
              "accepted_at": "2025-08-27T20:52:07.000Z",
              "filed": "2025-08-27",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 28440000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-04-28",
              "end": "2025-07-27",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001045810-24-000264",
              "accepted_at": "2024-08-28T21:05:08.000Z",
              "filed": "2024-08-28",
              "concept": "Revenues",
              "unit": "USD",
              "value": 30040000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2024-04-29",
              "end": "2024-07-28",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001045810-24-000264",
              "accepted_at": "2024-08-28T21:05:08.000Z",
              "filed": "2024-08-28",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 18642000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2024-04-29",
              "end": "2024-07-28",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ]
        }
      },
      {
        "fiscal_period": "FY2026Q1",
        "prior_fiscal_period": "FY2025Q1",
        "current_period_end": "2025-04-27",
        "prior_period_end": "2024-04-28",
        "current_start": "2025-01-27",
        "prior_start": "2024-01-29",
        "current_days": 91,
        "prior_days": 91,
        "cutoff": "2026-12-29",
        "revenue_current_usd": 44062000000,
        "revenue_prior_usd": 26044000000,
        "operating_income_current_usd": 21638000000,
        "operating_income_prior_usd": 16909000000,
        "margin_prior": {
          "numerator": 16909,
          "denominator": 26044
        },
        "margin_current": {
          "numerator": 10819,
          "denominator": 22031
        },
        "delta_operating_income_usd": 4729000000,
        "revenue_effect_usd": {
          "numerator": 76166590500000,
          "denominator": 6511
        },
        "margin_effect_usd": {
          "numerator": -45376071500000,
          "denominator": 6511
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "69.183",
        "yoy_operating_income_pct": "27.967",
        "margin_change_bp": "-1581.67",
        "display": {
          "delta_operating_income_usd_bn": "+4.729",
          "revenue_effect_usd_bn": "+11.69814",
          "margin_effect_usd_bn": "-6.96914",
          "yoy_revenue_pct": "+69.183",
          "yoy_operating_income_pct": "+27.967",
          "margin_change_bp": "-1581.67"
        },
        "current_revenue_derived": false,
        "current_operating_income_derived": false,
        "prior_revenue_derived": false,
        "prior_operating_income_derived": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001045810-25-000116",
              "accepted_at": "2025-05-28T20:32:57.000Z",
              "filed": "2025-05-28",
              "concept": "Revenues",
              "unit": "USD",
              "value": 44062000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-01-27",
              "end": "2025-04-27",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001045810-25-000116",
              "accepted_at": "2025-05-28T20:32:57.000Z",
              "filed": "2025-05-28",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 21638000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2025-01-27",
              "end": "2025-04-27",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001045810-24-000124",
              "accepted_at": "2024-05-29T20:36:32.000Z",
              "filed": "2024-05-29",
              "concept": "Revenues",
              "unit": "USD",
              "value": 26044000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2024-01-29",
              "end": "2024-04-28",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001045810-24-000124",
              "accepted_at": "2024-05-29T20:36:32.000Z",
              "filed": "2024-05-29",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 16909000000,
              "form": "10-Q",
              "derived": false,
              "derivation": null,
              "source": "original_10q_10k",
              "start": "2024-01-29",
              "end": "2024-04-28",
              "rounding_residual_raw": null,
              "alternate_raw": null,
              "components": []
            }
          ]
        }
      },
      {
        "fiscal_period": "FY2025Q4",
        "prior_fiscal_period": "FY2024Q4",
        "current_period_end": "2025-01-26",
        "prior_period_end": "2024-01-28",
        "current_start": "2024-10-28",
        "prior_start": "2023-10-30",
        "current_days": 91,
        "prior_days": 91,
        "cutoff": "2026-12-29",
        "revenue_current_usd": 39331000000,
        "revenue_prior_usd": 22103000000,
        "operating_income_current_usd": 24033000000,
        "operating_income_prior_usd": 13615000000,
        "margin_prior": {
          "numerator": 13615,
          "denominator": 22103
        },
        "margin_current": {
          "numerator": 24033,
          "denominator": 39331
        },
        "delta_operating_income_usd": 10418000000,
        "revenue_effect_usd": {
          "numerator": 234559220000000,
          "denominator": 22103
        },
        "margin_effect_usd": {
          "numerator": -4290166000000,
          "denominator": 22103
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "77.944",
        "yoy_operating_income_pct": "76.519",
        "margin_change_bp": "-49.35",
        "display": {
          "delta_operating_income_usd_bn": "+10.418",
          "revenue_effect_usd_bn": "+10.61210",
          "margin_effect_usd_bn": "-0.19410",
          "yoy_revenue_pct": "+77.944",
          "yoy_operating_income_pct": "+76.519",
          "margin_change_bp": "-49.35"
        },
        "current_revenue_derived": true,
        "current_operating_income_derived": true,
        "prior_revenue_derived": true,
        "prior_operating_income_derived": true,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001045810-25-000023",
              "accepted_at": "2025-02-26T21:48:33.000Z",
              "filed": "2025-02-26",
              "concept": "Revenues",
              "unit": "USD",
              "value": 39331000000,
              "form": "10-K+10-Q",
              "derived": true,
              "derivation": "derived_q4_annual_minus_first_three",
              "source": "derived_from_original_filings",
              "start": "2024-10-28",
              "end": "2025-01-26",
              "rounding_residual_raw": 0,
              "alternate_raw": 39331000000,
              "components": [
                {
                  "accession": "0001045810-25-000023",
                  "accepted_at": "2025-02-26T21:48:33.000Z",
                  "filed": "2025-02-26",
                  "concept": "Revenues",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0001045810-24-000124",
                  "accepted_at": "2024-05-29T20:36:32.000Z",
                  "filed": "2024-05-29",
                  "concept": "Revenues",
                  "unit": "USD",
                  "value": 26044000000
                },
                {
                  "accession": "0001045810-24-000264",
                  "accepted_at": "2024-08-28T21:05:08.000Z",
                  "filed": "2024-08-28",
                  "concept": "Revenues",
                  "unit": "USD",
                  "value": 30040000000
                },
                {
                  "accession": "0001045810-24-000316",
                  "accepted_at": "2024-11-20T21:31:22.000Z",
                  "filed": "2024-11-20",
                  "concept": "Revenues",
                  "unit": "USD",
                  "value": 35082000000
                }
              ]
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001045810-25-000023",
              "accepted_at": "2025-02-26T21:48:33.000Z",
              "filed": "2025-02-26",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 24033000000,
              "form": "10-K+10-Q",
              "derived": true,
              "derivation": "derived_q4_annual_minus_first_three",
              "source": "derived_from_original_filings",
              "start": "2024-10-28",
              "end": "2025-01-26",
              "rounding_residual_raw": -1000000,
              "alternate_raw": 24034000000,
              "components": [
                {
                  "accession": "0001045810-25-000023",
                  "accepted_at": "2025-02-26T21:48:33.000Z",
                  "filed": "2025-02-26",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0001045810-24-000124",
                  "accepted_at": "2024-05-29T20:36:32.000Z",
                  "filed": "2024-05-29",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 16909000000
                },
                {
                  "accession": "0001045810-24-000264",
                  "accepted_at": "2024-08-28T21:05:08.000Z",
                  "filed": "2024-08-28",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 18642000000
                },
                {
                  "accession": "0001045810-24-000316",
                  "accepted_at": "2024-11-20T21:31:22.000Z",
                  "filed": "2024-11-20",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": 21869000000
                }
              ]
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001045810-24-000029",
              "accepted_at": "2024-02-21T21:36:57.000Z",
              "filed": "2024-02-21",
              "concept": "Revenues",
              "unit": "USD",
              "value": 22103000000,
              "form": "10-K+10-Q",
              "derived": true,
              "derivation": "derived_q4_annual_minus_first_three",
              "source": "derived_from_original_filings",
              "start": "2023-10-30",
              "end": "2024-01-28",
              "rounding_residual_raw": 0,
              "alternate_raw": 22103000000,
              "components": [
                {
                  "accession": "0001045810-24-000029",
                  "accepted_at": "2024-02-21T21:36:57.000Z",
                  "filed": "2024-02-21",
                  "concept": "Revenues",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0001045810-23-000093",
                  "accepted_at": "2023-05-26T20:17:32.000Z",
                  "filed": "2023-05-26",
                  "concept": "Revenues",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0001045810-23-000175",
                  "accepted_at": "2023-08-25T23:36:34.000Z",
                  "filed": "2023-08-28",
                  "concept": "Revenues",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0001045810-23-000227",
                  "accepted_at": "2023-11-21T21:36:29.000Z",
                  "filed": "2023-11-21",
                  "concept": "Revenues",
                  "unit": "USD",
                  "value": null
                }
              ]
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001045810-24-000029",
              "accepted_at": "2024-02-21T21:36:57.000Z",
              "filed": "2024-02-21",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 13615000000,
              "form": "10-K+10-Q",
              "derived": true,
              "derivation": "derived_q4_annual_minus_first_three",
              "source": "derived_from_original_filings",
              "start": "2023-10-30",
              "end": "2024-01-28",
              "rounding_residual_raw": 1000000,
              "alternate_raw": 13614000000,
              "components": [
                {
                  "accession": "0001045810-24-000029",
                  "accepted_at": "2024-02-21T21:36:57.000Z",
                  "filed": "2024-02-21",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0001045810-23-000093",
                  "accepted_at": "2023-05-26T20:17:32.000Z",
                  "filed": "2023-05-26",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0001045810-23-000175",
                  "accepted_at": "2023-08-25T23:36:34.000Z",
                  "filed": "2023-08-28",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": null
                },
                {
                  "accession": "0001045810-23-000227",
                  "accepted_at": "2023-11-21T21:36:29.000Z",
                  "filed": "2023-11-21",
                  "concept": "OperatingIncomeLoss",
                  "unit": "USD",
                  "value": null
                }
              ]
            }
          ]
        }
      }
    ],
    "payload_digest": "5872b57993336f478c7ad562b552cd826a62b965d69fd34a3a171df511d4e430",
    "unknown_quarters": [],
    "caveats": [
      "Same fiscal quarter year-over-year only. No annual or YTD substitution.",
      "Each quarter is 91 days with positive revenue and a consistent concept.",
      "Derived Q4 values keep original component filing clocks.",
      "Arithmetic identity only. Not causal, predictive, valuation, or alpha."
    ]
  },
  "CVX": {
    "schema_id": "research_company_profit_bridge_v1",
    "status": "unknown",
    "reason": "alias_same_period_conflict",
    "ticker": "CVX",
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
    "cik": "0000093410",
    "identity": {
      "ticker": "CVX",
      "cik": "0000093410",
      "entity_name": "Chevron Corp"
    },
    "source_pins": {
      "asgi": {
        "sha256": "38dfc550e9c6d221d0a58e88cb6271ab46a2cf64d07c13c439c07f9eb179e275",
        "bytes": 113583,
        "receipt_count": 45
      },
      "report93": {
        "source_id": "sec_companyfacts_zip",
        "filed_cutoff": "2026-12-29",
        "companyfacts_sha256": "43eaec6a9fa044700a81b6c2283acf92d0e29e710c1c33150429ef5e68e70336",
        "companyfacts_bytes": 4868252,
        "submissions_sha256": "de3241d46a1f7a8b61024bd5da4a9713866c15e4e6b00bb17de6ffaa78362f76",
        "submissions_bytes": 158359,
        "cik_map_sha256": "737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953",
        "cik_map_bytes": 246697
      }
    },
    "rounding": {
      "delta_oi_usd_bn": "half_even_3dp",
      "effect_usd_bn": "half_even_5dp",
      "yoy_pct": "half_even_3dp",
      "margin_bp": "half_even_2dp"
    },
    "identity_formula": "m=OI/R; delta_OI=(R1-R0)*m0+R1*(m1-m0)",
    "net_income_substituted": false,
    "abspath_omitted": true,
    "label": "Company same-quarter YoY operating-income bridge",
    "measured_quarters": 0,
    "pair_count": 0,
    "pairs": [],
    "payload_digest": null,
    "unknown_quarters": [
      {
        "fiscal_period": "FY2026Q3",
        "start": "2026-07-01",
        "end": "2026-09-30",
        "revenue_status": "conflict",
        "revenue_reason": "alias_same_period_conflict",
        "operating_income_status": "unmeasured",
        "operating_income_reason": "original_quarterly_fact_unavailable"
      },
      {
        "fiscal_period": "FY2026Q2",
        "start": "2026-04-01",
        "end": "2026-06-30",
        "revenue_status": "conflict",
        "revenue_reason": "alias_same_period_conflict",
        "operating_income_status": "unmeasured",
        "operating_income_reason": "original_quarterly_fact_unavailable"
      },
      {
        "fiscal_period": "FY2026Q1",
        "start": "2026-01-01",
        "end": "2026-03-31",
        "revenue_status": "conflict",
        "revenue_reason": "alias_same_period_conflict",
        "operating_income_status": "unmeasured",
        "operating_income_reason": "original_quarterly_fact_unavailable"
      },
      {
        "fiscal_period": "FY2025Q4",
        "start": "2025-10-01",
        "end": "2025-12-31",
        "revenue_status": "conflict",
        "revenue_reason": "alias_same_period_conflict",
        "operating_income_status": "unmeasured",
        "operating_income_reason": "q4_derivation_unavailable"
      },
      {
        "fiscal_period": "FY2025Q3",
        "start": "2025-07-01",
        "end": "2025-09-30",
        "revenue_status": "conflict",
        "revenue_reason": "alias_same_period_conflict",
        "operating_income_status": "unmeasured",
        "operating_income_reason": "original_quarterly_fact_unavailable"
      },
      {
        "fiscal_period": "FY2025Q2",
        "start": "2025-04-01",
        "end": "2025-06-30",
        "revenue_status": "conflict",
        "revenue_reason": "alias_same_period_conflict",
        "operating_income_status": "unmeasured",
        "operating_income_reason": "original_quarterly_fact_unavailable"
      },
      {
        "fiscal_period": "FY2025Q1",
        "start": "2025-01-01",
        "end": "2025-03-31",
        "revenue_status": "conflict",
        "revenue_reason": "alias_same_period_conflict",
        "operating_income_status": "unmeasured",
        "operating_income_reason": "original_quarterly_fact_unavailable"
      },
      {
        "fiscal_period": "FY2024Q4",
        "start": "2024-10-01",
        "end": "2024-12-31",
        "revenue_status": "conflict",
        "revenue_reason": "alias_same_period_conflict",
        "operating_income_status": "unmeasured",
        "operating_income_reason": "q4_derivation_unavailable"
      },
      {
        "fiscal_period": "FY2024Q3",
        "start": "2024-07-01",
        "end": "2024-09-30",
        "revenue_status": "conflict",
        "revenue_reason": "alias_same_period_conflict",
        "operating_income_status": "unmeasured",
        "operating_income_reason": "original_quarterly_fact_unavailable"
      },
      {
        "fiscal_period": "FY2024Q2",
        "start": "2024-04-01",
        "end": "2024-06-30",
        "revenue_status": "conflict",
        "revenue_reason": "alias_same_period_conflict",
        "operating_income_status": "unmeasured",
        "operating_income_reason": "original_quarterly_fact_unavailable"
      },
      {
        "fiscal_period": "FY2024Q1",
        "start": "2024-01-01",
        "end": "2024-03-31",
        "revenue_status": "conflict",
        "revenue_reason": "alias_same_period_conflict",
        "operating_income_status": "unmeasured",
        "operating_income_reason": "original_quarterly_fact_unavailable"
      },
      {
        "fiscal_period": "FY2023Q4",
        "start": "2023-10-01",
        "end": "2023-12-31",
        "revenue_status": "conflict",
        "revenue_reason": "alias_same_period_conflict",
        "operating_income_status": "unmeasured",
        "operating_income_reason": "q4_derivation_unavailable"
      }
    ],
    "caveats": [
      "CVX revenue aliases conflict in the same period.",
      "CVX operating income original quarterly facts are unavailable.",
      "Q4 operating income derivation is unavailable.",
      "Unknown stays Unknown. Net income is not substituted.",
      "Arithmetic identity only. Not causal, predictive, valuation, or alpha."
    ]
  }
});
