/**
 * Macro brief and official release tables.
 * Pure HTML. No fetch, no computed prints. Missing numbers stay Unknown and a
 * stored zero stays zero.
 */

import { escapeHtml, safeHttpUrl } from "./format.js";

export const MACRO_BRIEF_SCHEMA_ID = "research_macro_brief_v1";
export const MACRO_CANONICAL_SCHEMA_ID = "research_macro_canonical_v1";
export const UNKNOWN = "Unknown";

const REFRESH_COMMAND = "python scripts/refresh_macro_canonical.py";

const REASONS = Object.freeze({
  evidence_dir_missing: "No macro snapshot has been saved on this machine yet.",
  manifest_missing: "No macro snapshot has been saved on this machine yet.",
  source_not_in_snapshot: "This release is not in the saved snapshot.",
  source_file_missing: "This release's saved file is missing.",
  source_hash_mismatch: "The saved file changed after it was downloaded, so it is not shown.",
  publication_date_unverified: "The release date is not known, and the numbers were downloaded after this as-of date.",
  published_after_as_of: "Published after this as-of date, so its numbers are withheld.",
  pinned_brief_missing: "The reviewed December 30, 2026 brief is not in the snapshot.",
  pinned_brief_hash_mismatch: "The saved brief does not match the reviewed copy, so it is not shown.",
  before_pinned_brief_cutoff: "The reviewed brief only covers dates from December 29, 2026.",
  invalid_as_of: "An exact YYYY-MM-DD as-of date is required.",
  as_of_in_future: "The as-of date is in the future.",
  tenant_local_reads_forbidden: "This view is only available on the local operator dashboard.",
});

const CAN_REFRESH = new Set([
  "evidence_dir_missing",
  "manifest_missing",
  "source_not_in_snapshot",
  "source_file_missing",
  "source_hash_mismatch",
]);

const HORIZONS = Object.freeze({
  mom: "vs prior month",
  mom_level: "vs prior month",
  yoy: "vs year ago",
  prior_quarter: "in the prior quarter",
  vs_prior_actual_date: "vs prior trading date",
});

function rows(value) {
  return Array.isArray(value) ? value.filter((item) => item && typeof item === "object") : [];
}

function text(value) {
  const raw = value === null || value === undefined ? "" : String(value).trim();
  return raw ? escapeHtml(raw) : UNKNOWN;
}

/** Keep the printed decimals. Add thousands separators to the whole part. */
export function formatPrinted(value) {
  if (typeof value !== "string" || !/^-?\d+(\.\d+)?$/.test(value)) return UNKNOWN;
  const [whole, decimals] = value.split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return (decimals ? `${grouped}.${decimals}` : grouped).replace("-", "\u2212");
}

export function reasonText(reason) {
  return REASONS[reason] || `Unavailable: ${String(reason || "no reason given").replaceAll("_", " ")}.`;
}

function reasonHtml(reason) {
  const refresh = CAN_REFRESH.has(reason) ? ` Run <code>${REFRESH_COMMAND}</code> from <code>schwab_skill</code>.` : "";
  return `${escapeHtml(reasonText(reason))}${refresh}`;
}

/** Empty string when the payload may be shown, otherwise a reason code. */
export function macroPayloadProblem(payload, schemaId) {
  if (!payload || typeof payload !== "object") return "no_response";
  if (payload.schema_id !== schemaId) return "unrecognized_response";
  if (payload.promotion !== false || payload.research_only !== true) return "unrecognized_response";
  if (payload.audience !== "operator" || payload.authorized !== true) return payload.reason || "not_authorized";
  return payload.status === "ok" || payload.status === "partial" ? "" : payload.reason || "unavailable";
}

function changeHtml(change) {
  const number = formatPrinted(change.value_printed);
  const label = HORIZONS[change.horizon] || String(change.horizon || "").replaceAll("_", " ");
  // The prior-quarter entry is that quarter's own rate, not a difference.
  const sign = change.horizon !== "prior_quarter" && /^\d/.test(number) && Number(change.value_printed) > 0 ? "+" : "";
  const notes = [String(change.printed_or_derived || "").startsWith("derived") ? "derived" : "", change.note || ""];
  const note = notes.filter(Boolean).join("; ");
  const unit = number === UNKNOWN ? "" : ` ${escapeHtml(change.unit || "")}`;
  return `<li><span class="rmc-num">${sign}${number}</span>${unit} ${escapeHtml(label)}${
    note ? ` <span class="rmc-muted">(${escapeHtml(note)})</span>` : ""
  }</li>`;
}

function indicatorHtml(row) {
  const changes = rows(row.changes);
  const flag = row.preliminary === true ? ` <span class="rmc-flag">preliminary</span>` : "";
  return `<tr data-indicator="${text(row.id)}">
    <th scope="row">${text(row.name)}<span class="rmc-muted">${text(row.seasonal_adjustment)}</span></th>
    <td class="rmc-num">${formatPrinted(row.value_printed)}</td>
    <td>${text(row.unit)}</td>
    <td><span class="rmc-num">${text(row.period)}</span>${flag}</td>
    <td>${changes.length ? `<ul>${changes.map(changeHtml).join("")}</ul>` : `<span class="rmc-muted">None listed</span>`}</td>
  </tr>`;
}

function sourceLinkHtml(url, label) {
  const safe = safeHttpUrl(url);
  return safe ? `<a href="${escapeHtml(safe)}" target="_blank" rel="noopener noreferrer">${escapeHtml(label)}</a>` : "";
}

function groupMetaHtml(group) {
  const parts = [
    group.publication_date ? `Published ${escapeHtml(group.publication_date)}` : "Publication date not recorded",
    group.retrieved_at ? `retrieved ${escapeHtml(String(group.retrieved_at).slice(0, 10))} UTC` : "",
    group.basis === "canonical_release" ? "" : "fixed December 30, 2026 copy, does not refresh",
    sourceLinkHtml(group.source_url, "Official source"),
  ];
  const due =
    group.newer_release_due === true
      ? ` <span class="rmc-flag">A newer release was scheduled by this date. Refresh the snapshot.</span>`
      : group.basis === "canonical_release" && group.newer_release_due !== false
        ? ` <span class="rmc-muted">The page gives no next release date, so a newer release may be out.</span>`
        : "";
  return `<p class="rmc-muted">${parts.filter(Boolean).join(" · ")}</p>${due}`;
}

function groupHtml(group) {
  const open = `<section class="rmc-group" data-macro-group="${text(group.id)}" data-status="${text(group.status)}"><h4>${text(group.label)}</h4>`;
  if (group.status !== "ok") return `${open}<p class="rmc-unavailable">${reasonHtml(group.reason)}</p></section>`;
  return `${open}${groupMetaHtml(group)}
    <div class="rmc-scroll" tabindex="0" role="region" aria-label="${text(group.label)} figures">
      <table>
        <thead><tr><th scope="col">Measure</th><th scope="col">Latest</th><th scope="col">Unit</th><th scope="col">Period</th><th scope="col">Change</th></tr></thead>
        <tbody>${rows(group.rows).map(indicatorHtml).join("")}</tbody>
      </table>
    </div></section>`;
}

export function macroBriefHtml(payload) {
  const problem = macroPayloadProblem(payload, MACRO_BRIEF_SCHEMA_ID);
  const head = `<h3>What do the latest official releases say?</h3>`;
  if (problem) {
    const groups = rows(payload?.sections).flatMap((section) => rows(section.groups));
    const reasons = [...new Set(groups.map((group) => group.reason).filter(Boolean))];
    const lines = (reasons.length ? reasons : [problem]).map((reason) => `<p class="rmc-unavailable">${reasonHtml(reason)}</p>`);
    return `${head}${lines.join("")}`;
  }
  const missing = payload.group_count - payload.available_group_count;
  return `${head}
    <p>As of ${text(payload.as_of)}. ${text(payload.available_group_count)} of ${text(payload.group_count)} release groups available${
      missing ? `; ${missing} unavailable, with the reason shown in place` : ""
    }. These are the latest published vintages, not what was known at the time.</p>
    ${rows(payload.sections)
      .map((section) => `<div class="rmc-section"><h3>${text(section.title)}</h3>${rows(section.groups).map(groupHtml).join("")}</div>`)
      .join("")}
    <p class="rmc-muted">Research context only. Not a forecast or a trade signal.</p>`;
}

function columnHeadHtml(column) {
  const group = column.group ? `<span class="rmc-muted">${text(column.group)}</span>` : "";
  return `<th scope="col">${group}${text(column.label)}</th>`;
}

function releaseTableHtml(source) {
  const title = `<h4>${text(source.label)} <span class="rmc-muted">${text(source.agency)}</span></h4>`;
  if (source.status !== "ok") {
    return `<section class="rmc-group" data-macro-source="${text(source.id)}">${title}<p class="rmc-unavailable">${reasonHtml(source.reason)}</p></section>`;
  }
  const { release, table } = source;
  const receipts = rows(source.receipts);
  let currentGroup = null;
  const body = rows(table.rows)
    .map((row) => {
      const heading =
        row.group && row.group !== currentGroup
          ? `<tr><th scope="rowgroup" colspan="${table.columns.length + 1}">${text(row.group)}</th></tr>`
          : "";
      currentGroup = row.group;
      const isPeriod = /^\d{4}-\d{2}$/.test(row.label);
      return `${heading}<tr><th scope="row"${isPeriod ? ' class="rmc-num"' : ""}>${text(row.label)}</th>${row.values
        .map((value) => `<td class="rmc-num">${formatPrinted(value)}</td>`)
        .join("")}</tr>`;
    })
    .join("");
  return `<section class="rmc-group" data-macro-source="${text(source.id)}">${title}
    <p>${text(release.title)}${release.release_id ? ` (${text(release.release_id)})` : ""}. Published ${text(
      release.publication_date,
    )}. Next release: ${text(release.next_release_date)}. ${receipts.map((item) => sourceLinkHtml(item.url, "Official source")).join(" ")}</p>
    <p class="rmc-muted">Unit: ${text(table.unit)}. Unknown means the release did not publish a value.</p>
    <div class="rmc-scroll" tabindex="0" role="region" aria-label="${text(source.label)} table">
      <table><thead><tr><th scope="col">Item</th>${rows(table.columns).map(columnHeadHtml).join("")}</tr></thead><tbody>${body}</tbody></table>
    </div></section>`;
}

export function macroReleaseTablesHtml(payload) {
  const sources = rows(payload?.sources);
  const problem = macroPayloadProblem(payload, MACRO_CANONICAL_SCHEMA_ID);
  if (problem && !(payload?.schema_id === MACRO_CANONICAL_SCHEMA_ID && sources.length)) {
    return `<p class="rmc-unavailable">${reasonHtml(problem)}</p>`;
  }
  return sources.map(releaseTableHtml).join("");
}
