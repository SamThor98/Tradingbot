import test from "node:test";
import assert from "node:assert/strict";
import { guideHtml } from "../../webapp/static/modules/researchDesk.js";

test("Edge guide links only to the explicit existing alias", () => {
  const actual = guideHtml({ steps: [null, {id: "edge", title: "Edge", body: "UNMEASURED is not a pass", href: "/?screen=research&section=edge"}] });
  assert.match(actual, /href="\/\?screen=research&amp;section=edge"/);
  assert.match(actual, /UNMEASURED is not a pass/);
  const malicious = guideHtml({ steps: [{id: "edge", title: "<img>", body: "<script>", href: "javascript:alert(1)"}, {id:"company",title:"Company",body:"Stored", href:"https://external.example"}] });
  assert.doesNotMatch(malicious, /<img>|<script>|href=/);
  assert.match(malicious, /&lt;img&gt;/);
});
