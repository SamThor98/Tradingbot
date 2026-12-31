/**
 * Compact BLS labor-macro Market Terrain card, table, and chart.
 * Validates by full canonical equality and independent recompute.
 * Unknown stays Unknown. Self-reported digest is not trusted.
 * Latest vintage, not PIT. Missing stays missing. No forward fill.
 */

import { LABOR_MACRO_CANONICAL } from "./laborMacroCanonical.js";

export const LABOR_MACRO_SCHEMA = "research_labor_macro_v1";
export const LABOR_MACRO_PATH = "/api/research-desk/labor-macro";
export const LABOR_MACRO_AS_OF = "2026-12-29";
export const LABOR_MACRO_DIGEST = "d3b37305cf0ec4e01cafdf6e21f2d36620d3b78467b05527cc550ceba5e0ba94";

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function unwrap(payload) {
  if (payload && payload.ok === true && payload.data && typeof payload.data === "object") return payload.data;
  return payload;
}

function deepEqual(left, right) {
  if (left === right) return true;
  if (left == null || right == null) return left === right;
  if (typeof left !== typeof right) return false;
  if (Array.isArray(left) || Array.isArray(right)) {
    if (!Array.isArray(left) || !Array.isArray(right) || left.length !== right.length) return false;
    return left.every((item, index) => deepEqual(item, right[index]));
  }
  if (typeof left === "object") {
    const leftKeys = Object.keys(left).sort();
    const rightKeys = Object.keys(right).sort();
    if (leftKeys.length !== rightKeys.length) return false;
    return leftKeys.every((key, index) => key === rightKeys[index] && deepEqual(left[key], right[key]));
  }
  return false;
}

function canonicalStringify(value) {
  if (value === null || typeof value !== "object") return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map((item) => canonicalStringify(item)).join(",")}]`;
  const keys = Object.keys(value).sort();
  return `{${keys.map((key) => `${JSON.stringify(key)}:${canonicalStringify(value[key])}`).join(",")}}`;
}

function sha256Hex(text) {
  const bytes = new TextEncoder().encode(text);
  const words = [];
  for (let i = 0; i < bytes.length; i += 1) words[i >> 2] |= bytes[i] << (24 - (i % 4) * 8);
  const bitLen = bytes.length * 8;
  words[bitLen >> 5] |= 0x80 << (24 - (bitLen % 32));
  words[(((bitLen + 64) >> 9) << 4) + 15] = bitLen;
  const k = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
  ];
  let h0 = 0x6a09e667;
  let h1 = 0xbb67ae85;
  let h2 = 0x3c6ef372;
  let h3 = 0xa54ff53a;
  let h4 = 0x510e527f;
  let h5 = 0x9b05688c;
  let h6 = 0x1f83d9ab;
  let h7 = 0x5be0cd19;
  const rr = (value, bits) => (value >>> bits) | (value << (32 - bits));
  for (let i = 0; i < words.length; i += 16) {
    const w = new Array(64);
    for (let t = 0; t < 16; t += 1) w[t] = words[i + t] | 0;
    for (let t = 16; t < 64; t += 1) {
      const s0 = rr(w[t - 15], 7) ^ rr(w[t - 15], 18) ^ (w[t - 15] >>> 3);
      const s1 = rr(w[t - 2], 17) ^ rr(w[t - 2], 19) ^ (w[t - 2] >>> 10);
      w[t] = (w[t - 16] + s0 + w[t - 7] + s1) | 0;
    }
    let a = h0;
    let b = h1;
    let c = h2;
    let d = h3;
    let e = h4;
    let f = h5;
    let g = h6;
    let h = h7;
    for (let t = 0; t < 64; t += 1) {
      const S1 = rr(e, 6) ^ rr(e, 11) ^ rr(e, 25);
      const ch = (e & f) ^ (~e & g);
      const temp1 = (h + S1 + ch + k[t] + w[t]) | 0;
      const S0 = rr(a, 2) ^ rr(a, 13) ^ rr(a, 22);
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const temp2 = (S0 + maj) | 0;
      h = g;
      g = f;
      f = e;
      e = (d + temp1) | 0;
      d = c;
      c = b;
      b = a;
      a = (temp1 + temp2) | 0;
    }
    h0 = (h0 + a) | 0;
    h1 = (h1 + b) | 0;
    h2 = (h2 + c) | 0;
    h3 = (h3 + d) | 0;
    h4 = (h4 + e) | 0;
    h5 = (h5 + f) | 0;
    h6 = (h6 + g) | 0;
    h7 = (h7 + h) | 0;
  }
  return [h0, h1, h2, h3, h4, h5, h6, h7].map((value) => (value >>> 0).toString(16).padStart(8, "0")).join("");
}

function pctFromTenths(tenths) {
  if (!Number.isSafeInteger(tenths)) return null;
  const sign = tenths < 0 ? "-" : "";
  const whole = Math.trunc(Math.abs(tenths) / 10);
  const frac = Math.abs(tenths) % 10;
  return `${sign}${whole}.${frac}`;
}

function signedPpFromTenths(delta) {
  if (!Number.isSafeInteger(delta)) return null;
  if (delta > 0) return `+${pctFromTenths(delta)} pp`;
  if (delta < 0) return `-${pctFromTenths(Math.abs(delta))} pp`;
  return "0.0 pp";
}

function signedData(value, text) {
  return `<data class="rlm-signed mono-nums" value="${escapeHtml(String(value))}">${escapeHtml(text)}</data>`;
}

function recomputeOk(payload) {
  const unemployment = payload.series?.LNS14000000;
  const participation = payload.series?.LNS11300000;
  if (!unemployment || !participation) return false;
  if (unemployment.current_value_tenths !== 40 || unemployment.prior_value_tenths !== 41 || unemployment.lag12_value_tenths !== 45) {
    return false;
  }
  if (participation.current_value_tenths !== 618 || participation.prior_value_tenths !== 619 || participation.lag12_value_tenths !== 625) {
    return false;
  }
  if (signedPpFromTenths(unemployment.current_value_tenths - unemployment.prior_value_tenths) !== "-0.1 pp") return false;
  if (signedPpFromTenths(unemployment.current_value_tenths - unemployment.lag12_value_tenths) !== "-0.5 pp") return false;
  if (signedPpFromTenths(participation.current_value_tenths - participation.prior_value_tenths) !== "-0.1 pp") return false;
  if (signedPpFromTenths(participation.current_value_tenths - participation.lag12_value_tenths) !== "-0.7 pp") return false;
  const rows = payload.rows;
  if (!Array.isArray(rows) || rows.length !== 23) return false;
  const oct = rows.find((row) => row.period === "2025-10");
  if (!oct || oct.unemployment_missing !== true || oct.participation_missing !== true) return false;
  if (oct.unemployment_pct !== null || oct.participation_pct !== null) return false;
  if (rows.some((row) => row.period === "2026-12")) return false;
  const paired = rows.filter((row) => row.paired_numeric === true).length;
  if (paired !== 22) return false;
  const body = { ...payload };
  delete body.payload_digest;
  const digest = sha256Hex(canonicalStringify(body));
  if (digest !== LABOR_MACRO_DIGEST) return false;
  return true;
}

export function validateLaborMacroPayload(payload) {
  const data = unwrap(payload);
  if (!data || typeof data !== "object") return { ok: false };
  if (!deepEqual(data, LABOR_MACRO_CANONICAL)) return { ok: false };
  if (!recomputeOk(data)) return { ok: false };
  return { ok: true, data };
}

function unknownCard(label) {
  return `<article class="cio-preview-macro-card" data-labor-macro="unknown"><strong>${escapeHtml(label)}</strong><span class="mono-nums">Unknown</span><small>BLS seasonally adjusted percent. Missing stays Unknown. Latest vintage, not PIT. Publication clock unknown.</small></article>`;
}

export function researchLaborMacroCardsHtml(payload) {
  const checked = validateLaborMacroPayload(payload);
  if (!checked.ok) {
    return `${unknownCard("Unemployment")}${unknownCard("Participation")}`;
  }
  const data = checked.data;
  return `<article class="cio-preview-macro-card" data-labor-macro="ok" data-labor-series="LNS14000000"><strong>Unemployment</strong>${signedData(data.unemployment_pct, `${data.unemployment_pct}%`)}<small>Nov 2026 · MoM ${escapeHtml(data.signed_unemployment_mom_pp)} · YoY ${escapeHtml(data.signed_unemployment_yoy_pp)} · BLS LNS14000000 · SA percent · retrieved ${escapeHtml(data.retrieval_utc)} · publication unknown · not PIT</small></article><article class="cio-preview-macro-card" data-labor-macro="ok" data-labor-series="LNS11300000"><strong>Participation</strong>${signedData(data.participation_pct, `${data.participation_pct}%`)}<small>Nov 2026 · MoM ${escapeHtml(data.signed_participation_mom_pp)} · YoY ${escapeHtml(data.signed_participation_yoy_pp)} · BLS LNS11300000 · SA percent · retrieved ${escapeHtml(data.retrieval_utc)} · publication unknown · not PIT</small></article>`;
}

function seriesTenths(rows, missingKey, tenthsKey) {
  return rows
    .filter((row) => row[missingKey] !== true && Number.isSafeInteger(row[tenthsKey]))
    .map((row) => row[tenthsKey]);
}

function sparklineHtml(rows, spec) {
  const width = 640;
  const height = 172;
  const padL = 58;
  const padR = 16;
  const padT = 24;
  const padB = 46;
  const innerW = width - padL - padR;
  const innerH = height - padT - padB;
  const values = seriesTenths(rows, spec.missingKey, spec.tenthsKey);
  const minT = Math.min(...values);
  const maxT = Math.max(...values);
  const midT = Math.round((minT + maxT) / 2);
  const span = Math.max(maxT - minT, 1);
  const xAt = (index) => padL + (rows.length === 1 ? innerW / 2 : (index * innerW) / (rows.length - 1));
  const yAt = (tenths) => padT + innerH - ((tenths - minT) / span) * innerH;
  const parts = [];
  let current = [];
  rows.forEach((row, index) => {
    if (row[spec.missingKey] === true || !Number.isSafeInteger(row[spec.tenthsKey])) {
      if (current.length) parts.push(current);
      current = [];
      return;
    }
    current.push(`${xAt(index).toFixed(1)},${yAt(row[spec.tenthsKey]).toFixed(1)}`);
  });
  if (current.length) parts.push(current);
  const lines = parts
    .map((pts) => `<polyline fill="none" stroke-width="2" points="${pts.join(" ")}"></polyline>`)
    .join("");
  const gapIndex = rows.findIndex((row) => row.period === "2025-10");
  const gapX = xAt(gapIndex);
  const ticks = [maxT, midT, minT]
    .map((tenths) => {
      const y = yAt(tenths).toFixed(1);
      return `<line class="rlm-tick" x1="${(padL - 4).toFixed(1)}" y1="${y}" x2="${padL}" y2="${y}"></line><text class="rlm-tick-label" data-labor-ytick="${escapeHtml(spec.seriesId)}" x="${(padL - 6).toFixed(1)}" y="${y}" text-anchor="end" dominant-baseline="middle">${escapeHtml(pctFromTenths(tenths))}%</text>`;
    })
    .join("");
  const xLabels = [
    { period: "2025-01", anchor: "start" },
    { period: "2025-10", anchor: "middle" },
    { period: "2026-11", anchor: "end" },
  ]
    .map((item) => {
      const index = rows.findIndex((row) => row.period === item.period);
      return `<text class="rlm-xtick-label" data-labor-xtick="${escapeHtml(spec.seriesId)}" x="${xAt(index).toFixed(1)}" y="${(height - 16).toFixed(1)}" text-anchor="${item.anchor}">${escapeHtml(item.period)}</text>`;
    })
    .join("");
  const rangeText = `${pctFromTenths(minT)}% to ${pctFromTenths(maxT)}%`;
  return `<figure class="rlm-spark" data-labor-chart="${escapeHtml(spec.seriesId)}">
    <figcaption class="rlm-legend"><span class="rlm-swatch ${escapeHtml(spec.swatchClass)}" aria-hidden="true"></span>${escapeHtml(spec.title)} · ${escapeHtml(spec.seriesId)} · percent · range ${escapeHtml(rangeText)} · <span class="rlm-gap-label" data-labor-gap="${escapeHtml(spec.seriesId)}">Oct 2025 missing</span></figcaption>
    <svg class="rlm-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHtml(spec.title)} ${escapeHtml(spec.seriesId)}, seasonally adjusted percent, ${escapeHtml(rangeText)}, January 2025 through November 2026. October 2025 is missing and is not filled. This scale is independent of the other labor series.">
      <text class="rlm-unit-label" x="${padL}" y="14" text-anchor="start">percent</text>
      <line class="rlm-axis" x1="${padL}" y1="${padT}" x2="${padL}" y2="${height - padB}"></line>
      <line class="rlm-axis" x1="${padL}" y1="${height - padB}" x2="${width - padR}" y2="${height - padB}"></line>
      ${ticks}
      <g class="${escapeHtml(spec.swatchClass)}">${lines}</g>
      <line class="rlm-gap" x1="${gapX.toFixed(1)}" y1="${padT}" x2="${gapX.toFixed(1)}" y2="${height - padB}"></line>
      ${xLabels}
    </svg>
  </figure>`;
}

function chartHtml(rows) {
  return `<div class="rlm-charts" role="group" aria-label="Separate BLS labor sparklines. Each series uses its own labeled percent scale. The lines are not plotted on a shared axis and do not cross.">
    ${sparklineHtml(rows, {
      seriesId: "LNS14000000",
      title: "Unemployment rate",
      missingKey: "unemployment_missing",
      tenthsKey: "unemployment_tenths",
      swatchClass: "rlm-unemp",
    })}
    ${sparklineHtml(rows, {
      seriesId: "LNS11300000",
      title: "Labor force participation rate",
      missingKey: "participation_missing",
      tenthsKey: "participation_tenths",
      swatchClass: "rlm-part",
    })}
    <p class="rlm-source-link">Source: <a href="https://www.bls.gov/cps/">BLS Current Population Survey</a> · <a href="https://data.bls.gov/timeseries/LNS14000000">LNS14000000</a> · <a href="https://data.bls.gov/timeseries/LNS11300000">LNS11300000</a> · latest vintage, not PIT</p>
  </div>`;
}

export function researchLaborMacroPanelHtml(payload) {
  const checked = validateLaborMacroPayload(payload);
  if (!checked.ok) {
    return `<section id="researchLaborMacroHost" class="rlm-root" data-labor-macro-status="unknown" aria-label="BLS labor macro"><h3>BLS labor macro</h3><p>Unknown. Missing stays Unknown. Latest vintage, not PIT. Publication and revision clocks unknown.</p></section>`;
  }
  const data = checked.data;
  const rows = data.rows
    .map((row) => {
      const u = row.unemployment_missing
        ? `<span class="rlm-missing">Missing</span>`
        : `<data class="mono-nums" value="${escapeHtml(row.unemployment_pct)}">${escapeHtml(row.unemployment_pct)}%</data>`;
      const p = row.participation_missing
        ? `<span class="rlm-missing">Missing</span>`
        : `<data class="mono-nums" value="${escapeHtml(row.participation_pct)}">${escapeHtml(row.participation_pct)}%</data>`;
      const note =
        row.period === "2025-10"
          ? "Appropriation lapse"
          : row.period === "2026-01"
            ? "Population control revision"
            : "";
      const monthLabel = note
        ? `${escapeHtml(row.period)}<br><small>${escapeHtml(note)}</small>`
        : escapeHtml(row.period);
      return `<tr data-labor-period="${escapeHtml(row.period)}"><th scope="row">${monthLabel}</th><td>${u}</td><td>${p}</td><td>${row.paired_numeric ? "yes" : "no"}</td><td>${escapeHtml(note)}</td></tr>`;
    })
    .join("");
  return `<section id="researchLaborMacroHost" class="rlm-root" data-labor-macro-status="ok" aria-label="BLS labor macro">
    <h3>BLS labor macro</h3>
    <p class="rlm-source">${escapeHtml(data.source_label)} · ${escapeHtml(data.seasonal_adjustment)} · units ${escapeHtml(data.units)} · retrieved ${escapeHtml(data.retrieval_utc)} · publication clock ${escapeHtml(data.publication_clock)} · revision clock ${escapeHtml(data.revision_clock)} · latest vintage, not PIT · cutoff ${escapeHtml(data.observation_cutoff)} · Dec 2026 absent · no forward fill</p>
    <p class="rlm-headline">Unemployment ${signedData("-0.1", data.signed_unemployment_mom_pp)} MoM and ${signedData("-0.5", data.signed_unemployment_yoy_pp)} YoY. Participation ${signedData("-0.1", data.signed_participation_mom_pp)} MoM and ${signedData("-0.7", data.signed_participation_yoy_pp)} YoY. 22/23 paired months. Not predictive. Not alpha.</p>
    ${chartHtml(data.rows)}
    <div class="rlm-table-wrap" tabindex="0">
      <table class="rlm-table">
        <caption>Monthly BLS prints. Oct 2025 Missing. Dec 2026 absent.</caption>
        <thead><tr><th scope="col">Month</th><th scope="col">Unemp. %</th><th scope="col">Part. %</th><th scope="col">Paired</th><th scope="col">Source note</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
  </section>`;
}

export function researchLaborMacroHtml(payload) {
  return `${researchLaborMacroCardsHtml(payload)}${researchLaborMacroPanelHtml(payload)}`;
}
