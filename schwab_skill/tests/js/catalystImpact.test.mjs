import test from "node:test";
import assert from "node:assert/strict";

import {
  IMPACT_HEADER,
  catalystImpactHtml,
  catalystImpactView,
  citationHtml,
  escapeHtml,
  materialityBadgeHtml,
} from "../../webapp/static/modules/catalystImpact.js";

test("ready impact renders materiality badges, TTM math, and config-driven pillar label", () => {
  const view = catalystImpactView({
    ok: true,
    data: {
      as_of: "2026-12-31T16:00:00Z",
      pillar_4_label: "Inflection watch",
      summary: { measured: 1, unmeasured: 0, pillar4_inflection: 1 },
      caveats: ["Display and research only."],
      items: [
        {
          ticker: "PLAB",
          event_date: "2027-01-15",
          tier: 2,
          short_label: "T2 Major",
          title: "Major contract award",
          impact_basis: "contract_vs_ttm",
          estimated_annual_revenue_impact_usd: 12000000,
          ttm_revenue_usd: 100000000,
          pct_of_ttm_revenue: 12,
          materiality_band: "material",
          pillar4_trajectory_inflection: true,
          allows_shrinking_revenue_exception: false,
          pillar_4_label: "Inflection watch",
          confidence: "high",
          citations: [
            {
              source_type: "sec_filing",
              form_type: "8-K",
              filing_date: "2026-12-20",
              accession_number: "0000810136-26-000099",
              url: "https://www.sec.gov/Archives/edgar/data/810136/000081013626000099/plab-8k.htm",
              excerpt: "contract valued at $12 million",
              as_of: "2026-12-31T16:00:00Z",
            },
          ],
        },
      ],
    },
  });
  assert.equal(view.state, "ready");
  const html = catalystImpactHtml(view);
  assert.match(html, /Tier 1 &amp; 2 only · \$0 local filings · Read-only/);
  assert.equal(IMPACT_HEADER, "Tier 1 & 2 only · $0 local filings · Read-only");
  assert.match(html, /catalyst-impact-materiality catalyst-impact-material/);
  assert.match(html, /data-materiality="material"/);
  assert.match(html, /Inflection watch/);
  assert.match(html, /12.0% of TTM revenue/);
  assert.match(html, /PLAB/);
  assert.match(html, /Filing citations/);
  assert.match(materialityBadgeHtml({ materiality_band: "transformative" }), /transformative/);
});

test("canonical pillar label from the API is what the panel renders", () => {
  const view = catalystImpactView({
    ok: true,
    data: { items: [], pillar_4_label: "Canonical inflection label" },
  });
  const html = catalystImpactHtml(view);
  assert.match(html, /Canonical inflection label/);
  assert.match(html, /catalyst-impact-pillar-label/);
});

test("unmeasured and empty states do not invent figures", () => {
  const empty = catalystImpactView({ ok: true, data: { items: [], pillar_4_label: "Inflection watch" } });
  assert.equal(empty.state, "empty");
  const emptyHtml = catalystImpactHtml(empty);
  assert.match(emptyHtml, /No Tier 1 or Tier 2 catalyst impact rows/);
  assert.doesNotMatch(emptyHtml, /\$12/);

  const view = catalystImpactView({
    ok: true,
    data: {
      pillar_4_label: "Inflection watch",
      items: [
        {
          ticker: "KLIC",
          tier: 1,
          title: "Phase 3 readout",
          event_date: "2027-02-10",
          impact_basis: "unmeasured",
          estimated_annual_revenue_impact_usd: null,
          estimated_tam_usd: null,
          pct_of_ttm_revenue: null,
          materiality_band: "unmeasured",
          confidence: "unmeasured",
          citations: [],
        },
      ],
    },
  });
  const html = catalystImpactHtml(view);
  assert.match(html, /unmeasured/);
  assert.match(html, /catalyst-impact-unmeasured/);
  assert.doesNotMatch(html, /\$2\.4B/);
});

test("citation URL safety rejects javascript links", () => {
  const html = citationHtml({
    source_type: "sec_filing",
    form_type: "8-K",
    url: "javascript:alert(1)",
    excerpt: "safe excerpt",
  });
  assert.doesNotMatch(html, /javascript:alert/);
  assert.doesNotMatch(html, /<a /);
  const safe = citationHtml({
    source_type: "sec_filing",
    form_type: "8-K",
    url: "https://www.sec.gov/Archives/edgar/data/1/x.htm",
    excerpt: "ok",
  });
  assert.match(safe, /https:\/\/www.sec.gov/);
});

test("renderer escapes untrusted impact fields", () => {
  const view = catalystImpactView({
    ok: true,
    data: {
      pillar_4_label: `<img src=x onerror=alert(1)>`,
      items: [
        {
          ticker: "PLAB",
          tier: 2,
          title: `<script>alert(1)</script>`,
          event_date: "2027-01-15",
          impact_basis: "contract_vs_ttm",
          estimated_annual_revenue_impact_usd: 1,
          pct_of_ttm_revenue: 1,
          materiality_band: "minor",
          citations: [
            {
              source_type: `sec"><script>`,
              form_type: "8-K",
              url: "javascript:alert(1)",
              excerpt: `<b>xss</b>`,
            },
          ],
        },
      ],
    },
  });
  const html = catalystImpactHtml(view);
  assert.match(html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
  assert.doesNotMatch(html, /<script>alert\(1\)<\/script>/);
  assert.doesNotMatch(html, /<img src=x/);
  assert.doesNotMatch(html, /javascript:alert/);
  assert.equal(escapeHtml(`<x y="z">`), "&lt;x y=&quot;z&quot;&gt;");
});
