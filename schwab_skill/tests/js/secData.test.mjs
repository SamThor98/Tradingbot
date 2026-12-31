import test from "node:test";
import assert from "node:assert/strict";

import { noDataMessage, secDataHtml, stampLine } from "../../webapp/static/modules/secData.js";

test("sec data renderer shows no data yet and escaped names", () => {
  assert.equal(noDataMessage({ status: "no_data_yet" }), "No data yet");
  const html = secDataHtml({
    profile: { status: "ok", name: "ACME <script>", symbol: "ACME", sic: "3674", source: "sec_edgar_submissions", accepted_at: "2026-03-20T16:05:00Z" },
    fundamentals: { status: "no_data_yet", message: "No data yet" },
    insiders: { status: "no_data_yet", message: "No data yet" },
    institutions: { status: "no_data_yet", message: "No data yet" },
    clusters: { status: "no_data_yet", items: [] },
  });
  assert.match(html, /No data yet/);
  assert.match(html, /ACME &lt;script&gt;/);
  assert.doesNotMatch(html, /<script>/);
  assert.match(stampLine({ source: "sec_edgar_form4", accepted_at: "2026-03-10T16:01:00Z" }), /accepted 2026-03-10/);
});
