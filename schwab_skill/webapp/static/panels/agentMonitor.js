/**
 * Read-only agent monitor. Shows task, objective, last work, and wait/drift.
 * Approve and reject stay on the Tab agents panel. Nothing here places an order.
 */

import { api } from "../modules/api.js";
import { escapeHtml } from "../modules/format.js";
import { loadWhenFoldOpens } from "../modules/afterTodayBoot.js";
import {
  ASYNC_EMPTY,
  ASYNC_ERROR,
  ASYNC_LOADING,
  ASYNC_SUCCESS,
  setAsyncState,
} from "../modules/asyncState.js";

function pill(status) {
  return `<span class="pill agent-monitor-pill" data-status="${escapeHtml(status || "")}">${escapeHtml(status || "unknown")}</span>`;
}

function flagsHtml(flags) {
  const rows = Array.isArray(flags) ? flags.filter(Boolean) : [];
  if (!rows.length) return "";
  return `<p class="muted small">${rows.map((flag) => `<span class="pill">${escapeHtml(flag)}</span>`).join(" ")}</p>`;
}

function decisionsHtml(rows) {
  const list = Array.isArray(rows) ? rows : [];
  if (!list.length) return "<p class='muted small'>No scored replay decisions stored for this prompt.</p>";
  const body = list
    .map((row) => {
      const ret = row.realized_return_pct == null ? "—" : Number(row.realized_return_pct).toFixed(2);
      return `<tr>
        <td>${escapeHtml(row.ticker || "")}</td>
        <td>${escapeHtml(row.as_of || "")}</td>
        <td>${escapeHtml(row.decision || "")}</td>
        <td>${escapeHtml(ret)}</td>
      </tr>`;
    })
    .join("");
  return `<div class="table-wrap"><table>
    <thead><tr><th>Ticker</th><th>As of</th><th>Decision</th><th>Replay return %</th></tr></thead>
    <tbody>${body}</tbody>
  </table></div>`;
}

function candidateHtml(row) {
  if (!row) return "";
  const review = row.review
    ? `${escapeHtml(row.review.verdict || "")} by ${escapeHtml(row.review.reviewer || "")}`
    : "no verdict yet";
  return `<p class="muted small">Candidate <code>${escapeHtml(row.id || "")}</code> ${escapeHtml(row.status || "")} · ${review}</p>
    <p class="muted small">${escapeHtml(row.excerpt || "")}</p>
    ${flagsHtml(row.flags)}`;
}

function workerCard(worker) {
  const live = worker.live || {};
  const activity = worker.last_activity
    ? `${escapeHtml(worker.last_activity.day || "")} ${escapeHtml(worker.last_activity.ticker || "")} · n=${worker.last_activity.n ?? "—"}`
    : "No attribution rows yet";
  const candidates = (worker.candidates || []).map(candidateHtml).join("");
  return `<article class="agent-monitor-card" data-status="${escapeHtml(worker.status || "")}">
    <header class="agent-monitor-card-head">
      <strong>${escapeHtml(worker.id || "")}</strong>
      ${pill(worker.status)}
    </header>
    <p>${escapeHtml(worker.task || "")}</p>
    <p class="muted small">Live <code>${escapeHtml(live.id || "none")}</code> · contract ${live.contract_ok === false ? "broken" : "holds"} · ${activity}</p>
    <p class="muted small">${escapeHtml(live.excerpt || "")}</p>
    ${flagsHtml(worker.flags)}
    ${candidates}
    ${worker.decision_prompt === false ? "<p class='muted small'>Non-decision prompt. Outcome scoring skips it.</p>" : decisionsHtml(worker.last_decisions)}
  </article>`;
}

function votesHtml(rows) {
  const list = Array.isArray(rows) ? rows : [];
  if (!list.length) {
    return "<p class='muted small'>Last scan votes are not on this payload. Replay decisions and attributions still show below.</p>";
  }
  return list
    .map((row) => {
      const votes = (row.votes || [])
        .map((vote) => `${escapeHtml(vote.name || "")} ${escapeHtml(vote.score ?? "—")}: ${escapeHtml(vote.reason || "")}`)
        .join(" · ");
      return `<p><strong>${escapeHtml(row.ticker || "")}</strong> <span class="muted small">${votes}</span></p>`;
    })
    .join("");
}

function packetsHtml(rows) {
  const list = Array.isArray(rows) ? rows : [];
  if (!list.length) return "<p class='muted small'>No decision packets stored yet.</p>";
  return list
    .map(
      (row) =>
        `<p class="muted small">${escapeHtml(row.created_at || "")} ${escapeHtml(row.ticker || "")} ${escapeHtml(row.kind || "")} ${escapeHtml(row.verdict || "")} ${escapeHtml(row.rationale || "")}</p>`,
    )
    .join("");
}

function render(data) {
  const summary = data.summary || {};
  const objective = data.objective || {};
  const lab = data.lab || {};
  const grok = data.grok || {};
  const report = lab.report || {};
  const attention = (summary.attention || []).map((row) => `<li>${escapeHtml(row)}</li>`).join("");
  const workers = (data.workers || []).map(workerCard).join("");
  const notes = (data.notes || []).map((row) => `<p class="muted small">${escapeHtml(row)}</p>`).join("");
  const provenance = data.provenance || {};
  return `<div class="agent-monitor-summary">
      <p>${pill("on_task")} ${summary.on_task ?? 0}
        ${pill("waiting_for_you")} ${summary.waiting_for_you ?? 0}
        ${pill("drifted")} ${summary.drifted ?? 0}
        ${pill("stale")} ${summary.stale ?? 0}
        ${pill("off")} ${summary.off ?? 0}</p>
      <p class="muted small">${escapeHtml(objective.statement || "")}</p>
      ${attention ? `<ul class="agent-monitor-attention">${attention}</ul>` : "<p class='muted small'>No wait, drift, or stale flags.</p>"}
    </div>
    <div class="agent-monitor-side">
      <article class="agent-monitor-card" data-status="${escapeHtml(lab.status || "")}">
        <header class="agent-monitor-card-head"><strong>Overnight lab</strong>${pill(lab.status)}</header>
        <p>${escapeHtml(lab.task || "")}</p>
        <p class="muted small">Night ${escapeHtml(report.night_id || "—")} · tokens ${escapeHtml(report.tokens ?? "—")} · spend ${escapeHtml(report.spend_usd ?? "—")} · parse failures ${escapeHtml(report.parse_failure ?? "—")} · shadows installed ${report.shadows_installed ? "yes" : "no"}</p>
        ${flagsHtml(lab.flags)}
      </article>
      <article class="agent-monitor-card" data-status="${escapeHtml(grok.status || "")}">
        <header class="agent-monitor-card-head"><strong>Grok specialist</strong>${pill(grok.status)}</header>
        <p>${escapeHtml(grok.task || "")}</p>
        <p class="muted small">Mode ${escapeHtml(grok.mode || "off")} · model ${escapeHtml(grok.model || "—")}</p>
      </article>
    </div>
    <h4>Last scan persona votes</h4>
    ${votesHtml(data.last_scan_votes)}
    <h4>Prompt workers</h4>
    <div class="agent-monitor-grid">${workers || "<p class='muted small'>No prompt workers seeded.</p>"}</div>
    <h4>Recent decision packets</h4>
    ${packetsHtml(data.recent_packets)}
    ${notes}
    <p class="muted small">Source ${escapeHtml(provenance.source || "")} · ${escapeHtml(provenance.as_of || data.as_of || "")}</p>
    <p class="muted small"><a href="#tabAgentsSection">Open Tab agents to approve or reject</a></p>`;
}

async function refresh() {
  const panel = document.getElementById("agentMonitorPanel");
  if (!panel) return;
  setAsyncState(panel, ASYNC_LOADING, { message: "Loading agent monitor…" });
  const out = await api.get("/api/tab-agents/monitor");
  if (!out.ok) {
    setAsyncState(panel, ASYNC_ERROR, {
      headline: "Agent monitor unavailable",
      message: out.error || "Could not load the agent monitor.",
      onRetry: () => void refresh(),
    });
    return;
  }
  const data = out.data || {};
  if (!Array.isArray(data.workers) || !data.workers.length) {
    setAsyncState(panel, ASYNC_EMPTY, {
      headline: "No agents to monitor",
      message: "Seed the tab-agent registry, then refresh.",
    });
    return;
  }
  setAsyncState(panel, ASYNC_SUCCESS, { html: render(data) });
}

export function bindAgentMonitor() {
  document.getElementById("agentMonitorRefreshBtn")?.addEventListener("click", () => void refresh());
  loadWhenFoldOpens("agentMonitorSection", () => {
    void refresh();
  });
}
