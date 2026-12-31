/**
 * Native CSP host for the pinned public macro brief.
 * Verifies exact payload bytes itself. Does not trust caller-supplied rows.
 * No iframe, no new research-desk API, no source-registry increment.
 */

const PIN_SHA = "6236C53A607DF42290AF46D07384C5382157D18ADB0CA5C2548B49D827517AC5";
const PIN_BYTES = 51698;
const MAX_BYTES = 51698;
const PAYLOAD_PATH = "/MACRO_BRIEF_PUBLIC.json";
const EXPECTED_GROUPS = ["inflation_wages", "labor", "activity_demand", "rates_credit"];
const EXPECTED_DATASETS = [
  "inflation",
  "bea_pce",
  "ppi",
  "bls_eci",
  "labor",
  "jolts",
  "housing_final",
  "fed_g17",
  "bea_gdp",
  "retail",
  "treasury_curve",
  "fed_g19",
];
const EXPECTED_CUTOFF = {
  inflation: "2026-12-29",
  bea_pce: null,
  ppi: "2026-12-29",
  bls_eci: "2026-12-29",
  labor: "2026-12-29",
  jolts: null,
  housing_final: "2026-12-29",
  fed_g17: null,
  bea_gdp: null,
  retail: "2026-12-29",
  treasury_curve: "2026-12-29",
  fed_g19: "2026-12-29",
};
const SECTION_TITLES = {
  inflation_wages: "Inflation and wages",
  labor: "Labor",
  activity_demand: "Activity and demand",
  rates_credit: "Rates and credit",
};

function fail(code, detail) {
  const err = new Error(detail || code);
  err.code = code;
  throw err;
}

function isUnavailable(value) {
  return value === null || value === undefined || value === "";
}

function exactValue(obj) {
  if (!obj) return "";
  if (Object.prototype.hasOwnProperty.call(obj, "value_printed") && obj.value_printed != null) {
    return String(obj.value_printed);
  }
  if (Object.prototype.hasOwnProperty.call(obj, "value") && obj.value != null) {
    return String(obj.value);
  }
  return "";
}

function bytesToHex(buf) {
  const u = new Uint8Array(buf);
  let s = "";
  for (let i = 0; i < u.length; i += 1) s += u[i].toString(16).padStart(2, "0");
  return s.toUpperCase();
}

async function sha256Hex(bytes) {
  if (!globalThis.crypto || !crypto.subtle || !crypto.subtle.digest) {
    fail("hash_unavailable", "SHA-256 is unavailable in this host.");
  }
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return bytesToHex(digest);
}

function el(tag, attrs, children) {
  const node = document.createElement(tag);
  if (attrs) {
    Object.keys(attrs).forEach((key) => {
      if (key === "text") node.textContent = attrs[key];
      else node.setAttribute(key, attrs[key]);
    });
  }
  (children || []).forEach((child) => {
    if (child) node.appendChild(child);
  });
  return node;
}

function chip(text, kind) {
  return el("span", { class: "macro-overview-chip" + (kind ? " " + kind : ""), text });
}

function publicationText(clocks) {
  if (!clocks) return { text: "unavailable", unavailable: true };
  const bits = [];
  if (clocks.publication_release_utc) bits.push(clocks.publication_release_utc);
  if (clocks.publication_release_utc_status) bits.push("status " + clocks.publication_release_utc_status);
  if (clocks.publication_release_date) bits.push(clocks.publication_release_date);
  if (clocks.publication_release_local_stated) bits.push(clocks.publication_release_local_stated);
  if (Object.prototype.hasOwnProperty.call(clocks, "publication_release_utc_printed") && isUnavailable(clocks.publication_release_utc_printed)) {
    bits.push("printed UTC unavailable");
  }
  if (clocks.publication_utc_derived_from_independent_receipt) {
    bits.push(
      "derived UTC " +
        clocks.publication_utc_derived_from_independent_receipt +
        " · " +
        (clocks.publication_utc_derived_label || "derived"),
    );
  }
  if (clocks.publication_release_date_stated) bits.push(clocks.publication_release_date_stated);
  const dateOnly =
    (clocks.publication_release_date || clocks.publication_release_date_stated) &&
    isUnavailable(clocks.publication_release_utc) &&
    isUnavailable(clocks.publication_release_time);
  if (dateOnly) bits.push("publication time Unknown");
  if (clocks.publication_unknown === true && !clocks.publication_release_utc) bits.push("publication unavailable");
  if (!bits.length) return { text: "unavailable", unavailable: true };
  const unavailable = !clocks.publication_release_utc && !clocks.publication_release_date && !clocks.publication_release_date_stated;
  return { text: bits.join(" · "), unavailable };
}

function retrievalText(clocks) {
  if (!clocks) return { text: "unavailable", unavailable: true };
  if (clocks.gdp_retrieval_clock_strings_differ_flagged_not_repaired === true) {
    return {
      text:
        (clocks.retrieval_utc_start || "start unavailable") +
        " → public clock matrix " +
        clocks.retrieval_utc_end_public_clock_matrix +
        " · parsed receipt " +
        clocks.retrieval_utc_end_parsed_receipt +
        " · same-instant GDP clocks; strings differ, flagged not repaired",
      unavailable: false,
    };
  }
  if (clocks.retrieval_utc_start || clocks.retrieval_utc_end) {
    const start = clocks.retrieval_utc_start || "start unavailable";
    const end = clocks.retrieval_utc_end || "end unavailable";
    return { text: start + " → " + end, unavailable: false };
  }
  if (clocks.rendered_verified_at_utc) {
    return {
      text: "HTTP retrieval unavailable; rendered verified " + clocks.rendered_verified_at_utc,
      unavailable: true,
    };
  }
  return { text: "unavailable", unavailable: true };
}

function measureText(row) {
  return [
    row.unit,
    "basis " + row.measure_basis,
    "seasonal " + row.seasonal_adjustment,
    "nominal_or_real " + row.nominal_or_real,
  ].join(" · ");
}

function changeLines(reported) {
  if (!reported) return null;
  const wrap = el("div", { class: "macro-overview-changes" });
  Object.keys(reported).forEach((key) => {
    const ch = reported[key];
    const bits = [key, exactValue(ch), ch.unit || "", ch.printed_or_derived || ""];
    if (Object.prototype.hasOwnProperty.call(ch, "ci90_pp")) bits.push("CI90 ±" + ch.ci90_pp + " pp");
    if (Object.prototype.hasOwnProperty.call(ch, "significant")) {
      bits.push(ch.significant === false ? "not significant" : "significant " + String(ch.significant));
    }
    wrap.appendChild(el("div", { class: "muted", text: bits.filter(Boolean).join(" · ") }));
  });
  return wrap;
}

function addDl(dl, label, value, unavailable) {
  dl.appendChild(el("dt", { text: label }));
  dl.appendChild(el("dd", { class: "hash", text: unavailable ? "unavailable" : String(value) }));
}

function rawLocalityText(group) {
  const id = group && group.dataset_id;
  if (id === "housing_final") {
    return "Housing raw SHA and bytes remain null. This is not a laptop hash.";
  }
  if (id === "inflation" || id === "ppi" || id === "labor" || id === "jolts" || id === "retail" || id === "treasury_curve") {
    let text = "Public raw verified on desktop elsewhere.";
    if (id === "ppi") text += " PPI computed_changes.json extract remains laptop-only.";
    return text;
  }
  const raw = (group && (group.raw_source_pin_from_clock_master || group.raw_source_pin_from_clock_delta)) || null;
  if (raw && raw.sha256) {
    return "Public snapshot raw pin " + raw.sha256 + " / " + raw.bytes + ". This host does not independently rehash that raw file.";
  }
  return "Public snapshot raw pin unavailable.";
}

function receiptLocalityText(group) {
  const rec = group && group.public_receipt;
  if (!rec || !rec.sha256) return "Public snapshot receipt unavailable.";
  return "Public snapshot receipt " + rec.role + " " + rec.sha256 + " / " + rec.bytes + ".";
}

function provenance(group) {
  const details = el("details", { class: "macro-overview-provenance" });
  details.appendChild(el("summary", { text: "Provenance, receipt hashes, retrieval, revisions" }));
  const dl = el("dl");
  addDl(dl, "dataset_id", group.dataset_id);
  addDl(dl, "official_url", group.official_url);
  addDl(dl, "cutoff", group.cutoff, isUnavailable(group.cutoff));
  addDl(dl, "vintage", group.vintage_label_from_source);
  addDl(dl, "point_in_time", String(group.point_in_time));
  const pub = publicationText(group.clocks);
  addDl(dl, "publication", pub.text, pub.unavailable && pub.text === "unavailable");
  if (group.clocks && group.clocks.publication_release_utc_status) {
    addDl(dl, "publication_release_utc_status", group.clocks.publication_release_utc_status);
  }
  if (group.dataset_id === "bls_eci") {
    addDl(dl, "eci_printed_local", group.clocks.publication_release_local_stated);
    addDl(dl, "eci_printed_utc", "unavailable");
  }
  const ret = retrievalText(group.clocks);
  addDl(dl, "retrieval", ret.text, ret.unavailable && !group.clocks.rendered_verified_at_utc);
  addDl(dl, "revision_clock_utc", group.clocks && group.clocks.revision_clock_utc, !(group.clocks && group.clocks.revision_clock_utc));
  if (group.public_receipt) {
    addDl(dl, "public_receipt_role", group.public_receipt.role);
    addDl(dl, "public_receipt_sha256", group.public_receipt.sha256);
    addDl(dl, "public_receipt_bytes", group.public_receipt.bytes);
  }
  if (group.public_extract) {
    addDl(dl, "public_extract_role", group.public_extract.role);
    addDl(dl, "public_extract_sha256", group.public_extract.sha256);
    addDl(dl, "public_extract_bytes", group.public_extract.bytes);
  }
  if (group.dataset_id === "ppi") {
    addDl(dl, "ppi_computed_extract_desktop", "unavailable; computed_changes.json bytes are not present on this desktop host");
  }
  if (group.public_report) {
    addDl(dl, "public_report_sha256", group.public_report.sha256);
    addDl(dl, "public_report_bytes", group.public_report.bytes);
  }
  const raw = group.raw_source_pin_from_clock_master || group.raw_source_pin_from_clock_delta;
  if (raw) {
    addDl(dl, "raw_source_sha256", raw.sha256, isUnavailable(raw.sha256));
    addDl(dl, "raw_source_bytes", raw.bytes, isUnavailable(raw.bytes));
    if (raw.note) addDl(dl, "raw_source_note", raw.note);
  } else {
    addDl(dl, "raw_source_sha256", null, true);
  }
  addDl(dl, "hash_locality", "Laptop transfer pins. Desktop overlap is receipt-level only where files exist locally.");
  addDl(dl, "raw_hash_locality", rawLocalityText(group));
  addDl(dl, "receipt_locality", receiptLocalityText(group));
  if (group.revisions_stated) addDl(dl, "revisions_stated", group.revisions_stated);
  if (group.quote_nature) addDl(dl, "quote_nature", group.quote_nature);
  if (group.fred_separation) {
    addDl(dl, "fred_separation", group.fred_separation);
    addDl(
      dl,
      "historical_fred_caveat",
      "Prior standalone FRED label swap is historical status. Current desktop labels are independently resolved. Historical FRED redistributed DGS2/DGS10 prints remain a separate series and date. No FRED numerical substitution into Treasury XML CMT.",
    );
  }
  details.appendChild(dl);
  const rev = el("ul");
  group.rows.forEach((row) => {
    rev.appendChild(
      el("li", {
        text:
          row.id +
          " revision: " +
          (row.revision == null ? "unavailable" : String(row.revision)) +
          " · preliminary: " +
          String(row.preliminary),
      }),
    );
  });
  details.appendChild(rev);
  return details;
}

function renderGroup(group) {
  const card = el("article", { class: "macro-overview-card", "data-dataset-id": group.dataset_id });
  card.appendChild(el("h3", { text: group.dataset_id }));
  const chips = el("div", { class: "macro-overview-chips" });
  chips.appendChild(chip("section " + group.group));
  chips.appendChild(chip("stale unknown", "unknown"));
  const pub = publicationText(group.clocks);
  chips.appendChild(chip(pub.unavailable ? "publication " + pub.text : "publication " + pub.text, pub.unavailable ? "unavailable" : ""));
  const ret = retrievalText(group.clocks);
  chips.appendChild(chip("retrieval " + ret.text, ret.unavailable ? "unavailable" : ""));
  if (isUnavailable(group.cutoff)) chips.appendChild(chip("cutoff unavailable", "unavailable"));
  else chips.appendChild(chip("cutoff " + group.cutoff));
  card.appendChild(chips);
  card.appendChild(
    el("p", {
      class: "muted",
      text:
        "Observation latest in extract: " +
        group.latest_observation_period_in_extract +
        (group.latest_observation_qualifier ? " · " + group.latest_observation_qualifier : "") +
        " · mixed vintage clocks stay source-specific",
    }),
  );
  card.appendChild(el("p", { class: "muted", text: rawLocalityText(group) }));
  card.appendChild(el("p", { class: "muted", text: receiptLocalityText(group) }));
  if (group.dataset_id === "bea_pce") {
    card.appendChild(el("p", { class: "muted", text: "PCE 0.1 / core 0.2 / real 0.3 are month-over-month percent changes from the preceding month." }));
  }
  if (group.dataset_id === "bls_eci") {
    card.appendChild(
      el("p", {
        class: "muted",
        text: "ECI 3-month compensation is SA current-dollar. ECI 12-month compensation and wages are NSA current-dollar. Printed 8:30 a.m. (ET); printed UTC unavailable.",
      }),
    );
  }
  if (group.dataset_id === "ppi") {
    card.appendChild(
      el("p", {
        class: "muted",
        text: "PPI publication UTC 2026-12-15T13:30:00Z · publication_release_utc_status stated_in_public_report; absent_from_PUBLIC_RECEIPT.",
      }),
    );
  }
  if (group.dataset_id === "housing_final") {
    card.appendChild(
      el("p", {
        class: "muted",
        text: "Housing starts MoM −7.1 ±12.6 CI90 not significant; YoY −9.7 ±11.9 CI90 not significant.",
      }),
    );
  }
  if (group.dataset_id === "fed_g17" || group.dataset_id === "fed_g19") {
    card.appendChild(el("p", { class: "muted", text: group.dataset_id + " publication is date-only. Publication time Unknown." }));
  }
  if (group.dataset_id === "treasury_curve") {
    card.appendChild(
      el("p", {
        class: "muted",
        text: "Prior standalone FRED label swap is historical status. Current desktop labels are independently resolved. Treasury XML CMT is distinct from historical FRED redistributed series. No FRED numerical substitution.",
      }),
    );
  }
  if (group.dataset_id === "bea_gdp") {
    card.appendChild(
      el("p", {
        class: "muted",
        text: "GDP retrieval end strings 2026-12-30T21:38:18.95251Z and 2026-12-30T21:38:18.952510Z are the same instant; flagged not repaired.",
      }),
    );
  }

  const table = el("table", { class: "macro-overview-table" });
  table.appendChild(el("caption", { text: group.dataset_id + " exact public extract values" }));
  const thead = el("thead");
  const hr = el("tr");
  ["Indicator", "Value", "Units, basis, seasonal, nominal/real", "Observation date", "Publication date/time", "Stale", "Printed or derived"].forEach((heading, idx) => {
    hr.appendChild(el("th", { scope: "col", class: idx === 1 ? "num" : "", text: heading }));
  });
  thead.appendChild(hr);
  table.appendChild(thead);
  const tb = el("tbody");
  group.rows.forEach((row) => {
    const tr = el("tr", { "data-indicator-id": row.id });
    tr.appendChild(el("th", { scope: "row", "data-label": "Indicator", text: row.name }));
    tr.appendChild(el("td", { class: "num", "data-label": "Value", text: exactValue(row) }));
    tr.appendChild(el("td", { "data-label": "Units, basis, seasonal, nominal/real", text: measureText(row) }));
    tr.appendChild(el("td", { "data-label": "Observation date", text: row.period_printed ? row.period + " · " + row.period_printed : row.period }));
    tr.appendChild(el("td", { "data-label": "Publication date/time", text: pub.unavailable && pub.text === "unavailable" ? "unavailable" : pub.text }));
    tr.appendChild(el("td", { "data-label": "Stale", text: "unknown" }));
    const pod = el("td", { "data-label": "Printed or derived", text: row.printed_or_derived });
    const changes = changeLines(row.reported_change);
    if (changes) pod.appendChild(changes);
    tr.appendChild(pod);
    tb.appendChild(tr);
  });
  table.appendChild(tb);
  card.appendChild(table);
  card.appendChild(provenance(group));
  return card;
}

function validate(payload, byteLength, sha) {
  if (byteLength > MAX_BYTES) fail("oversize", "Payload exceeds pinned byte bound.");
  if (byteLength !== PIN_BYTES) fail("wrong_size", "Payload byte length does not match pin.");
  if (sha !== PIN_SHA) fail("tamper_or_mismatch", "Payload SHA-256 does not match pin.");
  if (!payload || typeof payload !== "object") fail("missing_payload", "Payload object missing.");
  if (payload.schema !== "offline_cio_macro_brief_public_v1") fail("wrong_flags", "Unexpected schema.");
  if (payload.mode !== "offline_preview_snapshot_not_live_activation") fail("wrong_flags", "Unexpected mode.");
  const flags = [
    ["network_used", false],
    ["source_fetch_used", false],
    ["new_source_count", 0],
    ["source_group_count", 12],
    ["indicator_row_count", 29],
    ["averaging_used", false],
    ["regime_prediction_causal_trading_alpha", false],
    ["pit_claim", false],
    ["latest_claim_beyond_existing_evidence", false],
    ["raw_html_read", false],
    ["raw_headers_read", false],
    ["ppi_original_private_receipt_read", false],
  ];
  for (let i = 0; i < flags.length; i += 1) {
    if (payload[flags[i][0]] !== flags[i][1]) fail("wrong_flags", "Flag mismatch: " + flags[i][0]);
  }
  if (!payload.stale_policy || payload.stale_policy.stale_status_default !== "unknown") fail("wrong_flags", "Stale policy mismatch.");
  if (payload.stale_policy.publication_unknown_is_not_stale !== true) fail("wrong_flags", "Publication-unknown policy mismatch.");
  if (payload.stale_policy.source_specific_freshness_policy_verified !== false) fail("wrong_flags", "Freshness policy flag mismatch.");
  if (!Array.isArray(payload.groups) || payload.groups.length !== 4) fail("wrong_flags", "Section groups missing.");
  for (let i = 0; i < 4; i += 1) if (payload.groups[i] !== EXPECTED_GROUPS[i]) fail("wrong_flags", "Section group order mismatch.");
  if (!Array.isArray(payload.source_groups) || payload.source_groups.length !== 12) fail("wrong_flags", "Source group count mismatch.");
  const seenDs = {};
  const seenRow = {};
  let rowCount = 0;
  for (let i = 0; i < payload.source_groups.length; i += 1) {
    const group = payload.source_groups[i];
    if (!group || group.dataset_id !== EXPECTED_DATASETS[i]) fail("source_mismatch", "Dataset order or identity mismatch.");
    if (seenDs[group.dataset_id]) fail("duplicates", "Duplicate dataset_id.");
    seenDs[group.dataset_id] = true;
    if (EXPECTED_GROUPS.indexOf(group.group) < 0) fail("source_mismatch", "Unknown section group.");
    if (group.cutoff !== EXPECTED_CUTOFF[group.dataset_id]) fail("wrong_cutoff", "Cutoff mismatch for " + group.dataset_id);
    if (group.stale_status !== "unknown") fail("wrong_flags", "Group stale_status must remain unknown.");
    if (group.point_in_time !== false) fail("wrong_flags", "point_in_time must be false.");
    if (!Array.isArray(group.rows) || !group.rows.length) fail("missing_payload", "Source group has no rows.");
    for (let r = 0; r < group.rows.length; r += 1) {
      const row = group.rows[r];
      if (!row || !row.id) fail("missing_payload", "Indicator id missing.");
      if (seenRow[row.id]) fail("duplicates", "Duplicate indicator id.");
      seenRow[row.id] = true;
      if (row.stale_status !== "unknown") fail("wrong_flags", "Row stale_status must remain unknown.");
      if (isUnavailable(row.unit) || isUnavailable(row.period) || isUnavailable(row.name)) fail("missing_payload", "Indicator unit, period, or name missing.");
      if (isUnavailable(row.measure_basis) || isUnavailable(row.seasonal_adjustment) || isUnavailable(row.nominal_or_real)) {
        fail("missing_payload", "Indicator measure_basis, seasonal_adjustment, or nominal_or_real missing.");
      }
      if (!Object.prototype.hasOwnProperty.call(row, "value") && !Object.prototype.hasOwnProperty.call(row, "value_printed")) {
        fail("missing_payload", "Indicator value missing.");
      }
      rowCount += 1;
    }
  }
  if (rowCount !== 29) fail("wrong_flags", "Indicator row count is not 29.");
  const blocked = payload.blocked_access_note;
  if (!blocked) fail("missing_payload", "Blocked access note missing.");
  if (blocked.counted_as_dataset !== false || blocked.counted_as_source_group !== false) fail("wrong_flags", "Blocked note counted as source.");
  if (blocked.macro_observation !== false || blocked.valid_source !== false) fail("wrong_flags", "Blocked note treated as evidence.");
  const tsy = payload.source_groups.filter((item) => item.dataset_id === "treasury_curve")[0];
  if (!tsy || tsy.latest_observation_period_in_extract !== "2026-12-29") fail("wrong_cutoff", "Treasury observation cutoff mismatch.");
  if (tsy.newer_than_cutoff_excluded !== "2026-12-30") fail("wrong_cutoff", "Treasury newer-than-cutoff exclusion mismatch.");
}

function render(root, payload) {
  root.replaceChildren();
  const banner = el("div", { class: "macro-overview-banner" });
  banner.appendChild(
    el("p", {
      text:
        "Pin verified by this host. SHA-256 " +
        PIN_SHA +
        ". Bytes " +
        PIN_BYTES +
        ". Twelve source groups. Twenty-nine indicators. Offline snapshot, not live activation, not a new measured signal, and not market-data coverage.",
    }),
  );
  banner.appendChild(
    el("p", {
      text: "Stale status for every group and indicator is unknown. Unknown publication is not stale. Unavailable clocks stay labeled unavailable. Mixed vintage clocks stay explicit.",
    }),
  );
  banner.appendChild(
    el("p", {
      text: "Receipt hashes are laptop-transfer pins. This desktop host does not hold the PPI computed_changes.json extract bytes. Existing source cards are not duplicated as new signals. new_source_count remains 0.",
    }),
  );
  root.appendChild(banner);

  EXPECTED_GROUPS.forEach((gid) => {
    const section = el("section", { id: "macro-section-" + gid, "aria-labelledby": "macro-heading-" + gid });
    section.appendChild(el("h2", { id: "macro-heading-" + gid, text: SECTION_TITLES[gid] }));
    payload.source_groups
      .filter((group) => group.group === gid)
      .forEach((group) => {
        section.appendChild(renderGroup(group));
      });
    root.appendChild(section);
  });

  const blocked = payload.blocked_access_note;
  const bsec = el("section", { id: "macro-section-blocked", "aria-labelledby": "macro-heading-blocked" });
  bsec.appendChild(el("h2", { id: "macro-heading-blocked", text: "Blocked access note" }));
  const box = el("aside", { class: "macro-overview-blocked", "data-evidence-id": blocked.evidence_id });
  box.appendChild(el("p", { text: "NVIDIA IR HTTP " + blocked.http_status + " access denied. This note is not a macro observation, not earnings data, and not a thirteenth source group." }));
  box.appendChild(el("p", { text: "Publication date/time: unavailable. Retrieval UTC " + blocked.retrieval_utc + " is not publication time." }));
  bsec.appendChild(box);
  root.appendChild(bsec);

  const unk = el("section", { "aria-labelledby": "macro-heading-unknowns" });
  unk.appendChild(el("h2", { id: "macro-heading-unknowns", text: "Unknown and unavailable items already in the payload" }));
  const ul = el("ul");
  (payload.unknowns || []).forEach((item) => ul.appendChild(el("li", { text: item })));
  unk.appendChild(ul);
  const det = el("details");
  det.appendChild(el("summary", { text: "Contradictions flagged, not repaired" }));
  const cul = el("ul");
  (payload.contradictions_flagged_not_repaired || []).forEach((item) => cul.appendChild(el("li", { text: item })));
  det.appendChild(cul);
  unk.appendChild(det);
  root.appendChild(unk);
}

function showFail(root, err) {
  root.replaceChildren();
  const panel = el("div", { class: "macro-overview-fail", role: "alert" });
  panel.textContent = "Fail closed: " + (err.code || "error") + ". " + (err.message || "Payload rejected.") + " No indicator table is shown.";
  root.appendChild(panel);
  root.setAttribute("data-macro-overview-state", "fail");
  root.setAttribute("data-indicator-count", "0");
}

async function readBoundedBytes(response) {
  if (!response.body || typeof response.body.getReader !== "function") {
    fail("missing_payload", "Pinned payload stream is unavailable.");
  }
  const reader = response.body.getReader();
  const chunks = [];
  let total = 0;
  while (true) {
    const step = await reader.read();
    if (step.done) break;
    const piece = step.value instanceof Uint8Array ? step.value : new Uint8Array(step.value);
    if (total + piece.byteLength > PIN_BYTES) {
      try {
        await reader.cancel();
      } catch {
        /* ignore cancel after overflow */
      }
      fail("oversize_predecode", "Payload exceeds pinned byte bound before decode.");
    }
    chunks.push(piece);
    total += piece.byteLength;
  }
  if (total !== PIN_BYTES) fail("wrong_size", "Payload byte length does not match pin.");
  const bytes = new Uint8Array(total);
  let offset = 0;
  for (let i = 0; i < chunks.length; i += 1) {
    bytes.set(chunks[i], offset);
    offset += chunks[i].byteLength;
  }
  return bytes;
}

async function loadPinnedPayload() {
  const response = await fetch(PAYLOAD_PATH, { method: "GET", credentials: "omit", cache: "no-store" });
  if (!response.ok) fail("missing_payload", "Pinned payload is missing.");
  const bytes = await readBoundedBytes(response);
  const sha = await sha256Hex(bytes);
  if (sha !== PIN_SHA) fail("tamper_or_mismatch", "Payload SHA-256 does not match pin.");
  let payload;
  try {
    payload = JSON.parse(new TextDecoder("utf-8").decode(bytes));
  } catch {
    fail("tamper_or_mismatch", "Payload is not valid canonical JSON.");
  }
  validate(payload, bytes.length, sha);
  return payload;
}

let overviewGeneration = 0;
let overviewInflight = null;

function overlayCoveringBrief() {
  return ["researchEarningsCalendarSection", "researchCompanyFinancingSection", "researchAlphabetIssuerSection"].some((id) => {
    const node = document.getElementById(id);
    return Boolean(node && !node.hidden);
  });
}

function briefTabActive() {
  const panel = document.getElementById("operatorBriefPanel");
  return Boolean(panel && !panel.hidden && !overlayCoveringBrief());
}

function canCommit(generation, details) {
  return generation === overviewGeneration && details.open && briefTabActive();
}

async function loadExpanded(root, details) {
  if (overviewInflight) return overviewInflight;
  const generation = ++overviewGeneration;
  overviewInflight = (async () => {
    root.setAttribute("data-macro-overview-state", "loading");
    root.replaceChildren(el("p", { class: "muted", text: "Checking pinned macro overview payload…" }));
    try {
      const payload = await loadPinnedPayload();
      if (!canCommit(generation, details)) return;
      render(root, payload);
      root.setAttribute("data-macro-overview-state", "ready");
      root.setAttribute("data-indicator-count", "29");
      root.setAttribute("data-source-group-count", "12");
    } catch (err) {
      if (!canCommit(generation, details)) return;
      showFail(root, err);
    } finally {
      if (generation === overviewGeneration) overviewInflight = null;
    }
  })();
  return overviewInflight;
}

export function notifyMacroOverviewTab(tab) {
  if (tab === "brief") return;
  overviewGeneration += 1;
  overviewInflight = null;
  const root = document.getElementById("macroOverviewMount");
  const details = document.getElementById("macroOverviewDetails");
  if (root && root.getAttribute("data-macro-overview-state") === "loading") {
    root.setAttribute("data-macro-overview-state", "idle");
    root.setAttribute("data-indicator-count", "0");
    root.replaceChildren(el("p", { class: "muted", text: "Open this overview to load the pinned public macro brief. Missing or invalid content stays fail-closed." }));
  }
  if (details) details.open = false;
}

export function bindMacroOverviewHost(mount) {
  const root = mount || document.getElementById("macroOverviewMount");
  const details = document.getElementById("macroOverviewDetails");
  if (!root || !details) return;
  if (details.dataset.macroOverviewHostBound === "true") return;
  details.dataset.macroOverviewHostBound = "true";
  root.setAttribute("data-macro-overview-state", "idle");
  details.addEventListener("toggle", () => {
    if (!details.open) {
      overviewGeneration += 1;
      overviewInflight = null;
      return;
    }
    if (root.getAttribute("data-macro-overview-state") === "ready") return;
    void loadExpanded(root, details);
  });
}

export async function bindMacroOverview(mount) {
  bindMacroOverviewHost(mount);
}
