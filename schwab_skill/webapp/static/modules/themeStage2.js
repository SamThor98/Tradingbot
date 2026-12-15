/**
 * Read-only Stage 2 table for themes and sector ETFs.
 * The flag comes from the server, which calls the existing Stage 2 check.
 */

import { escapeHtml, safeText } from "./format.js";

const STATUS_LABEL = {
  stage_2: "Stage 2",
  not_stage_2: "Not Stage 2",
  unavailable: "No price data",
  placeholder: "Not a ticker basket",
};

function statusLabel(status) {
  return STATUS_LABEL[status] || "No price data";
}

function basisLabel(row) {
  if (row?.basis === "reference_etf") return `Reference ETF ${safeText((row.symbols || [])[0] || "")}`;
  if (row?.basis === "equal_weight") return "Equal-weighted members";
  if (row?.basis === "member") return `Member ${safeText((row.symbols || [])[0] || "")}`;
  if (row?.basis === "placeholder") return "Placeholder";
  return "No priced members";
}

export function themeStage2View(envelope) {
  if (!envelope || envelope.ok === false) {
    return {
      state: "error",
      headline: "Theme Stage 2 is unavailable.",
      detail: safeText(envelope?.error || "Could not read theme and sector Stage 2."),
      retry: true,
      themes: [],
      sectors: [],
    };
  }
  const data = envelope.data && typeof envelope.data === "object" ? envelope.data : {};
  const themes = Array.isArray(data.themes) ? data.themes : [];
  const sectors = Array.isArray(data.sectors) ? data.sectors : [];
  if (!themes.length && !sectors.length) {
    return {
      state: "empty",
      headline: "No themes or sector ETFs to show.",
      detail: "The theme file and the sector ETF list were both empty.",
      retry: false,
      themes: [],
      sectors: [],
    };
  }
  return {
    state: "success",
    headline: "Stage 2, read only.",
    detail: "Each theme is its reference ETF, or an equal-weighted blend of resolved members. Sector rows use the existing sector ETF list. This panel does not scan or trade.",
    retry: false,
    themes,
    sectors,
  };
}

function tone(status) {
  if (status === "stage_2") return "good";
  if (status === "not_stage_2") return "bad";
  return "neutral";
}

function themeRows(themes) {
  if (!themes.length) return "";
  const rows = themes
    .map((row) => {
      const unresolved = Array.isArray(row?.unresolved) && row.unresolved.length
        ? ` Unresolved: ${row.unresolved.join(", ")}.`
        : "";
      const note = row?.note ? ` ${row.note}` : "";
      return `<tr>
        <td>${escapeHtml(safeText(row?.name || "—"))}</td>
        <td>${escapeHtml(basisLabel(row))}</td>
        <td>${escapeHtml((row?.symbols || []).join(", ") || "—")}</td>
        <td><span class="pill ${tone(row?.status)}">${escapeHtml(statusLabel(row?.status))}</span></td>
        <td class="muted small">${escapeHtml(`${note}${unresolved}`.trim() || "—")}</td>
      </tr>`;
    })
    .join("");
  return `<table class="theme-stage2-table">
    <caption class="visually-hidden">Theme Stage 2, read only</caption>
    <thead><tr><th>Theme</th><th>Priced as</th><th>Symbols</th><th>Stage 2</th><th>Note</th></tr></thead>
    <tbody>${rows}</tbody>
  </table>`;
}

function sectorRows(sectors) {
  if (!sectors.length) return "";
  const rows = sectors
    .map(
      (row) => `<tr>
        <td>${escapeHtml(safeText(row?.symbol || "—"))}</td>
        <td><span class="pill ${tone(row?.status)}">${escapeHtml(statusLabel(row?.status))}</span></td>
      </tr>`,
    )
    .join("");
  return `<table class="theme-stage2-table">
    <caption class="visually-hidden">Sector ETF Stage 2, read only</caption>
    <thead><tr><th>Sector ETF</th><th>Stage 2</th></tr></thead>
    <tbody>${rows}</tbody>
  </table>`;
}

export function themeStage2Html(view) {
  const alertTone = view.state === "error" ? "bad" : "neutral";
  const retry = view.retry
    ? `<button type="button" class="btn small secondary" data-theme-stage2-retry>Retry</button>`
    : "";
  return `<div class="operator-alert operator-alert--${alertTone}" data-state="${escapeHtml(view.state)}" role="status">
    <div class="operator-alert__body">
      <strong class="operator-alert__headline">${escapeHtml(view.headline)}</strong>
      <p class="operator-alert__detail">${escapeHtml(view.detail)}</p>
    </div>
    ${retry}
  </div>
  ${themeRows(view.themes || [])}
  ${sectorRows(view.sectors || [])}`;
}
