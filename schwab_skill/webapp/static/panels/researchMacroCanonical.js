/**
 * Loads the macro brief under Market Terrain, at the terrain's as-of date.
 * Full release tables load only when their section is opened.
 */

import { api } from "../modules/api.js";
import { macroBriefHtml, macroReleaseTablesHtml } from "../modules/researchMacroCanonical.js";

export const MACRO_CANONICAL_CSS_HREF = "/static/researchMacroCanonical.css";
const TIMEOUT_MS = 30000;

export function macroPath(kind, asOf) {
  return `/api/research-desk/macro-${kind}?as_of=${encodeURIComponent(asOf)}`;
}

/** Response data, or a short message when the request did not work. */
export async function fetchMacro(kind, asOf, get = (path, options) => api.get(path, options)) {
  let out;
  try {
    out = await get(macroPath(kind, asOf), { timeoutMs: TIMEOUT_MS });
  } catch {
    out = null;
  }
  if (out?.ok === true && out.data) return { data: out.data, error: "" };
  if (out?.status === 404) return { data: null, error: "This server does not have the macro brief yet. Restart it to load the new version." };
  return { data: null, error: "The macro brief request failed." };
}

let _host = null;
let _asOf = "";
let _generation = 0;

function messageHtml(message) {
  return `<p class="rmc-unavailable" role="status">${message}</p>`;
}

function ensureHost() {
  if (_host) return _host;
  if (!document.querySelector('link[data-macro-canonical-css="1"]')) {
    const link = document.createElement("link");
    link.rel = "stylesheet";
    link.href = MACRO_CANONICAL_CSS_HREF;
    link.setAttribute("data-macro-canonical-css", "1");
    document.head?.appendChild(link);
  }
  _host = document.createElement("section");
  _host.id = "researchMacroBriefHost";
  _host.className = "research-macro-canonical";
  _host.setAttribute("aria-label", "Macro brief");
  return _host;
}

/** Terrain redraws replace the body, so put the same element back each time. */
export function mountMacroBrief(body) {
  if (body && _generation) body.appendChild(ensureHost());
}

function bindTables(asOf) {
  const details = _host.querySelector("[data-macro-tables]");
  const target = details?.querySelector("[data-macro-tables-body]");
  details?.addEventListener("toggle", async () => {
    if (!details.open || details.dataset.loaded === "1") return;
    details.dataset.loaded = "1";
    target.innerHTML = messageHtml("Loading release tables…");
    const { data, error } = await fetchMacro("canonical", asOf);
    if (error) details.dataset.loaded = "";
    target.innerHTML = error ? messageHtml(error) : macroReleaseTablesHtml(data);
  });
}

export async function loadMacroBrief(body, asOf) {
  if (!body) return;
  const generation = ++_generation;
  const changed = asOf !== _asOf;
  _asOf = asOf;
  mountMacroBrief(body);
  if (!asOf) {
    _host.innerHTML = messageHtml("The macro brief needs an exact as-of date from Market Terrain.");
    return;
  }
  if (changed) _host.innerHTML = messageHtml("Loading macro brief…");
  const { data, error } = await fetchMacro("brief", asOf);
  if (generation !== _generation) return;
  _host.innerHTML = error
    ? messageHtml(error)
    : `${macroBriefHtml(data)}<details data-macro-tables="1"><summary>Full release tables</summary><div data-macro-tables-body="1"></div></details>`;
  bindTables(asOf);
}
