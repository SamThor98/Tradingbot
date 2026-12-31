export const DIGEST_SHA = "ac36fc46d3e1e38886f900f0db1e94ab46fe14606f0cbac79a9a3f16fd7e50a0";
export const DIGEST_BYTES = 6492;
export const DIGEST_CANONICAL = "d1f0d9b0a74d99b1c9669d0fcea31dd5a55e195236f8df6c4275d05a7d973e27";

const branded = new WeakSet();
const nativeDigest = globalThis.crypto?.subtle?.digest.bind(globalThis.crypto.subtle);
const hex = (bytes) => Array.from(new Uint8Array(bytes), (n) => n.toString(16).padStart(2, "0")).join("");

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function deepFreeze(value) {
  if (value !== null && typeof value === "object") {
    for (const item of Object.values(value)) deepFreeze(item);
    Object.freeze(value);
  }
  return value;
}

export async function decodeQualificationDigest(bytes) {
  if (!(bytes instanceof Uint8Array) || bytes.length !== DIGEST_BYTES || !nativeDigest) return null;
  try {
    const own = new Uint8Array(bytes);
    if (hex(await nativeDigest("SHA-256", own)) !== DIGEST_SHA) return null;
    const payload = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(own));
    if (
      payload.schema_id !== "cio_alpha_qualification_digest_v1" ||
      payload.payload_digest !== DIGEST_CANONICAL ||
      payload.headline !== "No alpha is qualified." ||
      payload.promotion !== false ||
      payload.qualification !== false ||
      payload.alpha_claim !== false ||
      payload.forecast !== false ||
      payload.plugin_live !== "regime_v2_only" ||
      payload.count_increment !== 0 ||
      payload.future_only !== true ||
      payload.audience !== "operator"
    ) {
      return null;
    }
    deepFreeze(payload);
    branded.add(payload);
    return payload;
  } catch {
    return null;
  }
}

export function isVerifiedQualificationDigest(payload) {
  return branded.has(payload);
}

function rowsHtml(rows) {
  return rows
    .map(
      (row) => `<tr>
        <th scope="row">${escapeHtml(row.label)}</th>
        <td>${escapeHtml(row.value)}</td>
        <td>${escapeHtml(row.status)}</td>
        <td>${escapeHtml(row.source_id)}</td>
      </tr>`,
    )
    .join("");
}

export function qualificationDigestHtml(payload) {
  if (!isVerifiedQualificationDigest(payload)) {
    return `<section class="aqd" data-aqd-status="denied"><h2>Qualification digest unavailable</h2><p>Stale or tampered bytes are rejected. No alpha is qualified.</p></section>`;
  }
  const changes = payload.what_would_change.map((item) => `<li>${escapeHtml(item)}</li>`).join("");
  const why = payload.why.map((item) => `<li>${escapeHtml(item)}</li>`).join("");
  return `<section class="aqd" data-aqd-status="ready" data-aqd-promotion="false" tabindex="-1" aria-labelledby="aqdHeading">
    <p class="aqd-kicker">Operator evidence · read-only</p>
    <h2 id="aqdHeading">${escapeHtml(payload.headline)}</h2>
    <p class="aqd-lead">Plugin LIVE stays ${escapeHtml(payload.plugin_live)}. Floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00. Empty books are not a profit factor. This card is not a forecast.</p>
    <h3>Why</h3>
    <ul>${why}</ul>
    <h3>Measured and gate</h3>
    <div class="aqd-table-wrap" tabindex="0" role="region" aria-label="Measured and gate facts"><table class="aqd-table"><caption>Measured and gate facts</caption><thead><tr><th>Item</th><th>Value</th><th>Class</th><th>Source</th></tr></thead><tbody>${rowsHtml(payload.measured)}</tbody></table></div>
    <h3>Exploratory, not qualification</h3>
    <div class="aqd-table-wrap" tabindex="0" role="region" aria-label="Exploratory studies"><table class="aqd-table"><caption>Exploratory studies</caption><thead><tr><th>Item</th><th>Value</th><th>Class</th><th>Source</th></tr></thead><tbody>${rowsHtml(payload.exploratory)}</tbody></table></div>
    <h3>Diagnostics</h3>
    <div class="aqd-table-wrap" tabindex="0" role="region" aria-label="Diagnostic audits"><table class="aqd-table"><caption>Diagnostic audits</caption><thead><tr><th>Item</th><th>Value</th><th>Class</th><th>Source</th></tr></thead><tbody>${rowsHtml(payload.diagnostic)}</tbody></table></div>
    <h3>Unmeasured</h3>
    <div class="aqd-table-wrap" tabindex="0" role="region" aria-label="Unmeasured or gated evidence"><table class="aqd-table"><caption>Unmeasured or gated evidence</caption><thead><tr><th>Item</th><th>Value</th><th>Class</th><th>Source</th></tr></thead><tbody>${rowsHtml(payload.unmeasured)}</tbody></table></div>
    <h3>What would change it</h3>
    <ol>${changes}</ol>
    <p class="aqd-note">Existing Foundations disposition still stores 56 snapshots. Current frozen ledger is 136 snapshots and 0 real events. Count increment remains 0.</p>
  </section>`;
}

export function createQualificationDigestGate() {
  let generation = 0;
  return Object.freeze({
    invalidate() {
      generation += 1;
    },
    async request(readBytes, commit) {
      const ticket = ++generation;
      let payload = null;
      try {
        payload = await decodeQualificationDigest(await readBytes());
      } catch {
        payload = null;
      }
      if (ticket !== generation) return { stale: true, payload: null };
      commit(payload);
      return { stale: false, payload };
    },
  });
}
