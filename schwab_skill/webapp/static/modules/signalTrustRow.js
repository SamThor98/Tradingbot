/**
 * Shared trust chips for scan detail + pending queue.
 * Provenance and data-quality chrome stay hidden.
 */

import { escapeHtml } from "./format.js";
import { formatFilterReasons } from "./filterReasons.js";
import {
  renderSignalProvenanceChip,
  renderTradeableVerdict,
} from "./signalProvenance.js";

function renderFilterHint(sig = {}) {
  const reasons = formatFilterReasons(sig._filter_reasons);
  if (!reasons.length) return "";
  const preview = reasons.slice(0, 2).join(" | ");
  const suffix = reasons.length > 2 ? ` (+${reasons.length - 2})` : "";
  return `<span class="signal-trust-filter-hint muted">${escapeHtml(preview)}${suffix}</span>`;
}

/** HTML trust row: tradeable verdict and filter hint. */
export function renderSignalTrustRow(sig = {}) {
  void renderSignalProvenanceChip;
  const parts = [renderTradeableVerdict(sig)].filter(Boolean);
  const filterHint = renderFilterHint(sig);
  if (!parts.length && !filterHint) return "";
  return `
    <div class="signal-trust-row">
      <div class="signal-trust-chips">${parts.join("")}</div>
      ${filterHint}
    </div>
  `;
}
