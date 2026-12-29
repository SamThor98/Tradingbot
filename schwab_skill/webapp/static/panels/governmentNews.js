/**
 * Government-news headline tracker. Read-only.
 *
 * Tags are keyword matches from the server. Stage 2 flags are the existing
 * Stage 2 check on each sector ETF. This panel does not trade.
 */

import { buildOperatorAlertHtml } from "../modules/asyncState.js";
import { escapeHtml, safeHttpUrl, safeText } from "../modules/format.js";

const BODY_ID = "governmentNewsBody";
const SOURCE_ID = "governmentNewsSource";

function stage2Label(flag) {
  if (flag === true) return "In Stage 2";
  if (flag === false) return "Not in Stage 2";
  return "Unavailable";
}

function stage2Tone(flag) {
  if (flag === true) return "ok";
  if (flag === false) return "bad";
  return "warn";
}

/**
 * @param {object} payload API data object
 * @returns {string}
 */
export function renderGovernmentNewsHtml(payload) {
  const data = payload && typeof payload === "object" ? payload : {};
  const items = Array.isArray(data.items) ? data.items : [];
  if (!items.length) {
    return buildOperatorAlertHtml({
      tone: "neutral",
      headline: "No tagged headlines.",
      detail: "Nothing in this batch matched the keyword subject list.",
    });
  }
  const rows = items
    .map((item) => {
      const subjects = (item.subjects || [])
        .map((subject) => {
          const words = (subject.matched_keywords || []).join(", ");
          return `<div><strong>${escapeHtml(safeText(subject.label))}</strong> <span class="muted">matched ${escapeHtml(words)}</span></div>`;
        })
        .join("");
      const sectors = (item.sectors || [])
        .map((sector) => {
          const tone = stage2Tone(sector.stage2);
          const extra = sector.stage2_error
            ? `<span class="muted">${escapeHtml(safeText(sector.stage2_error))}</span>`
            : "";
          const fromThemes = sector.etf_source === "themes" ? " themes file" : "";
          return `<div class="gov-news-sector" data-tone="${tone}"><span class="mono-nums">${escapeHtml(safeText(sector.etf))}</span> ${escapeHtml(safeText(sector.label))} — ${stage2Label(sector.stage2)}${fromThemes ? `<span class="muted">${escapeHtml(fromThemes)}</span>` : ""} ${extra}</div>`;
        })
        .join("");
      const when = item.published_at ? escapeHtml(safeText(item.published_at)) : "";
      const outlet = item.outlet ? escapeHtml(safeText(item.outlet)) : "";
      const headline = escapeHtml(safeText(item.headline));
      const href = safeHttpUrl(item.url);
      const title = href
        ? `<a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">${headline}</a>`
        : headline;
      return `<tr>
        <td>${title}<div class="muted gov-news-meta">${outlet}${outlet && when ? " · " : ""}${when}</div></td>
        <td>${subjects}</td>
        <td>${sectors}</td>
      </tr>`;
    })
    .join("");
  const quality =
    data.data_quality && data.data_quality !== "ok"
      ? `<p class="gov-news-quality" data-tone="warn">Stage 2 data quality: ${escapeHtml(safeText(data.data_quality))}. ${(data.stage2_errors || []).map((line) => escapeHtml(safeText(line))).join(" ")}</p>`
      : "";
  const freshnessNote =
    data.freshness === "stale"
      ? `<p class="stale-data-warning" role="status">Showing a stale headline snapshot while a refresh runs.</p>`
      : data.freshness === "cached"
        ? `<p class="muted small" role="status">Showing a cached headline snapshot.</p>`
        : "";
  return `${freshnessNote}${quality}<div class="table-wrap"><table class="gov-news-table">
    <thead><tr><th>Headline</th><th>Subjects</th><th>Sectors and Stage 2</th></tr></thead>
    <tbody>${rows}</tbody>
  </table></div>`;
}

function paintSource(data) {
  const el = document.getElementById(SOURCE_ID);
  if (!el) return;
  const parts = [data.source_detail, data.needs, data.themes_note].filter(Boolean);
  el.textContent = parts.join(" ");
}

let newsPolls = 0;
const NEWS_POLL_MAX = 8;

export async function refreshGovernmentNews() {
  const body = document.getElementById(BODY_ID);
  if (!body) return;
  if (!body.dataset.readyShell) {
    body.setAttribute("data-state", "loading");
    body.innerHTML = "<p class=\"muted\">Headline snapshot loading. System stays usable while this finishes.</p>";
  }
  const { api } = await import("../modules/api.js");
  const out = await api.get("/api/government-news");
  if (!out?.ok) {
    body.setAttribute("data-state", "error");
    body.innerHTML = buildOperatorAlertHtml({
      headline: "Government news did not load.",
      detail: safeText(out?.error || "Request failed."),
      retry: true,
      retryAttr: "data-gov-news-retry",
    });
    return;
  }
  const data = out.data || {};
  paintSource(data);
  body.dataset.readyShell = "1";
  if (data.freshness === "pending") {
    body.setAttribute("data-state", "loading");
    body.innerHTML = "<p class=\"muted\">Headline compute is running in the background. This panel does not trade.</p>";
    window.setTimeout(() => {
      void refreshGovernmentNews();
    }, 1500);
    return;
  }
  if (data.freshness === "error" || data.source === "error") {
    body.setAttribute("data-state", "error");
    body.innerHTML = buildOperatorAlertHtml({
      headline: "Headline refresh failed.",
      detail: safeText(data.disclaimer || "The background headline compute did not finish."),
      retry: true,
      retryAttr: "data-gov-news-retry",
    });
    return;
  }
  const items = Array.isArray(data.items) ? data.items : [];
  body.setAttribute(
    "data-state",
    data.freshness === "stale" || data.freshness === "cached"
      ? data.freshness === "stale"
        ? "stale"
        : "partial"
      : items.length
        ? "success"
        : "empty",
  );
  body.innerHTML = renderGovernmentNewsHtml(data);
  if (data.freshness === "stale" || data.freshness === "cached") {
    if (newsPolls < NEWS_POLL_MAX) {
      newsPolls += 1;
      window.setTimeout(() => {
        void refreshGovernmentNews();
      }, 4000);
    }
  } else {
    newsPolls = 0;
  }
}

export function mountGovernmentNews() {
  const refresh = document.getElementById("governmentNewsRefresh");
  if (refresh && refresh.dataset.bound !== "true") {
    refresh.dataset.bound = "true";
    refresh.addEventListener("click", () => {
      void refreshGovernmentNews();
    });
  }
  const body = document.getElementById(BODY_ID);
  if (body && body.dataset.bound !== "true") {
    body.dataset.bound = "true";
    body.addEventListener("click", (event) => {
      const target = event.target;
      if (target && target.closest && target.closest("[data-gov-news-retry]")) {
        void refreshGovernmentNews();
      }
    });
  }
  if (document.body.classList.contains("ui-screen-diagnostics")) {
    void refreshGovernmentNews();
  }
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mountGovernmentNews);
  } else {
    mountGovernmentNews();
  }
}
