/**
 * Alphabet issuer direct reconciled candidate panel.
 * Read-only static candidate display. Unknown stays Unknown.
 * GOOG Class C and GOOGL Class A stay separate securities.
 */

export const ALPHABET_ISSUER_VERSION = "cio_alphabet_issuer_candidate_v1";
export const ALPHABET_ISSUER_OPERATING_PATH = "/api/research-desk/alphabet-issuer-operating-history";
export const ALPHABET_ISSUER_FINANCING_PATH = "/api/research-desk/alphabet-issuer-financing";
export const ALPHABET_ISSUER_TICKERS = Object.freeze(["GOOG", "GOOGL"]);
export const ALPHABET_ISSUER_SCHEMA = "research_alphabet_issuer_supplement_candidate_v1";
export const ALPHABET_ISSUER_AS_OF = "2026-12-29";
export const ALPHABET_ISSUER_HEADING = "Alphabet issuer direct reconciled candidate";

const UNKNOWN = "Unknown";
const IDENTITY = Object.freeze({
  GOOG: Object.freeze({ share_class: "Class C", class_label: "Alphabet Class C", cik: "0001652044" }),
  GOOGL: Object.freeze({ share_class: "Class A", class_label: "Alphabet Class A", cik: "0001652044" }),
});

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function unwrap(payload) {
  if (payload && payload.ok === true && payload.data && typeof payload.data === "object") return payload.data;
  return payload;
}

function fail(reason, extra = {}) {
  return { ok: false, status: extra.status || "unavailable", reason, rows: [], ...extra };
}

function formatUsd(value) {
  if (value == null) return { text: UNKNOWN, raw: UNKNOWN, kind: "unknown" };
  const abs = Math.abs(value);
  if (abs > 0 && abs < 1_000_000_000) {
    return {
      text: `${(value / 1_000_000).toLocaleString("en-US", { maximumFractionDigits: 3, minimumFractionDigits: 3 })} USD m`,
      raw: `${value.toLocaleString("en-US")} USD`,
      kind: value < 0 ? "negative" : "positive",
    };
  }
  return {
    text: `${(value / 1_000_000_000).toLocaleString("en-US", { maximumFractionDigits: 3, minimumFractionDigits: 3 })} USD bn`,
    raw: `${value.toLocaleString("en-US")} USD`,
    kind: value < 0 ? "negative" : value === 0 ? "zero" : "positive",
  };
}

function metricCell(value) {
  const formatted = formatUsd(value);
  return `<span data-rcf-kind="${escapeHtml(formatted.kind)}">${escapeHtml(formatted.text)}</span>
    <span class="rcf-raw">raw ${escapeHtml(formatted.raw)}</span>`;
}

export function classifyAlphabetIssuerPayload(payload, { expectedTicker = "" } = {}) {
  const data = unwrap(payload);
  if (!data || typeof data !== "object") return fail("unavailable");
  if (data.schema_id !== ALPHABET_ISSUER_SCHEMA) return fail("unavailable");
  if (data.read_only !== true || data.research_only !== true) return fail("unavailable");
  if (data.promotion !== false || data.qualification !== false) return fail("unavailable");
  if (data.pit_certified !== false) return fail("unavailable");
  if (data.status === "unavailable" || data.status === "invalid") {
    return fail(typeof data.reason === "string" && data.reason ? data.reason : "unavailable", {
      status: data.status,
      ticker: typeof data.ticker === "string" ? data.ticker : "",
    });
  }
  const ticker = typeof data.ticker === "string" ? data.ticker.trim().toUpperCase() : "";
  if (!ALPHABET_ISSUER_TICKERS.includes(ticker)) return fail("ticker_not_reviewed");
  if (expectedTicker && ticker !== String(expectedTicker).trim().toUpperCase()) return fail("ticker_mismatch");
  const identity = data.identity || {};
  const expected = IDENTITY[ticker];
  if (identity.ticker !== ticker || identity.cik !== expected.cik) return fail("unavailable");
  if (identity.share_class !== expected.share_class || identity.class_label !== expected.class_label) {
    return fail("unavailable");
  }
  if (data.as_of !== ALPHABET_ISSUER_AS_OF) return fail("cutoff_mismatch");
  if (data.receipt_count !== 78) return fail("unavailable");
  if (!Array.isArray(data.rows) || data.rows.length !== 12) return fail("unavailable");
  return {
    ok: true,
    status: data.status,
    ticker,
    as_of: data.as_of,
    identity,
    rows: data.rows,
    measured: data.measured,
    receipt_count: data.receipt_count,
    debt_definition: data.debt_definition,
    label: data.label || ALPHABET_ISSUER_HEADING,
  };
}

function receiptHtml(list) {
  if (!Array.isArray(list) || !list.length) return UNKNOWN;
  return `<ul>${list
    .map((item) => {
      const type = item.receipt_type ? ` · ${escapeHtml(item.receipt_type)}` : "";
      const audited =
        item.audited === false ? " · unaudited" : item.audited === true ? " · audited" : "";
      return `<li>
        <span>Accession ${escapeHtml(item.accession || UNKNOWN)}</span>
        <span>Accepted ${escapeHtml(item.accepted_at || UNKNOWN)}</span>
        <span>Filed ${escapeHtml(item.filed || UNKNOWN)}</span>
        <span>${escapeHtml(item.concept || UNKNOWN)} · ${escapeHtml(item.unit || "USD")}${type}${audited}</span>
        <span>raw ${escapeHtml(item.value == null ? UNKNOWN : String(item.value))}</span>
      </li>`;
    })
    .join("")}</ul>`;
}

function q4Note(row) {
  if (row.period_end !== "2025-12-31") return "";
  return `<p class="rcf-banner" data-alphabet-q4-8k="true">2025Q4 revenue 113.828 USD bn is the direct unaudited issuer 8-K EX-99.1 print.</p>`;
}

export function alphabetIssuerHtml(payload, { expectedTicker = "" } = {}) {
  const classified =
    payload && typeof payload.ok === "boolean" && Array.isArray(payload.rows)
      ? payload
      : classifyAlphabetIssuerPayload(payload, { expectedTicker });
  if (!classified.ok) {
    return `<section class="rcf-root" data-alphabet-status="${escapeHtml(classified.status || "unavailable")}" data-alphabet-version="${ALPHABET_ISSUER_VERSION}">
      <header class="rcf-header">
        <p class="rcf-kicker">CIO Brain · read-only research</p>
        <h2 id="researchAlphabetIssuerHeading" tabindex="-1">${ALPHABET_ISSUER_HEADING}</h2>
        <p class="rcf-banner" role="status">Alphabet issuer candidate failed closed. ${escapeHtml(classified.reason || UNKNOWN)}. ${UNKNOWN} stays ${UNKNOWN}.</p>
      </header>
      <p><button type="button" data-alphabet-return="true">Return to previous section</button></p>
    </section>`;
  }
  const latest = classified.rows[0];
  const historyRows = classified.rows
    .map((row) => {
      const q4 = row.period_end === "2025-12-31" ? " · direct unaudited 8-K" : "";
      return `<tr data-alphabet-period="${escapeHtml(row.period_end)}">
        <th scope="row">${escapeHtml(row.fiscal_period)}${escapeHtml(q4)}</th>
        <td>${escapeHtml(row.period_end)}</td>
        <td>${metricCell(row.revenue_usd)}</td>
        <td>${metricCell(row.operating_income_usd)}</td>
        <td>${metricCell(row.net_income_usd)}</td>
      </tr>`;
    })
    .join("");
  const financeRows = classified.rows
    .map((row) => {
      const debt = row.debt_status === "unknown" ? null : row.debt_usd;
      return `<tr data-alphabet-finance-period="${escapeHtml(row.period_end)}">
        <th scope="row">${escapeHtml(row.fiscal_period)}</th>
        <td>${escapeHtml(row.period_end)}</td>
        <td>${metricCell(row.cash_usd)}</td>
        <td>${metricCell(debt)}</td>
        <td>${escapeHtml(row.debt_status === "unknown" ? UNKNOWN : "measured carrying")}</td>
      </tr>`;
    })
    .join("");
  const cards = classified.rows
    .map((row) => {
      const debt = row.debt_status === "unknown" ? null : row.debt_usd;
      return `<article class="rcf-card" data-alphabet-period="${escapeHtml(row.period_end)}">
        <h3>${escapeHtml(row.fiscal_period)} · ${escapeHtml(row.period_end)}</h3>
        ${q4Note(row)}
        <dl>
          <div><dt>Revenue</dt><dd>${metricCell(row.revenue_usd)}</dd></div>
          <div><dt>Operating income</dt><dd>${metricCell(row.operating_income_usd)}</dd></div>
          <div><dt>Net income</dt><dd>${metricCell(row.net_income_usd)}</dd></div>
          <div><dt>Cash &amp; equivalents</dt><dd>${metricCell(row.cash_usd)}</dd></div>
          <div><dt>Debt carrying excl. leases + CP</dt><dd>${metricCell(debt)}</dd></div>
        </dl>
        <details class="rcf-receipts">
          <summary>Source receipts for ${escapeHtml(row.fiscal_period)}</summary>
          <dl>
            <div><dt>revenue_usd</dt><dd>${receiptHtml(row.receipts?.revenue_usd)}</dd></div>
            <div><dt>cash_usd</dt><dd>${receiptHtml(row.receipts?.cash_usd)}</dd></div>
            <div><dt>debt_usd</dt><dd>${receiptHtml(row.receipts?.debt_usd)}</dd></div>
          </dl>
        </details>
      </article>`;
    })
    .join("");
  return `<section class="rcf-root" data-alphabet-status="${escapeHtml(classified.status)}" data-alphabet-selected="${escapeHtml(classified.ticker)}" data-alphabet-class="${escapeHtml(classified.identity.share_class)}" data-alphabet-version="${ALPHABET_ISSUER_VERSION}">
    <header class="rcf-header">
      <p class="rcf-kicker">CIO Brain · read-only research</p>
      <h2 id="researchAlphabetIssuerHeading" tabindex="-1">${ALPHABET_ISSUER_HEADING}</h2>
      <p class="rcf-lead">${escapeHtml(classified.identity.class_label)} · CIK ${escapeHtml(classified.identity.cik)}. Issuer metrics are shared. GOOG and GOOGL stay distinct securities. Existing GOOGL partial history is unchanged.</p>
      <p class="rcf-banner" role="status">Partial stored issuer candidate. Debt is notes carrying excluding finance leases plus commercial paper. Four older debt quarters stay Unknown. No promotion. Not PIT.</p>
      ${q4Note(classified.rows.find((row) => row.period_end === "2025-12-31") || {})}
    </header>
    <div class="rcf-tickers" role="group" aria-label="Alphabet issuer candidate securities">
      ${ALPHABET_ISSUER_TICKERS.map(
        (ticker) =>
          `<button type="button" data-alphabet-ticker="${ticker}" aria-pressed="${ticker === classified.ticker ? "true" : "false"}">${ticker} ${IDENTITY[ticker].share_class}</button>`,
      ).join("")}
    </div>
    <dl class="rcf-kpis">
      <div><dt>Selected security</dt><dd>${escapeHtml(classified.ticker)} · ${escapeHtml(classified.identity.class_label)}</dd></div>
      <div><dt>As of</dt><dd>${escapeHtml(classified.as_of)}</dd></div>
      <div><dt>Latest revenue</dt><dd>${metricCell(latest?.revenue_usd ?? null)}</dd></div>
      <div><dt>Latest cash</dt><dd>${metricCell(latest?.cash_usd ?? null)}</dd></div>
      <div><dt>Latest debt carrying</dt><dd>${metricCell(latest?.debt_usd ?? null)}</dd></div>
      <div><dt>Receipts</dt><dd>${escapeHtml(String(classified.receipt_count))}</dd></div>
    </dl>
    <div class="rcf-table-wrap" tabindex="0">
      <table class="rcf-table">
        <caption>Operating history · ${escapeHtml(classified.ticker)}</caption>
        <thead><tr><th>Period</th><th>End</th><th>Revenue</th><th>Operating income</th><th>Net income</th></tr></thead>
        <tbody>${historyRows}</tbody>
      </table>
    </div>
    <div class="rcf-table-wrap" tabindex="0">
      <table class="rcf-table">
        <caption>Financing · cash and debt carrying excl. leases + CP · ${escapeHtml(classified.ticker)}</caption>
        <thead><tr><th>Period</th><th>End</th><th>Cash</th><th>Debt</th><th>Debt status</th></tr></thead>
        <tbody>${financeRows}</tbody>
      </table>
    </div>
    <div class="rcf-cards">${cards}</div>
    <p><button type="button" data-alphabet-return="true">Return to previous section</button></p>
  </section>`;
}

export function bindAlphabetIssuer(root, { onTicker, onReturn } = {}) {
  root.querySelectorAll("[data-alphabet-ticker]").forEach((button) => {
    button.addEventListener("click", () => {
      const ticker = button.getAttribute("data-alphabet-ticker") || "";
      if (typeof onTicker === "function") onTicker(ticker);
    });
  });
  root.querySelector("[data-alphabet-return]")?.addEventListener("click", () => {
    if (typeof onReturn === "function") onReturn();
  });
}

export function createAlphabetIssuerSession({ fetchJson, expectedTicker = "GOOG" } = {}) {
  let ticker = ALPHABET_ISSUER_TICKERS.includes(expectedTicker) ? expectedTicker : "GOOG";
  let classified = fail("idle", { status: "unavailable", ticker });
  let generation = 0;
  return {
    getTicker: () => ticker,
    html: () => alphabetIssuerHtml(classified, { expectedTicker: ticker }),
    async load(nextTicker) {
      const symbol = String(nextTicker || ticker).trim().toUpperCase();
      const token = ++generation;
      ticker = ALPHABET_ISSUER_TICKERS.includes(symbol) ? symbol : ticker;
      if (!ALPHABET_ISSUER_TICKERS.includes(symbol)) {
        classified = fail("ticker_not_reviewed", { status: "unavailable", ticker: symbol });
        return { stale: false, classified };
      }
      try {
        const operating = await fetchJson(
          `${ALPHABET_ISSUER_OPERATING_PATH}?ticker=${encodeURIComponent(symbol)}&as_of=${ALPHABET_ISSUER_AS_OF}`,
        );
        const financing = await fetchJson(
          `${ALPHABET_ISSUER_FINANCING_PATH}?ticker=${encodeURIComponent(symbol)}&as_of=${ALPHABET_ISSUER_AS_OF}`,
        );
        if (token !== generation) return { stale: true, classified };
        const left = classifyAlphabetIssuerPayload(operating, { expectedTicker: symbol });
        const right = classifyAlphabetIssuerPayload(financing, { expectedTicker: symbol });
        if (!left.ok || !right.ok || left.ticker !== right.ticker) {
          classified = left.ok ? right : left;
        } else {
          classified = left;
        }
      } catch (_error) {
        if (token !== generation) return { stale: true, classified };
        classified = fail("unavailable", { status: "unavailable", ticker: symbol });
      }
      return { stale: token !== generation, classified };
    },
  };
}
