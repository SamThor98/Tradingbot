/**
 * Today prompt agent. Approve / reject / rollback are explicit.
 * The primary number is the shared risk-adjusted score, not win rate.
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

function statCell(block) {
  if (!block || block.mean == null) return "";
  const weeks = block.n_weeks != null ? ` w${block.n_weeks}` : "";
  return `${num(block.shrunk, 4)} <span class="muted small">${escapeHtml(block.status || "")}${escapeHtml(weeks)}</span>`;
}

function renderInto(panelId, data, changes, onText) {
  const panel = document.getElementById(panelId);
  if (!panel) return;
  const on = onText;
  const versions = (data.score && data.score.versions) || [];
  const rows = versions
    .map((row) => `<tr>
      <td><code>${escapeHtml(row.version_id)}</code></td>
      <td>${escapeHtml(human(row.prompt_key))}</td>
      <td>${escapeHtml(row.n ?? "")}${row.n_live != null || row.n_replay != null ? ` <span class="muted small">live ${escapeHtml(row.n_live ?? "")} / replay ${escapeHtml(row.n_replay ?? "")}</span>` : ""}</td>
      <td>${escapeHtml(human(row.sample_status) || (row.sufficient ? "readable" : ""))}</td>
      <td>${row.not_scored_reason ? escapeHtml(human(row.not_scored_reason)) : row.primary_unbounded ? "unbounded" : num(row.primary_score)} <span class="muted small">${escapeHtml(human(row.primary_metric))}</span></td>
      <td>${row.primary_metric === "brier" ? "" : num(row.spy_sortino)}</td>
      <td>${num(row.spy_total_return, 3)}</td>
      <td>${statCell(row.excess_vs_spy)}</td>
      <td>${statCell(row.selection_vs_pool)}</td>
      <td>${num(row.max_drawdown, 3)}</td>
      <td>${row.primary_metric === "brier" ? "" : num(row.spy_max_drawdown, 3)}</td>
      <td>${escapeHtml(row.max_drawdown_duration_days ?? "")}</td>
      <td>${row.win_rate == null ? "" : `${(Number(row.win_rate) * 100).toFixed(1)}%`}</td>
      <td>${num(row.avg_realized_return_pct, 2)}</td>
    </tr>`)
    .join("");
  const comparisons = ((data.score && data.score.comparisons) || [])
    .map((row) => `${escapeHtml(row.version_id)}: ${escapeHtml(row.edge_vs_live)}`)
    .join("; ");
  const prompts = (data.prompts || [])
    .map((group) => {
      const bits = [group.live, group.shadow, ...(group.pending || []), ...(group.retired || []).slice(-2)]
        .filter(Boolean)
        .map((row) => {
          const id = escapeHtml(row.id);
          let actions = "";
          if (row.status === "pending" || row.status === "shadow") {
            actions = `<button type="button" class="btn small primary" data-agent-action="approve" data-version-id="${id}">Approve</button>
              <button type="button" class="btn small secondary" data-agent-action="reject" data-version-id="${id}">Reject</button>`;
            if (row.status === "pending") {
              actions += `<button type="button" class="btn small secondary" data-agent-action="shadow" data-version-id="${id}">Shadow</button>`;
            }
          } else if (row.status === "retired") {
            actions = `<button type="button" class="btn small secondary" data-agent-action="rollback" data-version-id="${id}">Roll back</button>`;
          }
          return `<p><span class="pill">${escapeHtml(human(row.status))}</span> <code>${id}</code> ${escapeHtml(human(row.prompt_key))}</p>
            <p class="muted small">${escapeHtml(row.rationale || "")}</p>
            <div class="inline-form compact">${actions}</div>`;
        })
        .join("");
      return `<h4>${escapeHtml(human(group.prompt_key))}</h4>${bits}`;
    })
    .join("");
  const feed = (changes || [])
    .slice()
    .reverse()
    .slice(0, 8)
    .map((row) => `<pre class="small">${escapeHtml(row.summary || "")}</pre>`)
    .join("");
  panel.innerHTML = `<p class="muted small">${escapeHtml(on)}</p>
    <h4>Change reports</h4>
    ${feed || ""}
    <div class="table-wrap"><table>
      <thead><tr><th>Version</th><th>Prompt</th><th>n</th><th>Sample</th><th>Score</th><th>SPY Sortino</th><th>SPY</th><th>Excess</th><th>Selection</th><th>Max DD</th><th>SPY max DD</th><th>DD days</th><th>Win rate</th><th>Avg return</th></tr></thead>
      <tbody>${rows}</tbody>
    </table></div>
    <p class="muted small">${escapeHtml(comparisons)}</p>
    ${prompts}`;
}

async function refresh(tab, panelId, onText) {
  const panel = document.getElementById(panelId);
  if (!panel) return;
  const [out, changes] = await Promise.all([
    api.get(`/api/tab-agent/${tab}`, { timeoutMs: 420000 }),
    api.get("/api/tab-agent/changes"),
  ]);
  if (!out.ok) {
    panel.innerHTML = `<p class="error">${escapeHtml(out.error || "Could not load the agent.")}</p>`;
    return;
  }
  const rows = ((changes.data && changes.data.changes) || []).filter((row) => row.tab_id === tab);
  renderInto(panelId, out.data || {}, rows, onText);
}

function bind(tab, refreshId, proposeId, panelId, onText) {
  document.getElementById(refreshId)?.addEventListener("click", () => void refresh(tab, panelId, onText));
  document.getElementById(proposeId)?.addEventListener("click", async () => {
    await api.post(`/api/tab-agent/${tab}/propose`, {});
    await refresh(tab, panelId, onText);
  });
  document.getElementById(panelId)?.addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-agent-action]");
    if (!btn) return;
    await api.post(`/api/tab-agent/${tab}/${btn.getAttribute("data-agent-action")}`, {
      version_id: btn.getAttribute("data-version-id"),
    });
    await refresh(tab, panelId, onText);
  });
  const foldId = tab === "debate" ? "debateTabAgent" : "todayTabAgent";
  loadWhenFoldOpens(foldId, () => {
    void refresh(tab, panelId, onText);
  });
}

export function bindTodayTabAgent() {
  bind(
    "today",
    "todayAgentRefreshBtn",
    "todayAgentProposeBtn",
    "todayTabAgentPanel",
    "",
  );
  bind(
    "debate",
    "debateAgentRefreshBtn",
    "debateAgentProposeBtn",
    "debateTabAgentPanel",
    "",
  );
}
