/**
 * Client-side GET cache for dashboard panels.
 *
 * Concurrent identical GETs share one network request. Successful responses
 * stay fresh for a short TTL, then stale-while-revalidate until the SWR
 * window ends. Mutations and manual refresh call invalidateFetchCache(prefix).
 * observeLazyPanel loads a panel when it enters the viewport, with an
 * immediate fallback when IntersectionObserver is unavailable.
 */

const DEFAULT_TTL_MS = 1500;
const DEFAULT_SWR_MS = 8000;

const inflightGets = new Map();
const responseCache = new Map();
const keyEpoch = new Map();

let ttlMs = DEFAULT_TTL_MS;
let swrMs = DEFAULT_SWR_MS;

function nowMs() {
  return Date.now();
}

function methodOf(options = {}) {
  return String(options.method || "GET").toUpperCase();
}

function headerEntries(headers) {
  if (!headers) return [];
  const entries = [];
  const push = (name, value) => {
    const key = String(name || "").toLowerCase();
    if (!key || key === "x-request-id") return;
    entries.push([key, String(value)]);
  };
  if (typeof headers.forEach === "function") {
    headers.forEach((value, name) => push(name, value));
  } else {
    Object.entries(headers).forEach(([name, value]) => push(name, value));
  }
  entries.sort((a, b) => a[0].localeCompare(b[0]));
  return entries;
}

function cacheKey(url, options = {}) {
  const method = methodOf(options);
  let extra = "";
  try {
    extra = JSON.stringify({
      headers: headerEntries(options.headers),
      credentials: options.credentials || "same-origin",
    });
  } catch {
    extra = "";
  }
  return `${method} ${String(url)} ${extra}`;
}

function epochOf(key) {
  return keyEpoch.get(key) || 0;
}

function bumpEpoch(key) {
  keyEpoch.set(key, epochOf(key) + 1);
}

function snapshotFromResponse(response, bodyText) {
  const headers = [];
  if (response.headers && typeof response.headers.forEach === "function") {
    response.headers.forEach((value, name) => {
      headers.push([name, value]);
    });
  }
  return {
    status: response.status,
    statusText: response.statusText || "",
    headers,
    bodyText,
    ok: Boolean(response.ok),
  };
}

function reviveResponse(snapshot) {
  return new Response(snapshot.bodyText, {
    status: snapshot.status,
    statusText: snapshot.statusText,
    headers: snapshot.headers,
  });
}

function readCache(key) {
  const entry = responseCache.get(key);
  if (!entry) return null;
  const now = nowMs();
  if (now >= entry.staleUntil) {
    responseCache.delete(key);
    return null;
  }
  return entry;
}

async function networkGet(url, options) {
  const fetchImpl = typeof options.fetchImpl === "function" ? options.fetchImpl : globalThis.fetch;
  const fetchOptions = { ...options };
  delete fetchOptions.fetchImpl;
  delete fetchOptions.ttlMs;
  delete fetchOptions.swrMs;
  delete fetchOptions.cache;
  const response = await fetchImpl(url, {
    credentials: "same-origin",
    ...fetchOptions,
    method: "GET",
  });
  const bodyText = await response.text();
  return snapshotFromResponse(response, bodyText);
}

function storeSnapshot(key, snapshot, options = {}) {
  if (!snapshot.ok) return;
  const ttl = Number(options.ttlMs ?? ttlMs);
  const swr = Number(options.swrMs ?? swrMs);
  const freshFor = Number.isFinite(ttl) && ttl >= 0 ? ttl : DEFAULT_TTL_MS;
  const staleFor = Number.isFinite(swr) && swr >= 0 ? swr : DEFAULT_SWR_MS;
  const stamped = nowMs();
  responseCache.set(key, {
    snapshot,
    freshUntil: stamped + freshFor,
    staleUntil: stamped + freshFor + staleFor,
  });
}

function refresh(key, url, options) {
  const existing = inflightGets.get(key);
  if (existing) return existing;
  const epoch = epochOf(key);
  const pending = networkGet(url, options)
    .then((snapshot) => {
      if (epochOf(key) === epoch) storeSnapshot(key, snapshot, options);
      return snapshot;
    })
    .finally(() => {
      if (inflightGets.get(key) === pending) inflightGets.delete(key);
    });
  inflightGets.set(key, pending);
  return pending;
}

export function configureFetchCache({ ttlMs: nextTtl, swrMs: nextSwr } = {}) {
  if (nextTtl != null && Number.isFinite(Number(nextTtl)) && Number(nextTtl) >= 0) {
    ttlMs = Number(nextTtl);
  }
  if (nextSwr != null && Number.isFinite(Number(nextSwr)) && Number(nextSwr) >= 0) {
    swrMs = Number(nextSwr);
  }
  return { ttlMs, swrMs };
}

export function resetFetchCache() {
  inflightGets.clear();
  responseCache.clear();
  keyEpoch.clear();
  ttlMs = DEFAULT_TTL_MS;
  swrMs = DEFAULT_SWR_MS;
}

export function invalidateFetchCache(prefix = "") {
  const needle = String(prefix || "");
  const keys = new Set([...responseCache.keys(), ...inflightGets.keys(), ...keyEpoch.keys()]);
  for (const key of keys) {
    if (needle && !key.includes(needle)) continue;
    bumpEpoch(key);
    responseCache.delete(key);
    inflightGets.delete(key);
  }
}

export async function cachedFetch(url, options = {}) {
  const method = methodOf(options);
  if (method !== "GET" || options.cache === "no-store") {
    const fetchImpl = typeof options.fetchImpl === "function" ? options.fetchImpl : globalThis.fetch;
    const fetchOptions = { ...options };
    delete fetchOptions.fetchImpl;
    delete fetchOptions.ttlMs;
    delete fetchOptions.swrMs;
    delete fetchOptions.cache;
    return fetchImpl(url, { credentials: "same-origin", ...fetchOptions, method });
  }

  const key = cacheKey(url, options);
  const hit = readCache(key);
  const now = nowMs();
  if (hit && now < hit.freshUntil) {
    return reviveResponse(hit.snapshot);
  }
  if (hit && now < hit.staleUntil) {
    void refresh(key, url, options).catch(() => {});
    return reviveResponse(hit.snapshot);
  }

  const snapshot = await refresh(key, url, options);
  return reviveResponse(snapshot);
}

export function observeLazyPanel(el, loadFn, options = {}) {
  if (!el || typeof loadFn !== "function") {
    return { disconnect() {} };
  }

  let loaded = false;
  const run = () => {
    if (loaded) return undefined;
    loaded = true;
    return loadFn();
  };

  const Observer = options.IntersectionObserver || globalThis.IntersectionObserver;
  if (typeof Observer !== "function") {
    void run();
    return { disconnect() {} };
  }

  const observer = new Observer(
    (entries) => {
      for (const entry of entries) {
        if (!entry || !entry.isIntersecting) continue;
        observer.disconnect();
        void run();
        break;
      }
    },
    {
      root: options.root || null,
      rootMargin: options.rootMargin || "120px 0px",
      threshold: options.threshold ?? 0.04,
    },
  );
  observer.observe(el);
  return {
    disconnect() {
      observer.disconnect();
    },
  };
}
