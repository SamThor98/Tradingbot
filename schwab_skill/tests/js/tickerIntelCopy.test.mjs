import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../webapp/static/proto/terminal");
const tickerSrc = fs.readFileSync(path.join(ROOT, "ticker.js"), "utf8");
const intelSrc = fs.readFileSync(path.join(ROOT, "intel.js"), "utf8");
const tickerCss = fs.readFileSync(path.join(ROOT, "ticker.css"), "utf8");
const intelCss = fs.readFileSync(path.join(ROOT, "intel.css"), "utf8");

function loadTickerCopy() {
  const start = tickerSrc.indexOf("function humanize(");
  const end = tickerSrc.indexOf("function shortZoneLabel(");
  assert.ok(start >= 0 && end > start);
  const pillarInfo = (row, k) => row?.pillars?.[k] || { evidence: [] };
  return new Function("pillarInfo", `${tickerSrc.slice(start, end)}; return { compactEvidence, evidenceItems, shortCatalystLabel };`)(pillarInfo);
}

function loadIntelCopy() {
  const start = intelSrc.indexOf("function isBlank(");
  const end = intelSrc.indexOf("function safeHttpUrl(");
  assert.ok(start >= 0 && end > start);
  return new Function(`${intelSrc.slice(start, end)}; return { shortHeadline, stripNewsSource, detailChip };`)();
}

test("ticker catalyst labels stay short", () => {
  const { shortCatalystLabel } = loadTickerCopy();
  assert.equal(shortCatalystLabel("Libervant full-approval eligibility, ages 12+ (VALTOCO orphan exclusivity expires)"), "Libervant eligibility");
  assert.equal(shortCatalystLabel("ET-105 PDUFA (adult refractory GERD)"), "ET-105 PDUFA");
  assert.equal(shortCatalystLabel("Libervant PDUFA, ages 6-11 label expansion"), "Libervant PDUFA");
});

test("ticker P1 and P3 evidence keep numbers in short labels", () => {
  const { compactEvidence, evidenceItems } = loadTickerCopy();
  assert.equal(compactEvidence("Last: $53.98 broken 2026-11-06 on 2.4x volume, held"), "Last break $53.98 · 2026-11-06 · 2.4x");
  assert.equal(compactEvidence("heavy up volume 4/5, key levels eaten 5/5, stock personality 1/5"), "Up vol 4/5 · Levels 5/5 · Personality 1/5");
  assert.equal(
    compactEvidence("Scheduled eligibility: Libervant full-approval eligibility, ages 12+ (VALTOCO orphan exclusivity expires) on 2027-01-10 (T-9d, Tier 1)"),
    "Libervant eligibility · 2027-01-10",
  );
  assert.equal(
    compactEvidence("Scheduled PDUFA: ET-105 PDUFA (adult refractory GERD) on 2027-01-18 (T-17d, Tier 1)"),
    "ET-105 PDUFA · 2027-01-18",
  );
  const items = evidenceItems({
    pillars: {
      p3_catalyst: {
        evidence: [
          "Scheduled eligibility: Libervant full-approval eligibility, ages 12+ (VALTOCO orphan exclusivity expires) on 2027-01-10 (T-9d, Tier 1)",
          "Scheduled PDUFA: ET-105 PDUFA (adult refractory GERD) on 2027-01-18 (T-17d, Tier 1)",
          "Tier 1: ET-105 PDUFA Jan 18, 2027; Libervant ages 6-11 PDUFA Mar 29, 2027",
          "Catalyst tier: T1 Binary",
        ],
      },
    },
  }, "p3_catalyst");
  assert.deepEqual(items, ["Libervant eligibility · 2027-01-10", "ET-105 PDUFA · 2027-01-18"]);
});

test("ticker header keeps the date and leaves stop/buy on the level cards", () => {
  assert.match(tickerSrc, /\$\("heroDeltas"\)\.textContent = row\.lastDate \? dateText\(row\.lastDate\) : "";/);
  assert.doesNotMatch(tickerSrc, /deltaBits\.push\("Stop "/);
  assert.doesNotMatch(tickerSrc, /deltaBits\.push\("Buy "/);
  assert.match(tickerSrc, /shortCatalystLabel\(ev\.event/);
  assert.match(tickerCss, /#tickerTimeline \.tl-node/);
  assert.match(tickerCss, /white-space: nowrap/);
});

test("intel rows shorten filing headlines and strip news sources", () => {
  const { shortHeadline, stripNewsSource, detailChip } = loadIntelCopy();
  assert.equal(
    shortHeadline("Item 9A auditor ICFR opinion and related report dates rolled forward one year; Deloitte still concludes controls are effective"),
    "Item 9A auditor ICFR opinion and",
  );
  assert.equal(stripNewsSource("Fed holds rates steady - Reuters", "Reuters"), "Fed holds rates steady");
  assert.equal(detailChip({ chip: "$1.2M", headline: "Buyback", badge: "8-K" }), "$1.2M");
  assert.equal(detailChip({ chip: "Buyback", headline: "Buyback announced", headlineFull: "Buyback announced", badge: "8-K" }), "");
  assert.equal(detailChip({ chip: "T1", headline: "ET-105 PDUFA", badge: "Catalyst" }), "T1");
  assert.equal(detailChip({ chip: "Tariffs and trade", headline: "Fed holds rates", stream: "news", badge: "News" }), "");
});

test("ticker P3 seed summary keeps the catalyst date", () => {
  const { compactEvidence } = loadTickerCopy();
  assert.equal(
    compactEvidence("Tier 1: ET-105 PDUFA Jan 18, 2027; Libervant ages 6-11 PDUFA Mar 29, 2027"),
    "ET-105 PDUFA · Jan 18, 2027",
  );
});

test("intel preview drops repeated labels and source-only row copy", () => {
  assert.doesNotMatch(intelSrc, /previewStat\("Stream"/);
  assert.doesNotMatch(intelSrc, /previewStat\("When"/);
  assert.doesNotMatch(intelSrc, /previewStat\("Materiality"/);
  assert.doesNotMatch(intelSrc, /previewStat\("Direction"/);
  assert.match(intelSrc, /stripNewsSource/);
  assert.match(intelSrc, /headlineFull/);
  assert.match(intelCss, /white-space: nowrap/);
  assert.doesNotMatch(intelSrc, /No rows/);
});
