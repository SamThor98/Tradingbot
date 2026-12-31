/**
 * Panels mounted beside the Research Desk must carry the desk cutoff, and must
 * not keep evidence that was loaded under a later one. Offline.
 */

import assert from "node:assert/strict";
import test from "node:test";

const { api } = await import("../../webapp/static/modules/api.js");
const { loadAlphaDisposition, mountAlphaDispositionHost } = await import("../../webapp/static/panels/alphaDisposition.js");
const { loadCalendar, loadCompanyView } = await import("../../webapp/static/panels/researchCompanyEvidence.js");
const { mountAlphaDigest, mountWeeklyStage } = await import("../../webapp/static/panels/researchStageDigest.js");

const EARLY = "2026-11-20";
const cutoffOf = (path) => new URL(path, "https://x.test").searchParams.get("as_of");
const settle = () => new Promise((resolve) => setImmediate(resolve));

function installPage() {
  const nodes = new Map();
  const el = (id) => {
    if (!nodes.has(id)) nodes.set(id, node());
    return nodes.get(id);
  };
  function node() {
    return {
      innerHTML: "",
      value: "",
      dataset: {},
      listeners: {},
      setAttribute() {},
      removeAttribute() {},
      addEventListener(type, fn) {
        this.listeners[type] = fn;
      },
      insertAdjacentHTML(_position, html) {
        this.innerHTML += html;
      },
      querySelector(selector) {
        const id = /^#([\w-]+)$/.exec(selector)?.[1];
        return id && (nodes.has(id) || this.innerHTML.includes(`id="${id}"`)) ? el(id) : null;
      },
      querySelectorAll: () => [],
      appendChild() {},
    };
  }
  const location = { href: "https://127.0.0.1:8182/" };
  const paths = [];
  globalThis.window = { location, addEventListener() {} };
  globalThis.document = {
    getElementById: el,
    querySelector: () => null,
    querySelectorAll: () => [],
    createElement: node,
    head: node(),
  };
  const page = {
    el,
    paths,
    reply: () => ({ ok: false, error: "stubbed" }),
    select(asOf) {
      location.href = `https://127.0.0.1:8182/${asOf ? `?as_of=${asOf}` : ""}`;
    },
  };
  api.get = async (path) => {
    paths.push(path);
    return page.reply(path);
  };
  return page;
}

test("the earnings calendar and company views request the desk cutoff", async () => {
  const page = installPage();
  page.reply = () => ({ ok: true, data: { status: "ok", as_of: "2026-12-30", rows: [], caveats: [] } });
  await loadCalendar();
  await loadCalendar();
  assert.deepEqual(page.paths.map(cutoffOf), [null], "a loaded calendar is not read twice");
  page.select(EARLY);
  await loadCalendar();
  assert.equal(cutoffOf(page.paths.at(-1)), EARLY, "a new cutoff rereads the calendar");
  page.el("researchSecCompanyTicker").value = "MSFT";
  await loadCompanyView();
  assert.equal(cutoffOf(page.paths.at(-1)), EARLY);
  assert.match(page.paths.at(-1), /ticker=MSFT/);
});

test("a calendar reply for the previous cutoff is dropped", async () => {
  const page = installPage();
  const pending = [];
  page.reply = () => new Promise((resolve) => pending.push(resolve));
  page.select("2026-12-28");
  const first = loadCalendar();
  page.select("2026-11-02");
  const second = loadCalendar();
  pending[1]({ ok: false, error: "EARLY-CUTOFF" });
  await second;
  pending[0]({ ok: false, error: "LATER-CUTOFF" });
  await first;
  assert.match(page.el("researchSecCalendarBody").innerHTML, /EARLY-CUTOFF/);
  assert.doesNotMatch(page.el("researchSecCalendarBody").innerHTML, /LATER-CUTOFF/);
});

test("alpha dispositions request the desk cutoff and clear when it changes", async () => {
  const page = installPage();
  mountAlphaDispositionHost();
  await loadAlphaDisposition();
  page.el("researchAlphaDispositionBody").innerHTML = "LATER-ROW";
  page.select(EARLY);
  mountAlphaDispositionHost();
  assert.doesNotMatch(page.el("researchAlphaDispositionBody").innerHTML, /LATER-ROW/);
  await loadAlphaDisposition();
  assert.deepEqual(page.paths.map(cutoffOf), [null, EARLY]);
});

test("the weekly stage never reads past the desk cutoff and rereads when it changes", async () => {
  const page = installPage();
  const body = page.el("researchFollowingBody");
  await mountWeeklyStage(body);
  await mountWeeklyStage(body, { deskCutoff: EARLY });
  await settle();
  assert.deepEqual(page.paths.map(cutoffOf), [null, EARLY]);
});

test("the alpha digest requests the desk cutoff and withholds a later seal", async () => {
  const page = installPage();
  const body = page.el("researchEdgeBody");
  page.reply = () => ({
    ok: true,
    data: { schema_id: "research_alpha_digest_v1", as_of: "2026-12-30", headline: "LATER-DIGEST", sections: {} },
  });
  page.select(EARLY);
  await mountAlphaDigest(body, { deskCutoff: EARLY });
  assert.equal(cutoffOf(page.paths.at(-1)), EARLY);
  assert.match(page.el("researchAlphaDigestHost").innerHTML, /Withheld/);
  assert.doesNotMatch(page.el("researchAlphaDigestHost").innerHTML, /LATER-DIGEST/);
});
