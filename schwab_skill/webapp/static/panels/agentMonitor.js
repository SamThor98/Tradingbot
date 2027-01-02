/**
 * Read-only agent monitor. Shows task, objective, last work, and wait/drift.
 * Approve and reject stay on the Tab agents panel.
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

const ENUM_LABELS = {
  WAITING_FOR_YOU: "Waiting",
  WAITING: "Waiting",
  HM_TASK: "Task",
  PROMPT_MESSAGE_UNKNOWN: "No message",
  TICKER_STILL_OPEN: "Open",
  HOLD_OFF_OPEN: "Hold off",
  ON_TASK: "On task",
  DRIFTED: "Drifted",
  STALE: "Quiet",
  OFF: "Off",
  IDLE: "Idle",
  RUNNING: "Running",
  ON: "On",
  SHADOW: "Shadow",
  PENDING: "Pending",
  LIVE: "Live",
  RETIRED: "Retired",
  CONTRACT_BROKEN: "Contract broken",
  META_PREFIX: "Meta prefix",
  SHORT_LANGUAGE: "Short language",
  MAX_POSITIONS: "Max positions",
  MARKET_CAP_PENALTY: "Market cap",
  REJECT_STILL_OPEN: "Reject open",
  PARSE_FAILURES: "Parse failures",
  API_ERROR: "API error",
  NO_REPORT: "No report",
  STATUS_ERROR: "Status error",
  MODE_OFF: "Off",
  MISSING_LIVE: "No live prompt",
};

export function stripDebugNoise(value) {
  let text = String(value || "");
  text = text.replace(/\[(?:SHADOW|DEBUG(?:\s+FAIL)?|[A-Z0-9 _/-]+)\]\s*-?\s*/gi, " ");
  text = text.replace(/\bDEBUG:\s*/gi, "");
  text = text.replace(/(?:^|\s)Line\s+\d+:\s*/gi, " ");
  return text.replace(/\s+/g, " ").trim();
}

export function humanizeEnum(value) {
  let raw = String(value ?? "").trim();
  if (!raw) return "";
  raw = stripDebugNoise(raw);
  if (!raw) return "";
  const key = raw.replace(/[\s-]+/g, "_").replace(/_+/g, "_").toUpperCase();
  if (ENUM_LABELS[key]) return ENUM_LABELS[key];
  if (/unknown|missing/i.test(raw) && /[_A-Z]/.test(raw) && raw === raw.toUpperCase()) {
    return ENUM_LABELS[key] || "";
  }
  const words = raw.replace(/[_-]+/g, " ").replace(/\s+/g, " ").trim().toLowerCase();
  if (!words) return "";
  return words.replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function stripDisclaimers(value) {
  return String(value || "")
    .replace(/\s*Does not score scans or place orders\.?/gi, "")
    .replace(/\s*This monitor does not place orders\.?/gi, "")
    .replace(/\s*Nothing here places(?: or prepares)? an order\.?/gi, "")
    .replace(/\s+/g, " ")
    .trim();
}

function shown(value) {
  const text = stripDisclaimers(stripDebugNoise(value));
  if (!text) return "";
  const low = text.toLowerCase();
  if (low === "unknown" || low === "missing" || low === "n/a" || low === "none" || text === "—" || text === "-") {
    return "";
  }
  return text;
}

function looksLikeEnum(value) {
  const raw = String(value || "").trim();
  if (!raw) return false;
  return /[_-]/.test(raw) || raw === raw.toUpperCase();
}

function labelOf(value) {
  const raw = String(value || "").trim();
  if (!raw) return "";
  const mapped = humanizeEnum(raw);
  if (mapped && mapped !== raw) return mapped;
  return looksLikeEnum(raw) ? mapped : shown(raw);
}

function pill(status) {
  const shownStatus = humanizeEnum(status === "stale" ? "quiet" : status) || "";
  if (!shownStatus) return "";
  return `<span class="pill agent-monitor-pill" data-status="${escapeHtml(status || "")}">${escapeHtml(shownStatus)}</span>`;
}

function flagsHtml(flags) {
  const rows = Array.isArray(flags) ? flags.filter(Boolean) : [];
  if (!rows.length) return "";
  return `<p class="muted small">${rows.map((flag) => {
    const label = humanizeEnum(flag);
    return label ? `<span class="pill">${escapeHtml(label)}</span>` : "";
  }).join(" ")}</p>`;
}

function promptDetails(text) {
  const raw = String(text || "").trim();
  if (!raw) return "";
  return `<details class="agent-prompt-details"><summary>Prompt</summary><pre class="muted small">${escapeHtml(raw)}</pre></details>`;
}

function decisionsHtml(rows) {
  const list = Array.isArray(rows) ? rows : [];
  if (!list.length) return "<p class='muted small'>No scored decisions.</p>";
  const body = list
    .map((row) => {
      const ret = row.realized_return_pct == null || row.realized_return_pct === ""
        ? ""
        : Number(row.realized_return_pct).toFixed(2);
      return `<tr>
        <td>${escapeHtml(row.ticker || "")}</td>
        <td>${escapeHtml(row.as_of || "")}</td>
        <td>${escapeHtml(labelOf(row.decision))}</td>
        <td>${escapeHtml(ret)}</td>
      </tr>`;
    })
    .join("");
  return `<div class="table-wrap"><table>
    <thead><tr><th>Ticker</th><th>Date</th><th>Decision</th><th>Replay return %</th></tr></thead>
    <tbody>${body}</tbody>
  </table></div>`;
}

function candidateHtml(row) {
  if (!row) return "";
  const review = row.review
    ? `${escapeHtml(labelOf(row.review.verdict))} by ${escapeHtml(row.review.reviewer || "")}`
    : "";
  const status = humanizeEnum(row.status);
  return `<p class="muted small">Candidate ${escapeHtml(row.id || "")}${status ? ` · ${escapeHtml(status)}` : ""}${review ? ` · ${review}` : ""}</p>
    ${promptDetails(row.excerpt)}
    ${flagsHtml(row.flags)}`;
}

function workerCard(worker) {
  const live = worker.live || {};
  const activity = worker.last_activity
    ? `${escapeHtml(worker.last_activity.day || "")} ${escapeHtml(worker.last_activity.ticker || "")}${worker.last_activity.n != null ? ` · n=${escapeHtml(worker.last_activity.n)}` : ""}`
    : "";
  const candidates = (worker.candidates || []).map(candidateHtml).join("");
  const task = shown(worker.task);
  const liveBits = [
    live.id ? escapeHtml(live.id) : "",
    live.contract_ok === false ? "Contract broken" : "",
    activity,
  ].filter(Boolean).join(" · ");
  return `<article class="agent-monitor-card" data-status="${escapeHtml(worker.status || "")}">
    <header class="agent-monitor-card-head">
      <strong>${escapeHtml(labelOf(worker.id) || worker.id || "")}</strong>
      ${pill(worker.status)}
    </header>
    ${task ? `<p>${escapeHtml(task)}</p>` : ""}
    ${liveBits ? `<p class="muted small">${liveBits}</p>` : ""}
    ${promptDetails(live.excerpt)}
    ${flagsHtml(worker.flags)}
    ${candidates}
    ${worker.decision_prompt === false ? "" : decisionsHtml(worker.last_decisions)}
  </article>`;
}

function votesHtml(rows) {
  const list = Array.isArray(rows) ? rows : [];
  if (!list.length) return "";
  return list
    .map((row) => {
      const votes = (row.votes || [])
        .map((vote) => {
          const score = vote.score == null || vote.score === "" ? "" : vote.score;
          const reason = shown(vote.reason);
          return `${escapeHtml(labelOf(vote.name))}${score !== "" ? ` ${escapeHtml(score)}` : ""}${reason ? `: ${escapeHtml(reason)}` : ""}`;
        })
        .filter(Boolean)
        .join(" · ");
      return `<p><strong>${escapeHtml(row.ticker || "")}</strong> <span class="muted small">${votes}</span></p>`;
    })
    .join("");
}

function packetsHtml(rows) {
  const list = Array.isArray(rows) ? rows : [];
  if (!list.length) return "";
  return list
    .map((row) => {
      const bits = [
        shown(row.created_at),
        row.ticker,
        labelOf(row.kind),
        labelOf(row.verdict),
        shown(row.rationale),
      ].filter(Boolean);
      return `<p class="muted small">${bits.map((bit) => escapeHtml(bit)).join(" ")}</p>`;
    })
    .join("");
}

function attentionHtml(rows) {
  const list = Array.isArray(rows) ? rows : [];
  if (!list.length) return "";
  return `<ul class="agent-monitor-attention">${list.map((row) => {
    const text = String(row || "");
    const parts = text.split(":").map((part) => part.trim()).filter(Boolean);
    const label = parts.map((part) => labelOf(part) || shown(part)).filter(Boolean).join(": ");
    return label ? `<li>${escapeHtml(label)}</li>` : "";
  }).join("")}</ul>`;
}

function notesHtml(rows) {
  const list = Array.isArray(rows) ? rows : [];
  return list
    .map((row) => shown(row))
    .filter((row) => row && !/place[sd]? (an |or prepares an )?order/i.test(row) && !/does not place/i.test(row))
    .map((row) => `<p class="muted small">${escapeHtml(row)}</p>`)
    .join("");
}

export function renderAgentMonitorHtml(data) {
  const summary = data.summary || {};
  const objective = data.objective || {};
  const lab = data.lab || {};
  const grok = data.grok || {};
  const report = lab.report || {};
  const workers = (data.workers || []).map(workerCard).join("");
  const votes = votesHtml(data.last_scan_votes);
  const packets = packetsHtml(data.recent_packets);
  const labBits = [
    report.night_id ? `Night ${escapeHtml(report.night_id)}` : "",
    report.tokens != null && report.tokens !== "" ? `tokens ${escapeHtml(report.tokens)}` : "",
    report.spend_usd != null && report.spend_usd !== "" ? `spend ${escapeHtml(report.spend_usd)}` : "",
    report.parse_failure != null && report.parse_failure !== "" ? `parse failures ${escapeHtml(report.parse_failure)}` : "",
    report.shadows_installed ? "shadows installed" : "",
  ].filter(Boolean).join(" · ");
  const grokBits = [
    grok.mode ? `Mode ${escapeHtml(humanizeEnum(grok.mode) || grok.mode)}` : "",
    grok.model ? `model ${escapeHtml(grok.model)}` : "",
  ].filter(Boolean).join(" · ");
  return `<div class="agent-monitor-summary">
      <p>${pill("on_task")} ${summary.on_task ?? 0}
        ${pill("waiting_for_you")} ${summary.waiting_for_you ?? 0}
        ${pill("drifted")} ${summary.drifted ?? 0}
        ${pill("stale")} ${summary.stale ?? 0}
        ${pill("off")} ${summary.off ?? 0}</p>
      ${shown(objective.statement) ? `<p class="muted small">${escapeHtml(shown(objective.statement))}</p>` : ""}
      ${attentionHtml(summary.attention)}
    </div>
    <div class="agent-monitor-side">
      <article class="agent-monitor-card" data-status="${escapeHtml(lab.status || "")}">
        <header class="agent-monitor-card-head"><strong>Overnight lab</strong>${pill(lab.status)}</header>
        ${shown(lab.task) ? `<p>${escapeHtml(shown(lab.task))}</p>` : ""}
        ${labBits ? `<p class="muted small">${labBits}</p>` : ""}
        ${flagsHtml(lab.flags)}
      </article>
      <article class="agent-monitor-card" data-status="${escapeHtml(grok.status || "")}">
        <header class="agent-monitor-card-head"><strong>Grok specialist</strong>${pill(grok.status)}</header>
        ${shown(grok.task) ? `<p>${escapeHtml(shown(grok.task))}</p>` : ""}
        ${grokBits ? `<p class="muted small">${grokBits}</p>` : ""}
      </article>
    </div>
    ${votes ? `<h4>Last scan persona votes</h4>${votes}` : ""}
    <h4>Prompt workers</h4>
    <div class="agent-monitor-grid">${workers || "<p class='muted small'>No prompt workers.</p>"}</div>
    ${packets ? `<h4>Recent decision packets</h4>${packets}` : ""}
    ${notesHtml(data.notes)}
    <p class="muted small"><a href="/data#dataAgentsView">Open Tab agents to approve or reject</a></p>`;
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
      message: "Refresh after agents are seeded.",
    });
    return;
  }
  setAsyncState(panel, ASYNC_SUCCESS, { html: renderAgentMonitorHtml(data) });
}

export function bindAgentMonitor() {
  const panel = document.getElementById("agentMonitorPanel");
  const section = document.getElementById("agentMonitorSection");
  if (!panel && !section) return;
  document.getElementById("agentMonitorRefreshBtn")?.addEventListener("click", () => void refresh());
  loadWhenFoldOpens("agentMonitorSection", () => {
    void refresh();
  });
}
