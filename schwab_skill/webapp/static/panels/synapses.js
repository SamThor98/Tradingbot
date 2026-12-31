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
    honesty: data.honesty_notice || "",
    coverage: data.coverage_note || "",
    asOf: data.as_of || "",
    symbol: data.symbol || "",
  };
}

function streamBadges(finding) {
  const streams = Array.isArray(finding.streams_involved) ? finding.streams_involved : [];
  const stamps = finding.as_of_by_stream || {};
  return streams
    .map((stream) => {
      const stamp = stamps[stream] ? ` · ${escapeHtml(stamps[stream])}` : "";
      return `<span class="syn-badge">${escapeHtml(stream)}${stamp}</span>`;
    })
    .join("");
}

export function synapsesHtml(view) {
  if (view.state === "error") {
    return `<p class="syn-error" role="alert">${escapeHtml(view.error)}</p>`;
  }
  const honesty = view.honesty
    ? `<p class="syn-banner" role="note">${escapeHtml(view.honesty)}</p>`
    : "";
  const coverage = view.coverage
    ? `<p class="syn-coverage">${escapeHtml(view.coverage)}</p>`
    : "";
  if (view.state === "empty") {
    return `${honesty}${coverage}<p class="syn-empty">No measured convergences or divergences for this filter. Missing streams stay closed.</p>`;
  }
  const cards = view.findings
    .map((finding) => {
      const symbol = finding.symbol || view.symbol || "";
      const href = finding.ticker_hub_url || tickerHubHref(symbol);
      return `<article class="syn-card" data-kind="${escapeHtml(finding.kind || "")}">
        <header class="syn-meta">
          <h3>${escapeHtml(finding.title || "Synapse")}</h3>
          <span class="syn-badge">${escapeHtml(finding.kind || "")}</span>
          <span class="syn-badge">${escapeHtml(symbol)}</span>
        </header>
        <p>${escapeHtml(finding.summary || "")}</p>
        <div class="syn-badges" aria-label="Streams and as-of dates">${streamBadges(finding)}</div>
        <p class="syn-asof">${escapeHtml(finding.caveat || view.honesty || "")}</p>
        <p><a href="${escapeHtml(href)}">Open ${escapeHtml(symbol)} in Ticker Hub</a></p>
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
        <h2 id="synapsesHeading">Cross-stream synapses</h2>
        <p>Named rules compare cached streams. Every card cites the measured numbers and dates.</p>
        <div class="syn-toolbar" role="toolbar" aria-label="Synapse filters">
          <button type="button" data-kind="" aria-pressed="true">All</button>
          <button type="button" data-kind="convergence" aria-pressed="false">Convergences</button>
          <button type="button" data-kind="divergence" aria-pressed="false">Divergences</button>
          <label>Ticker <input id="synapsesTicker" maxlength="10" autocomplete="off" /></label>
          <button type="button" id="synapsesLoad">Load synapses</button>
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
  body.innerHTML = `<p role="status">Loading cached cross-stream findings.</p>`;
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
