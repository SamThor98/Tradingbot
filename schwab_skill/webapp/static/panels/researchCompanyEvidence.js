/**
 * Hosts the SEC earnings calendar (Earnings tab) and the company financing,
 * profit bridge, and annual cash views (Company tab). Read-only GETs.
 */

import { api } from "../modules/api.js";
import { deskAsOf, withDeskAsOf } from "../modules/deskAsOf.js";
import {
  CALENDAR_PATH,
  COMPANY_VIEWS,
  UNIVERSE_PATH,
  calendarHtml,
  companyOptionsHtml,
  companyViewHtml,
  noticeHtml,
  reasonText,
} from "../modules/researchCompanyEvidence.js";

const TIMEOUT_MS = 30000;
let calendarState = "idle";
let calendarPath = "";
let universeState = "idle";
let companyGen = 0;
let companyAsOf = null;
let activeView = COMPANY_VIEWS[0].id;

const byId = (id) => document.getElementById(id);

async function fetchPayload(path) {
  try {
    const result = await api.get(path, { timeoutMs: TIMEOUT_MS });
    if (result?.ok) return { payload: result.data };
    return { error: result?.user_message || result?.error || "Request failed." };
  } catch (err) {
    return { error: err?.message || "Request failed." };
  }
}

export async function loadCalendar() {
  const body = byId("researchSecCalendarBody");
  const path = withDeskAsOf(CALENDAR_PATH);
  if (!body || (path === calendarPath && calendarState !== "idle")) return;
  if (path !== calendarPath) body.innerHTML = noticeHtml("Loading the earnings calendar.", "loading");
  calendarPath = path;
  calendarState = "loading";
  body.setAttribute("aria-busy", "true");
  const { payload, error } = await fetchPayload(path);
  if (path !== calendarPath) return; // the cutoff changed while this was loading
  body.innerHTML = error ? noticeHtml(`Could not load. ${error}`, "error") : calendarHtml(payload);
  body.removeAttribute("aria-busy");
  // Errors and closed payloads retry the next time the tab opens.
  calendarState = ["ok", "partial"].includes(payload?.status) ? "done" : "idle";
}

export async function loadUniverse() {
  const select = byId("researchSecCompanyTicker");
  const body = byId("researchSecCompanyBody");
  if (!select || !body || universeState !== "idle") return;
  universeState = "loading";
  const { payload, error } = await fetchPayload(UNIVERSE_PATH);
  if (error || payload?.status !== "ok") {
    universeState = "idle";
    body.innerHTML = noticeHtml(error ? `Could not load. ${error}` : `Unavailable. ${reasonText(payload?.reason)}`, "error");
    return;
  }
  select.innerHTML = companyOptionsHtml(payload.rows);
  byId("researchSecCompanyLoad")?.removeAttribute("disabled");
  universeState = "done";
}

function syncViewButtons() {
  document.querySelectorAll("[data-sec-company-view]").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.secCompanyView === activeView));
  });
}

export async function loadCompanyView() {
  const body = byId("researchSecCompanyBody");
  const ticker = byId("researchSecCompanyTicker")?.value || "";
  const view = COMPANY_VIEWS.find((item) => item.id === activeView);
  if (!body || !ticker || !view) return;
  const gen = ++companyGen;
  companyAsOf = deskAsOf();
  body.setAttribute("aria-busy", "true");
  body.innerHTML = noticeHtml(`Loading ${ticker} ${view.label.toLowerCase()}.`, "loading");
  const { payload, error } = await fetchPayload(withDeskAsOf(`${view.path}?ticker=${encodeURIComponent(ticker)}`, companyAsOf));
  if (gen !== companyGen) return; // a newer request owns the panel
  body.innerHTML = error ? noticeHtml(`Could not load. ${error}`, "error") : companyViewHtml(view.id, payload);
  body.removeAttribute("aria-busy");
}

function onTab(tab) {
  if (tab === "earnings") void loadCalendar();
  if (tab !== "company") return;
  void loadUniverse();
  if (companyAsOf !== null && companyAsOf !== deskAsOf()) void loadCompanyView();
}

export function bootResearchCompanyEvidence() {
  const form = byId("researchSecCompanyForm");
  if (!form && !byId("researchSecCalendarBody")) return;
  form?.addEventListener("submit", (event) => {
    event.preventDefault();
    void loadCompanyView();
  });
  byId("researchSecCompanyTicker")?.addEventListener("change", () => {
    void loadCompanyView();
  });
  document.querySelectorAll("[data-sec-company-view]").forEach((button) => {
    button.addEventListener("click", () => {
      activeView = button.dataset.secCompanyView;
      syncViewButtons();
      void loadCompanyView();
    });
  });
  window.addEventListener("research_tab_change", (event) => onTab(event.detail?.tab));
  // The tab may already be open when this module runs.
  if (byId("researchEarningsSection")?.classList.contains("research-tab-hidden") === false) onTab("earnings");
  if (byId("researchCompanySection")?.classList.contains("research-tab-hidden") === false) onTab("company");
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootResearchCompanyEvidence);
  } else {
    bootResearchCompanyEvidence();
  }
}
