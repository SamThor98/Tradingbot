/** Hard-pinned previously verified Alphabet profit-bridge payloads. */
function deepFreeze(value) {
  if (!value || typeof value !== "object") return value;
  Object.freeze(value);
  for (const key of Object.keys(value)) deepFreeze(value[key]);
  return value;
}
export const PROFIT_BRIDGE_CANONICAL = deepFreeze({
  "GOOG": {
    "schema_id": "research_alphabet_profit_bridge_v1",
    "status": "ok",
    "reason": null,
    "ticker": "GOOG",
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
    "issuer_financials_shared": true,
    "cik": "0001652044",
    "identity": {
      "ticker": "GOOG",
      "share_class": "Class C",
      "class_label": "Alphabet Class C",
      "cik": "0001652044",
      "paired_ticker": "GOOGL"
    },
    "source_pins": {
      "issuer": {
        "sha256": "7cabcd32e89fefca98e6f4cac0eaa94104eee84eb776bb41d506f7c8a095b4fe",
        "bytes": 124174
      },
      "candidate": {
        "sha256": "3cb39f1cfdcdfd1caa6d679b3719b05284dd852dfe84cf31dd06be9428fb1212",
        "bytes": 105606
      }
    },
    "measured_quarters": 12,
    "pair_count": 8,
    "rounding": {
      "delta_oi_usd_bn": "half_even_3dp",
      "effect_usd_bn": "half_even_5dp",
      "yoy_pct": "half_even_3dp",
      "margin_bp": "half_even_2dp"
    },
    "identity_formula": "m=OI/R; delta_OI=(R1-R0)*m0+R1*(m1-m0)",
    "pairs": [
      {
        "fiscal_period": "2026Q3",
        "current_period_end": "2026-09-30",
        "prior_period_end": "2025-09-30",
        "current_start": "2026-07-01",
        "prior_start": "2025-07-01",
        "cutoff": "2026-12-29",
        "revenue_current_usd": 127577000000,
        "revenue_prior_usd": 102346000000,
        "operating_income_current_usd": 40576000000,
        "operating_income_prior_usd": 31228000000,
        "margin_prior": {
          "numerator": 15614,
          "denominator": 51173
        },
        "margin_current": {
          "numerator": 40576,
          "denominator": 127577
        },
        "delta_operating_income_usd": 9348000000,
        "revenue_effect_usd": {
          "numerator": 393956834000000,
          "denominator": 51173
        },
        "margin_effect_usd": {
          "numerator": 84408370000000,
          "denominator": 51173
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "24.653",
        "yoy_operating_income_pct": "29.935",
        "margin_change_bp": "129.29",
        "display": {
          "delta_operating_income_usd_bn": "+9.348",
          "revenue_effect_usd_bn": "+7.69853",
          "margin_effect_usd_bn": "+1.64947",
          "yoy_revenue_pct": "+24.653",
          "yoy_operating_income_pct": "+29.935",
          "margin_change_bp": "+129.29"
        },
        "unaudited_2025q4_revenue": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001652044-26-000084",
              "accepted_at": "2026-10-29T00:29:06.000Z",
              "filed": "2026-10-29",
              "concept": "Revenues",
              "unit": "USD",
              "value": 127577000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001652044-26-000084",
              "accepted_at": "2026-10-29T00:29:06.000Z",
              "filed": "2026-10-29",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 40576000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001652044-25-000091",
              "accepted_at": "2025-10-30T01:55:01.000Z",
              "filed": "2025-10-30",
              "concept": "Revenues",
              "unit": "USD",
              "value": 102346000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001652044-25-000091",
              "accepted_at": "2025-10-30T01:55:01.000Z",
              "filed": "2025-10-30",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 31228000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ]
        }
      },
      {
        "fiscal_period": "2026Q2",
        "current_period_end": "2026-06-30",
        "prior_period_end": "2025-06-30",
        "current_start": "2026-04-01",
        "prior_start": "2025-04-01",
        "cutoff": "2026-12-29",
        "revenue_current_usd": 119796000000,
        "revenue_prior_usd": 96428000000,
        "operating_income_current_usd": 40770000000,
        "operating_income_prior_usd": 31271000000,
        "margin_prior": {
          "numerator": 31271,
          "denominator": 96428
        },
        "margin_current": {
          "numerator": 6795,
          "denominator": 19966
        },
        "delta_operating_income_usd": 9499000000,
        "revenue_effect_usd": {
          "numerator": 182685182000000,
          "denominator": 24107
        },
        "margin_effect_usd": {
          "numerator": 46307211000000,
          "denominator": 24107
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "24.234",
        "yoy_operating_income_pct": "30.376",
        "margin_change_bp": "160.35",
        "display": {
          "delta_operating_income_usd_bn": "+9.499",
          "revenue_effect_usd_bn": "+7.57810",
          "margin_effect_usd_bn": "+1.92090",
          "yoy_revenue_pct": "+24.234",
          "yoy_operating_income_pct": "+30.376",
          "margin_change_bp": "+160.35"
        },
        "unaudited_2025q4_revenue": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001652044-26-000071",
              "accepted_at": "2026-07-23T01:15:54.000Z",
              "filed": "2026-07-23",
              "concept": "Revenues",
              "unit": "USD",
              "value": 119796000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001652044-26-000071",
              "accepted_at": "2026-07-23T01:15:54.000Z",
              "filed": "2026-07-23",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 40770000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001652044-25-000062",
              "accepted_at": "2025-07-23T23:44:01.000Z",
              "filed": "2025-07-24",
              "concept": "Revenues",
              "unit": "USD",
              "value": 96428000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001652044-25-000062",
              "accepted_at": "2025-07-23T23:44:01.000Z",
              "filed": "2025-07-24",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 31271000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ]
        }
      },
      {
        "fiscal_period": "2026Q1",
        "current_period_end": "2026-03-31",
        "prior_period_end": "2025-03-31",
        "current_start": "2026-01-01",
        "prior_start": "2025-01-01",
        "cutoff": "2026-12-29",
        "revenue_current_usd": 109896000000,
        "revenue_prior_usd": 90234000000,
        "operating_income_current_usd": 39696000000,
        "operating_income_prior_usd": 30606000000,
        "margin_prior": {
          "numerator": 5101,
          "denominator": 15039
        },
        "margin_current": {
          "numerator": 1654,
          "denominator": 4579
        },
        "delta_operating_income_usd": 9090000000,
        "revenue_effect_usd": {
          "numerator": 33431954000000,
          "denominator": 5013
        },
        "margin_effect_usd": {
          "numerator": 12136216000000,
          "denominator": 5013
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "21.790",
        "yoy_operating_income_pct": "29.700",
        "margin_change_bp": "220.29",
        "display": {
          "delta_operating_income_usd_bn": "+9.090",
          "revenue_effect_usd_bn": "+6.66905",
          "margin_effect_usd_bn": "+2.42095",
          "yoy_revenue_pct": "+21.790",
          "yoy_operating_income_pct": "+29.700",
          "margin_change_bp": "+220.29"
        },
        "unaudited_2025q4_revenue": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001652044-26-000048",
              "accepted_at": "2026-04-30T01:02:11.000Z",
              "filed": "2026-04-30",
              "concept": "Revenues",
              "unit": "USD",
              "value": 109896000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001652044-26-000048",
              "accepted_at": "2026-04-30T01:02:11.000Z",
              "filed": "2026-04-30",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 39696000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001652044-25-000043",
              "accepted_at": "2025-04-25T01:05:29.000Z",
              "filed": "2025-04-25",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 90234000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001652044-25-000043",
              "accepted_at": "2025-04-25T01:05:29.000Z",
              "filed": "2025-04-25",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 30606000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ]
        }
      },
      {
        "fiscal_period": "2025Q4",
        "current_period_end": "2025-12-31",
        "prior_period_end": "2024-12-31",
        "current_start": "2025-10-01",
        "prior_start": "2024-10-01",
        "cutoff": "2026-12-29",
        "revenue_current_usd": 113828000000,
        "revenue_prior_usd": 96469000000,
        "operating_income_current_usd": 35934000000,
        "operating_income_prior_usd": 30972000000,
        "margin_prior": {
          "numerator": 30972,
          "denominator": 96469
        },
        "margin_current": {
          "numerator": 17967,
          "denominator": 56914
        },
        "delta_operating_income_usd": 4962000000,
        "revenue_effect_usd": {
          "numerator": 537642948000000,
          "denominator": 96469
        },
        "margin_effect_usd": {
          "numerator": -58963770000000,
          "denominator": 96469
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "17.994",
        "yoy_operating_income_pct": "16.021",
        "margin_change_bp": "-53.70",
        "display": {
          "delta_operating_income_usd_bn": "+4.962",
          "revenue_effect_usd_bn": "+5.57322",
          "margin_effect_usd_bn": "-0.61122",
          "yoy_revenue_pct": "+17.994",
          "yoy_operating_income_pct": "+16.021",
          "margin_change_bp": "-53.70"
        },
        "unaudited_2025q4_revenue": true,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001652044-26-000012",
              "accepted_at": "2026-02-04T21:01:37.000Z",
              "filed": "2026-02-04",
              "concept": "revenue",
              "unit": "USD",
              "value": 113828000000,
              "form": "8-K",
              "receipt_type": "issuer_8k_ex99_1_unaudited",
              "audited": false
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001652044-26-000018",
              "accepted_at": "2026-02-05T02:56:03.000Z",
              "filed": "2026-02-05",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 129039000000,
              "form": "10-K",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-25-000043",
              "accepted_at": "2025-04-25T01:05:29.000Z",
              "filed": "2025-04-25",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 30606000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-25-000062",
              "accepted_at": "2025-07-23T23:44:01.000Z",
              "filed": "2025-07-24",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 31271000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-25-000091",
              "accepted_at": "2025-10-30T01:55:01.000Z",
              "filed": "2025-10-30",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 31228000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001652044-25-000014",
              "accepted_at": "2025-02-05T01:41:40.000Z",
              "filed": "2025-02-05",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 350018000000,
              "form": "10-K",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000053",
              "accepted_at": "2024-04-26T00:22:11.000Z",
              "filed": "2024-04-26",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 80539000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000079",
              "accepted_at": "2024-07-23T23:12:07.000Z",
              "filed": "2024-07-24",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 84742000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000118",
              "accepted_at": "2024-10-29T23:33:10.000Z",
              "filed": "2024-10-30",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 88268000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001652044-25-000014",
              "accepted_at": "2025-02-05T01:41:40.000Z",
              "filed": "2025-02-05",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 112390000000,
              "form": "10-K",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000053",
              "accepted_at": "2024-04-26T00:22:11.000Z",
              "filed": "2024-04-26",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 25472000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000079",
              "accepted_at": "2024-07-23T23:12:07.000Z",
              "filed": "2024-07-24",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 27425000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000118",
              "accepted_at": "2024-10-29T23:33:10.000Z",
              "filed": "2024-10-30",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 28521000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ]
        }
      },
      {
        "fiscal_period": "2025Q3",
        "current_period_end": "2025-09-30",
        "prior_period_end": "2024-09-30",
        "current_start": "2025-07-01",
        "prior_start": "2024-07-01",
        "cutoff": "2026-12-29",
        "revenue_current_usd": 102346000000,
        "revenue_prior_usd": 88268000000,
        "operating_income_current_usd": 31228000000,
        "operating_income_prior_usd": 28521000000,
        "margin_prior": {
          "numerator": 28521,
          "denominator": 88268
        },
        "margin_current": {
          "numerator": 15614,
          "denominator": 51173
        },
        "delta_operating_income_usd": 2707000000,
        "revenue_effect_usd": {
          "numerator": 100379659500000,
          "denominator": 22067
        },
        "margin_effect_usd": {
          "numerator": -40644290500000,
          "denominator": 22067
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "15.949",
        "yoy_operating_income_pct": "9.491",
        "margin_change_bp": "-179.96",
        "display": {
          "delta_operating_income_usd_bn": "+2.707",
          "revenue_effect_usd_bn": "+4.54886",
          "margin_effect_usd_bn": "-1.84186",
          "yoy_revenue_pct": "+15.949",
          "yoy_operating_income_pct": "+9.491",
          "margin_change_bp": "-179.96"
        },
        "unaudited_2025q4_revenue": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001652044-25-000091",
              "accepted_at": "2025-10-30T01:55:01.000Z",
              "filed": "2025-10-30",
              "concept": "Revenues",
              "unit": "USD",
              "value": 102346000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001652044-25-000091",
              "accepted_at": "2025-10-30T01:55:01.000Z",
              "filed": "2025-10-30",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 31228000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001652044-24-000118",
              "accepted_at": "2024-10-29T23:33:10.000Z",
              "filed": "2024-10-30",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 88268000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001652044-24-000118",
              "accepted_at": "2024-10-29T23:33:10.000Z",
              "filed": "2024-10-30",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 28521000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ]
        }
      },
      {
        "fiscal_period": "2025Q2",
        "current_period_end": "2025-06-30",
        "prior_period_end": "2024-06-30",
        "current_start": "2025-04-01",
        "prior_start": "2024-04-01",
        "cutoff": "2026-12-29",
        "revenue_current_usd": 96428000000,
        "revenue_prior_usd": 84742000000,
        "operating_income_current_usd": 31271000000,
        "operating_income_prior_usd": 27425000000,
        "margin_prior": {
          "numerator": 27425,
          "denominator": 84742
        },
        "margin_current": {
          "numerator": 31271,
          "denominator": 96428
        },
        "delta_operating_income_usd": 3846000000,
        "revenue_effect_usd": {
          "numerator": 160244275000000,
          "denominator": 42371
        },
        "margin_effect_usd": {
          "numerator": 2714591000000,
          "denominator": 42371
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "13.790",
        "yoy_operating_income_pct": "14.024",
        "margin_change_bp": "6.64",
        "display": {
          "delta_operating_income_usd_bn": "+3.846",
          "revenue_effect_usd_bn": "+3.78193",
          "margin_effect_usd_bn": "+0.06407",
          "yoy_revenue_pct": "+13.790",
          "yoy_operating_income_pct": "+14.024",
          "margin_change_bp": "+6.64"
        },
        "unaudited_2025q4_revenue": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001652044-25-000062",
              "accepted_at": "2025-07-23T23:44:01.000Z",
              "filed": "2025-07-24",
              "concept": "Revenues",
              "unit": "USD",
              "value": 96428000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001652044-25-000062",
              "accepted_at": "2025-07-23T23:44:01.000Z",
              "filed": "2025-07-24",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 31271000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001652044-24-000079",
              "accepted_at": "2024-07-23T23:12:07.000Z",
              "filed": "2024-07-24",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 84742000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001652044-24-000079",
              "accepted_at": "2024-07-23T23:12:07.000Z",
              "filed": "2024-07-24",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 27425000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ]
        }
      },
      {
        "fiscal_period": "2025Q1",
        "current_period_end": "2025-03-31",
        "prior_period_end": "2024-03-31",
        "current_start": "2025-01-01",
        "prior_start": "2024-01-01",
        "cutoff": "2026-12-29",
        "revenue_current_usd": 90234000000,
        "revenue_prior_usd": 80539000000,
        "operating_income_current_usd": 30606000000,
        "operating_income_prior_usd": 25472000000,
        "margin_prior": {
          "numerator": 25472,
          "denominator": 80539
        },
        "margin_current": {
          "numerator": 5101,
          "denominator": 15039
        },
        "delta_operating_income_usd": 5134000000,
        "revenue_effect_usd": {
          "numerator": 246951040000000,
          "denominator": 80539
        },
        "margin_effect_usd": {
          "numerator": 166536186000000,
          "denominator": 80539
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "12.038",
        "yoy_operating_income_pct": "20.155",
        "margin_change_bp": "229.16",
        "display": {
          "delta_operating_income_usd_bn": "+5.134",
          "revenue_effect_usd_bn": "+3.06623",
          "margin_effect_usd_bn": "+2.06777",
          "yoy_revenue_pct": "+12.038",
          "yoy_operating_income_pct": "+20.155",
          "margin_change_bp": "+229.16"
        },
        "unaudited_2025q4_revenue": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001652044-25-000043",
              "accepted_at": "2025-04-25T01:05:29.000Z",
              "filed": "2025-04-25",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 90234000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001652044-25-000043",
              "accepted_at": "2025-04-25T01:05:29.000Z",
              "filed": "2025-04-25",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 30606000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001652044-24-000053",
              "accepted_at": "2024-04-26T00:22:11.000Z",
              "filed": "2024-04-26",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 80539000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001652044-24-000053",
              "accepted_at": "2024-04-26T00:22:11.000Z",
              "filed": "2024-04-26",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 25472000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ]
        }
      },
      {
        "fiscal_period": "2024Q4",
        "current_period_end": "2024-12-31",
        "prior_period_end": "2023-12-31",
        "current_start": "2024-10-01",
        "prior_start": "2023-10-01",
        "cutoff": "2026-12-29",
        "revenue_current_usd": 96469000000,
        "revenue_prior_usd": 86310000000,
        "operating_income_current_usd": 30972000000,
        "operating_income_prior_usd": 23697000000,
        "margin_prior": {
          "numerator": 2633,
          "denominator": 9590
        },
        "margin_current": {
          "numerator": 30972,
          "denominator": 96469
        },
        "delta_operating_income_usd": 7275000000,
        "revenue_effect_usd": {
          "numerator": 2674864700000,
          "denominator": 959
        },
        "margin_effect_usd": {
          "numerator": 4301860300000,
          "denominator": 959
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "11.770",
        "yoy_operating_income_pct": "30.700",
        "margin_change_bp": "465.00",
        "display": {
          "delta_operating_income_usd_bn": "+7.275",
          "revenue_effect_usd_bn": "+2.78922",
          "margin_effect_usd_bn": "+4.48578",
          "yoy_revenue_pct": "+11.770",
          "yoy_operating_income_pct": "+30.700",
          "margin_change_bp": "+465.00"
        },
        "unaudited_2025q4_revenue": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001652044-25-000014",
              "accepted_at": "2025-02-05T01:41:40.000Z",
              "filed": "2025-02-05",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 350018000000,
              "form": "10-K",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000053",
              "accepted_at": "2024-04-26T00:22:11.000Z",
              "filed": "2024-04-26",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 80539000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000079",
              "accepted_at": "2024-07-23T23:12:07.000Z",
              "filed": "2024-07-24",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 84742000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000118",
              "accepted_at": "2024-10-29T23:33:10.000Z",
              "filed": "2024-10-30",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 88268000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001652044-25-000014",
              "accepted_at": "2025-02-05T01:41:40.000Z",
              "filed": "2025-02-05",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 112390000000,
              "form": "10-K",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000053",
              "accepted_at": "2024-04-26T00:22:11.000Z",
              "filed": "2024-04-26",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 25472000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000079",
              "accepted_at": "2024-07-23T23:12:07.000Z",
              "filed": "2024-07-24",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 27425000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000118",
              "accepted_at": "2024-10-29T23:33:10.000Z",
              "filed": "2024-10-30",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 28521000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001652044-24-000022",
              "accepted_at": "2024-01-31T02:43:43.000Z",
              "filed": "2024-01-31",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 307394000000,
              "form": "10-K",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-23-000045",
              "accepted_at": "2023-04-26T00:15:00.000Z",
              "filed": "2023-04-26",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 69787000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-23-000070",
              "accepted_at": "2023-07-25T23:13:26.000Z",
              "filed": "2023-07-26",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 74604000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-23-000094",
              "accepted_at": "2023-10-24T22:39:13.000Z",
              "filed": "2023-10-25",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 76693000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001652044-24-000022",
              "accepted_at": "2024-01-31T02:43:43.000Z",
              "filed": "2024-01-31",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 84293000000,
              "form": "10-K",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-23-000045",
              "accepted_at": "2023-04-26T00:15:00.000Z",
              "filed": "2023-04-26",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 17415000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-23-000070",
              "accepted_at": "2023-07-25T23:13:26.000Z",
              "filed": "2023-07-26",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 21838000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-23-000094",
              "accepted_at": "2023-10-24T22:39:13.000Z",
              "filed": "2023-10-25",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 21343000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ]
        }
      }
    ],
    "payload_digest": "32b3261c934fd353a8ed6e975397edf542a994af2dcd93027aafd481cf6c3713",
    "q4_2025_revenue_unaudited": true,
    "abspath_omitted": true,
    "label": "Alphabet same-quarter YoY operating-income bridge",
    "caveats": [
      "GOOG Class C and GOOGL Class A share Alphabet issuer financials.",
      "Same fiscal quarter year-over-year only. No annual or YTD substitution.",
      "2025Q4 revenue is the direct unaudited issuer 8-K EX-99.1 print.",
      "Arithmetic identity only. Not causal, predictive, valuation, or alpha."
    ]
  },
  "GOOGL": {
    "schema_id": "research_alphabet_profit_bridge_v1",
    "status": "ok",
    "reason": null,
    "ticker": "GOOGL",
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
    "issuer_financials_shared": true,
    "cik": "0001652044",
    "identity": {
      "ticker": "GOOGL",
      "share_class": "Class A",
      "class_label": "Alphabet Class A",
      "cik": "0001652044",
      "paired_ticker": "GOOG"
    },
    "source_pins": {
      "issuer": {
        "sha256": "7cabcd32e89fefca98e6f4cac0eaa94104eee84eb776bb41d506f7c8a095b4fe",
        "bytes": 124174
      },
      "candidate": {
        "sha256": "e6ede68fdacdade9f523388ff11ad62a66271c97bcfeb89166e22761f1ac89d4",
        "bytes": 105607
      }
    },
    "measured_quarters": 12,
    "pair_count": 8,
    "rounding": {
      "delta_oi_usd_bn": "half_even_3dp",
      "effect_usd_bn": "half_even_5dp",
      "yoy_pct": "half_even_3dp",
      "margin_bp": "half_even_2dp"
    },
    "identity_formula": "m=OI/R; delta_OI=(R1-R0)*m0+R1*(m1-m0)",
    "pairs": [
      {
        "fiscal_period": "2026Q3",
        "current_period_end": "2026-09-30",
        "prior_period_end": "2025-09-30",
        "current_start": "2026-07-01",
        "prior_start": "2025-07-01",
        "cutoff": "2026-12-29",
        "revenue_current_usd": 127577000000,
        "revenue_prior_usd": 102346000000,
        "operating_income_current_usd": 40576000000,
        "operating_income_prior_usd": 31228000000,
        "margin_prior": {
          "numerator": 15614,
          "denominator": 51173
        },
        "margin_current": {
          "numerator": 40576,
          "denominator": 127577
        },
        "delta_operating_income_usd": 9348000000,
        "revenue_effect_usd": {
          "numerator": 393956834000000,
          "denominator": 51173
        },
        "margin_effect_usd": {
          "numerator": 84408370000000,
          "denominator": 51173
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "24.653",
        "yoy_operating_income_pct": "29.935",
        "margin_change_bp": "129.29",
        "display": {
          "delta_operating_income_usd_bn": "+9.348",
          "revenue_effect_usd_bn": "+7.69853",
          "margin_effect_usd_bn": "+1.64947",
          "yoy_revenue_pct": "+24.653",
          "yoy_operating_income_pct": "+29.935",
          "margin_change_bp": "+129.29"
        },
        "unaudited_2025q4_revenue": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001652044-26-000084",
              "accepted_at": "2026-10-29T00:29:06.000Z",
              "filed": "2026-10-29",
              "concept": "Revenues",
              "unit": "USD",
              "value": 127577000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001652044-26-000084",
              "accepted_at": "2026-10-29T00:29:06.000Z",
              "filed": "2026-10-29",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 40576000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001652044-25-000091",
              "accepted_at": "2025-10-30T01:55:01.000Z",
              "filed": "2025-10-30",
              "concept": "Revenues",
              "unit": "USD",
              "value": 102346000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001652044-25-000091",
              "accepted_at": "2025-10-30T01:55:01.000Z",
              "filed": "2025-10-30",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 31228000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ]
        }
      },
      {
        "fiscal_period": "2026Q2",
        "current_period_end": "2026-06-30",
        "prior_period_end": "2025-06-30",
        "current_start": "2026-04-01",
        "prior_start": "2025-04-01",
        "cutoff": "2026-12-29",
        "revenue_current_usd": 119796000000,
        "revenue_prior_usd": 96428000000,
        "operating_income_current_usd": 40770000000,
        "operating_income_prior_usd": 31271000000,
        "margin_prior": {
          "numerator": 31271,
          "denominator": 96428
        },
        "margin_current": {
          "numerator": 6795,
          "denominator": 19966
        },
        "delta_operating_income_usd": 9499000000,
        "revenue_effect_usd": {
          "numerator": 182685182000000,
          "denominator": 24107
        },
        "margin_effect_usd": {
          "numerator": 46307211000000,
          "denominator": 24107
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "24.234",
        "yoy_operating_income_pct": "30.376",
        "margin_change_bp": "160.35",
        "display": {
          "delta_operating_income_usd_bn": "+9.499",
          "revenue_effect_usd_bn": "+7.57810",
          "margin_effect_usd_bn": "+1.92090",
          "yoy_revenue_pct": "+24.234",
          "yoy_operating_income_pct": "+30.376",
          "margin_change_bp": "+160.35"
        },
        "unaudited_2025q4_revenue": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001652044-26-000071",
              "accepted_at": "2026-07-23T01:15:54.000Z",
              "filed": "2026-07-23",
              "concept": "Revenues",
              "unit": "USD",
              "value": 119796000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001652044-26-000071",
              "accepted_at": "2026-07-23T01:15:54.000Z",
              "filed": "2026-07-23",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 40770000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001652044-25-000062",
              "accepted_at": "2025-07-23T23:44:01.000Z",
              "filed": "2025-07-24",
              "concept": "Revenues",
              "unit": "USD",
              "value": 96428000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001652044-25-000062",
              "accepted_at": "2025-07-23T23:44:01.000Z",
              "filed": "2025-07-24",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 31271000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ]
        }
      },
      {
        "fiscal_period": "2026Q1",
        "current_period_end": "2026-03-31",
        "prior_period_end": "2025-03-31",
        "current_start": "2026-01-01",
        "prior_start": "2025-01-01",
        "cutoff": "2026-12-29",
        "revenue_current_usd": 109896000000,
        "revenue_prior_usd": 90234000000,
        "operating_income_current_usd": 39696000000,
        "operating_income_prior_usd": 30606000000,
        "margin_prior": {
          "numerator": 5101,
          "denominator": 15039
        },
        "margin_current": {
          "numerator": 1654,
          "denominator": 4579
        },
        "delta_operating_income_usd": 9090000000,
        "revenue_effect_usd": {
          "numerator": 33431954000000,
          "denominator": 5013
        },
        "margin_effect_usd": {
          "numerator": 12136216000000,
          "denominator": 5013
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "21.790",
        "yoy_operating_income_pct": "29.700",
        "margin_change_bp": "220.29",
        "display": {
          "delta_operating_income_usd_bn": "+9.090",
          "revenue_effect_usd_bn": "+6.66905",
          "margin_effect_usd_bn": "+2.42095",
          "yoy_revenue_pct": "+21.790",
          "yoy_operating_income_pct": "+29.700",
          "margin_change_bp": "+220.29"
        },
        "unaudited_2025q4_revenue": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001652044-26-000048",
              "accepted_at": "2026-04-30T01:02:11.000Z",
              "filed": "2026-04-30",
              "concept": "Revenues",
              "unit": "USD",
              "value": 109896000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001652044-26-000048",
              "accepted_at": "2026-04-30T01:02:11.000Z",
              "filed": "2026-04-30",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 39696000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001652044-25-000043",
              "accepted_at": "2025-04-25T01:05:29.000Z",
              "filed": "2025-04-25",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 90234000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001652044-25-000043",
              "accepted_at": "2025-04-25T01:05:29.000Z",
              "filed": "2025-04-25",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 30606000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ]
        }
      },
      {
        "fiscal_period": "2025Q4",
        "current_period_end": "2025-12-31",
        "prior_period_end": "2024-12-31",
        "current_start": "2025-10-01",
        "prior_start": "2024-10-01",
        "cutoff": "2026-12-29",
        "revenue_current_usd": 113828000000,
        "revenue_prior_usd": 96469000000,
        "operating_income_current_usd": 35934000000,
        "operating_income_prior_usd": 30972000000,
        "margin_prior": {
          "numerator": 30972,
          "denominator": 96469
        },
        "margin_current": {
          "numerator": 17967,
          "denominator": 56914
        },
        "delta_operating_income_usd": 4962000000,
        "revenue_effect_usd": {
          "numerator": 537642948000000,
          "denominator": 96469
        },
        "margin_effect_usd": {
          "numerator": -58963770000000,
          "denominator": 96469
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "17.994",
        "yoy_operating_income_pct": "16.021",
        "margin_change_bp": "-53.70",
        "display": {
          "delta_operating_income_usd_bn": "+4.962",
          "revenue_effect_usd_bn": "+5.57322",
          "margin_effect_usd_bn": "-0.61122",
          "yoy_revenue_pct": "+17.994",
          "yoy_operating_income_pct": "+16.021",
          "margin_change_bp": "-53.70"
        },
        "unaudited_2025q4_revenue": true,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001652044-26-000012",
              "accepted_at": "2026-02-04T21:01:37.000Z",
              "filed": "2026-02-04",
              "concept": "revenue",
              "unit": "USD",
              "value": 113828000000,
              "form": "8-K",
              "receipt_type": "issuer_8k_ex99_1_unaudited",
              "audited": false
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001652044-26-000018",
              "accepted_at": "2026-02-05T02:56:03.000Z",
              "filed": "2026-02-05",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 129039000000,
              "form": "10-K",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-25-000043",
              "accepted_at": "2025-04-25T01:05:29.000Z",
              "filed": "2025-04-25",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 30606000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-25-000062",
              "accepted_at": "2025-07-23T23:44:01.000Z",
              "filed": "2025-07-24",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 31271000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-25-000091",
              "accepted_at": "2025-10-30T01:55:01.000Z",
              "filed": "2025-10-30",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 31228000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001652044-25-000014",
              "accepted_at": "2025-02-05T01:41:40.000Z",
              "filed": "2025-02-05",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 350018000000,
              "form": "10-K",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000053",
              "accepted_at": "2024-04-26T00:22:11.000Z",
              "filed": "2024-04-26",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 80539000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000079",
              "accepted_at": "2024-07-23T23:12:07.000Z",
              "filed": "2024-07-24",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 84742000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000118",
              "accepted_at": "2024-10-29T23:33:10.000Z",
              "filed": "2024-10-30",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 88268000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001652044-25-000014",
              "accepted_at": "2025-02-05T01:41:40.000Z",
              "filed": "2025-02-05",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 112390000000,
              "form": "10-K",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000053",
              "accepted_at": "2024-04-26T00:22:11.000Z",
              "filed": "2024-04-26",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 25472000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000079",
              "accepted_at": "2024-07-23T23:12:07.000Z",
              "filed": "2024-07-24",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 27425000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000118",
              "accepted_at": "2024-10-29T23:33:10.000Z",
              "filed": "2024-10-30",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 28521000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ]
        }
      },
      {
        "fiscal_period": "2025Q3",
        "current_period_end": "2025-09-30",
        "prior_period_end": "2024-09-30",
        "current_start": "2025-07-01",
        "prior_start": "2024-07-01",
        "cutoff": "2026-12-29",
        "revenue_current_usd": 102346000000,
        "revenue_prior_usd": 88268000000,
        "operating_income_current_usd": 31228000000,
        "operating_income_prior_usd": 28521000000,
        "margin_prior": {
          "numerator": 28521,
          "denominator": 88268
        },
        "margin_current": {
          "numerator": 15614,
          "denominator": 51173
        },
        "delta_operating_income_usd": 2707000000,
        "revenue_effect_usd": {
          "numerator": 100379659500000,
          "denominator": 22067
        },
        "margin_effect_usd": {
          "numerator": -40644290500000,
          "denominator": 22067
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "15.949",
        "yoy_operating_income_pct": "9.491",
        "margin_change_bp": "-179.96",
        "display": {
          "delta_operating_income_usd_bn": "+2.707",
          "revenue_effect_usd_bn": "+4.54886",
          "margin_effect_usd_bn": "-1.84186",
          "yoy_revenue_pct": "+15.949",
          "yoy_operating_income_pct": "+9.491",
          "margin_change_bp": "-179.96"
        },
        "unaudited_2025q4_revenue": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001652044-25-000091",
              "accepted_at": "2025-10-30T01:55:01.000Z",
              "filed": "2025-10-30",
              "concept": "Revenues",
              "unit": "USD",
              "value": 102346000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001652044-25-000091",
              "accepted_at": "2025-10-30T01:55:01.000Z",
              "filed": "2025-10-30",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 31228000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001652044-24-000118",
              "accepted_at": "2024-10-29T23:33:10.000Z",
              "filed": "2024-10-30",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 88268000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001652044-24-000118",
              "accepted_at": "2024-10-29T23:33:10.000Z",
              "filed": "2024-10-30",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 28521000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ]
        }
      },
      {
        "fiscal_period": "2025Q2",
        "current_period_end": "2025-06-30",
        "prior_period_end": "2024-06-30",
        "current_start": "2025-04-01",
        "prior_start": "2024-04-01",
        "cutoff": "2026-12-29",
        "revenue_current_usd": 96428000000,
        "revenue_prior_usd": 84742000000,
        "operating_income_current_usd": 31271000000,
        "operating_income_prior_usd": 27425000000,
        "margin_prior": {
          "numerator": 27425,
          "denominator": 84742
        },
        "margin_current": {
          "numerator": 31271,
          "denominator": 96428
        },
        "delta_operating_income_usd": 3846000000,
        "revenue_effect_usd": {
          "numerator": 160244275000000,
          "denominator": 42371
        },
        "margin_effect_usd": {
          "numerator": 2714591000000,
          "denominator": 42371
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "13.790",
        "yoy_operating_income_pct": "14.024",
        "margin_change_bp": "6.64",
        "display": {
          "delta_operating_income_usd_bn": "+3.846",
          "revenue_effect_usd_bn": "+3.78193",
          "margin_effect_usd_bn": "+0.06407",
          "yoy_revenue_pct": "+13.790",
          "yoy_operating_income_pct": "+14.024",
          "margin_change_bp": "+6.64"
        },
        "unaudited_2025q4_revenue": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001652044-25-000062",
              "accepted_at": "2025-07-23T23:44:01.000Z",
              "filed": "2025-07-24",
              "concept": "Revenues",
              "unit": "USD",
              "value": 96428000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001652044-25-000062",
              "accepted_at": "2025-07-23T23:44:01.000Z",
              "filed": "2025-07-24",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 31271000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001652044-24-000079",
              "accepted_at": "2024-07-23T23:12:07.000Z",
              "filed": "2024-07-24",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 84742000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001652044-24-000079",
              "accepted_at": "2024-07-23T23:12:07.000Z",
              "filed": "2024-07-24",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 27425000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ]
        }
      },
      {
        "fiscal_period": "2025Q1",
        "current_period_end": "2025-03-31",
        "prior_period_end": "2024-03-31",
        "current_start": "2025-01-01",
        "prior_start": "2024-01-01",
        "cutoff": "2026-12-29",
        "revenue_current_usd": 90234000000,
        "revenue_prior_usd": 80539000000,
        "operating_income_current_usd": 30606000000,
        "operating_income_prior_usd": 25472000000,
        "margin_prior": {
          "numerator": 25472,
          "denominator": 80539
        },
        "margin_current": {
          "numerator": 5101,
          "denominator": 15039
        },
        "delta_operating_income_usd": 5134000000,
        "revenue_effect_usd": {
          "numerator": 246951040000000,
          "denominator": 80539
        },
        "margin_effect_usd": {
          "numerator": 166536186000000,
          "denominator": 80539
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "12.038",
        "yoy_operating_income_pct": "20.155",
        "margin_change_bp": "229.16",
        "display": {
          "delta_operating_income_usd_bn": "+5.134",
          "revenue_effect_usd_bn": "+3.06623",
          "margin_effect_usd_bn": "+2.06777",
          "yoy_revenue_pct": "+12.038",
          "yoy_operating_income_pct": "+20.155",
          "margin_change_bp": "+229.16"
        },
        "unaudited_2025q4_revenue": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001652044-25-000043",
              "accepted_at": "2025-04-25T01:05:29.000Z",
              "filed": "2025-04-25",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 90234000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001652044-25-000043",
              "accepted_at": "2025-04-25T01:05:29.000Z",
              "filed": "2025-04-25",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 30606000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001652044-24-000053",
              "accepted_at": "2024-04-26T00:22:11.000Z",
              "filed": "2024-04-26",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 80539000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001652044-24-000053",
              "accepted_at": "2024-04-26T00:22:11.000Z",
              "filed": "2024-04-26",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 25472000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ]
        }
      },
      {
        "fiscal_period": "2024Q4",
        "current_period_end": "2024-12-31",
        "prior_period_end": "2023-12-31",
        "current_start": "2024-10-01",
        "prior_start": "2023-10-01",
        "cutoff": "2026-12-29",
        "revenue_current_usd": 96469000000,
        "revenue_prior_usd": 86310000000,
        "operating_income_current_usd": 30972000000,
        "operating_income_prior_usd": 23697000000,
        "margin_prior": {
          "numerator": 2633,
          "denominator": 9590
        },
        "margin_current": {
          "numerator": 30972,
          "denominator": 96469
        },
        "delta_operating_income_usd": 7275000000,
        "revenue_effect_usd": {
          "numerator": 2674864700000,
          "denominator": 959
        },
        "margin_effect_usd": {
          "numerator": 4301860300000,
          "denominator": 959
        },
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": "11.770",
        "yoy_operating_income_pct": "30.700",
        "margin_change_bp": "465.00",
        "display": {
          "delta_operating_income_usd_bn": "+7.275",
          "revenue_effect_usd_bn": "+2.78922",
          "margin_effect_usd_bn": "+4.48578",
          "yoy_revenue_pct": "+11.770",
          "yoy_operating_income_pct": "+30.700",
          "margin_change_bp": "+465.00"
        },
        "unaudited_2025q4_revenue": false,
        "receipts": {
          "current_revenue": [
            {
              "accession": "0001652044-25-000014",
              "accepted_at": "2025-02-05T01:41:40.000Z",
              "filed": "2025-02-05",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 350018000000,
              "form": "10-K",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000053",
              "accepted_at": "2024-04-26T00:22:11.000Z",
              "filed": "2024-04-26",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 80539000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000079",
              "accepted_at": "2024-07-23T23:12:07.000Z",
              "filed": "2024-07-24",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 84742000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000118",
              "accepted_at": "2024-10-29T23:33:10.000Z",
              "filed": "2024-10-30",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 88268000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "current_operating_income": [
            {
              "accession": "0001652044-25-000014",
              "accepted_at": "2025-02-05T01:41:40.000Z",
              "filed": "2025-02-05",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 112390000000,
              "form": "10-K",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000053",
              "accepted_at": "2024-04-26T00:22:11.000Z",
              "filed": "2024-04-26",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 25472000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000079",
              "accepted_at": "2024-07-23T23:12:07.000Z",
              "filed": "2024-07-24",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 27425000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-24-000118",
              "accepted_at": "2024-10-29T23:33:10.000Z",
              "filed": "2024-10-30",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 28521000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_revenue": [
            {
              "accession": "0001652044-24-000022",
              "accepted_at": "2024-01-31T02:43:43.000Z",
              "filed": "2024-01-31",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 307394000000,
              "form": "10-K",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-23-000045",
              "accepted_at": "2023-04-26T00:15:00.000Z",
              "filed": "2023-04-26",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 69787000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-23-000070",
              "accepted_at": "2023-07-25T23:13:26.000Z",
              "filed": "2023-07-26",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 74604000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-23-000094",
              "accepted_at": "2023-10-24T22:39:13.000Z",
              "filed": "2023-10-25",
              "concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
              "unit": "USD",
              "value": 76693000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ],
          "prior_operating_income": [
            {
              "accession": "0001652044-24-000022",
              "accepted_at": "2024-01-31T02:43:43.000Z",
              "filed": "2024-01-31",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 84293000000,
              "form": "10-K",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-23-000045",
              "accepted_at": "2023-04-26T00:15:00.000Z",
              "filed": "2023-04-26",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 17415000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-23-000070",
              "accepted_at": "2023-07-25T23:13:26.000Z",
              "filed": "2023-07-26",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 21838000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            },
            {
              "accession": "0001652044-23-000094",
              "accepted_at": "2023-10-24T22:39:13.000Z",
              "filed": "2023-10-25",
              "concept": "OperatingIncomeLoss",
              "unit": "USD",
              "value": 21343000000,
              "form": "10-Q",
              "receipt_type": null,
              "audited": null
            }
          ]
        }
      }
    ],
    "payload_digest": "32b3261c934fd353a8ed6e975397edf542a994af2dcd93027aafd481cf6c3713",
    "q4_2025_revenue_unaudited": true,
    "abspath_omitted": true,
    "label": "Alphabet same-quarter YoY operating-income bridge",
    "caveats": [
      "GOOG Class C and GOOGL Class A share Alphabet issuer financials.",
      "Same fiscal quarter year-over-year only. No annual or YTD substitution.",
      "2025Q4 revenue is the direct unaudited issuer 8-K EX-99.1 print.",
      "Arithmetic identity only. Not causal, predictive, valuation, or alpha."
    ]
  }
});
