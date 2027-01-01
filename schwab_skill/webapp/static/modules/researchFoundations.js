/**
 * Research Foundations evidence library renderer.
 * Pure HTML plus an event binder. No fetch, no fabricated metrics, no orders.
 *
 * Root integration (do not edit consumers in this file):
 *   import { researchFoundationsHtml, bindResearchFoundations } from "./modules/researchFoundations.js";
 *   host.innerHTML = researchFoundationsHtml(payload, uiState);
 *   bindResearchFoundations(host, handlers);
 * Load `/static/researchFoundations.css` after readability.css.
 */

import { escapeHtml, safeHttpUrl } from "./format.js";
import { displayReason, humanizeKey } from "./humanize.js";

export const RESEARCH_FOUNDATIONS_CSS_HREF = "/static/researchFoundations.css";
export const RESEARCH_FOUNDATIONS_HEADING = "What the literature claims, and what this desk measured.";
export const RESEARCH_FOUNDATIONS_READ_DEPTHS = Object.freeze([
  "full_read",
  "abstract",
  "citation_only",
]);

const UNKNOWN = "—";

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function listRows(value) {
  return Array.isArray(value) ? value.filter((row) => isPlainObject(row)) : [];
}

function stringList(value) {
  if (!Array.isArray(value)) return [];
  return value
    .map((item) => (typeof item === "string" || typeof item === "number" ? String(item).trim() : ""))
    .filter(Boolean);
}

/** Finite measured numbers only. Missing stays unmeasured. Zero stays zero. */
export function measuredNumber(value) {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (typeof value !== "string") return null;
  const raw = value.trim();
  if (!raw || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(raw)) return null;
  const number = Number(raw);
  return Number.isFinite(number) ? number : null;
}

export function measuredInteger(value) {
  if (typeof value === "boolean" || (value && typeof value === "object")) return null;
  if (typeof value === "string" && !/^-?\d+$/.test(value.trim())) return null;
  const number = measuredNumber(value);
  if (number == null || !Number.isSafeInteger(number)) return null;
  return number;
}

export function formatCount(value) {
  const number = measuredInteger(value);
  return number == null ? UNKNOWN : String(number);
}

export function formatMetric(value, digits = 4) {
  const number = measuredNumber(value);
  if (number == null) return UNKNOWN;
  return number.toFixed(digits);
}

export function classifyFoundationsStatus(payload) {
  if (payload == null) return "unknown";
  if (!isPlainObject(payload)) return "unknown";
  if (payload.ok === false || payload.status === "error") return "error";
  if (payload.status === "unavailable") return "unavailable";
  if (payload.status === "invalid") return "error";
  if (payload.status === "unknown") return "unknown";
  if (payload.status === "partial") return "partial";
  if (payload.stale === true) return "stale";
  const sources = listRows(payload.sources);
  if (payload.status === "ok" && sources.length === 0 && measuredInteger(payload?.counts?.annotated_sources) === 0) {
    return "empty";
  }
  return payload.status === "ok" || payload.status == null ? "ok" : String(payload.status);
}

export function safePrimaryUrl(value) {
  const href = safeHttpUrl(value);
  if (!href) return "";
  try {
    const parsed = new URL(href);
    if (parsed.protocol !== "https:") return "";
    return parsed.href;
  } catch {
    return "";
  }
}

function text(value) {
  if (value == null || value === "") return UNKNOWN;
  return escapeHtml(String(value));
}

function readDepthLabel(value) {
  const depth = String(value || "");
  if (depth === "full_read") return "Full read";
  if (depth === "abstract") return "Abstract";
  if (depth === "citation_only") return "Citation only";
  return UNKNOWN;
}

function kpi(label, value) {
  return `<div class="rf-kpi"><dt>${escapeHtml(label)}</dt><dd class="mono-nums">${escapeHtml(formatCount(value))}</dd></div>`;
}

function sourceLink(url) {
  const href = safePrimaryUrl(url);
  if (!href) return "";
  return `<a class="rf-source-link" href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">Primary source</a>`;
}

function localResultHtml(local) {
  if (!isPlainObject(local)) {
    return "";
  }
  const status = text(displayReason(local.status) || local.status);
  const runs = listRows(local.runs);
  if (!runs.length) {
    return `<p>Local result: <strong>${status}</strong>. PF ${escapeHtml(formatMetric(local.pf))}.</p>`;
  }
  const items = runs
    .map((run) => {
      const pf = formatMetric(run.pf);
      const n = formatCount(run.n);
      const failed = run.failed === true ? "failed" : run.failed === false ? "not marked failed" : UNKNOWN;
      return `<li><span class="mono-nums">${text(humanizeKey(run.id) || run.id)}</span> · n ${escapeHtml(n)} · PF ${escapeHtml(pf)} · ${escapeHtml(failed)}</li>`;
    })
    .join("");
  return `<div class="rf-local"><p>Local result: <strong>${status}</strong></p><ul>${items}</ul></div>`;
}

function cardHtml(card) {
  const authors = stringList(card.authors);
  const published = card.published == null || card.published === "" ? UNKNOWN : String(card.published);
  return `<article class="rf-card" data-rf-card="${escapeHtml(String(card.id || ""))}" data-rf-category="${escapeHtml(String(card.category || ""))}" data-rf-depth="${escapeHtml(String(card.read_depth || ""))}">
    <header class="rf-card-head">
      <p class="rf-kicker">${text(humanizeKey(card.category) || card.category)}</p>
      <h3>${text(card.title)}</h3>
      <p class="rf-meta">${authors.length ? escapeHtml(authors.join(", ")) : UNKNOWN} · ${escapeHtml(published)}</p>
    </header>
    <p class="rf-depth"><span class="rf-flag">${escapeHtml(readDepthLabel(card.read_depth))}</span> ${sourceLink(card.primary_url)}</p>
    <dl class="rf-fields">
      <div><dt>Mechanism</dt><dd>${text(card.mechanism)}</dd></div>
      <div><dt>Limits</dt><dd>${text(card.limits)}</dd></div>
      <div><dt>Proposed experiment</dt><dd>${text(card.proposed_experiment)}</dd></div>
    </dl>
    ${localResultHtml(card.local_result)}
  </article>`;
}

function runTable(rows, emptyLabel, regionLabel) {
  const items = listRows(rows);
  if (!items.length) return `<p class="rf-muted">${escapeHtml(emptyLabel)}</p>`;
  const body = items
    .map((row) => {
      const failed = row.failed === true ? "yes" : row.failed === false ? "no" : UNKNOWN;
      return `<tr>
        <td>${text(humanizeKey(row.id) || row.id)}</td>
        <td>${text(displayReason(row.window || row.kind) || row.window || row.kind)}</td>
        <td class="mono-nums">${escapeHtml(formatCount(row.n))}</td>
        <td class="mono-nums">${escapeHtml(formatMetric(row.pf))}</td>
        <td class="mono-nums">${escapeHtml(formatMetric(row.worst_era_pf))}</td>
        <td>${escapeHtml(failed)}</td>
        <td>${text(displayReason(row.fail_reason) || row.fail_reason || row.cost_note)}</td>
      </tr>`;
    })
    .join("");
  const label = escapeHtml(regionLabel || emptyLabel);
  return `<div class="rf-table-wrap" tabindex="0" role="region" aria-label="${label}"><table class="rf-table" aria-label="${label}">
    <thead><tr><th scope="col">Run</th><th scope="col">Window</th><th scope="col">n</th><th scope="col">PF</th><th scope="col">Worst era</th><th scope="col">Failed</th><th scope="col">Notes</th></tr></thead>
    <tbody>${body}</tbody>
  </table></div>`;
}

function simpleList(rows, emptyLabel, render) {
  const items = Array.isArray(rows) ? rows : [];
  if (!items.length) return `<p class="rf-muted">${escapeHtml(emptyLabel)}</p>`;
  return `<ul class="rf-list">${items.map(render).join("")}</ul>`;
}

function filterSources(payload, uiState) {
  const sources = listRows(payload.sources);
  const query = String(uiState.query || "").trim().toLowerCase();
  const category = String(uiState.category || "all");
  const depth = String(uiState.readDepth || "all");
  return sources.filter((card) => {
    if (category !== "all" && String(card.category || "") !== category) return false;
    if (depth !== "all" && String(card.read_depth || "") !== depth) return false;
    if (!query) return true;
    const hay = [
      card.id,
      card.title,
      card.category,
      card.mechanism,
      card.limits,
      card.proposed_experiment,
      ...(Array.isArray(card.authors) ? card.authors : []),
    ]
      .map((part) => String(part || "").toLowerCase())
      .join(" ");
    return hay.includes(query);
  });
}

function controlsHtml(payload, uiState) {
  const categories = ["all", ...stringList(payload.categories)];
  const depths = ["all", ...RESEARCH_FOUNDATIONS_READ_DEPTHS];
  const query = escapeHtml(String(uiState.query || ""));
  const category = String(uiState.category || "all");
  const depth = String(uiState.readDepth || "all");
  const catOpts = categories
    .map((item) => `<option value="${escapeHtml(item)}"${item === category ? " selected" : ""}>${escapeHtml(item === "all" ? "all" : humanizeKey(item) || item)}</option>`)
    .join("");
  const depthOpts = depths
    .map((item) => `<option value="${escapeHtml(item)}"${item === depth ? " selected" : ""}>${escapeHtml(item === "all" ? "all" : readDepthLabel(item))}</option>`)
    .join("");
  return `<form class="rf-controls" data-rf-filters="1">
    <label class="rf-field" for="researchFoundationsQuery">Search
      <input id="researchFoundationsQuery" name="query" type="search" maxlength="120" value="${query}" autocomplete="off" />
    </label>
    <label class="rf-field" for="researchFoundationsCategory">Category
      <select id="researchFoundationsCategory" name="category">${catOpts}</select>
    </label>
    <label class="rf-field" for="researchFoundationsDepth">Read depth
      <select id="researchFoundationsDepth" name="readDepth">${depthOpts}</select>
    </label>
  </form>`;
}

function statusBanner(status, payload) {
  const reason = payload && (payload.reason || payload.error || payload.detail);
  if (status === "ok") {
    return `<p class="rf-banner" data-rf-status="ok">Research only. Promotion blocked.</p>`;
  }
  const label = {
    unavailable: "Unavailable",
    unknown: UNKNOWN,
    partial: "Partial sources",
    error: "Error",
    stale: "",
    empty: "Empty",
  }[status] || status;
  const detail = reason ? ` ${escapeHtml(displayReason(reason) || String(reason))}` : "";
  return `<p class="rf-banner" data-rf-status="${escapeHtml(status)}" role="status">${escapeHtml(label)}.${detail} Promotion blocked.</p>`;
}

/**
 * @param {object|null} payload assembler JSON
 * @param {object} uiState { query, category, readDepth }
 */
export function researchFoundationsHtml(payload, uiState = {}) {
  const state = isPlainObject(uiState) ? uiState : {};
  const status = classifyFoundationsStatus(payload);
  if (!isPlainObject(payload) || status === "unavailable" || status === "unknown" || status === "error") {
    return `<section class="research-foundations" data-rf-root="1">
      <header class="rf-hero">
        <p class="rf-kicker">Research foundations</p>
        <h2>${escapeHtml(RESEARCH_FOUNDATIONS_HEADING)}</h2>
      </header>
      ${statusBanner(status, isPlainObject(payload) ? payload : { reason: "" })}
    </section>`;
  }

  const counts = isPlainObject(payload.counts) ? payload.counts : {};
  const visible = filterSources(payload, state);
  const plugin = payload.plugin_live == null || payload.plugin_live === "" ? UNKNOWN : (humanizeKey(payload.plugin_live) || String(payload.plugin_live));
  const cards = visible.length
    ? visible.map(cardHtml).join("")
    : `<p class="rf-muted">No study cards match this search.</p>`;

  const hypotheses = listRows(payload.hypotheses);
  const planned = listRows(payload.planned_experiments);
  const falsify = Array.isArray(payload.falsification) ? payload.falsification : [];
  const blockers = listRows(payload.data_blockers);
  const unmeasured = listRows(payload.unmeasured);
  const audit = isPlainObject(payload.quarantined_alpha_audit) ? payload.quarantined_alpha_audit : null;
  const evidence = isPlainObject(payload.evidence_ledger) ? payload.evidence_ledger : null;

  return `<section class="research-foundations" data-rf-root="1">
    <header class="rf-hero">
      <p class="rf-kicker">Research foundations</p>
      <h2>${escapeHtml(RESEARCH_FOUNDATIONS_HEADING)}</h2>
      <p class="rf-lead">Search annotated sources, planned experiments, stored baseline runs, and the conditions that would falsify a claim. Literature figures are not local profit factors.</p>
      ${statusBanner(status, payload)}
      <p class="rf-meta">Plugin LIVE: <span class="mono-nums">${escapeHtml(plugin)}</span> · Promotion: false</p>
    </header>
    <dl class="rf-kpis">
      ${kpi("Annotated sources", counts.annotated_sources)}
      ${kpi("Planned experiments", counts.planned_experiments)}
      ${kpi("Baseline runs", counts.baseline_runs)}
      ${kpi("Baseline failures", counts.baseline_failures)}
      ${kpi("Falsification conditions", counts.falsification_conditions)}
      ${kpi("Evidence snapshots", counts.evidence_snapshots)}
      ${kpi("Evidence events", counts.evidence_events)}
    </dl>
    ${controlsHtml(payload, state)}
    <p class="rf-match" aria-live="polite">${visible.length} matching cards</p>
    <div class="rf-cards">${cards}</div>
    <section class="rf-block" aria-labelledby="rfHypothesesHeading">
      <h3 id="rfHypothesesHeading">Examined hypotheses</h3>
      ${simpleList(hypotheses, `Examined hypotheses ${UNKNOWN}`, (row) => `<li><strong>${text(humanizeKey(row.id) || row.id)}</strong> · ${text(displayReason(row.result) || row.result)} · development excess ${escapeHtml(formatMetric(row.development_mean_excess_spy))} · examined excess ${escapeHtml(formatMetric(row.examined_mean_excess_spy))}</li>`)}
    </section>
    <section class="rf-block" aria-labelledby="rfPlannedHeading">
      <h3 id="rfPlannedHeading">Planned experiments</h3>
      ${simpleList(planned, `Planned experiments ${UNKNOWN}`, (row) => `<li><strong>${text(humanizeKey(row.id) || row.id)}</strong> · ${text(displayReason(row.historical_status) || row.historical_status)} · PF ${escapeHtml(formatMetric(row.measured_pf))}<br />${text(row.mechanism)}</li>`)}
    </section>
    <section class="rf-block">
      <h3>Baseline runs, including failures</h3>
      ${runTable(payload.baseline_runs, `Baseline runs ${UNKNOWN}`, "Baseline runs, including failures")}
    </section>
    <section class="rf-block">
      <h3>Failed tests</h3>
      ${runTable(payload.failed_tests, `Failed tests ${UNKNOWN}`, "Failed tests")}
    </section>
    <section class="rf-block" aria-labelledby="rfBlockHeading">
      <h3 id="rfBlockHeading">Data blockers</h3>
      ${simpleList(blockers, `Data blockers ${UNKNOWN}`, (row) => `<li><strong>${text(humanizeKey(row.id) || row.id)}</strong> · ${text(displayReason(row.status) || row.status)} · ${text(displayReason(row.reason || row.source) || row.reason || row.source)}</li>`)}
    </section>
    <section class="rf-block" aria-labelledby="rfFalsifyHeading">
      <h3 id="rfFalsifyHeading">Falsification conditions</h3>
      ${simpleList(falsify, `Falsification conditions ${UNKNOWN}`, (row) => `<li><strong>${text(row.id)}</strong> · ${text(row.condition)}</li>`)}
    </section>
    <section class="rf-block" aria-labelledby="rfUnmeasuredHeading">
      <h3 id="rfUnmeasuredHeading">Unmeasured</h3>
      ${simpleList(unmeasured, "No unmeasured rows stored.", (row) => `<li><strong>${text(humanizeKey(row.id) || row.id)}</strong> · ${text(displayReason(row.status) || row.status)} · ${text(displayReason(row.reason) || row.reason)}</li>`)}
    </section>
    <section class="rf-block" aria-labelledby="rfAuditHeading">
      <h3 id="rfAuditHeading">Quarantined alpha audit</h3>
      ${
        audit
          ? `<p>${text(audit.note)}</p><p>Cycle-2 verdict ${text(audit.cycle2_verdict)}. Strongest candidate ${audit.strongest_candidate == null ? "none" : text(audit.strongest_candidate)}. Examined excess ${escapeHtml(formatMetric(audit.examined_mean_excess_spy_15bps))}.</p>`
          : `<p class="rf-muted">Quarantined alpha audit ${UNKNOWN}</p>`
      }
    </section>
    <section class="rf-block" aria-labelledby="rfLedgerHeading">
      <h3 id="rfLedgerHeading">Evidence ledger</h3>
      ${
        evidence
          ? `<p>Status ${text(evidence.status)}. Snapshots ${escapeHtml(formatCount(evidence.snapshot_count))}. Events ${escapeHtml(formatCount(evidence.event_count))}. ${text(evidence.note)}</p>`
          : `<p class="rf-muted">Evidence ledger ${UNKNOWN}</p>`
      }
    </section>
    <section class="rf-block">
      <h3>Limits</h3>
      ${simpleList(payload.caveats, `Limits ${UNKNOWN}`, (item) => `<li>${text(item)}</li>`)}
    </section>
  </section>`;
}

function closestControl(target, attr) {
  if (!target || typeof target.closest !== "function") return null;
  return target.closest(`[${attr}]`);
}

export function bindResearchFoundations(root, handlers = {}) {
  if (!root || typeof root.addEventListener !== "function") return () => {};
  if (typeof root._researchFoundationsUnbind === "function") root._researchFoundationsUnbind();

  const emit = () => {
    const query = root.querySelector?.("#researchFoundationsQuery")?.value || "";
    const category = root.querySelector?.("#researchFoundationsCategory")?.value || "all";
    const readDepth = root.querySelector?.("#researchFoundationsDepth")?.value || "all";
    handlers.onFilterChange?.({ query, category, readDepth });
  };

  const onInput = (event) => {
    if (event.target && (event.target.id === "researchFoundationsQuery" || event.target.name === "query")) {
      emit();
    }
  };
  const onChange = (event) => {
    const form = closestControl(event.target, "data-rf-filters") || event.target?.form;
    if (!form && event.target?.id !== "researchFoundationsCategory" && event.target?.id !== "researchFoundationsDepth") {
      if (event.target?.name !== "category" && event.target?.name !== "readDepth") return;
    }
    emit();
  };
  const onSubmit = (event) => {
    const form = event.target;
    if (!form || form.getAttribute?.("data-rf-filters") == null) return;
    event.preventDefault?.();
    emit();
  };

  root.addEventListener("input", onInput);
  root.addEventListener("change", onChange);
  root.addEventListener("submit", onSubmit);
  const unbind = () => {
    root.removeEventListener?.("input", onInput);
    root.removeEventListener?.("change", onChange);
    root.removeEventListener?.("submit", onSubmit);
    if (root._researchFoundationsUnbind === unbind) root._researchFoundationsUnbind = null;
  };
  root._researchFoundationsUnbind = unbind;
  return unbind;
}
