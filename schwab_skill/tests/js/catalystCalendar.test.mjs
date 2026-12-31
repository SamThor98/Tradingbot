import test from "node:test";
import assert from "node:assert/strict";

import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import {
  CALENDAR_HEADER,
  catalystCalendarHtml,
  catalystCalendarView,
  catalystTierBadgeHtml,
  escapeHtml,
  pillar4BadgeHtml,
  pillar4LabelFromEnvelope,
} from "../../webapp/static/modules/catalystCalendar.js";

const MODULE_SOURCE = readFileSync(
  join(dirname(fileURLToPath(import.meta.url)), "../../webapp/static/modules/catalystCalendar.js"),
  "utf8",
);

test("ready calendar renders tier badges, dates, and provenance", () => {
  const view = catalystCalendarView({
    ok: true,
    data: {
      as_of: "2026-12-31T16:00:00Z",
      cache_hit: true,
      dropped_low_tier_count: 2,
      pillar_4_label: "Desk Pillar Four",
      pillar_labels: { pillar_4: "Desk Pillar Four" },
      sources: [{ source: "sec_edgar", status: "ok", event_count: 1, as_of: "2026-12-31T16:00:00Z" }],
      events: [
        {
          ticker: "KLIC",
          event_date: "2027-02-10",
          days_until: 41,
          tier: 1,
          catalyst_tier_label: "T1 Binary",
          title: "Phase 3 readout",
          universe_sources: ["bench", "scanner"],
          source: "sec_edgar",
          source_url: "https://www.sec.gov/Archives/edgar/data/56978/000005697826000010/klic-p3.htm",
          as_of: "2026-12-31T16:00:00Z",
        },
        {
          ticker: "PLAB",
          event_date: "2027-01-15",
          days_until: 15,
          tier: 2,
          catalyst_tier_label: "T2 Major",
          title: "Earnings",
          universe_sources: ["bench"],
          source: "ir",
          source_url: "https://example.com/plab-ir",
          as_of: "2026-12-31T16:00:00Z",
        },
      ],
    },
  });
  assert.equal(view.state, "ready");
  const html = catalystCalendarHtml(view);
  assert.match(html, /Tier 1 &amp; 2 only · \$0 public sources · Read-only/);
  assert.equal(CALENDAR_HEADER, "Tier 1 & 2 only · $0 public sources · Read-only");
  assert.match(html, /catalyst-pillar4-badge/);
  assert.match(html, /Desk Pillar Four/);
  assert.equal(view.pillar4Label, "Desk Pillar Four");
  assert.match(html, /catalyst-tier-badge catalyst-tier-1/);
  assert.match(html, /T1 Binary/);
  assert.match(html, /catalyst-tier-badge catalyst-tier-2/);
  assert.match(html, /T2 Major/);
  assert.match(html, /2027-02-10/);
  assert.match(html, /41d/);
  assert.match(html, /KLIC/);
  assert.match(html, /bench/);
  assert.match(html, /sec_edgar/);
  assert.match(html, /as of 2026-12-31T16:00:00Z/);
  assert.match(catalystTierBadgeHtml({ tier: 1 }), /T1 Binary/);
});

test("empty calendar is an empty state", () => {
  const view = catalystCalendarView({ ok: true, data: { events: [], dropped_low_tier_count: 0 } });
  assert.equal(view.state, "empty");
  const html = catalystCalendarHtml(view);
  assert.match(html, /No Tier 1 or Tier 2 upcoming catalysts/);
  assert.doesNotMatch(html, /<table/);
});

test("error calendar does not invent events", () => {
  const view = catalystCalendarView({ ok: false, error: "catalyst_calendar failed." });
  assert.equal(view.state, "error");
  const html = catalystCalendarHtml(view);
  assert.match(html, /catalyst_calendar failed/);
  assert.doesNotMatch(html, /KLIC|PLAB/);
});

test("renderer escapes untrusted event fields", () => {
  const view = catalystCalendarView({
    ok: true,
    data: {
      events: [
        {
          ticker: "PLAB",
          event_date: "2027-01-15",
          days_until: 15,
          tier: 2,
          title: `<script>alert(1)</script>`,
          universe_sources: [`<img src=x onerror=alert(1)>`],
          source: `sec"><script>`,
          source_url: "javascript:alert(1)",
          as_of: `<b>now</b>`,
        },
      ],
    },
  });
  const html = catalystCalendarHtml(view);
  assert.match(html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
  assert.doesNotMatch(html, /<script>alert\(1\)<\/script>/);
  assert.doesNotMatch(html, /<img src=x/);
  assert.doesNotMatch(html, /javascript:alert/);
  assert.equal(escapeHtml(`<x y="z">`), "&lt;x y=&quot;z&quot;&gt;");
});

test("pillar 4 badge uses the config-driven API label and stays XSS-safe", () => {
  const envelope = {
    ok: true,
    data: {
      events: [],
      pillar_4_label: `Inflect <script>alert(1)</script>`,
      pillar_labels: { pillar_4: `Inflect <script>alert(1)</script>` },
    },
  };
  assert.equal(pillar4LabelFromEnvelope(envelope), `Inflect <script>alert(1)</script>`);
  const view = catalystCalendarView(envelope);
  const html = catalystCalendarHtml(view);
  assert.match(html, /catalyst-pillar4-badge/);
  assert.match(html, /Inflect &lt;script&gt;alert\(1\)&lt;\/script&gt;/);
  assert.doesNotMatch(html, /<script>alert\(1\)<\/script>/);
  assert.equal(pillar4BadgeHtml(""), "");
  assert.doesNotMatch(MODULE_SOURCE, /Quality growth/);
  assert.doesNotMatch(MODULE_SOURCE, /Business about to inflect/);
});
