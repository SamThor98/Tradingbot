/**
 * Loads the Today decision inbox from /api/decision-inbox.
 */

import { api } from "../modules/api.js";
import { decisionInboxHtml } from "../modules/decisionInbox.js";
import { captureFocus, restoreFocus } from "../modules/focusKeeper.js";
import { htmlText } from "../modules/format.js";

let selectedId = "";
let _inboxGen = 0;
let paintedPayload = {};
/** Unsent form values by item id, so a refresh cannot discard typed notes. */
const drafts = new Map();
const DRAFT_FIELDS = ["action", "note", "challenge"];

function host() {
  return document.getElementById("decisionInboxBody");
}

function formField(form, name) {
  return form.querySelector(`[name="${name}"]`);
}

function scanClock(payload, id) {
  return (payload.items || []).find((row) => row?.id === id)?.scan_at || "";
}

function stashDraft(body) {
  const form = body.querySelector("[data-inbox-form]");
  if (!form) return;
  const id = form.getAttribute("data-inbox-form") || "";
  const values = Object.fromEntries(DRAFT_FIELDS.map((name) => [name, formField(form, name)?.value || ""]));
  if (!values.note && !values.challenge) {
    drafts.delete(id);
    return;
  }
  // Keep the clock the note was first written against.
  drafts.set(id, { ...values, scanAt: drafts.get(id)?.scanAt ?? scanClock(paintedPayload, id) });
}

function restoreDraft(body, payload) {
  const form = body.querySelector("[data-inbox-form]");
  const id = form?.getAttribute("data-inbox-form") || "";
  const values = drafts.get(id);
  if (!values) return;
  DRAFT_FIELDS.forEach((name) => {
    const field = formField(form, name);
    if (field) field.value = values[name];
  });
  if (values.scanAt !== scanClock(payload, id)) {
    showStatus("The scan changed after you started this note. Check the evidence above before recording.");
  }
}

function paint(body, payload) {
  stashDraft(body);
  const focus = captureFocus(body);
  body.innerHTML = decisionInboxHtml(payload, selectedId);
  restoreDraft(body, payload);
  paintedPayload = payload;
  bind(body, payload);
  restoreFocus(body, focus);
}

/** The live region sits outside the body so a repaint cannot wipe the message. */
function showStatus(message, isError = false) {
  const status = document.querySelector("#decisionInboxSection [data-inbox-status]");
  if (!status) return;
  status.className = isError ? "error" : "muted";
  status.textContent = message;
}

function bind(body, payload) {
  body.querySelectorAll("[data-inbox-id]").forEach((btn) => {
    btn.addEventListener("click", () => {
      selectedId = btn.getAttribute("data-inbox-id") || "";
      showStatus("");
      paint(body, payload);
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
    if (!out.ok) {
      showStatus(out.user_message || out.error || "Record failed.", true);
      return;
    }
    showStatus("Decision recorded. No order was placed.");
    form.reset();
    drafts.delete(item.id);
    void refreshDecisionInbox();
  });
}

export async function refreshDecisionInbox() {
  const body = host();
  if (!body) return;
  const gen = ++_inboxGen;
  body.setAttribute("aria-busy", "true");
  const out = await api.get("/api/decision-inbox", { timeoutMs: 30000 });
  // A slower, older reply must not replace a newer as_of.
  if (gen !== _inboxGen) return;
  const section = document.getElementById("decisionInboxSection");
  if (!out.ok) {
    if (section) section.dataset.state = "error";
    const missing = Number(out.status) === 404;
    const message = missing
      ? "Decision inbox API is not on this running process. Static UI can load, but records stay unavailable until the operator restarts the dashboard."
      : out.user_message || out.error || "Decision inbox failed.";
    stashDraft(body);
    const focus = captureFocus(body);
    body.innerHTML = `<p class="cio-briefing-kicker">Decision inbox</p>
      <div class="research-desk-retained-error" role="status"><p class="error">${htmlText(message)}</p>
      <button type="button" class="btn small secondary" data-inbox-retry>Retry</button></div>`;
    body.querySelector("[data-inbox-retry]")?.addEventListener("click", () => {
      void refreshDecisionInbox();
    });
    restoreFocus(body, focus);
    body.removeAttribute("aria-busy");
    return;
  }
  const payload = out.data || {};
  if (!selectedId && Array.isArray(payload.items) && payload.items[0]) selectedId = payload.items[0].id;
  if (section) section.dataset.state = Array.isArray(payload.items) && payload.items.length ? "success" : "empty";
  paint(body, payload);
  body.removeAttribute("aria-busy");
}

export function bootDecisionInbox() {
  if (!document.getElementById("decisionInboxSection")) return;
  void refreshDecisionInbox();
  document.getElementById("refreshBtn")?.addEventListener("click", () => {
    void refreshDecisionInbox();
  });
  window.addEventListener("desk_data_change", () => {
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
