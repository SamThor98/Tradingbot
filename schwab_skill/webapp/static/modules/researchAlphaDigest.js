/**
 * Alpha digest card: the reviewed statement, with each figure rechecked by the
 * backend. Pure HTML. No fetch, no promotion control.
 *
 * Expected payload schema_id: research_alpha_digest_v1.
 */

import { escapeHtml, htmlText } from "./format.js";

export const ALPHA_DIGEST_PATH = "/api/research-desk/alpha-digest";
export const ALPHA_DIGEST_SCHEMA_ID = "research_alpha_digest_v1";

const SECTIONS = Object.freeze([
  ["measured", "Measured and gates"],
  ["exploratory", "Exploratory, not qualification"],
  ["diagnostic", "Diagnostics"],
  ["unmeasured", "Not measured yet"],
]);

const ROW_STATES = Object.freeze({
  verified: "Matches the review",
  confirmed_live: "Source updated, same figure",
  changed_since_review: "Changed since the review",
  source_changed: "Withheld: source changed since the review",
  source_missing: "Withheld: source not on this machine",
  source_unreadable: "Withheld: source could not be read",
});

const REASONS = Object.freeze({
  digest_pin_missing: "The reviewed digest file is missing.",
  digest_pin_unreadable: "The reviewed digest file could not be read.",
  digest_pin_mismatch: "The digest file does not match the reviewed copy.",
  signal_edge_ledger_missing: "The signal edge ledger is missing, so nothing here can be checked.",
  signal_edge_ledger_unreadable: "The signal edge ledger could not be read, so nothing here can be checked.",
  digest_outdated_versus_ledger: "The edge ledger's plugin or floor settings changed after this digest was reviewed.",
  digest_after_as_of: "This digest was sealed after the selected as-of date.",
  invalid_as_of: "as_of must be an exact YYYY-MM-DD date.",
});

/** Accept only a research-only operator payload that claims nothing. */
export function validAlphaDigest(payload) {
  return Boolean(
    payload &&
      payload.schema_id === ALPHA_DIGEST_SCHEMA_ID &&
      payload.audience === "operator" &&
      payload.research_only === true &&
      payload.promotion === false &&
      payload.qualification === false &&
      payload.alpha_claim === false &&
      payload.forecast === false &&
      payload.sections &&
      SECTIONS.every(
        ([key]) =>
          Array.isArray(payload.sections[key]) &&
          payload.sections[key].every((row) => row && Object.hasOwn(ROW_STATES, row.state)),
      ),
  );
}

function tableHtml(title, head, rows) {
  return `<h4>${title}</h4><div class="rsd-scroll" role="region" aria-label="${title}" tabindex="0"><table>
    <thead><tr>${head.map((label) => `<th scope="col">${label}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table></div>`;
}

function rowHtml(row) {
  const was = row.reviewed_value ? `<br><small class="rsd-muted">Reviewed as: ${htmlText(row.reviewed_value)}</small>` : "";
  return `<tr data-alpha-digest-row="${escapeHtml(row.id)}" data-state="${escapeHtml(row.state)}">
    <th scope="row">${htmlText(row.label)}</th><td>${row.value === null ? "Unavailable" : htmlText(row.value)}${was}</td><td>${ROW_STATES[row.state]}</td></tr>`;
}

function bookHtml(book) {
  const clears = book.clears_floors === true ? "Yes" : book.clears_floors === false ? "No" : "Not stated";
  return `<tr><th scope="row">${htmlText(book.run_id)}</th><td>${htmlText(book.pf_mean)}</td><td>${htmlText(book.worst_era_pf)}</td><td>${clears}</td><td>${htmlText(book.verdict)}</td></tr>`;
}

const listHtml = (tag, items) => `<${tag}>${items.map((item) => `<li>${htmlText(item)}</li>`).join("")}</${tag}>`;

function readyHtml(payload) {
  const gaps = payload.review_gaps?.length
    ? `<div class="rsd-warn" role="status"><strong>Check before relying on this</strong>${listHtml("ul", payload.review_gaps)}</div>`
    : "";
  const books = payload.ledger_books?.length
    ? tableHtml(
        `Edge ledger books (ledger updated ${htmlText(payload.ledger_updated)})`,
        ["Book", "PF mean", "Worst-era PF", "Clears both floors", "Ledger verdict"],
        payload.ledger_books.map(bookHtml).join(""),
      )
    : "";
  return `<p class="rsd-headline">${htmlText(payload.headline)}</p>
    <p class="rsd-muted">Reviewed ${htmlText(payload.as_of)}.</p>
    ${gaps}
    ${listHtml("ul", payload.why || [])}
    ${books}
    ${SECTIONS.map(([key, title]) => tableHtml(title, ["Item", "Figure", "Check"], payload.sections[key].map(rowHtml).join(""))).join("")}
    <h4>What would change it</h4>
    ${listHtml("ol", payload.what_would_change || [])}`;
}

/** view: { loading, error, payload }. */
export function alphaDigestHtml(view = {}) {
  let state = "ready";
  let body = "";
  if (view.loading) {
    state = "loading";
    body = `<p class="rsd-muted" role="status">Checking the digest against its sources…</p>`;
  } else if (view.error) {
    state = "error";
    body = `<p class="rsd-warn" role="status">${htmlText(view.error)}</p>`;
  } else if (!validAlphaDigest(view.payload)) {
    state = "unavailable";
    body = `<p class="rsd-warn" role="status">Alpha digest is unavailable: the response was not recognized.</p>`;
  } else if (!view.payload.headline) {
    state = "unavailable";
    const reason = view.payload.reason;
    body = `<p class="rsd-warn" role="status">Alpha digest is unavailable. ${htmlText(REASONS[reason] || reason)}</p>`;
  } else {
    body = readyHtml(view.payload);
  }
  return `<section class="rsd" data-alpha-digest-state="${state}" aria-label="Alpha digest">
    <h3>Alpha digest</h3>
    ${body}
    <p class="rsd-muted">Read-only. This is not a forecast, and an empty book is not a profit factor.</p>
  </section>`;
}
