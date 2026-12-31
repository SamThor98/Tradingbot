function deepFreeze(value) {
  if (value === null || typeof value !== "object") return value;
  for (const key of Object.keys(value)) deepFreeze(value[key]);
  return Object.freeze(value);
}
export const JOLTS_CANONICAL = deepFreeze({
  "alpha_claim": false,
  "api_revision_clock": "Unknown",
  "as_of": "2026-12-29",
  "audience": "operator",
  "authorized": true,
  "catalog_warnings": [
    "Unable to get Catalog Data for series JTS000000000000000JOL",
    "Unable to get Catalog Data for series JTS000000000000000JOR",
    "Unable to get Catalog Data for series JTS000000000000000HIL",
    "Unable to get Catalog Data for series JTS000000000000000HIR",
    "Unable to get Catalog Data for series JTS000000000000000QUL",
    "Unable to get Catalog Data for series JTS000000000000000QUR"
  ],
  "causal_claim": false,
  "coverage": "national total nonfarm, all establishment sizes",
  "definitions": {
    "hires_quits": "flows over the reference month",
    "hires_quits_rate_denominator": "employment",
    "level_yoy": "percent change versus the same calendar month one year earlier",
    "missing_base": "null; no imputation",
    "openings": "stock on the last business day of the reference month",
    "openings_rate_denominator": "employment plus openings",
    "quits_are_not_layoffs": true,
    "rate_changes": "percentage points"
  },
  "derived_comparisons": 330,
  "http_status": 200,
  "latest": [
    {
      "footnote_label": "P: preliminary",
      "kind": "level",
      "mom": "214",
      "mom_unit": "thousand_delta",
      "month": "2026-10",
      "name": "Job openings level",
      "series_id": "JTS000000000000000JOL",
      "timing": "stock",
      "unit": "thousands of jobs",
      "value": "7739",
      "yoy": "7.935843793584379358437935844",
      "yoy_unit": "percent"
    },
    {
      "footnote_label": "P: preliminary",
      "kind": "rate",
      "mom": "0.1",
      "mom_unit": "percentage_point",
      "month": "2026-10",
      "name": "Job openings rate",
      "series_id": "JTS000000000000000JOR",
      "timing": "stock",
      "unit": "percent",
      "value": "4.6",
      "yoy": "0.3",
      "yoy_unit": "percentage_point"
    },
    {
      "footnote_label": "P: preliminary",
      "kind": "level",
      "mom": "-104",
      "mom_unit": "thousand_delta",
      "month": "2026-10",
      "name": "Hires level",
      "series_id": "JTS000000000000000HIL",
      "timing": "flow",
      "unit": "thousands of events",
      "value": "5365",
      "yoy": "3.571428571428571428571428571",
      "yoy_unit": "percent"
    },
    {
      "footnote_label": "P: preliminary",
      "kind": "rate",
      "mom": "0.0",
      "mom_unit": "percentage_point",
      "month": "2026-10",
      "name": "Hires rate",
      "series_id": "JTS000000000000000HIR",
      "timing": "flow",
      "unit": "percent",
      "value": "3.4",
      "yoy": "0.1",
      "yoy_unit": "percentage_point"
    },
    {
      "footnote_label": "P: preliminary",
      "kind": "level",
      "mom": "-134",
      "mom_unit": "thousand_delta",
      "month": "2026-10",
      "name": "Quits level",
      "series_id": "JTS000000000000000QUL",
      "timing": "flow",
      "unit": "thousands of events",
      "value": "3300",
      "yoy": "10.73825503355704697986577181",
      "yoy_unit": "percent"
    },
    {
      "footnote_label": "P: preliminary",
      "kind": "rate",
      "mom": "-0.1",
      "mom_unit": "percentage_point",
      "month": "2026-10",
      "name": "Quits rate",
      "series_id": "JTS000000000000000QUR",
      "timing": "flow",
      "unit": "percent",
      "value": "2.1",
      "yoy": "0.2",
      "yoy_unit": "percentage_point"
    }
  ],
  "latest_vintage_not_pit": true,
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
    "2026-10"
  ],
  "official_ids_confirmed_by_rendered_release_crosscheck": true,
  "payload_digest": "30485e45326c7583fe03f843f42989960e38a5a3d26fb047a48bc59553583779",
  "pit_certified": false,
  "promotion": false,
  "qualification": false,
  "raw_bytes": 18271,
  "raw_sha256": "532a9c4f788cce6425b1ef1eff43da81ce511079a23932f70e6e082fb962d2c3",
  "raw_values": 204,
  "read_only": true,
  "reason": null,
  "registration_key_used": false,
  "research_only": true,
  "retrieval_utc_end": "2026-12-30T21:26:37.560366Z",
  "retrieval_utc_start": "2026-12-30T21:26:37.385134Z",
  "schema_id": "research_jolts_v1",
  "seasonal_adjustment": "seasonally adjusted",
  "series": [
    {
      "change_note": "Month-over-month is a thousand-job delta. Year-over-year is a percent change.",
      "kind": "level",
      "name": "Job openings level",
      "observations": [
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": null,
          "mom_unit": null,
          "month": "2024-01",
          "period": "M01",
          "period_name": "January",
          "value": "8378",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "62",
          "mom_unit": "thousand_delta",
          "month": "2024-02",
          "period": "M02",
          "period_name": "February",
          "value": "8440",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-234",
          "mom_unit": "thousand_delta",
          "month": "2024-03",
          "period": "M03",
          "period_name": "March",
          "value": "8206",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-677",
          "mom_unit": "thousand_delta",
          "month": "2024-04",
          "period": "M04",
          "period_name": "April",
          "value": "7529",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "253",
          "mom_unit": "thousand_delta",
          "month": "2024-05",
          "period": "M05",
          "period_name": "May",
          "value": "7782",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-366",
          "mom_unit": "thousand_delta",
          "month": "2024-06",
          "period": "M06",
          "period_name": "June",
          "value": "7416",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "10",
          "mom_unit": "thousand_delta",
          "month": "2024-07",
          "period": "M07",
          "period_name": "July",
          "value": "7426",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "94",
          "mom_unit": "thousand_delta",
          "month": "2024-08",
          "period": "M08",
          "period_name": "August",
          "value": "7520",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-577",
          "mom_unit": "thousand_delta",
          "month": "2024-09",
          "period": "M09",
          "period_name": "September",
          "value": "6943",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "436",
          "mom_unit": "thousand_delta",
          "month": "2024-10",
          "period": "M10",
          "period_name": "October",
          "value": "7379",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "187",
          "mom_unit": "thousand_delta",
          "month": "2024-11",
          "period": "M11",
          "period_name": "November",
          "value": "7566",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-271",
          "mom_unit": "thousand_delta",
          "month": "2024-12",
          "period": "M12",
          "period_name": "December",
          "value": "7295",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "136",
          "mom_unit": "thousand_delta",
          "month": "2025-01",
          "period": "M01",
          "period_name": "January",
          "value": "7431",
          "yoy": "-11.30341370255430890427309620",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-189",
          "mom_unit": "thousand_delta",
          "month": "2025-02",
          "period": "M02",
          "period_name": "February",
          "value": "7242",
          "yoy": "-14.19431279620853080568720379",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-290",
          "mom_unit": "thousand_delta",
          "month": "2025-03",
          "period": "M03",
          "period_name": "March",
          "value": "6952",
          "yoy": "-15.28150134048257372654155496",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "146",
          "mom_unit": "thousand_delta",
          "month": "2025-04",
          "period": "M04",
          "period_name": "April",
          "value": "7098",
          "yoy": "-5.724531810333377606587860274",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "212",
          "mom_unit": "thousand_delta",
          "month": "2025-05",
          "period": "M05",
          "period_name": "May",
          "value": "7310",
          "yoy": "-6.065278848625032125417630429",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-106",
          "mom_unit": "thousand_delta",
          "month": "2025-06",
          "period": "M06",
          "period_name": "June",
          "value": "7204",
          "yoy": "-2.858683926645091693635382956",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-115",
          "mom_unit": "thousand_delta",
          "month": "2025-07",
          "period": "M07",
          "period_name": "July",
          "value": "7089",
          "yoy": "-4.538109345542687853487745758",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-170",
          "mom_unit": "thousand_delta",
          "month": "2025-08",
          "period": "M08",
          "period_name": "August",
          "value": "6919",
          "yoy": "-7.992021276595744680851063830",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "250",
          "mom_unit": "thousand_delta",
          "month": "2025-09",
          "period": "M09",
          "period_name": "September",
          "value": "7169",
          "yoy": "3.255077056027653751980411926",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "1",
          "mom_unit": "thousand_delta",
          "month": "2025-10",
          "period": "M10",
          "period_name": "October",
          "value": "7170",
          "yoy": "-2.832362108686813931427022632",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-324",
          "mom_unit": "thousand_delta",
          "month": "2025-11",
          "period": "M11",
          "period_name": "November",
          "value": "6846",
          "yoy": "-9.516256938937351308485329104",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-296",
          "mom_unit": "thousand_delta",
          "month": "2025-12",
          "period": "M12",
          "period_name": "December",
          "value": "6550",
          "yoy": "-10.21247429746401644962302947",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "690",
          "mom_unit": "thousand_delta",
          "month": "2026-01",
          "period": "M01",
          "period_name": "January",
          "value": "7240",
          "yoy": "-2.570313551338985331718476652",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-318",
          "mom_unit": "thousand_delta",
          "month": "2026-02",
          "period": "M02",
          "period_name": "February",
          "value": "6922",
          "yoy": "-4.418668876001104667219000276",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-35",
          "mom_unit": "thousand_delta",
          "month": "2026-03",
          "period": "M03",
          "period_name": "March",
          "value": "6887",
          "yoy": "-0.9349827387802071346375143843",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "698",
          "mom_unit": "thousand_delta",
          "month": "2026-04",
          "period": "M04",
          "period_name": "April",
          "value": "7585",
          "yoy": "6.861087630318399549168779938",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-48",
          "mom_unit": "thousand_delta",
          "month": "2026-05",
          "period": "M05",
          "period_name": "May",
          "value": "7537",
          "yoy": "3.105335157318741450068399453",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-355",
          "mom_unit": "thousand_delta",
          "month": "2026-06",
          "period": "M06",
          "period_name": "June",
          "value": "7182",
          "yoy": "-0.3053858967240421987784564131",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "153",
          "mom_unit": "thousand_delta",
          "month": "2026-07",
          "period": "M07",
          "period_name": "July",
          "value": "7335",
          "yoy": "3.470165044435040203131612357",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-145",
          "mom_unit": "thousand_delta",
          "month": "2026-08",
          "period": "M08",
          "period_name": "August",
          "value": "7190",
          "yoy": "3.916750975574504986269692152",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "335",
          "mom_unit": "thousand_delta",
          "month": "2026-09",
          "period": "M09",
          "period_name": "September",
          "value": "7525",
          "yoy": "4.965825080206444413446784768",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "P: preliminary",
          "footnotes": [
            {
              "code": "P",
              "text": "preliminary"
            }
          ],
          "latest": "true",
          "mom": "214",
          "mom_unit": "thousand_delta",
          "month": "2026-10",
          "period": "M10",
          "period_name": "October",
          "value": "7739",
          "yoy": "7.935843793584379358437935844",
          "yoy_unit": "percent"
        }
      ],
      "series_id": "JTS000000000000000JOL",
      "timing": "stock",
      "timing_note": "Stock on the last business day of the month.",
      "unit": "thousands of jobs"
    },
    {
      "change_note": "Month-over-month and year-over-year changes are percentage points.",
      "kind": "rate",
      "name": "Job openings rate",
      "observations": [
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": null,
          "mom_unit": null,
          "month": "2024-01",
          "period": "M01",
          "period_name": "January",
          "value": "5.1",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2024-02",
          "period": "M02",
          "period_name": "February",
          "value": "5.1",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2024-03",
          "period": "M03",
          "period_name": "March",
          "value": "5.0",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.4",
          "mom_unit": "percentage_point",
          "month": "2024-04",
          "period": "M04",
          "period_name": "April",
          "value": "4.6",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2024-05",
          "period": "M05",
          "period_name": "May",
          "value": "4.7",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.2",
          "mom_unit": "percentage_point",
          "month": "2024-06",
          "period": "M06",
          "period_name": "June",
          "value": "4.5",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2024-07",
          "period": "M07",
          "period_name": "July",
          "value": "4.5",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2024-08",
          "period": "M08",
          "period_name": "August",
          "value": "4.6",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.4",
          "mom_unit": "percentage_point",
          "month": "2024-09",
          "period": "M09",
          "period_name": "September",
          "value": "4.2",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.3",
          "mom_unit": "percentage_point",
          "month": "2024-10",
          "period": "M10",
          "period_name": "October",
          "value": "4.5",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2024-11",
          "period": "M11",
          "period_name": "November",
          "value": "4.6",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.2",
          "mom_unit": "percentage_point",
          "month": "2024-12",
          "period": "M12",
          "period_name": "December",
          "value": "4.4",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2025-01",
          "period": "M01",
          "period_name": "January",
          "value": "4.5",
          "yoy": "-0.6",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2025-02",
          "period": "M02",
          "period_name": "February",
          "value": "4.4",
          "yoy": "-0.7",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.2",
          "mom_unit": "percentage_point",
          "month": "2025-03",
          "period": "M03",
          "period_name": "March",
          "value": "4.2",
          "yoy": "-0.8",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2025-04",
          "period": "M04",
          "period_name": "April",
          "value": "4.3",
          "yoy": "-0.3",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2025-05",
          "period": "M05",
          "period_name": "May",
          "value": "4.4",
          "yoy": "-0.3",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2025-06",
          "period": "M06",
          "period_name": "June",
          "value": "4.3",
          "yoy": "-0.2",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2025-07",
          "period": "M07",
          "period_name": "July",
          "value": "4.3",
          "yoy": "-0.2",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2025-08",
          "period": "M08",
          "period_name": "August",
          "value": "4.2",
          "yoy": "-0.4",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2025-09",
          "period": "M09",
          "period_name": "September",
          "value": "4.3",
          "yoy": "0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2025-10",
          "period": "M10",
          "period_name": "October",
          "value": "4.3",
          "yoy": "-0.2",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.2",
          "mom_unit": "percentage_point",
          "month": "2025-11",
          "period": "M11",
          "period_name": "November",
          "value": "4.1",
          "yoy": "-0.5",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2025-12",
          "period": "M12",
          "period_name": "December",
          "value": "4.0",
          "yoy": "-0.4",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.4",
          "mom_unit": "percentage_point",
          "month": "2026-01",
          "period": "M01",
          "period_name": "January",
          "value": "4.4",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.2",
          "mom_unit": "percentage_point",
          "month": "2026-02",
          "period": "M02",
          "period_name": "February",
          "value": "4.2",
          "yoy": "-0.2",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2026-03",
          "period": "M03",
          "period_name": "March",
          "value": "4.2",
          "yoy": "0.0",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.4",
          "mom_unit": "percentage_point",
          "month": "2026-04",
          "period": "M04",
          "period_name": "April",
          "value": "4.6",
          "yoy": "0.3",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2026-05",
          "period": "M05",
          "period_name": "May",
          "value": "4.5",
          "yoy": "0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.2",
          "mom_unit": "percentage_point",
          "month": "2026-06",
          "period": "M06",
          "period_name": "June",
          "value": "4.3",
          "yoy": "0.0",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2026-07",
          "period": "M07",
          "period_name": "July",
          "value": "4.4",
          "yoy": "0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2026-08",
          "period": "M08",
          "period_name": "August",
          "value": "4.3",
          "yoy": "0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.2",
          "mom_unit": "percentage_point",
          "month": "2026-09",
          "period": "M09",
          "period_name": "September",
          "value": "4.5",
          "yoy": "0.2",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "P: preliminary",
          "footnotes": [
            {
              "code": "P",
              "text": "preliminary"
            }
          ],
          "latest": "true",
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2026-10",
          "period": "M10",
          "period_name": "October",
          "value": "4.6",
          "yoy": "0.3",
          "yoy_unit": "percentage_point"
        }
      ],
      "series_id": "JTS000000000000000JOR",
      "timing": "stock",
      "timing_note": "Stock rate. Denominator is employment plus openings.",
      "unit": "percent"
    },
    {
      "change_note": "Month-over-month is a thousand-event delta. Year-over-year is a percent change.",
      "kind": "level",
      "name": "Hires level",
      "observations": [
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": null,
          "mom_unit": null,
          "month": "2024-01",
          "period": "M01",
          "period_name": "January",
          "value": "5591",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "27",
          "mom_unit": "thousand_delta",
          "month": "2024-02",
          "period": "M02",
          "period_name": "February",
          "value": "5618",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-166",
          "mom_unit": "thousand_delta",
          "month": "2024-03",
          "period": "M03",
          "period_name": "March",
          "value": "5452",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "17",
          "mom_unit": "thousand_delta",
          "month": "2024-04",
          "period": "M04",
          "period_name": "April",
          "value": "5469",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "23",
          "mom_unit": "thousand_delta",
          "month": "2024-05",
          "period": "M05",
          "period_name": "May",
          "value": "5492",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-355",
          "mom_unit": "thousand_delta",
          "month": "2024-06",
          "period": "M06",
          "period_name": "June",
          "value": "5137",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "293",
          "mom_unit": "thousand_delta",
          "month": "2024-07",
          "period": "M07",
          "period_name": "July",
          "value": "5430",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-226",
          "mom_unit": "thousand_delta",
          "month": "2024-08",
          "period": "M08",
          "period_name": "August",
          "value": "5204",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "223",
          "mom_unit": "thousand_delta",
          "month": "2024-09",
          "period": "M09",
          "period_name": "September",
          "value": "5427",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-199",
          "mom_unit": "thousand_delta",
          "month": "2024-10",
          "period": "M10",
          "period_name": "October",
          "value": "5228",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-73",
          "mom_unit": "thousand_delta",
          "month": "2024-11",
          "period": "M11",
          "period_name": "November",
          "value": "5155",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "137",
          "mom_unit": "thousand_delta",
          "month": "2024-12",
          "period": "M12",
          "period_name": "December",
          "value": "5292",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-54",
          "mom_unit": "thousand_delta",
          "month": "2025-01",
          "period": "M01",
          "period_name": "January",
          "value": "5238",
          "yoy": "-6.313718476122339474154891790",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-2",
          "mom_unit": "thousand_delta",
          "month": "2025-02",
          "period": "M02",
          "period_name": "February",
          "value": "5236",
          "yoy": "-6.799572801708793164827340691",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "97",
          "mom_unit": "thousand_delta",
          "month": "2025-03",
          "period": "M03",
          "period_name": "March",
          "value": "5333",
          "yoy": "-2.182685253118121790168745415",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "58",
          "mom_unit": "thousand_delta",
          "month": "2025-04",
          "period": "M04",
          "period_name": "April",
          "value": "5391",
          "yoy": "-1.426220515633571036752605595",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-63",
          "mom_unit": "thousand_delta",
          "month": "2025-05",
          "period": "M05",
          "period_name": "May",
          "value": "5328",
          "yoy": "-2.986161689730517115804806992",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-1",
          "mom_unit": "thousand_delta",
          "month": "2025-06",
          "period": "M06",
          "period_name": "June",
          "value": "5327",
          "yoy": "3.698656803581857115047693206",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-102",
          "mom_unit": "thousand_delta",
          "month": "2025-07",
          "period": "M07",
          "period_name": "July",
          "value": "5225",
          "yoy": "-3.775322283609576427255985267",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-80",
          "mom_unit": "thousand_delta",
          "month": "2025-08",
          "period": "M08",
          "period_name": "August",
          "value": "5145",
          "yoy": "-1.133743274404304381245196003",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "99",
          "mom_unit": "thousand_delta",
          "month": "2025-09",
          "period": "M09",
          "period_name": "September",
          "value": "5244",
          "yoy": "-3.372028745163073521282476506",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-64",
          "mom_unit": "thousand_delta",
          "month": "2025-10",
          "period": "M10",
          "period_name": "October",
          "value": "5180",
          "yoy": "-0.9181331293037490436113236419",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-161",
          "mom_unit": "thousand_delta",
          "month": "2025-11",
          "period": "M11",
          "period_name": "November",
          "value": "5019",
          "yoy": "-2.638215324927255092143549952",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "253",
          "mom_unit": "thousand_delta",
          "month": "2025-12",
          "period": "M12",
          "period_name": "December",
          "value": "5272",
          "yoy": "-0.3779289493575207860922146636",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "75",
          "mom_unit": "thousand_delta",
          "month": "2026-01",
          "period": "M01",
          "period_name": "January",
          "value": "5347",
          "yoy": "2.080946926307751050019091256",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-448",
          "mom_unit": "thousand_delta",
          "month": "2026-02",
          "period": "M02",
          "period_name": "February",
          "value": "4899",
          "yoy": "-6.436210847975553857906799083",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "636",
          "mom_unit": "thousand_delta",
          "month": "2026-03",
          "period": "M03",
          "period_name": "March",
          "value": "5535",
          "yoy": "3.787736733545846615413463341",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-320",
          "mom_unit": "thousand_delta",
          "month": "2026-04",
          "period": "M04",
          "period_name": "April",
          "value": "5215",
          "yoy": "-3.264700426636987571879057689",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "37",
          "mom_unit": "thousand_delta",
          "month": "2026-05",
          "period": "M05",
          "period_name": "May",
          "value": "5252",
          "yoy": "-1.426426426426426426426426426",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "80",
          "mom_unit": "thousand_delta",
          "month": "2026-06",
          "period": "M06",
          "period_name": "June",
          "value": "5332",
          "yoy": "0.09386146048432513609911770227",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-186",
          "mom_unit": "thousand_delta",
          "month": "2026-07",
          "period": "M07",
          "period_name": "July",
          "value": "5146",
          "yoy": "-1.511961722488038277511961722",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "125",
          "mom_unit": "thousand_delta",
          "month": "2026-08",
          "period": "M08",
          "period_name": "August",
          "value": "5271",
          "yoy": "2.448979591836734693877551020",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "198",
          "mom_unit": "thousand_delta",
          "month": "2026-09",
          "period": "M09",
          "period_name": "September",
          "value": "5469",
          "yoy": "4.290617848970251716247139588",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "P: preliminary",
          "footnotes": [
            {
              "code": "P",
              "text": "preliminary"
            }
          ],
          "latest": "true",
          "mom": "-104",
          "mom_unit": "thousand_delta",
          "month": "2026-10",
          "period": "M10",
          "period_name": "October",
          "value": "5365",
          "yoy": "3.571428571428571428571428571",
          "yoy_unit": "percent"
        }
      ],
      "series_id": "JTS000000000000000HIL",
      "timing": "flow",
      "timing_note": "Flow over the month.",
      "unit": "thousands of events"
    },
    {
      "change_note": "Month-over-month and year-over-year changes are percentage points.",
      "kind": "rate",
      "name": "Hires rate",
      "observations": [
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": null,
          "mom_unit": null,
          "month": "2024-01",
          "period": "M01",
          "period_name": "January",
          "value": "3.6",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2024-02",
          "period": "M02",
          "period_name": "February",
          "value": "3.6",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2024-03",
          "period": "M03",
          "period_name": "March",
          "value": "3.5",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2024-04",
          "period": "M04",
          "period_name": "April",
          "value": "3.5",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2024-05",
          "period": "M05",
          "period_name": "May",
          "value": "3.5",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.2",
          "mom_unit": "percentage_point",
          "month": "2024-06",
          "period": "M06",
          "period_name": "June",
          "value": "3.3",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2024-07",
          "period": "M07",
          "period_name": "July",
          "value": "3.4",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2024-08",
          "period": "M08",
          "period_name": "August",
          "value": "3.3",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2024-09",
          "period": "M09",
          "period_name": "September",
          "value": "3.4",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2024-10",
          "period": "M10",
          "period_name": "October",
          "value": "3.3",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2024-11",
          "period": "M11",
          "period_name": "November",
          "value": "3.3",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2024-12",
          "period": "M12",
          "period_name": "December",
          "value": "3.3",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2025-01",
          "period": "M01",
          "period_name": "January",
          "value": "3.3",
          "yoy": "-0.3",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2025-02",
          "period": "M02",
          "period_name": "February",
          "value": "3.3",
          "yoy": "-0.3",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2025-03",
          "period": "M03",
          "period_name": "March",
          "value": "3.4",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2025-04",
          "period": "M04",
          "period_name": "April",
          "value": "3.4",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2025-05",
          "period": "M05",
          "period_name": "May",
          "value": "3.4",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2025-06",
          "period": "M06",
          "period_name": "June",
          "value": "3.4",
          "yoy": "0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2025-07",
          "period": "M07",
          "period_name": "July",
          "value": "3.3",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2025-08",
          "period": "M08",
          "period_name": "August",
          "value": "3.2",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2025-09",
          "period": "M09",
          "period_name": "September",
          "value": "3.3",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2025-10",
          "period": "M10",
          "period_name": "October",
          "value": "3.3",
          "yoy": "0.0",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2025-11",
          "period": "M11",
          "period_name": "November",
          "value": "3.2",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2025-12",
          "period": "M12",
          "period_name": "December",
          "value": "3.3",
          "yoy": "0.0",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2026-01",
          "period": "M01",
          "period_name": "January",
          "value": "3.4",
          "yoy": "0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.3",
          "mom_unit": "percentage_point",
          "month": "2026-02",
          "period": "M02",
          "period_name": "February",
          "value": "3.1",
          "yoy": "-0.2",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.4",
          "mom_unit": "percentage_point",
          "month": "2026-03",
          "period": "M03",
          "period_name": "March",
          "value": "3.5",
          "yoy": "0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.2",
          "mom_unit": "percentage_point",
          "month": "2026-04",
          "period": "M04",
          "period_name": "April",
          "value": "3.3",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2026-05",
          "period": "M05",
          "period_name": "May",
          "value": "3.3",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2026-06",
          "period": "M06",
          "period_name": "June",
          "value": "3.4",
          "yoy": "0.0",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.2",
          "mom_unit": "percentage_point",
          "month": "2026-07",
          "period": "M07",
          "period_name": "July",
          "value": "3.2",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2026-08",
          "period": "M08",
          "period_name": "August",
          "value": "3.3",
          "yoy": "0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2026-09",
          "period": "M09",
          "period_name": "September",
          "value": "3.4",
          "yoy": "0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "P: preliminary",
          "footnotes": [
            {
              "code": "P",
              "text": "preliminary"
            }
          ],
          "latest": "true",
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2026-10",
          "period": "M10",
          "period_name": "October",
          "value": "3.4",
          "yoy": "0.1",
          "yoy_unit": "percentage_point"
        }
      ],
      "series_id": "JTS000000000000000HIR",
      "timing": "flow",
      "timing_note": "Flow rate. Denominator is employment.",
      "unit": "percent"
    },
    {
      "change_note": "Month-over-month is a thousand-event delta. Year-over-year is a percent change.",
      "kind": "level",
      "name": "Quits level",
      "observations": [
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": null,
          "mom_unit": null,
          "month": "2024-01",
          "period": "M01",
          "period_name": "January",
          "value": "3347",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "135",
          "mom_unit": "thousand_delta",
          "month": "2024-02",
          "period": "M02",
          "period_name": "February",
          "value": "3482",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-193",
          "mom_unit": "thousand_delta",
          "month": "2024-03",
          "period": "M03",
          "period_name": "March",
          "value": "3289",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "149",
          "mom_unit": "thousand_delta",
          "month": "2024-04",
          "period": "M04",
          "period_name": "April",
          "value": "3438",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-52",
          "mom_unit": "thousand_delta",
          "month": "2024-05",
          "period": "M05",
          "period_name": "May",
          "value": "3386",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-106",
          "mom_unit": "thousand_delta",
          "month": "2024-06",
          "period": "M06",
          "period_name": "June",
          "value": "3280",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "79",
          "mom_unit": "thousand_delta",
          "month": "2024-07",
          "period": "M07",
          "period_name": "July",
          "value": "3359",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-119",
          "mom_unit": "thousand_delta",
          "month": "2024-08",
          "period": "M08",
          "period_name": "August",
          "value": "3240",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-117",
          "mom_unit": "thousand_delta",
          "month": "2024-09",
          "period": "M09",
          "period_name": "September",
          "value": "3123",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "92",
          "mom_unit": "thousand_delta",
          "month": "2024-10",
          "period": "M10",
          "period_name": "October",
          "value": "3215",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-165",
          "mom_unit": "thousand_delta",
          "month": "2024-11",
          "period": "M11",
          "period_name": "November",
          "value": "3050",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "35",
          "mom_unit": "thousand_delta",
          "month": "2024-12",
          "period": "M12",
          "period_name": "December",
          "value": "3085",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "118",
          "mom_unit": "thousand_delta",
          "month": "2025-01",
          "period": "M01",
          "period_name": "January",
          "value": "3203",
          "yoy": "-4.302360322677024200776815058",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-50",
          "mom_unit": "thousand_delta",
          "month": "2025-02",
          "period": "M02",
          "period_name": "February",
          "value": "3153",
          "yoy": "-9.448592762780011487650775416",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "303",
          "mom_unit": "thousand_delta",
          "month": "2025-03",
          "period": "M03",
          "period_name": "March",
          "value": "3456",
          "yoy": "5.077531164487686226816661599",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-312",
          "mom_unit": "thousand_delta",
          "month": "2025-04",
          "period": "M04",
          "period_name": "April",
          "value": "3144",
          "yoy": "-8.551483420593368237347294939",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "143",
          "mom_unit": "thousand_delta",
          "month": "2025-05",
          "period": "M05",
          "period_name": "May",
          "value": "3287",
          "yoy": "-2.923803898405197873597164796",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-33",
          "mom_unit": "thousand_delta",
          "month": "2025-06",
          "period": "M06",
          "period_name": "June",
          "value": "3254",
          "yoy": "-0.7926829268292682926829268293",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-122",
          "mom_unit": "thousand_delta",
          "month": "2025-07",
          "period": "M07",
          "period_name": "July",
          "value": "3132",
          "yoy": "-6.757963679666567430782971122",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-37",
          "mom_unit": "thousand_delta",
          "month": "2025-08",
          "period": "M08",
          "period_name": "August",
          "value": "3095",
          "yoy": "-4.475308641975308641975308642",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-105",
          "mom_unit": "thousand_delta",
          "month": "2025-09",
          "period": "M09",
          "period_name": "September",
          "value": "2990",
          "yoy": "-4.258725584373999359590137688",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-10",
          "mom_unit": "thousand_delta",
          "month": "2025-10",
          "period": "M10",
          "period_name": "October",
          "value": "2980",
          "yoy": "-7.309486780715396578538102644",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "139",
          "mom_unit": "thousand_delta",
          "month": "2025-11",
          "period": "M11",
          "period_name": "November",
          "value": "3119",
          "yoy": "2.262295081967213114754098361",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "106",
          "mom_unit": "thousand_delta",
          "month": "2025-12",
          "period": "M12",
          "period_name": "December",
          "value": "3225",
          "yoy": "4.538087520259319286871961102",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-94",
          "mom_unit": "thousand_delta",
          "month": "2026-01",
          "period": "M01",
          "period_name": "January",
          "value": "3131",
          "yoy": "-2.247892600686856072432094911",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-85",
          "mom_unit": "thousand_delta",
          "month": "2026-02",
          "period": "M02",
          "period_name": "February",
          "value": "3046",
          "yoy": "-3.393593403108150967332699017",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "114",
          "mom_unit": "thousand_delta",
          "month": "2026-03",
          "period": "M03",
          "period_name": "March",
          "value": "3160",
          "yoy": "-8.564814814814814814814814815",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-117",
          "mom_unit": "thousand_delta",
          "month": "2026-04",
          "period": "M04",
          "period_name": "April",
          "value": "3043",
          "yoy": "-3.212468193384223918575063613",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "110",
          "mom_unit": "thousand_delta",
          "month": "2026-05",
          "period": "M05",
          "period_name": "May",
          "value": "3153",
          "yoy": "-4.076665652570733191359902647",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "60",
          "mom_unit": "thousand_delta",
          "month": "2026-06",
          "period": "M06",
          "period_name": "June",
          "value": "3213",
          "yoy": "-1.259987707437000614628149969",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-124",
          "mom_unit": "thousand_delta",
          "month": "2026-07",
          "period": "M07",
          "period_name": "July",
          "value": "3089",
          "yoy": "-1.372924648786717752234993614",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-45",
          "mom_unit": "thousand_delta",
          "month": "2026-08",
          "period": "M08",
          "period_name": "August",
          "value": "3044",
          "yoy": "-1.647819063004846526655896607",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "390",
          "mom_unit": "thousand_delta",
          "month": "2026-09",
          "period": "M09",
          "period_name": "September",
          "value": "3434",
          "yoy": "14.84949832775919732441471572",
          "yoy_unit": "percent"
        },
        {
          "footnote_label": "P: preliminary",
          "footnotes": [
            {
              "code": "P",
              "text": "preliminary"
            }
          ],
          "latest": "true",
          "mom": "-134",
          "mom_unit": "thousand_delta",
          "month": "2026-10",
          "period": "M10",
          "period_name": "October",
          "value": "3300",
          "yoy": "10.73825503355704697986577181",
          "yoy_unit": "percent"
        }
      ],
      "series_id": "JTS000000000000000QUL",
      "timing": "flow",
      "timing_note": "Flow over the month. Quits are voluntary separations, not layoffs.",
      "unit": "thousands of events"
    },
    {
      "change_note": "Month-over-month and year-over-year changes are percentage points.",
      "kind": "rate",
      "name": "Quits rate",
      "observations": [
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": null,
          "mom_unit": null,
          "month": "2024-01",
          "period": "M01",
          "period_name": "January",
          "value": "2.1",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2024-02",
          "period": "M02",
          "period_name": "February",
          "value": "2.2",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2024-03",
          "period": "M03",
          "period_name": "March",
          "value": "2.1",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2024-04",
          "period": "M04",
          "period_name": "April",
          "value": "2.2",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2024-05",
          "period": "M05",
          "period_name": "May",
          "value": "2.1",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2024-06",
          "period": "M06",
          "period_name": "June",
          "value": "2.1",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2024-07",
          "period": "M07",
          "period_name": "July",
          "value": "2.1",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2024-08",
          "period": "M08",
          "period_name": "August",
          "value": "2.1",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2024-09",
          "period": "M09",
          "period_name": "September",
          "value": "2.0",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2024-10",
          "period": "M10",
          "period_name": "October",
          "value": "2.0",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2024-11",
          "period": "M11",
          "period_name": "November",
          "value": "1.9",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2024-12",
          "period": "M12",
          "period_name": "December",
          "value": "1.9",
          "yoy": null,
          "yoy_unit": null
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2025-01",
          "period": "M01",
          "period_name": "January",
          "value": "2.0",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2025-02",
          "period": "M02",
          "period_name": "February",
          "value": "2.0",
          "yoy": "-0.2",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.2",
          "mom_unit": "percentage_point",
          "month": "2025-03",
          "period": "M03",
          "period_name": "March",
          "value": "2.2",
          "yoy": "0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.2",
          "mom_unit": "percentage_point",
          "month": "2025-04",
          "period": "M04",
          "period_name": "April",
          "value": "2.0",
          "yoy": "-0.2",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2025-05",
          "period": "M05",
          "period_name": "May",
          "value": "2.1",
          "yoy": "0.0",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2025-06",
          "period": "M06",
          "period_name": "June",
          "value": "2.1",
          "yoy": "0.0",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2025-07",
          "period": "M07",
          "period_name": "July",
          "value": "2.0",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2025-08",
          "period": "M08",
          "period_name": "August",
          "value": "2.0",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2025-09",
          "period": "M09",
          "period_name": "September",
          "value": "1.9",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2025-10",
          "period": "M10",
          "period_name": "October",
          "value": "1.9",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2025-11",
          "period": "M11",
          "period_name": "November",
          "value": "2.0",
          "yoy": "0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2025-12",
          "period": "M12",
          "period_name": "December",
          "value": "2.0",
          "yoy": "0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2026-01",
          "period": "M01",
          "period_name": "January",
          "value": "2.0",
          "yoy": "0.0",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2026-02",
          "period": "M02",
          "period_name": "February",
          "value": "1.9",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2026-03",
          "period": "M03",
          "period_name": "March",
          "value": "2.0",
          "yoy": "-0.2",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2026-04",
          "period": "M04",
          "period_name": "April",
          "value": "1.9",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.1",
          "mom_unit": "percentage_point",
          "month": "2026-05",
          "period": "M05",
          "period_name": "May",
          "value": "2.0",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2026-06",
          "period": "M06",
          "period_name": "June",
          "value": "2.0",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2026-07",
          "period": "M07",
          "period_name": "July",
          "value": "1.9",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.0",
          "mom_unit": "percentage_point",
          "month": "2026-08",
          "period": "M08",
          "period_name": "August",
          "value": "1.9",
          "yoy": "-0.1",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "none",
          "footnotes": [
            {}
          ],
          "latest": null,
          "mom": "0.3",
          "mom_unit": "percentage_point",
          "month": "2026-09",
          "period": "M09",
          "period_name": "September",
          "value": "2.2",
          "yoy": "0.3",
          "yoy_unit": "percentage_point"
        },
        {
          "footnote_label": "P: preliminary",
          "footnotes": [
            {
              "code": "P",
              "text": "preliminary"
            }
          ],
          "latest": "true",
          "mom": "-0.1",
          "mom_unit": "percentage_point",
          "month": "2026-10",
          "period": "M10",
          "period_name": "October",
          "value": "2.1",
          "yoy": "0.2",
          "yoy_unit": "percentage_point"
        }
      ],
      "series_id": "JTS000000000000000QUR",
      "timing": "flow",
      "timing_note": "Flow rate. Denominator is employment. Quits are not layoffs.",
      "unit": "percent"
    }
  ],
  "stated_next_release": "2027-01-05",
  "stated_release_id": "USDL-26-1744",
  "stated_release_time": "2026-12-01T15:00:00Z",
  "status": "ok"
});
