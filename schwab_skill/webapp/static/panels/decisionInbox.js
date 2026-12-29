/**
 * Loads the Today decision inbox from /api/decision-inbox.
 */

import { api } from "../modules/api.js";
import { decisionInboxHtml } from "../modules/decisionInbox.js";

let selectedId = "";

function host() {
  return document.getElementById("decisionInboxBody");
}

function bind(body, payload) {
  body.querySelectorAll("[data-inbox-id]").forEach((btn) => {
    btn.addEventListener("click", () => {
      selectedId = btn.getAttribute("data-inbox-id") || "";
      body.innerHTML = decisionInboxHtml(payload, selectedId);
      bind(body, payload);
    });
  });
  const form = body.querySelector("[data-inbox-form]");
  form?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const item = (payload.items || []).find((row) => row.id === selectedId) || (payload.items || [])[0];
    if (!item) return;
    const fields = new FormData(form);
    const out = await api.post("/api/decision-inbox", {
      ticker: item.ticker,
      action: String(fields.get("action") || ""),
      note: String(fields.get("note") || ""),
      challenge: String(fields.get("challenge") || "") || null,
      item_id: item.id,
      scan_at: item.scan_at,
    });
    const status = body.querySelector("[data-inbox-status]") || document.createElement("p");
    status.setAttribute("data-inbox-status", "1");
    status.className = out.ok ? "muted" : "error";
    status.textContent = out.ok ? "Decision recorded. No order was placed." : out.user_message || out.error || "Record failed.";
    if (!status.parentElement) body.appendChild(status);
    if (out.ok) void refreshDecisionInbox();
  });
}

export async function refreshDecisionInbox() {
  const body = host();
  if (!body) return;
  body.setAttribute("aria-busy", "true");
  const out = await api.get("/api/decision-inbox", { timeoutMs: 30000 });
  const section = document.getElementById("decisionInboxSection");
  if (!out.ok) {
    if (section) section.dataset.state = "error";
    const missing = Number(out.status) === 404;
    const message = missing
      ? "Decision inbox API is not on this running process. Static UI can load, but records stay unavailable until the operator restarts the dashboard."
      : out.user_message || out.error || "Decision inbox failed.";
    body.innerHTML = `<p class="error">${message}</p>
      <button type="button" class="btn small secondary" data-inbox-retry>Retry</button>`;
    body.querySelector("[data-inbox-retry]")?.addEventListener("click", () => {
      void refreshDecisionInbox();
    });
    body.removeAttribute("aria-busy");
    return;
  }
  const payload = out.data || {};
  if (!selectedId && Array.isArray(payload.items) && payload.items[0]) selectedId = payload.items[0].id;
  if (section) section.dataset.state = Array.isArray(payload.items) && payload.items.length ? "success" : "empty";
  body.innerHTML = decisionInboxHtml(payload, selectedId);
  bind(body, payload);
  body.removeAttribute("aria-busy");
}

export function bootDecisionInbox() {
  if (!document.getElementById("decisionInboxSection")) return;
  void refreshDecisionInbox();
  document.getElementById("refreshBtn")?.addEventListener("click", () => {
    void refreshDecisionInbox();
  });
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootDecisionInbox);
  } else {
    bootDecisionInbox();
  }
}
