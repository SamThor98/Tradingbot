/**
 * Accessible cross-stream synapse panel.
 *
 * Mounts into #synapsesSection / #synapsesBody when the host page provides them.
 * Research display only. Deep links go to Ticker Hub (?screen=ticker&symbol=XYZ).
 */

import { api } from "../modules/api.js";

const CSS_HREF = "/static/synapses.css";
const SECTION_ID = "synapsesSection";
const BODY_ID = "synapsesBody";

export function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function tickerHubHref(symbol) {
  const ticker = encodeURIComponent(String(symbol || "").toUpperCase());
  return `/?screen=ticker&symbol=${ticker}`;
}

export function synapsesView(envelope) {
  if (!envelope || envelope.ok !== true) {
    return {
      state: "error",
      error: envelope?.error || "Synapses unavailable.",
      findings: [],
      honesty: "",
      coverage: "",
    };
  }
  const data = envelope.data || {};
  const findings = Array.isArray(data.findings) ? data.findings : [];
  return {
    state: findings.length ? "ok" : "empty",
    error: "",
    findings,
    honesty: "",
    coverage: "",
    asOf: "",
    symbol: data.symbol || "",
  };
}

function human(value) {
  return String(value || "").replace(/_/g, " ").trim();
}

function streamBadges(finding) {
  const streams = Array.isArray(finding.streams_involved) ? finding.streams_involved : [];
  return streams
    .map((stream) => human(stream))
    .filter(Boolean)
    .map((stream) => `<span class="syn-badge">${escapeHtml(stream)}</span>`)
    .join("");
}

export function synapsesHtml(view) {
  if (view.state === "error") {
    return `<p class="syn-error" role="alert">${escapeHtml(view.error)}</p>`;
  }
  const honesty = "";
  const coverage = "";
  if (view.state === "empty") {
    return "";
  }
  const cards = view.findings
    .map((finding) => {
      const symbol = finding.symbol || view.symbol || "";
      const href = finding.ticker_hub_url || tickerHubHref(symbol);
      const caveat = String(finding.caveat || "");
      const hideCaveat = /\b(coverage|honesty|freshness|provenance|as of|unknown|missing)\b/i.test(caveat);
      return `<article class="syn-card" data-kind="${escapeHtml(finding.kind || "")}">
        <header class="syn-meta">
          <h3>${escapeHtml(finding.title || "Synapse")}</h3>
          ${human(finding.kind) ? `<span class="syn-badge">${escapeHtml(human(finding.kind))}</span>` : ""}
          ${symbol ? `<span class="syn-badge">${escapeHtml(symbol)}</span>` : ""}
        </header>
        <p>${escapeHtml(finding.summary || "")}</p>
        <div class="syn-badges">${streamBadges(finding)}</div>
        <p class="syn-asof">${hideCaveat ? "" : escapeHtml(caveat)}</p>
        <p><a href="${escapeHtml(href)}">${escapeHtml(symbol)}</a></p>
      </article>`;
    })
    .join("");
  return `${honesty}${coverage}<div class="syn-list">${cards}</div>`;
}

function ensureCss() {
  if (document.querySelector('link[data-synapses-css="1"]')) return;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = CSS_HREF;
  link.setAttribute("data-synapses-css", "1");
  document.head?.appendChild(link);
}

function ensureHost() {
  let section = document.getElementById(SECTION_ID);
  if (!section) return null;
  if (!document.getElementById(BODY_ID)) {
    section.insertAdjacentHTML(
      "beforeend",
      `<div class="syn-host">
        <h2 id="synapsesHeading">Synapses</h2>
        <p></p>
        <div class="syn-toolbar" role="toolbar" aria-label="Synapse filters">
          <button type="button" data-kind="" aria-pressed="true">All</button>
          <button type="button" data-kind="convergence" aria-pressed="false">Convergences</button>
          <button type="button" data-kind="divergence" aria-pressed="false">Divergences</button>
          <label>Ticker <input id="synapsesTicker" maxlength="10" autocomplete="off" /></label>
          <button type="button" id="synapsesLoad">Load</button>
        </div>
        <div id="${BODY_ID}" aria-live="polite"></div>
      </div>`,
    );
    section.setAttribute("aria-labelledby", "synapsesHeading");
  }
  return document.getElementById(BODY_ID);
}

let currentKind = "";

async function loadSynapses() {
  const body = document.getElementById(BODY_ID);
  if (!body) return;
  body.innerHTML = `<p role="status">Loading.</p>`;
  const ticker = (document.getElementById("synapsesTicker")?.value || "").trim().toUpperCase();
  const params = new URLSearchParams();
  if (currentKind) params.set("kind", currentKind);
  params.set("limit", "50");
  const path = ticker
    ? `/api/platform/synapses/${encodeURIComponent(ticker)}`
    : `/api/platform/synapses?${params.toString()}`;
  const envelope = await api.get(path, { timeoutMs: 30000 });
  let view = synapsesView(envelope);
  if (ticker && currentKind && view.state === "ok") {
    view = {
      ...view,
      findings: view.findings.filter((row) => row.kind === currentKind),
    };
    view.state = view.findings.length ? "ok" : "empty";
  }
  body.innerHTML = synapsesHtml(view);
  const section = document.getElementById(SECTION_ID);
  if (section) section.hidden = view.state === "empty";
}

export function mountSynapsesPanel() {
  const section = document.getElementById(SECTION_ID);
  if (!section) return;
  ensureCss();
  ensureHost();
  section.querySelectorAll("[data-kind]").forEach((button) => {
    button.addEventListener("click", () => {
      currentKind = button.getAttribute("data-kind") || "";
      section.querySelectorAll("[data-kind]").forEach((other) => {
        other.setAttribute("aria-pressed", other === button ? "true" : "false");
      });
      void loadSynapses();
    });
  });
  document.getElementById("synapsesLoad")?.addEventListener("click", () => {
    void loadSynapses();
  });
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => mountSynapsesPanel());
  } else {
    mountSynapsesPanel();
  }
}
