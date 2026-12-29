/**
 * Scheduled-job heartbeat. Read-only.
 *
 * Shows the last success this app can see in logs and status files, and
 * flags a job whose expected window passed with no success (the PC was off).
 */

import { buildOperatorAlertHtml } from "../modules/asyncState.js";
import { escapeHtml, safeText } from "../modules/format.js";

const BODY_ID = "jobHeartbeatBody";
const SUMMARY_ID = "jobHeartbeatSummary";

const STATUS_LABEL = {
  ok: "On time",
  waiting: "In window",
  missed: "Missed",
  disabled: "Off",
  not_visible: "Not on this machine",
};

function statusTone(status) {
  if (status === "ok") return "ok";
  if (status === "missed") return "bad";
  if (status === "waiting") return "warn";
  return "neutral";
}

function formatWhen(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return safeText(value);
  const formatted = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
  return `${formatted} ET`;
}

/**
 * @param {object} payload API data object
 * @returns {string}
 */
export function renderJobHeartbeatHtml(payload) {
  const data = payload && typeof payload === "object" ? payload : {};
  const jobs = Array.isArray(data.jobs) ? data.jobs : [];
  if (!jobs.length) {
    return buildOperatorAlertHtml({
      tone: "neutral",
      headline: "No scheduled jobs to show.",
      detail: "The heartbeat list was empty.",
    });
  }
  const rows = jobs
    .map((job) => {
      const tone = statusTone(job.status);
      const label = STATUS_LABEL[job.status] || safeText(job.status);
      const when = escapeHtml(formatWhen(job.last_success));
      return `<tr data-job="${escapeHtml(safeText(job.id))}" data-status="${escapeHtml(safeText(job.status))}">
        <td><strong>${escapeHtml(safeText(job.label))}</strong><div class="muted">${escapeHtml(safeText(job.expected))}</div></td>
        <td class="mono-nums">${when}</td>
        <td data-tone="${tone}">${escapeHtml(label)}</td>
        <td>${escapeHtml(safeText(job.detail))}</td>
      </tr>`;
    })
    .join("");
  return `<div class="table-wrap"><table class="job-heartbeat-table">
    <thead><tr><th>Job</th><th>Last success</th><th>Status</th><th>Note</th></tr></thead>
    <tbody>${rows}</tbody>
  </table></div>`;
}

function paintSummary(data) {
  const el = document.getElementById(SUMMARY_ID);
  if (!el) return;
  const missed = Number(data.missed_count) || 0;
  const labels = Array.isArray(data.missed_labels) ? data.missed_labels.join(", ") : "";
  const head = missed ? `${missed} missed: ${labels}.` : "No missed windows in the jobs this machine can see.";
  el.textContent = [head, data.clock_note].filter(Boolean).join(" ");
}

export async function refreshJobHeartbeat() {
  const body = document.getElementById(BODY_ID);
  if (!body) return;
  const prior = body.getAttribute("data-state");
  if (prior === "success" || prior === "empty") {
    body.setAttribute("data-refreshing", "true");
  } else {
    body.setAttribute("data-state", "loading");
    body.innerHTML = "<p class=\"muted\">Reading job logs…</p>";
  }
  const { api } = await import("../modules/api.js");
  const out = await api.get("/api/job-heartbeat");
  body.removeAttribute("data-refreshing");
  if (!out?.ok) {
    body.setAttribute("data-state", "error");
    body.innerHTML = buildOperatorAlertHtml({
      headline: "Job heartbeat did not load.",
      detail: safeText(out?.error || "Request failed."),
      retry: true,
      retryAttr: "data-job-heartbeat-retry",
    });
    return;
  }
  const data = out.data || {};
  paintSummary(data);
  const jobs = Array.isArray(data.jobs) ? data.jobs : [];
  body.setAttribute("data-state", jobs.length ? "success" : "empty");
  body.innerHTML = renderJobHeartbeatHtml(data);
}

export function mountJobHeartbeat() {
  const refresh = document.getElementById("jobHeartbeatRefresh");
  if (refresh && refresh.dataset.bound !== "true") {
    refresh.dataset.bound = "true";
    refresh.addEventListener("click", () => {
      void refreshJobHeartbeat();
    });
  }
  const body = document.getElementById(BODY_ID);
  if (body && body.dataset.bound !== "true") {
    body.dataset.bound = "true";
    body.addEventListener("click", (event) => {
      const target = event.target;
      if (target && target.closest && target.closest("[data-job-heartbeat-retry]")) {
        void refreshJobHeartbeat();
      }
    });
  }
  if (document.body.classList.contains("ui-screen-diagnostics")) {
    void refreshJobHeartbeat();
  }
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mountJobHeartbeat);
  } else {
    mountJobHeartbeat();
  }
}
