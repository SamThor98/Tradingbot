import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  alphaDispositionPath,
  classifyAlphaDispositionPayload,
  researchAlphaDispositionHtml,
} from "../../webapp/static/modules/researchAlphaDisposition.js";
import { api } from "../../webapp/static/modules/api.js";
import { state } from "../../webapp/static/modules/state.js";
import { loadAlphaDisposition, mountAlphaDispositionHost } from "../../webapp/static/panels/alphaDisposition.js";

// tests/test_alpha_disposition_evidence.py keeps this file equal to the route response.
const RESPONSE = readFileSync(new URL("../fixtures/alpha_disposition/response.json", import.meta.url), "utf8");
const DESK_SRC = readFileSync(new URL("../../webapp/static/panels/researchDesk.js", import.meta.url), "utf8");
const payload = () => JSON.parse(RESPONSE);

function itemSlice(html, id) {
  return html.split(`data-rad-id="${id}"`)[1].split("</article>")[0];
}

test("every candidate shows its disposition, reason, and cited sources", () => {
  const data = payload();
  const html = researchAlphaDispositionHtml(data);
  for (const item of data.items) {
    const group = html.split(`data-rad-group="${item.disposition}"`)[1].split('data-rad-group="')[0];
    assert.ok(group.includes(`data-rad-id="${item.id}"`), item.id);
    const row = itemSlice(html, item.id);
    assert.ok(row.includes(item.why), item.id);
    for (const id of item.source_ids) assert.ok(row.includes(`<strong>${id}</strong>`), `${item.id} cites ${id}`);
  }
  assert.match(html, /2026-12-29/);
  assert.doesNotMatch(html, /No candidate here is promoted or tradeable/);
  assert.match(html, /PF 1\.20 · worst era 1\.00/);
  assert.doesNotMatch(html, /does not promote anything/);
});

test("changed evidence is flagged on the citing candidate only", () => {
  const html = researchAlphaDispositionHtml(payload());
  assert.match(html, /data-rad-status="partial"/);
  assert.match(html, /Source files changed since this review: ledger/);
  assert.match(itemSlice(html, "synthetic:future"), /Evidence changed since this review: ledger/);
  assert.doesNotMatch(itemSlice(html, "synthetic:rejected"), /Evidence changed since this review/);
});

test("evidence that was not rechecked is flagged, not shown as current", () => {
  const html = researchAlphaDispositionHtml(payload());
  assert.match(html, /1 of 4 source files could not be rechecked on this machine/);
  assert.match(itemSlice(html, "synthetic:blocked"), /Evidence not rechecked since this review: absent/);
  assert.doesNotMatch(itemSlice(html, "synthetic:diagnostic"), /not rechecked since this review/);

  const data = payload();
  data.sources[0].current_state = "unreadable";
  assert.match(researchAlphaDispositionHtml(data), /Could not be read, not rechecked/);
  delete data.unverified_source_ids;
  assert.equal(classifyAlphaDispositionPayload(data).ok, false);
});

test("missing results are not shown as zero and stored precision is kept", () => {
  const html = researchAlphaDispositionHtml(payload());
  assert.doesNotMatch(itemSlice(html, "synthetic:blocked"), /No measured result is stored/);
  assert.match(itemSlice(html, "synthetic:future"), /<dt>Verified<\/dt><dd>—<\/dd>/);
  assert.match(itemSlice(html, "synthetic:rejected"), /title="-0\.0123456">-0\.01235</);
});

test("evidence text is escaped", () => {
  const data = payload();
  data.items[0].why = `<img src=x onerror="alert(1)">`;
  data.items[0].measured = { "<script>": "<script>" };
  const html = researchAlphaDispositionHtml(data);
  assert.doesNotMatch(html, /<img|<script|<b>benchmark/i);
});

test("anything other than a research-only payload fails closed", () => {
  const cases = {
    missing: () => null,
    schema: () => ({ ...payload(), schema_id: "other" }),
    promoted: () => ({ ...payload(), promotion: true }),
    ranked: () => ({ ...payload(), cross_strategy_ranking: [] }),
    count: () => ({ ...payload(), counts: { ...payload().counts, rejected: 7 } }),
    empty: () => ({ ...payload(), items: [] }),
  };
  for (const [name, build] of Object.entries(cases)) {
    assert.equal(classifyAlphaDispositionPayload(build()).ok, false, name);
    const html = researchAlphaDispositionHtml(build());
    assert.match(html, /data-rad-status="unavailable"/, name);
    assert.doesNotMatch(html, /data-rad-id=/, name);
  }
  const closed = { schema_id: "alpha_disposition_evidence_v1", ok: false, reason: "evidence_file_missing" };
  assert.match(researchAlphaDispositionHtml(closed), /The reviewed evidence file is not installed/);
});

test("companion pin failures name the pin, not a code-side hash", () => {
  const cases = {
    evidence_pin_missing: /pin file is not installed/,
    evidence_pin_unreadable: /pin file could not be read/,
    evidence_pin_invalid: /pin file is malformed/,
    evidence_pin_mismatch: /pin does not match the envelope sources/,
  };
  for (const [reason, pattern] of Object.entries(cases)) {
    const html = researchAlphaDispositionHtml({
      schema_id: "alpha_disposition_evidence_v1",
      ok: false,
      reason,
    });
    assert.match(html, /data-rad-status="unavailable"/, reason);
    assert.match(html, pattern, reason);
    assert.doesNotMatch(html, /data-rad-id=/, reason);
  }
});

test("as_of is optional and encoded", () => {
  assert.equal(alphaDispositionPath(), "/api/research-desk/alpha-disposition-evidence");
  assert.equal(alphaDispositionPath("a&b"), "/api/research-desk/alpha-disposition-evidence?as_of=a%26b");
});

/** Just enough DOM for the host: ids inserted as markup become elements. */
function fakeDocument() {
  const elements = new Map();
  const element = (id) => ({
    id,
    innerHTML: "",
    textContent: "",
    listeners: {},
    addEventListener(type, fn) {
      this.listeners[type] = fn;
    },
    insertAdjacentHTML(_where, html) {
      this.innerHTML += html;
      for (const [, found] of html.matchAll(/\sid="([^"]+)"/g)) elements.set(found, element(found));
    },
    setAttribute() {},
  });
  elements.set("researchFoundationsSection", element("researchFoundationsSection"));
  return {
    getElementById: (id) => elements.get(id) || null,
    querySelector: () => null,
    createElement: () => element(""),
    head: { appendChild() {} },
  };
}

async function withHost(getStub, run) {
  const saved = { document: globalThis.document, get: api.get, config: state.publicConfig };
  globalThis.document = fakeDocument();
  api.get = getStub;
  try {
    await run((id) => globalThis.document.getElementById(id));
  } finally {
    globalThis.document = saved.document;
    api.get = saved.get;
    state.publicConfig = saved.config;
  }
}

test("mounting is idempotent and loads only on click", async () => {
  const calls = [];
  const get = async (path) => {
    calls.push(path);
    return { ok: true, data: payload() };
  };
  await withHost(get, async (el) => {
    mountAlphaDispositionHost();
    mountAlphaDispositionHost();
    const markup = el("researchFoundationsSection").innerHTML;
    assert.equal(markup.split('id="researchAlphaDispositionHost"').length, 2);
    assert.deepEqual(calls, []);
    el("researchAlphaDispositionLoad").listeners.click();
    await new Promise((resolve) => setImmediate(resolve));
    assert.deepEqual(calls, ["/api/research-desk/alpha-disposition-evidence"]);
    assert.match(el("researchAlphaDispositionBody").innerHTML, /data-rad-id="synthetic:rejected"/);
  });
});

test("the host is not mounted for SaaS tenants", async () => {
  await withHost(async () => assert.fail("no request expected"), async (el) => {
    state.publicConfig = { saas_mode: true };
    mountAlphaDispositionHost();
    assert.equal(el("researchAlphaDispositionHost"), null);
  });
});

test("a failed reload clears earlier rows", async () => {
  const replies = [
    { ok: true, data: payload() },
    { ok: false, status: 500, error: "Synthetic failure." },
    { ok: false, status: 404 },
  ];
  await withHost(async () => replies.shift(), async (el) => {
    mountAlphaDispositionHost();
    assert.ok(await loadAlphaDisposition());
    assert.equal(await loadAlphaDisposition(), null);
    const body = el("researchAlphaDispositionBody");
    assert.match(body.innerHTML, /Synthetic failure\./);
    assert.doesNotMatch(body.innerHTML, /data-rad-id=/);
    await loadAlphaDisposition();
    assert.doesNotMatch(body.innerHTML, /does not serve candidate dispositions/);
  });
});

test("a slow earlier response cannot replace a newer one", async () => {
  const pending = [];
  await withHost(() => new Promise((resolve) => pending.push(resolve)), async (el) => {
    mountAlphaDispositionHost();
    const first = loadAlphaDisposition();
    const second = loadAlphaDisposition();
    pending[1]({ ok: true, data: payload() });
    await second;
    pending[0]({ ok: false, status: 500, error: "Late failure." });
    assert.equal(await first, null);
    assert.doesNotMatch(el("researchAlphaDispositionBody").innerHTML, /Late failure/);
  });
});

test("Foundations mounts the host", () => {
  const refresh = DESK_SRC.split("export async function refreshFoundationsDesk")[1].split("function captureSourceCoverageFocus")[0];
  assert.match(refresh, /mountAlphaDispositionHost\(\);/);
});
