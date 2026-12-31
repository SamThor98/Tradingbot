/**
 * Unit tests for webapp/static/modules/fetchCache.js.
 *
 * Uses Node's built-in fetch/Response plus a stubbed global fetch so the
 * suite stays offline and does not touch a live dashboard.
 */
import test from "node:test";
import assert from "node:assert/strict";

import {
  cachedFetch,
  configureFetchCache,
  invalidateFetchCache,
  observeLazyPanel,
  resetFetchCache,
} from "../../webapp/static/modules/fetchCache.js";

let fetchCalls = [];
let fetchImpl = defaultFetch;

async function defaultFetch(url, options = {}) {
  fetchCalls.push({ url: String(url), method: String(options.method || "GET").toUpperCase() });
  const seq = fetchCalls.length;
  return new Response(JSON.stringify({ ok: true, url: String(url), seq }), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

test.beforeEach(() => {
  fetchCalls = [];
  fetchImpl = defaultFetch;
  resetFetchCache();
  configureFetchCache({ ttlMs: 1500, swrMs: 8000 });
  globalThis.fetch = (...args) => fetchImpl(...args);
});

test("concurrent identical GETs share one network request", async () => {
  const [a, b, c] = await Promise.all([
    cachedFetch("/api/status"),
    cachedFetch("/api/status"),
    cachedFetch("/api/status"),
  ]);
  assert.equal(fetchCalls.length, 1);
  assert.equal(a.status, 200);
  assert.deepEqual(await a.json(), await b.json());
  assert.equal((await c.json()).url, "/api/status");
});

test("fresh TTL hits do not refetch", async () => {
  const first = await cachedFetch("/api/health");
  const second = await cachedFetch("/api/health");
  assert.equal(fetchCalls.length, 1);
  assert.equal((await first.json()).seq, 1);
  assert.equal((await second.json()).seq, 1);
});

test("invalidateFetchCache(prefix) forces the next GET to refetch", async () => {
  await cachedFetch("/api/status");
  await cachedFetch("/api/os/home");
  invalidateFetchCache("/api/status");
  await cachedFetch("/api/status");
  await cachedFetch("/api/os/home");
  assert.equal(fetchCalls.filter((c) => c.url === "/api/status").length, 2);
  assert.equal(fetchCalls.filter((c) => c.url === "/api/os/home").length, 1);
});

test("stale-while-revalidate returns the cached body and refreshes in the background", async () => {
  configureFetchCache({ ttlMs: 40, swrMs: 1000 });
  const first = await cachedFetch("/api/health");
  assert.equal((await first.json()).seq, 1);
  await new Promise((resolve) => setTimeout(resolve, 60));
  const stale = await cachedFetch("/api/health");
  assert.equal((await stale.json()).seq, 1);
  await new Promise((resolve) => setTimeout(resolve, 30));
  const refreshed = await cachedFetch("/api/health");
  assert.equal(fetchCalls.length, 2);
  assert.equal((await refreshed.json()).seq, 2);
});

test("POSTs are never cached or deduplicated", async () => {
  await Promise.all([
    cachedFetch("/api/scan", { method: "POST", body: "{}" }),
    cachedFetch("/api/scan", { method: "POST", body: "{}" }),
  ]);
  assert.equal(fetchCalls.filter((c) => c.method === "POST").length, 2);
});

test("observeLazyPanel loads once when the element intersects", async () => {
  let loads = 0;
  const observers = [];
  class FakeObserver {
    constructor(callback) {
      this.callback = callback;
      observers.push(this);
    }
    observe() {}
    disconnect() {
      this.disconnected = true;
    }
  }
  const handle = observeLazyPanel(
    { id: "panel" },
    () => {
      loads += 1;
    },
    { IntersectionObserver: FakeObserver },
  );
  assert.equal(loads, 0);
  observers[0].callback([{ isIntersecting: false }]);
  assert.equal(loads, 0);
  observers[0].callback([{ isIntersecting: true }]);
  observers[0].callback([{ isIntersecting: true }]);
  assert.equal(loads, 1);
  handle.disconnect();
});

test("observeLazyPanel falls back to an immediate load without IntersectionObserver", async () => {
  let loads = 0;
  observeLazyPanel({ id: "panel" }, () => {
    loads += 1;
  }, { IntersectionObserver: null });
  assert.equal(loads, 1);
});
