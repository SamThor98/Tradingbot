/**
 * Manual override for Today and Debate tab agents.
 * Approve and reject write Sam's review verdict. Rollback restores a retired prompt.
 * Nothing here places an order.
 */

import { api } from "../modules/api.js";
import { escapeHtml } from "../modules/format.js";
import { loadWhenFoldOpens } from "../modules/afterTodayBoot.js";

function num(value, digits = 3) {
  const n = Number(value);
  return Number.isFinite(n) ? n.toFixed(digits) : "";
}

function human(value) {
  return String(value || "").replace(/_/g, " ").trim();
}

function versionLine(row, actions) {
  if (!row) return "<p class='muted small'>None</p>";
  const review = row.review
    ? `<span class="pill">${escapeHtml(row.review.verdict)}</span> <span class="muted small">${escapeHtml(row.review.reviewer || "")}</span>`
    : "";
  const bits = [];
  if (row.n != null) bits.push(`n=${escapeHtml(row.n ?? "—")}`);
  if (row.n_live != null) bits.push(`live ${row.n_live}`);
  if (row.n_replay != null) bits.push(`replay ${row.n_replay}`);
  if (Number.isFinite(Number(row.primary_score))) bits.push(`${human(row.primary_metric) || "score"} ${num(row.primary_score)}`);
  if (Number.isFinite(Number(row.spy_sortino))) bits.push(`SPY Sortino ${num(row.spy_sortino)}`);
  if (Number.isFinite(Number(row.spy_max_drawdown))) bits.push(`SPY max DD ${num(row.spy_max_drawdown)}`);
  if (row.sample_status) bits.push(human(row.sample_status));
  if (Number.isFinite(Number(row.spy_total_return))) bits.push(`SPY ${num(row.spy_total_return)}`);
  if (Number.isFinite(Number(row.excess_vs_spy && row.excess_vs_spy.shrunk))) bits.push(`excess ${num(row.excess_vs_spy.shrunk, 4)}`);
  if (Number.isFinite(Number(row.selection_vs_pool && row.selection_vs_pool.shrunk))) bits.push(`selection ${num(row.selection_vs_pool.shrunk, 4)}`);
  if (Number.isFinite(Number(row.edge_vs_baseline))) bits.push(`edge ${num(row.edge_vs_baseline)}`);
  if (Number.isFinite(Number(row.max_drawdown))) bits.push(`max DD ${num(row.max_drawdown)}`);
  if (row.edge_vs_live) bits.push(row.edge_vs_live);
  if (row.decision_prompt === false) bits.push("non-decision");
  else if (row.not_scored_reason) bits.push(human(row.not_scored_reason));
  else if (row.degenerate) bits.push("no-variance");
  if (row.sample_status === "insufficient" || (row.excess_vs_spy && row.excess_vs_spy.status === "insufficient")) bits.push("insufficient");
  return `<p><span class="pill">${escapeHtml(row.status || "")}</span> <code>${escapeHtml(row.id || "")}</code></p>
    <p class="muted small">${escapeHtml(bits.join(" | "))}</p>
    <p class="muted small">${review}</p>
    <p class="muted small">${escapeHtml(row.rationale || "")}</p>
    <div class="inline-form compact">${actions}</div>`;
}

function actionButtons(tab, row, kind) {
  if (!row) return "";
  const id = escapeHtml(row.id || "");
  const tabId = escapeHtml(tab);
  if (kind === "shadow" || kind === "pending") {
    return `<button type="button" class="btn small primary" data-tab-agent-action="approve" data-tab="${tabId}" data-version-id="${id}">Approve</button>
      <button type="button" class="btn small secondary" data-tab-agent-action="reject" data-tab="${tabId}" data-version-id="${id}">Reject</button>`;
  }
  if (kind === "retired") {
    return `<button type="button" class="btn small secondary" data-tab-agent-action="rollback" data-tab="${tabId}" data-version-id="${id}">Rollback</button>`;
  }
  return "";
}

function renderDigest(digest) {
  if (!digest) return "";
  const tabs = (digest.tabs || [])
    .map((tab) => {
      const live = (tab.live || [])
        .map(
          (row) =>
            `${human(row.prompt_key)} ${row.version_id || ""}${row.n != null ? ` n=${row.n}` : ""}${row.n_live != null ? ` live ${row.n_live}` : ""}${row.n_replay != null ? ` replay ${row.n_replay}` : ""}${row.primary_score != null ? ` ${human(row.primary_metric)} ${row.primary_score}` : ""}`,
        )
        .join("; ");
      const events = (tab.events || []).map((row) => row.action).join(", ") || "none";
      return `<p><strong>${escapeHtml(tab.tab_id || "")}</strong> ${escapeHtml(live || "no live score")} | events: ${escapeHtml(events)}</p>`;
    })
    .join("");
  const errors = (digest.errors || []).map((row) => `${row.tab_id}: ${row.error}`).join("; ");
  return `<p class="muted small">Latest digest ${escapeHtml(digest.day || "")}</p>${tabs}${
    errors ? `<p class="error">${escapeHtml(errors)}</p>` : ""
  }`;
}

function render(board) {
  const tabs = (board.tabs || [])
    .map((tab) => {
      const prompts = (tab.prompts || [])
        .map((group) => {
          const pending = (group.pending || [])
            .map((row) => versionLine(row, actionButtons(tab.tab_id, row, "pending")))
            .join("");
          const retired = (group.retired || [])
            .map((row) => versionLine(row, actionButtons(tab.tab_id, row, "retired")))
            .join("");
          return `<h4>${escapeHtml(human(group.prompt_key))}</h4>
            <p class="muted small">Live</p>
            ${versionLine(group.live, "")}
            <p class="muted small">Shadow</p>
            ${versionLine(group.shadow, actionButtons(tab.tab_id, group.shadow, "shadow"))}
            ${pending ? `<p class="muted small">Pending</p>${pending}` : ""}
            ${retired ? `<p class="muted small">Retired</p>${retired}` : ""}`;
        })
        .join("");
      const waiting = tab.pending_reviews || [];
      const waitingText = waiting.length
        ? waiting
            .map((row) => `${human(row.prompt_key)} ${row.id || ""}${row.n != null ? ` n=${row.n}` : ""}`)
            .join("; ")
        : "None";
      return `<section class="card">
        <h3>${escapeHtml(human(tab.tab_id))}</h3>
        <p class="muted small">Pending reviews: ${escapeHtml(waitingText)}</p>
        ${prompts || ""}
      </section>`;
    })
    .join("");
  return `${renderDigest(board.digest)}<div id="tabAgentsStatus" class="muted small" aria-live="polite"></div>${tabs}`;
}

async function refresh() {
  const panel = document.getElementById("tabAgentsPanel");
  if (!panel) return;
  const out = await api.get("/api/tab-agents", { timeoutMs: 420000 });
  if (!out.ok) {
    panel.innerHTML = `<p class="error">${escapeHtml(out.error || "Could not load tab agents.")}</p>`;
    return;
  }
  panel.innerHTML = render(out.data || {});
}

export function bindTabAgents() {
  document.getElementById("tabAgentsRefreshBtn")?.addEventListener("click", () => void refresh());
  document.getElementById("tabAgentsPanel")?.addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-tab-agent-action]");
    if (!btn) return;
    const action = btn.getAttribute("data-tab-agent-action");
    const tab = btn.getAttribute("data-tab");
    const versionId = btn.getAttribute("data-version-id");
    const out = await api.post(`/api/tab-agents/${tab}/${action}`, { version_id: versionId });
    const status = document.getElementById("tabAgentsStatus");
    if (!out.ok && status) {
      status.innerHTML = `<span class="error">${escapeHtml(out.error || "Request failed.")}</span>`;
    } else if (status) {
      status.textContent = "";
    }
    await refresh();
  });
  loadWhenFoldOpens("tabAgentsSection", () => {
    void refresh();
  });
}
