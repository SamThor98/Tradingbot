/**
 * Local research watchlist collection.
 * In-memory client state, explicit JSON import/export, user-entered identity
 * and evidence clocks. Host may inject a cache-loader callback for measured
 * closes. No module fetch, no auto persistence, no sharing, no live quotes,
 * no portfolio reads, no consensus, no orders.
 *
 * Root integration (do not edit consumers in this file):
 *   import {
 *     createEmptyWatchlistCollection,
 *     createWatchlistSession,
 *     researchWatchlistsHtml,
 *     bindResearchWatchlists,
 *     applyWatchlistEvent,
 *   } from "./modules/researchWatchlists.js";
 *   const session = createWatchlistSession();
 *   host.innerHTML = researchWatchlistsHtml(session.getState(), session.getUi());
 *   bindResearchWatchlists(host, session.handlers());
 * Load `/static/researchWatchlists.css` after readability.css.
 *
 * Callbacks (all optional; a session supplies them):
 *   onSelectGroup(id)
 *   onAddGroup(name)
 *   onRenameGroup({ id, name })
 *   onRemoveGroup(id)
 *   onSelectMember({ groupId, ticker })
 *   onAddMember({ groupId, ticker })
 *   onUpdateMember({ groupId, ticker, identity, note })
 *   onRemoveMember({ groupId, ticker })
 *   onAddEvidence({ groupId, ticker, label, asOf, note })
 *   onUpdateEvidence({ groupId, ticker, evidenceId, label, asOf, note })
 *   onRemoveEvidence({ groupId, ticker, evidenceId })
 *   onToggleCompare({ groupId, ticker })
 *   onFilterChange(query)
 *   onExport()
 *   onImportText(text)
 *   onImportConfirm()
 *   onImportCancel()
 *   onMarketCutoff(asOf)
 *   onRequestMarketData({ tickers, asOf })
 *
 * Market payload (host injects; this module never fetches):
 *   schema_id: "research_watchlist_market_data_v1"
 *   as_of, rows[{ ticker, close, close_date, missing, stale, horizons, provenance }]
 */

import { escapeHtml } from "./format.js";

export const RESEARCH_WATCHLISTS_CSS_HREF = "/static/researchWatchlists.css";
export const RESEARCH_WATCHLISTS_KIND = "research_watchlist_collection";
export const RESEARCH_WATCHLISTS_HEADING = "Group the names you are actually following.";
export const SCHEMA_VERSION = 1;
export const MAX_GROUPS = 8;
export const MAX_MEMBERS_PER_GROUP = 24;
export const MAX_TOTAL_MEMBERS = 64;
export const MAX_EVIDENCE_PER_MEMBER = 8;
export const MAX_COMPARE = 4;
export const MAX_NOTE_CHARS = 2000;
export const MAX_LABEL_CHARS = 120;
export const MAX_NAME_CHARS = 80;
export const MAX_IMPORT_CHARS = 100000;
export const MAX_MARKET_TICKERS = 24;
export const MARKET_SCHEMA_ID = "research_watchlist_market_data_v1";
export const MARKET_AUDIENCE = "operator";
export const MARKET_PRICE_BASIS = "split_adjusted_close";
export const UNKNOWN = "Unknown";
const ISO_DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

const TICKER_RE = /^[A-Z][A-Z0-9.-]{0,9}$/;
const ID_RE = /^[A-Za-z][A-Za-z0-9_-]{0,31}$/;
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const ISO_CLOCK_RE =
  /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-]\d{2}:\d{2})$/;
const URL_LIKE = /^(?:https?:)?\/\//i;
const FORBIDDEN_IMPORT_KEYS = Object.freeze([
  "portfolio",
  "holdings",
  "positions",
  "quotes",
  "prices",
  "consensus",
  "orders",
]);

function isPlainObject(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function clipText(value, max) {
  if (typeof value !== "string" && typeof value !== "number") return "";
  return String(value).trim().slice(0, max);
}

function displayOrUnknown(value) {
  const text = clipText(value, MAX_NOTE_CHARS);
  return text || UNKNOWN;
}

export function normalizeTicker(value) {
  if (typeof value !== "string" && typeof value !== "number") return "";
  const symbol = String(value).trim().toUpperCase();
  return TICKER_RE.test(symbol) ? symbol : "";
}

function isRealDate(ymd) {
  const year = Number(ymd.slice(0, 4));
  const month = Number(ymd.slice(5, 7));
  const day = Number(ymd.slice(8, 10));
  if (!Number.isInteger(year) || !Number.isInteger(month) || !Number.isInteger(day)) return false;
  if (month < 1 || month > 12 || day < 1) return false;
  const stamp = new Date(Date.UTC(year, month - 1, day));
  return stamp.getUTCFullYear() === year && stamp.getUTCMonth() === month - 1 && stamp.getUTCDate() === day;
}

/** User-entered clocks only. Empty stays empty. Invalid is rejected. */
export function normalizeEvidenceClock(value) {
  if (value == null) return { ok: true, value: null };
  if (typeof value !== "string" && typeof value !== "number") {
    return { ok: false, error: "Evidence clock must be text." };
  }
  const raw = String(value).trim();
  if (!raw) return { ok: true, value: null };
  if (DATE_RE.test(raw)) {
    return isRealDate(raw)
      ? { ok: true, value: raw }
      : { ok: false, error: "Evidence date is not a real calendar day." };
  }
  if (ISO_CLOCK_RE.test(raw)) {
    const datePart = raw.slice(0, 10);
    if (!isRealDate(datePart)) return { ok: false, error: "Evidence timestamp date is not a real calendar day." };
    const utcMs = evidenceClockUtcMs(raw);
    if (utcMs == null) return { ok: false, error: "Evidence timestamp offset is invalid." };
    return { ok: true, value: raw };
  }
  return { ok: false, error: "Enter YYYY-MM-DD or a timezone-aware ISO timestamp." };
}

export function evidenceClockUtcMs(value) {
  if (typeof value !== "string" || !value) return null;
  if (DATE_RE.test(value)) {
    if (!isRealDate(value)) return null;
    const year = Number(value.slice(0, 4));
    const month = Number(value.slice(5, 7));
    const day = Number(value.slice(8, 10));
    return Date.UTC(year, month - 1, day);
  }
  if (!ISO_CLOCK_RE.test(value) || !isRealDate(value.slice(0, 10))) return null;
  const match = value.match(
    /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2})(?:\.(\d{1,6}))?)?(Z|[+-]\d{2}:\d{2})$/,
  );
  if (!match) return null;
  const hour = Number(match[4]);
  const minute = Number(match[5]);
  const second = Number(match[6] || "0");
  if (hour > 23 || minute > 59 || second > 59) return null;
  let offsetMin = 0;
  if (match[8] !== "Z") {
    const sign = match[8].startsWith("-") ? -1 : 1;
    const offH = Number(match[8].slice(1, 3));
    const offM = Number(match[8].slice(4, 6));
    if (offH > 14 || offM > 59) return null;
    offsetMin = sign * (offH * 60 + offM);
  }
  return Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3]), hour, minute, second) - offsetMin * 60000;
}

export function latestEvidenceClock(evidence) {
  const rows = Array.isArray(evidence) ? evidence : [];
  let best = null;
  let bestMs = null;
  for (const item of rows) {
    const clock = item?.asOf;
    const ms = evidenceClockUtcMs(clock);
    if (ms == null) continue;
    if (bestMs == null || ms > bestMs) {
      best = clock;
      bestMs = ms;
    }
  }
  return best;
}

export function memberKey(groupId, ticker) {
  return `${groupId}::${ticker}`;
}

function parseMemberKey(key) {
  if (typeof key !== "string") return null;
  const split = key.indexOf("::");
  if (split <= 0) return null;
  const groupId = key.slice(0, split);
  const ticker = normalizeTicker(key.slice(split + 2));
  if (!ID_RE.test(groupId) || !ticker) return null;
  return { groupId, ticker };
}

function emptyIdentity() {
  return { name: "", sector: "", industry: "", exchange: "" };
}

function normalizeIdentity(raw) {
  const source = isPlainObject(raw) ? raw : {};
  return {
    name: clipText(source.name, MAX_NAME_CHARS),
    sector: clipText(source.sector, MAX_NAME_CHARS),
    industry: clipText(source.industry, MAX_NAME_CHARS),
    exchange: clipText(source.exchange, MAX_NAME_CHARS),
  };
}

function nextId(prefix, existing) {
  const used = new Set(existing);
  for (let i = 1; i <= existing.length + 8; i += 1) {
    const id = `${prefix}${i}`;
    if (!used.has(id)) return id;
  }
  return `${prefix}${existing.length + 1}`;
}

function totalMembers(groups) {
  return groups.reduce((sum, group) => sum + group.members.length, 0);
}

function findGroup(state, groupId) {
  return state.groups.find((group) => group.id === groupId) || null;
}

function findMember(group, ticker) {
  return group?.members.find((row) => row.ticker === ticker) || null;
}

function pruneSelection(state) {
  if (!findGroup(state, state.selectedGroupId)) {
    state.selectedGroupId = state.groups[0]?.id || null;
  }
  const selected = parseMemberKey(state.selectedMemberKey);
  const group = selected ? findGroup(state, selected.groupId) : null;
  if (!selected || !findMember(group, selected.ticker)) {
    const fallbackGroup = findGroup(state, state.selectedGroupId);
    const fallbackTicker = fallbackGroup?.members[0]?.ticker;
    state.selectedMemberKey = fallbackTicker ? memberKey(fallbackGroup.id, fallbackTicker) : null;
  }
  state.compareKeys = state.compareKeys.filter((key) => {
    const parsed = parseMemberKey(key);
    return parsed && findMember(findGroup(state, parsed.groupId), parsed.ticker);
  });
  if (state.compareKeys.length > MAX_COMPARE) state.compareKeys = state.compareKeys.slice(0, MAX_COMPARE);
  return state;
}

export function createEmptyWatchlistCollection() {
  return {
    schemaVersion: SCHEMA_VERSION,
    kind: RESEARCH_WATCHLISTS_KIND,
    selectedGroupId: null,
    selectedMemberKey: null,
    compareKeys: [],
    groups: [],
  };
}

export function createEmptyUiState() {
  return {
    status: "",
    error: "",
    filter: "",
    importText: "",
    importPreview: null,
    importError: "",
    marketCutoff: "",
    marketPayload: null,
    marketError: "",
  };
}

export function normalizeMarketCutoff(value) {
  if (typeof value !== "string") return "";
  const text = value.trim();
  if (!ISO_DATE_RE.test(text)) return "";
  const [year, month, day] = text.split("-").map(Number);
  const stamp = new Date(Date.UTC(year, month - 1, day));
  if (stamp.getUTCFullYear() !== year || stamp.getUTCMonth() !== month - 1 || stamp.getUTCDate() !== day) return "";
  return text;
}

function measuredClose(value) {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function marketRowMap(payload) {
  const rows = Array.isArray(payload?.rows) ? payload.rows : [];
  const map = new Map();
  for (const row of rows) {
    const ticker = normalizeTicker(row?.ticker);
    if (ticker) map.set(ticker, row);
  }
  return map;
}

function freezeMarketRequest({ generation, asOf, tickers }) {
  return Object.freeze({
    generation,
    asOf,
    tickers: Object.freeze([...(tickers || [])]),
  });
}

function sameTickerList(left, right) {
  if (!Array.isArray(left) || !Array.isArray(right) || left.length !== right.length) return false;
  return left.every((ticker, index) => ticker === right[index]);
}

export function verifyWatchlistMarketPayload(payload, request) {
  if (!isPlainObject(payload)) return { ok: false, error: "Host returned an unrecognized cache payload." };
  if (payload.schema_id !== MARKET_SCHEMA_ID) return { ok: false, error: "Host returned an unrecognized cache payload." };
  if (payload.audience !== MARKET_AUDIENCE) return { ok: false, error: "Cache payload audience is not operator." };
  if (payload.authorized !== true) return { ok: false, error: "Cache payload is not authorized." };
  if (!["ok", "partial", "unavailable"].includes(payload.status)) {
    return { ok: false, error: "Cache payload status is not usable." };
  }
  if (payload.as_of !== request.asOf) return { ok: false, error: "Cache payload cutoff does not match the request." };
  if (!Array.isArray(payload.rows)) return { ok: false, error: "Cache payload rows must be an array." };
  if (payload.rows.length !== request.tickers.length) {
    return { ok: false, error: "Cache payload row set does not match the requested tickers." };
  }
  if (Array.isArray(payload.tickers) && !sameTickerList(payload.tickers, request.tickers)) {
    return { ok: false, error: "Cache payload ticker list does not match the requested tickers." };
  }
  const seenTickers = new Set();
  const seenDates = new Set();
  for (let index = 0; index < request.tickers.length; index += 1) {
    const expected = request.tickers[index];
    const row = payload.rows[index];
    if (!isPlainObject(row)) return { ok: false, error: "Cache payload row is not an object." };
    const ticker = normalizeTicker(row.ticker);
    if (ticker !== expected) return { ok: false, error: "Cache payload row order does not match the request." };
    if (seenTickers.has(ticker)) return { ok: false, error: "Cache payload contains a duplicate ticker." };
    seenTickers.add(ticker);
    if (row.cutoff != null && row.cutoff !== request.asOf) {
      return { ok: false, error: "Cache payload mixes cutoffs." };
    }
    const basis = row.price_basis || row.provenance?.price_basis;
    if (basis !== MARKET_PRICE_BASIS) return { ok: false, error: "Cache payload price basis is not split-adjusted close." };
    if (row.close_date != null) {
      if (typeof row.close_date !== "string" || !DATE_RE.test(row.close_date) || !isRealDate(row.close_date)) {
        return { ok: false, error: "Cache payload close date is invalid." };
      }
      if (row.close_date > request.asOf) return { ok: false, error: "Cache payload contains a future close date." };
      const dateKey = `${ticker}:${row.close_date}`;
      if (seenDates.has(dateKey)) return { ok: false, error: "Cache payload contains a duplicate close date." };
      seenDates.add(dateKey);
    }
  }
  return { ok: true, error: "" };
}

export function watchlistMarketTickers(state) {
  return watchlistMarketRequest(state).tickers;
}

export function watchlistMarketRequest(state) {
  const current = isPlainObject(state) ? state : createEmptyWatchlistCollection();
  const all = [];
  const seenAll = new Set();
  for (const group of current.groups || []) {
    for (const member of group.members || []) {
      const ticker = normalizeTicker(member?.ticker);
      if (!ticker || seenAll.has(ticker)) continue;
      seenAll.add(ticker);
      all.push(ticker);
    }
  }
  const group = (current.groups || []).find((row) => row.id === current.selectedGroupId) || null;
  const tickers = [];
  const seen = new Set();
  for (const member of group?.members || []) {
    const ticker = normalizeTicker(member?.ticker);
    if (!ticker || seen.has(ticker)) continue;
    seen.add(ticker);
    tickers.push(ticker);
    if (tickers.length >= MAX_MARKET_TICKERS) break;
  }
  return {
    tickers,
    requested: tickers.length,
    total: all.length,
    omitted: Math.max(0, all.length - tickers.length),
    groupId: group?.id || null,
    groupName: group?.name || null,
  };
}

const IMPORT_TOP_KEYS = Object.freeze([
  "schemaVersion",
  "kind",
  "selectedGroupId",
  "selectedMemberKey",
  "compareKeys",
  "groups",
]);
const IMPORT_GROUP_KEYS = Object.freeze(["id", "name", "members"]);
const IMPORT_MEMBER_KEYS = Object.freeze(["ticker", "identity", "note", "evidence"]);
const IMPORT_IDENTITY_KEYS = Object.freeze(["name", "sector", "industry", "exchange"]);
const IMPORT_EVIDENCE_KEYS = Object.freeze(["id", "label", "asOf", "note"]);

function rejectUnknownKeys(value, allowed, label) {
  if (!isPlainObject(value)) return `${label} must be an object.`;
  for (const key of Object.keys(value)) {
    if (FORBIDDEN_IMPORT_KEYS.includes(key)) return "Import cannot include portfolio, quote, consensus, or order fields.";
    if (!allowed.includes(key)) return `${label} has an unsupported key.`;
  }
  return "";
}

function nestedForbidden(value) {
  if (Array.isArray(value)) return value.some((item) => nestedForbidden(item));
  if (!isPlainObject(value)) return false;
  for (const [key, child] of Object.entries(value)) {
    if (FORBIDDEN_IMPORT_KEYS.includes(key)) return true;
    if (nestedForbidden(child)) return true;
  }
  return false;
}

function normalizeEvidenceItem(raw, existingIds, { requireId = false } = {}) {
  if (!isPlainObject(raw)) return { ok: false, error: "Each evidence row must be an object." };
  const keyError = rejectUnknownKeys(raw, IMPORT_EVIDENCE_KEYS, "Evidence row");
  if (keyError) return { ok: false, error: keyError };
  if (raw.label != null && typeof raw.label !== "string") return { ok: false, error: "Evidence label must be text." };
  if (raw.note != null && typeof raw.note !== "string") return { ok: false, error: "Evidence note must be text." };
  if (raw.asOf != null && typeof raw.asOf !== "string") return { ok: false, error: "Evidence clock must be text." };
  const clock = normalizeEvidenceClock(raw.asOf);
  if (!clock.ok) return clock;
  let id = typeof raw.id === "string" && ID_RE.test(raw.id) ? raw.id : "";
  if (requireId && !id) return { ok: false, error: "Each imported evidence row needs a valid id." };
  if (id && existingIds.includes(id)) return { ok: false, error: "Evidence ids must be unique on a name." };
  if (!id) id = nextId("e", existingIds);
  return {
    ok: true,
    item: {
      id,
      label: clipText(raw.label, MAX_LABEL_CHARS),
      asOf: clock.value,
      note: clipText(raw.note, MAX_NOTE_CHARS),
    },
  };
}

function normalizeMember(raw, { strict = false } = {}) {
  if (!isPlainObject(raw)) return { ok: false, error: "Each member must be an object." };
  if (strict) {
    const keyError = rejectUnknownKeys(raw, IMPORT_MEMBER_KEYS, "Member");
    if (keyError) return { ok: false, error: keyError };
    if (raw.identity != null && !isPlainObject(raw.identity)) return { ok: false, error: "Member identity must be an object." };
    if (raw.identity) {
      const identityError = rejectUnknownKeys(raw.identity, IMPORT_IDENTITY_KEYS, "Identity");
      if (identityError) return { ok: false, error: identityError };
    }
    if (raw.note != null && typeof raw.note !== "string") return { ok: false, error: "Member note must be text." };
    if (raw.ticker != null && typeof raw.ticker !== "string") return { ok: false, error: "Member ticker must be text." };
    if (!Array.isArray(raw.evidence) && raw.evidence != null) {
      return { ok: false, error: "Member evidence must be an array." };
    }
  }
  const ticker = normalizeTicker(raw.ticker);
  if (!ticker) return { ok: false, error: "Each member needs a valid ticker." };
  const evidence = [];
  if (raw.evidence != null && !Array.isArray(raw.evidence)) {
    return { ok: false, error: "Member evidence must be an array." };
  }
  const rows = Array.isArray(raw.evidence) ? raw.evidence : [];
  if (rows.length > MAX_EVIDENCE_PER_MEMBER) {
    return { ok: false, error: `A name can keep at most ${MAX_EVIDENCE_PER_MEMBER} evidence rows.` };
  }
  for (const row of rows) {
    const parsed = normalizeEvidenceItem(row, evidence.map((item) => item.id), { requireId: strict });
    if (!parsed.ok) return parsed;
    evidence.push(parsed.item);
  }
  return {
    ok: true,
    member: {
      ticker,
      identity: normalizeIdentity(raw.identity),
      note: clipText(raw.note, MAX_NOTE_CHARS),
      evidence,
    },
  };
}

export function validateWatchlistCollection(parsed) {
  if (!isPlainObject(parsed)) return { ok: false, error: "Watchlist JSON must be an object.", preview: null };
  if (nestedForbidden(parsed)) {
    return { ok: false, error: "Import cannot include portfolio, quote, consensus, or order fields.", preview: null };
  }
  const topError = rejectUnknownKeys(parsed, IMPORT_TOP_KEYS, "Watchlist JSON");
  if (topError) return { ok: false, error: topError, preview: null };
  if (parsed.kind !== RESEARCH_WATCHLISTS_KIND) {
    return { ok: false, error: "JSON kind must be research_watchlist_collection.", preview: null };
  }
  if (parsed.schemaVersion !== SCHEMA_VERSION) {
    return { ok: false, error: "schemaVersion must be 1.", preview: null };
  }
  if (!Array.isArray(parsed.groups)) {
    return { ok: false, error: "Watchlist JSON must include a groups array.", preview: null };
  }
  if (parsed.compareKeys != null && !Array.isArray(parsed.compareKeys)) {
    return { ok: false, error: "compareKeys must be an array.", preview: null };
  }
  if (parsed.groups.length > MAX_GROUPS) {
    return { ok: false, error: `Collection exceeds the ${MAX_GROUPS}-group cap.`, preview: null };
  }
  const groups = [];
  const usedGroupIds = [];
  let members = 0;
  for (const rawGroup of parsed.groups) {
    if (!isPlainObject(rawGroup)) return { ok: false, error: "Each group must be an object.", preview: null };
    const groupError = rejectUnknownKeys(rawGroup, IMPORT_GROUP_KEYS, "Group");
    if (groupError) return { ok: false, error: groupError, preview: null };
    if (typeof rawGroup.name !== "string") return { ok: false, error: "Each group needs a name.", preview: null };
    const name = clipText(rawGroup.name, MAX_NAME_CHARS);
    if (!name) return { ok: false, error: "Each group needs a name.", preview: null };
    const id = typeof rawGroup.id === "string" && ID_RE.test(rawGroup.id) ? rawGroup.id : nextId("g", usedGroupIds);
    if (usedGroupIds.includes(id)) return { ok: false, error: "Group ids must be unique.", preview: null };
    usedGroupIds.push(id);
    if (!Array.isArray(rawGroup.members)) {
      return { ok: false, error: "Each group must include a members array.", preview: null };
    }
    const rawMembers = rawGroup.members;
    if (rawMembers.length > MAX_MEMBERS_PER_GROUP) {
      return { ok: false, error: `A group can keep at most ${MAX_MEMBERS_PER_GROUP} names.`, preview: null };
    }
    const groupMembers = [];
    const seen = new Set();
    for (const rawMember of rawMembers) {
      const parsedMember = normalizeMember(rawMember, { strict: true });
      if (!parsedMember.ok) return { ok: false, error: parsedMember.error, preview: null };
      if (seen.has(parsedMember.member.ticker)) {
        return { ok: false, error: "A group cannot list the same ticker twice.", preview: null };
      }
      seen.add(parsedMember.member.ticker);
      groupMembers.push(parsedMember.member);
      members += 1;
      if (members > MAX_TOTAL_MEMBERS) {
        return { ok: false, error: `Collection exceeds the ${MAX_TOTAL_MEMBERS}-name cap.`, preview: null };
      }
    }
    groups.push({ id, name, members: groupMembers });
  }
  const preview = pruneSelection({
    schemaVersion: SCHEMA_VERSION,
    kind: RESEARCH_WATCHLISTS_KIND,
    selectedGroupId: typeof parsed.selectedGroupId === "string" ? parsed.selectedGroupId : groups[0]?.id || null,
    selectedMemberKey: typeof parsed.selectedMemberKey === "string" ? parsed.selectedMemberKey : null,
    compareKeys: Array.isArray(parsed.compareKeys) ? parsed.compareKeys.filter((key) => typeof key === "string") : [],
    groups,
  });
  return { ok: true, error: null, preview };
}

export function parseWatchlistCollectionText(text) {
  if (typeof text !== "string") return { ok: false, error: "Import text is missing.", preview: null };
  if (text.length > MAX_IMPORT_CHARS) return { ok: false, error: "Import file exceeds the local size cap.", preview: null };
  const trimmed = text.trim();
  if (!trimmed) return { ok: false, error: "Import text is empty.", preview: null };
  if (URL_LIKE.test(trimmed) && !trimmed.startsWith("{")) {
    return { ok: false, error: "Import payload must be JSON, not a URL.", preview: null };
  }
  let parsed;
  try {
    parsed = JSON.parse(trimmed);
  } catch {
    return { ok: false, error: "Import text is not valid JSON.", preview: null };
  }
  return validateWatchlistCollection(parsed);
}

export function serializeWatchlistCollection(state) {
  const current = isPlainObject(state) ? pruneSelection(clone(state)) : createEmptyWatchlistCollection();
  const payload = {
    schemaVersion: SCHEMA_VERSION,
    kind: RESEARCH_WATCHLISTS_KIND,
    selectedGroupId: current.selectedGroupId,
    selectedMemberKey: current.selectedMemberKey,
    compareKeys: current.compareKeys.slice(0, MAX_COMPARE),
    groups: current.groups.slice(0, MAX_GROUPS).map((group) => ({
      id: group.id,
      name: group.name,
      members: group.members.slice(0, MAX_MEMBERS_PER_GROUP).map((member) => ({
        ticker: member.ticker,
        identity: normalizeIdentity(member.identity),
        note: clipText(member.note, MAX_NOTE_CHARS),
        evidence: (member.evidence || []).slice(0, MAX_EVIDENCE_PER_MEMBER).map((item) => ({
          id: item.id,
          label: clipText(item.label, MAX_LABEL_CHARS),
          asOf: item.asOf || null,
          note: clipText(item.note, MAX_NOTE_CHARS),
        })),
      })),
    })),
  };
  return `${JSON.stringify(payload, null, 2)}\n`;
}

export function downloadWatchlistCollection(state, filename = "research-watchlists.json") {
  const text = serializeWatchlistCollection(state);
  if (typeof Blob === "undefined" || typeof document === "undefined") {
    return { ok: true, text, downloaded: false };
  }
  const blob = new Blob([text], { type: "application/json" });
  const href = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = href;
  link.download = filename;
  link.rel = "noopener";
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(href);
  return { ok: true, text, downloaded: true };
}

function fail(state, error) {
  return { ok: false, state, error };
}

function succeed(state) {
  return { ok: true, state: pruneSelection(state), error: "" };
}

export function applyWatchlistEvent(state, event) {
  const current = isPlainObject(state) ? pruneSelection(clone(state)) : createEmptyWatchlistCollection();
  const type = event?.type;
  if (type === "reset") return succeed(createEmptyWatchlistCollection());
  if (type === "selectGroup") {
    if (!findGroup(current, event.id)) return fail(current, "That group is not in this collection.");
    current.selectedGroupId = event.id;
    return succeed(current);
  }
  if (type === "addGroup") {
    const name = clipText(event.name, MAX_NAME_CHARS);
    if (!name) return fail(current, "Enter a group name.");
    if (current.groups.length >= MAX_GROUPS) return fail(current, `This collection already has ${MAX_GROUPS} groups.`);
    const group = { id: nextId("g", current.groups.map((row) => row.id)), name, members: [] };
    current.groups.push(group);
    current.selectedGroupId = group.id;
    return succeed(current);
  }
  if (type === "renameGroup") {
    const group = findGroup(current, event.id);
    const name = clipText(event.name, MAX_NAME_CHARS);
    if (!group) return fail(current, "That group is not in this collection.");
    if (!name) return fail(current, "Enter a group name.");
    group.name = name;
    return succeed(current);
  }
  if (type === "removeGroup") {
    if (!findGroup(current, event.id)) return fail(current, "That group is not in this collection.");
    current.groups = current.groups.filter((group) => group.id !== event.id);
    return succeed(current);
  }
  if (type === "selectMember") {
    const ticker = normalizeTicker(event.ticker);
    const group = findGroup(current, event.groupId);
    if (!group || !findMember(group, ticker)) return fail(current, "That name is not in the selected group.");
    current.selectedGroupId = group.id;
    current.selectedMemberKey = memberKey(group.id, ticker);
    return succeed(current);
  }
  if (type === "addMember") {
    const group = findGroup(current, event.groupId || current.selectedGroupId);
    const ticker = normalizeTicker(event.ticker);
    if (!group) return fail(current, "Create a group before adding a name.");
    if (!ticker) return fail(current, "Enter a valid ticker.");
    if (findMember(group, ticker)) return fail(current, "That ticker is already in this group.");
    if (group.members.length >= MAX_MEMBERS_PER_GROUP) {
      return fail(current, `This group already has ${MAX_MEMBERS_PER_GROUP} names.`);
    }
    if (totalMembers(current.groups) >= MAX_TOTAL_MEMBERS) {
      return fail(current, `This collection already has ${MAX_TOTAL_MEMBERS} names.`);
    }
    group.members.push({ ticker, identity: emptyIdentity(), note: "", evidence: [] });
    current.selectedGroupId = group.id;
    current.selectedMemberKey = memberKey(group.id, ticker);
    return succeed(current);
  }
  if (type === "updateMember") {
    const ticker = normalizeTicker(event.ticker);
    const group = findGroup(current, event.groupId);
    const member = findMember(group, ticker);
    if (!member) return fail(current, "That name is not in the selected group.");
    if (event.identity !== undefined) member.identity = normalizeIdentity(event.identity);
    if (event.note !== undefined) member.note = clipText(event.note, MAX_NOTE_CHARS);
    return succeed(current);
  }
  if (type === "removeMember") {
    const ticker = normalizeTicker(event.ticker);
    const group = findGroup(current, event.groupId);
    if (!group || !findMember(group, ticker)) return fail(current, "That name is not in the selected group.");
    group.members = group.members.filter((row) => row.ticker !== ticker);
    return succeed(current);
  }
  if (type === "addEvidence") {
    const ticker = normalizeTicker(event.ticker);
    const group = findGroup(current, event.groupId);
    const member = findMember(group, ticker);
    if (!member) return fail(current, "That name is not in the selected group.");
    if (member.evidence.length >= MAX_EVIDENCE_PER_MEMBER) {
      return fail(current, `This name already has ${MAX_EVIDENCE_PER_MEMBER} evidence rows.`);
    }
    const parsed = normalizeEvidenceItem(
      { label: event.label, asOf: event.asOf, note: event.note },
      member.evidence.map((item) => item.id),
    );
    if (!parsed.ok) return fail(current, parsed.error);
    member.evidence.push(parsed.item);
    return succeed(current);
  }
  if (type === "updateEvidence") {
    const ticker = normalizeTicker(event.ticker);
    const group = findGroup(current, event.groupId);
    const member = findMember(group, ticker);
    const item = member?.evidence.find((row) => row.id === event.evidenceId);
    if (!item) return fail(current, "That evidence row is not on this name.");
    const parsed = normalizeEvidenceItem(
      { id: item.id, label: event.label ?? item.label, asOf: event.asOf ?? item.asOf, note: event.note ?? item.note },
      member.evidence.filter((row) => row.id !== item.id).map((row) => row.id),
    );
    if (!parsed.ok) return fail(current, parsed.error);
    Object.assign(item, parsed.item);
    return succeed(current);
  }
  if (type === "removeEvidence") {
    const ticker = normalizeTicker(event.ticker);
    const group = findGroup(current, event.groupId);
    const member = findMember(group, ticker);
    if (!member?.evidence.some((row) => row.id === event.evidenceId)) {
      return fail(current, "That evidence row is not on this name.");
    }
    member.evidence = member.evidence.filter((row) => row.id !== event.evidenceId);
    return succeed(current);
  }
  if (type === "toggleCompare") {
    const ticker = normalizeTicker(event.ticker);
    const group = findGroup(current, event.groupId);
    if (!group || !findMember(group, ticker)) return fail(current, "That name is not in the selected group.");
    const key = memberKey(group.id, ticker);
    if (current.compareKeys.includes(key)) {
      current.compareKeys = current.compareKeys.filter((item) => item !== key);
      return succeed(current);
    }
    if (current.compareKeys.length >= MAX_COMPARE) {
      return fail(current, `Compare at most ${MAX_COMPARE} names at a time.`);
    }
    current.compareKeys.push(key);
    return succeed(current);
  }
  if (type === "importReplace") {
    const checked = validateWatchlistCollection(event.payload);
    if (!checked.ok) return fail(current, checked.error);
    return succeed(checked.preview);
  }
  return fail(current, "Unknown watchlist action.");
}

function companyHref(ticker) {
  return `/?screen=research&section=company&ticker=${encodeURIComponent(ticker)}`;
}

function field(id, label, value, extra = "") {
  return `<label class="rw-field" for="${escapeHtml(id)}">${escapeHtml(label)}
    <input id="${escapeHtml(id)}" ${extra} value="${escapeHtml(value || "")}" /></label>`;
}

function groupNavHtml(state) {
  if (!state.groups.length) {
    return `<p class="rw-muted">No groups yet. Create a named group, then add tickers you type yourself.</p>`;
  }
  return `<div class="rw-group-nav" role="group" aria-label="Watchlist groups">${state.groups
    .map((group) => {
      const selected = group.id === state.selectedGroupId;
      return `<button type="button" class="rw-group-btn" data-rw-select-group="${escapeHtml(group.id)}" aria-pressed="${selected ? "true" : "false"}">${escapeHtml(group.name)} <span class="rw-muted">${group.members.length}</span></button>`;
    })
    .join("")}</div>`;
}

function payloadMatchesUi(ui, payload) {
  if (!payload || payload.schema_id !== MARKET_SCHEMA_ID) return false;
  const cutoff = normalizeMarketCutoff(ui?.marketCutoff);
  if (!cutoff || payload.as_of !== cutoff) return false;
  if (payload.audience !== MARKET_AUDIENCE || payload.authorized !== true) return false;
  return true;
}

function cachedCloseLabel(ui, ticker) {
  const payload = ui?.marketPayload;
  if (!payloadMatchesUi(ui, payload)) return UNKNOWN;
  const row = marketRowMap(payload).get(ticker);
  if (!row || row.missing === true) return UNKNOWN;
  const close = measuredClose(row.close);
  if (close == null) return UNKNOWN;
  const stamp = typeof row.close_date === "string" && row.close_date ? row.close_date : UNKNOWN;
  const stale = row.stale === true ? " stale vs cached SPY" : "";
  return `${close} · ${stamp}${stale}`;
}

function membersTableHtml(state, ui) {
  const group = findGroup(state, state.selectedGroupId);
  if (!group) return "";
  const needle = clipText(ui.filter, MAX_NAME_CHARS).toLowerCase();
  const rows = group.members.filter((member) => {
    if (!needle) return true;
    const hay = `${member.ticker} ${member.identity.name} ${member.identity.sector} ${member.note}`.toLowerCase();
    return hay.includes(needle);
  });
  if (!group.members.length) {
    return `<p class="rw-muted">This group has no names yet.</p>`;
  }
  if (!rows.length) {
    return `<p class="rw-muted">No names in this group match the filter.</p>`;
  }
  const body = rows
    .map((member) => {
      const key = memberKey(group.id, member.ticker);
      const selected = state.selectedMemberKey === key;
      const compared = state.compareKeys.includes(key);
      const latest = latestEvidenceClock(member.evidence);
      return `<tr aria-selected="${selected ? "true" : "false"}">
        <td><button type="button" data-rw-select-member="${escapeHtml(member.ticker)}" data-rw-group="${escapeHtml(group.id)}">${escapeHtml(member.ticker)}</button></td>
        <td>${escapeHtml(displayOrUnknown(member.identity.name))}</td>
        <td>${escapeHtml(displayOrUnknown(member.identity.sector))}</td>
        <td>${escapeHtml(latest || UNKNOWN)}</td>
        <td>${member.evidence.length}</td>
        <td class="rw-market-cell">${escapeHtml(cachedCloseLabel(ui, member.ticker))}</td>
        <td><label class="rw-check"><input type="checkbox" data-rw-compare="${escapeHtml(member.ticker)}" data-rw-group="${escapeHtml(group.id)}" ${compared ? "checked" : ""} /> Compare</label></td>
      </tr>`;
    })
    .join("");
  return `<div class="rw-table-wrap" tabindex="0" role="region" aria-label="Names in the selected group">
    <table class="rw-table">
      <caption>User-entered names in ${escapeHtml(group.name)}</caption>
      <thead><tr>
        <th scope="col">Ticker</th>
        <th scope="col">Company</th>
        <th scope="col">Sector</th>
        <th scope="col">Latest evidence clock</th>
        <th scope="col">Evidence rows</th>
        <th scope="col">Cached close</th>
        <th scope="col">Compare</th>
      </tr></thead>
      <tbody>${body}</tbody>
    </table>
  </div>
  <p class="rw-scroll-hint">Scroll sideways to read every column. Missing identity and clocks stay ${UNKNOWN}.</p>`;
}

function memberEditorHtml(state) {
  const selected = parseMemberKey(state.selectedMemberKey);
  const group = selected ? findGroup(state, selected.groupId) : null;
  const member = selected ? findMember(group, selected.ticker) : null;
  if (!member || !group) {
    return `<section class="rw-panel"><h3>Selected name</h3><p class="rw-muted">Select a ticker to enter identity, a research note, and evidence clocks.</p></section>`;
  }
  const evidence = member.evidence
    .map(
      (item) => `<li class="rw-evidence-card">
        <p><strong>${escapeHtml(displayOrUnknown(item.label))}</strong>
          <span class="rw-muted"> · clock ${escapeHtml(item.asOf || UNKNOWN)}</span></p>
        <p>${escapeHtml(item.note || "No user-entered evidence note.")}</p>
        <button type="button" class="rw-btn secondary" data-rw-remove-evidence="${escapeHtml(item.id)}">Remove evidence row</button>
      </li>`,
    )
    .join("");
  return `<section class="rw-panel" aria-labelledby="rwMemberHeading">
    <h3 id="rwMemberHeading">${escapeHtml(member.ticker)} in ${escapeHtml(group.name)}</h3>
    <p class="rw-muted">Identity, notes, and clocks are user-entered. This panel does not fetch filings, quotes, or holdings.
      <a href="${escapeHtml(companyHref(member.ticker))}" target="_blank" rel="noopener noreferrer">Open company file</a>
      · <a class="ticker-hub-link" href="/?screen=ticker&amp;symbol=${encodeURIComponent(member.ticker)}" data-ticker="${escapeHtml(member.ticker)}">Open ticker hub</a></p>
    <form class="rw-form" data-rw-member-form data-rw-group="${escapeHtml(group.id)}" data-rw-ticker="${escapeHtml(member.ticker)}">
      ${field("rwIdentityName", "Company name", member.identity.name, `maxlength="${MAX_NAME_CHARS}" autocomplete="off"`)}
      ${field("rwIdentitySector", "Sector", member.identity.sector, `maxlength="${MAX_NAME_CHARS}" autocomplete="off"`)}
      ${field("rwIdentityIndustry", "Industry", member.identity.industry, `maxlength="${MAX_NAME_CHARS}" autocomplete="off"`)}
      ${field("rwIdentityExchange", "Exchange", member.identity.exchange, `maxlength="${MAX_NAME_CHARS}" autocomplete="off"`)}
      <label class="rw-field rw-field-wide" for="rwMemberNote">Research note
        <textarea id="rwMemberNote" maxlength="${MAX_NOTE_CHARS}" rows="3">${escapeHtml(member.note)}</textarea></label>
      <button type="submit" class="rw-btn">Save name</button>
      <button type="button" class="rw-btn secondary" data-rw-remove-member="${escapeHtml(member.ticker)}" data-rw-group="${escapeHtml(group.id)}">Remove name</button>
    </form>
    <h4>Evidence-linked notes</h4>
    <p class="rw-muted">Attach a label, the as-of clock you actually have, and a note. A missing clock stays ${UNKNOWN}. These rows are not verified filings.</p>
    <form class="rw-form" data-rw-evidence-form data-rw-group="${escapeHtml(group.id)}" data-rw-ticker="${escapeHtml(member.ticker)}">
      ${field("rwEvidenceLabel", "Evidence label", "", `maxlength="${MAX_LABEL_CHARS}" autocomplete="off"`)}
      ${field("rwEvidenceAsOf", "Evidence clock", "", `maxlength="40" autocomplete="off" placeholder="YYYY-MM-DD"`)}
      <label class="rw-field rw-field-wide" for="rwEvidenceNote">Evidence note
        <textarea id="rwEvidenceNote" maxlength="${MAX_NOTE_CHARS}" rows="2"></textarea></label>
      <button type="submit" class="rw-btn">Add evidence row</button>
    </form>
    ${member.evidence.length ? `<ul class="rw-evidence-list">${evidence}</ul>` : `<p class="rw-muted">No evidence rows on this name yet.</p>`}
  </section>`;
}

function comparisonHtml(state) {
  const columns = state.compareKeys
    .map((key) => {
      const parsed = parseMemberKey(key);
      const group = parsed ? findGroup(state, parsed.groupId) : null;
      const member = parsed ? findMember(group, parsed.ticker) : null;
      return member && group ? { group, member } : null;
    })
    .filter(Boolean);
  if (columns.length < 2) {
    return `<section class="rw-panel"><h3>Cross-company comparison</h3>
      <p class="rw-muted">Select two to ${MAX_COMPARE} names to compare user-entered identity, notes, and evidence clocks. This table does not load prices, peer medians, or consensus.</p></section>`;
  }
  const head = columns
    .map(({ group, member }) => `<th scope="col">${escapeHtml(member.ticker)}<span class="rw-muted"> · ${escapeHtml(group.name)}</span></th>`)
    .join("");
  const row = (label, getter) =>
    `<tr><th scope="row">${escapeHtml(label)}</th>${columns.map(({ member }) => `<td>${escapeHtml(getter(member))}</td>`).join("")}</tr>`;
  return `<section class="rw-panel">
    <h3>Cross-company comparison</h3>
    <p class="rw-muted">Side-by-side view of fields typed in this collection. Valuation workbook multiples and Company sector medians stay on their own surfaces.</p>
    <div class="rw-table-wrap" tabindex="0" role="region" aria-label="Cross-company comparison">
      <table class="rw-table">
        <caption>User-entered comparison, not a market snapshot</caption>
        <thead><tr><th scope="col">Field</th>${head}</tr></thead>
        <tbody>
          ${row("Company", (member) => displayOrUnknown(member.identity.name))}
          ${row("Sector", (member) => displayOrUnknown(member.identity.sector))}
          ${row("Industry", (member) => displayOrUnknown(member.identity.industry))}
          ${row("Exchange", (member) => displayOrUnknown(member.identity.exchange))}
          ${row("Research note", (member) => member.note || UNKNOWN)}
          ${row("Evidence rows", (member) => String(member.evidence.length))}
          ${row("Latest evidence clock", (member) => latestEvidenceClock(member.evidence) || UNKNOWN)}
        </tbody>
      </table>
    </div>
  </section>`;
}

function formatMeasured(value, digits = 2) {
  const number = measuredClose(value) ?? (typeof value === "number" && Number.isFinite(value) ? value : null);
  return number == null ? UNKNOWN : number.toFixed(digits);
}

function horizonLabel(row, horizon) {
  const sample = row?.horizons?.[String(horizon)];
  if (!sample || sample.status !== "ok" || typeof sample.vs_spy_pp !== "number" || !Number.isFinite(sample.vs_spy_pp)) {
    return UNKNOWN;
  }
  return `${sample.vs_spy_pp.toFixed(2)} pp`;
}

function staleLabel(row) {
  if (row?.stale === true) return "stale vs cached SPY";
  if (row?.stale === false) return "aligned to cached SPY";
  return UNKNOWN;
}

function marketDataHtml(state, ui) {
  const request = watchlistMarketRequest(state);
  const tickers = request.tickers;
  const payload = payloadMatchesUi(ui, ui.marketPayload) ? ui.marketPayload : null;
  const rows = payload ? marketRowMap(payload) : new Map();
  const omittedNote =
    request.omitted > 0
      ? `Requested ${request.requested} of ${request.total} collection names from selected group ${request.groupName || UNKNOWN}. ${request.omitted} omitted name${request.omitted === 1 ? "" : "s"} ${request.omitted === 1 ? "is" : "are"} not missing cache rows.`
      : `Requested ${request.requested} of ${request.total} collection names from selected group ${request.groupName || UNKNOWN}.`;
  const body = tickers
    .map((ticker) => {
      const row = rows.get(ticker);
      const provenance = row?.provenance && typeof row.provenance === "object" ? row.provenance : null;
      const showClose = Boolean(row && row.missing !== true && payload);
      return `<tr>
        <td>${escapeHtml(ticker)}</td>
        <td class="mono-nums">${escapeHtml(showClose ? formatMeasured(row.close) : UNKNOWN)}</td>
        <td>${escapeHtml(showClose ? row?.close_date || UNKNOWN : UNKNOWN)}</td>
        <td>${row?.missing === true ? "missing" : row?.missing === false ? "present" : UNKNOWN}</td>
        <td>${escapeHtml(staleLabel(row))}</td>
        <td class="mono-nums">${escapeHtml(horizonLabel(row, 1))}</td>
        <td class="mono-nums">${escapeHtml(horizonLabel(row, 5))}</td>
        <td class="mono-nums">${escapeHtml(horizonLabel(row, 20))}</td>
        <td>${escapeHtml(provenance?.relpath || UNKNOWN)}</td>
        <td class="rw-hash">${escapeHtml(provenance?.sha256 || UNKNOWN)}</td>
      </tr>`;
    })
    .join("");
  const spy = payload?.benchmark && typeof payload.benchmark === "object" ? payload.benchmark : null;
  const spyLine = spy
    ? `Benchmark SPY cached session ${spy.close_date || UNKNOWN}; stale versus cutoff: ${spy.stale === true ? "yes" : spy.stale === false ? "no" : UNKNOWN}. Aligned to cached SPY, not a live quote.`
    : "Benchmark SPY stays Unknown until a verified host payload arrives.";
  return `<section class="rw-panel rw-market" aria-labelledby="rwMarketHeading">
    <h3 id="rwMarketHeading">Cached market fields</h3>
    <p class="rw-muted">Measured compact closes and matched SPY-relative samples for names you typed. Price-only. Not a trade recommendation. User-entered notes stay in the panel above.</p>
    <p class="rw-muted">${escapeHtml(omittedNote)}</p>
    <form class="rw-form" data-rw-market-form>
      <label class="rw-field" for="rwMarketCutoff">Cache cutoff
        <input id="rwMarketCutoff" maxlength="10" autocomplete="off" placeholder="YYYY-MM-DD" value="${escapeHtml(ui.marketCutoff || "")}" /></label>
      <button type="submit" class="rw-btn" ${tickers.length ? "" : "disabled"}>Load cached closes</button>
    </form>
    ${ui.marketError ? `<p class="rw-error" role="alert">${escapeHtml(ui.marketError)}</p>` : ""}
    <p class="rw-muted">${escapeHtml(spyLine)}</p>
    ${
      tickers.length
        ? `<div class="rw-table-wrap" tabindex="0" role="region" aria-label="Cached watchlist market fields">
            <table class="rw-table">
              <caption>Host-injected cache payload for the selected group. Missing values stay ${UNKNOWN}. Omitted names are not listed as missing.</caption>
              <thead><tr>
                <th scope="col">Ticker</th>
                <th scope="col">Close</th>
                <th scope="col">Close date</th>
                <th scope="col">Missing</th>
                <th scope="col">Stale vs cached SPY</th>
                <th scope="col">1-session vs SPY</th>
                <th scope="col">5-session vs SPY</th>
                <th scope="col">20-session vs SPY</th>
                <th scope="col">Cache file</th>
                <th scope="col">SHA-256</th>
              </tr></thead>
              <tbody>${body}</tbody>
            </table>
          </div>`
        : `<p class="rw-muted">Add a user-entered ticker before requesting cached closes.</p>`
    }
    <p class="rw-muted">This module does not fetch, sync holdings or scan names, or invent consensus. At most ${MAX_MARKET_TICKERS} tickers from the selected group are requested.</p>
  </section>`;
}

function importExportHtml(ui) {
  const preview = ui.importPreview;
  const previewHtml = preview
    ? `<div class="rw-preview" role="status">
        <p>Import preview: ${preview.groups.length} group${preview.groups.length === 1 ? "" : "s"}, ${totalMembers(preview.groups)} name${totalMembers(preview.groups) === 1 ? "" : "s"}. Confirm to replace the in-memory collection.</p>
        <button type="button" class="rw-btn" data-rw-import-confirm>Confirm import</button>
        <button type="button" class="rw-btn secondary" data-rw-import-cancel>Cancel import</button>
      </div>`
    : "";
  return `<section class="rw-panel">
    <h3>Explicit JSON import and export</h3>
    <p class="rw-muted">Nothing is saved unless you export. Import replaces memory only after you confirm the preview. This collection is not shared.</p>
    <div class="rw-actions">
      <button type="button" class="rw-btn" data-rw-export>Export JSON</button>
    </div>
    <form class="rw-form" data-rw-import-form>
      <label class="rw-field rw-field-wide" for="rwImportText">Paste watchlist JSON
        <textarea id="rwImportText" rows="4">${escapeHtml(ui.importText || "")}</textarea></label>
      <label class="rw-field" for="rwImportFile">Or choose a JSON file
        <input id="rwImportFile" type="file" accept="application/json,.json" /></label>
      <button type="submit" class="rw-btn">Preview import</button>
    </form>
    ${ui.importError ? `<p class="rw-error" role="alert">${escapeHtml(ui.importError)}</p>` : ""}
    ${previewHtml}
  </section>`;
}

export function researchWatchlistsHtml(state, uiState = {}) {
  const current = isPlainObject(state) ? pruneSelection(clone(state)) : createEmptyWatchlistCollection();
  const ui = { ...createEmptyUiState(), ...(isPlainObject(uiState) ? uiState : {}) };
  const group = findGroup(current, current.selectedGroupId);
  return `<section class="research-watchlists" data-rw-root>
    <header class="rw-header">
      <p class="rw-kicker">Local watchlists</p>
      <h2>${escapeHtml(RESEARCH_WATCHLISTS_HEADING)}</h2>
      <p class="rw-lead">User-defined groups, company identity, research notes, and evidence clocks stay in this browser tab until you export JSON. Following still shows the desk bench, watch, book, and scan union. This module does not replace the US scanner.</p>
    </header>
    <p class="rw-status" aria-live="polite">${escapeHtml(ui.error || ui.status || "In-memory collection. No auto persistence.")}</p>
    <section class="rw-panel">
      <h3>Groups</h3>
      <form class="rw-form" data-rw-group-form>
        ${field("rwGroupName", "New group name", "", `maxlength="${MAX_NAME_CHARS}" autocomplete="off"`)}
        <button type="submit" class="rw-btn" ${current.groups.length >= MAX_GROUPS ? "disabled" : ""}>Add group</button>
      </form>
      ${groupNavHtml(current)}
      ${
        group
          ? `<form class="rw-form" data-rw-rename-form data-rw-group="${escapeHtml(group.id)}">
              ${field("rwRenameGroup", "Rename selected group", group.name, `maxlength="${MAX_NAME_CHARS}" autocomplete="off"`)}
              <button type="submit" class="rw-btn secondary">Rename group</button>
              <button type="button" class="rw-btn secondary" data-rw-remove-group="${escapeHtml(group.id)}">Remove group</button>
            </form>
            <form class="rw-form" data-rw-member-add-form data-rw-group="${escapeHtml(group.id)}">
              ${field("rwMemberTicker", "Add ticker", "", `maxlength="10" autocomplete="off" spellcheck="false"`)}
              <button type="submit" class="rw-btn">Add name</button>
            </form>
            <label class="rw-field" for="rwFilter">Filter names in this group
              <input id="rwFilter" maxlength="${MAX_NAME_CHARS}" value="${escapeHtml(ui.filter || "")}" /></label>
            ${membersTableHtml(current, ui)}`
          : ""
      }
    </section>
    ${memberEditorHtml(current)}
    ${marketDataHtml(current, ui)}
    ${comparisonHtml(current)}
    ${importExportHtml(ui)}
    <section class="rw-panel">
      <h3>Limits</h3>
      <ul class="rw-list">
        <li>At most ${MAX_GROUPS} groups, ${MAX_MEMBERS_PER_GROUP} names per group, ${MAX_TOTAL_MEMBERS} names in the collection, ${MAX_EVIDENCE_PER_MEMBER} evidence rows per name, and ${MAX_COMPARE} names in comparison.</li>
        <li>Notes and clocks are private user entries. They are not published research, expert feeds, or trade instructions.</li>
        <li>Cached closes appear only after the host injects a measured payload for an exact YYYY-MM-DD cutoff.</li>
        <li>Existing Notes, Library, Company, Screener, and Following tabs keep their current contracts until a later integration pass.</li>
      </ul>
    </section>
  </section>`;
}

function closestAttr(target, attr) {
  if (!target || typeof target.closest !== "function") return null;
  return target.closest(`[${attr}]`);
}

function formField(form, id) {
  return form?.querySelector?.(`#${id}`) || form?.querySelector?.(`[id="${id}"]`);
}

export function bindResearchWatchlists(root, handlers = {}) {
  if (!root || typeof root.addEventListener !== "function") return () => {};
  if (typeof root._researchWatchlistsUnbind === "function") root._researchWatchlistsUnbind();

  const onClick = (event) => {
    const groupBtn = closestAttr(event.target, "data-rw-select-group");
    if (groupBtn) {
      handlers.onSelectGroup?.(groupBtn.getAttribute("data-rw-select-group"));
      return;
    }
    const memberBtn = closestAttr(event.target, "data-rw-select-member");
    if (memberBtn) {
      handlers.onSelectMember?.({
        groupId: memberBtn.getAttribute("data-rw-group"),
        ticker: memberBtn.getAttribute("data-rw-select-member"),
      });
      return;
    }
    const removeGroup = closestAttr(event.target, "data-rw-remove-group");
    if (removeGroup) {
      handlers.onRemoveGroup?.(removeGroup.getAttribute("data-rw-remove-group"));
      return;
    }
    const removeMember = closestAttr(event.target, "data-rw-remove-member");
    if (removeMember) {
      handlers.onRemoveMember?.({
        groupId: removeMember.getAttribute("data-rw-group"),
        ticker: removeMember.getAttribute("data-rw-remove-member"),
      });
      return;
    }
    const removeEvidence = closestAttr(event.target, "data-rw-remove-evidence");
    if (removeEvidence) {
      handlers.onRemoveEvidence?.({ evidenceId: removeEvidence.getAttribute("data-rw-remove-evidence") });
      return;
    }
    if (closestAttr(event.target, "data-rw-export")) {
      handlers.onExport?.();
      return;
    }
    if (closestAttr(event.target, "data-rw-import-confirm")) {
      handlers.onImportConfirm?.();
      return;
    }
    if (closestAttr(event.target, "data-rw-import-cancel")) {
      handlers.onImportCancel?.();
    }
  };

  const onChange = (event) => {
    const compare = closestAttr(event.target, "data-rw-compare");
    if (compare) {
      handlers.onToggleCompare?.({
        groupId: compare.getAttribute("data-rw-group"),
        ticker: compare.getAttribute("data-rw-compare"),
      });
      return;
    }
    if (event.target?.id === "rwFilter") {
      handlers.onFilterChange?.(event.target.value || "");
      return;
    }
    if (event.target?.id === "rwImportFile") {
      const file = event.target.files?.[0];
      if (!file || typeof file.text !== "function") return;
      file.text().then((text) => handlers.onImportText?.(text)).catch(() => handlers.onImportText?.(""));
    }
  };

  const onInput = (event) => {
    if (event.target?.id === "rwFilter") handlers.onFilterChange?.(event.target.value || "");
    if (event.target?.id === "rwMarketCutoff") handlers.onMarketCutoff?.(event.target.value || "");
  };

  const onSubmit = (event) => {
    const form = event.target;
    if (!form || typeof form.getAttribute !== "function") return;
    if (form.getAttribute("data-rw-group-form") != null) {
      event.preventDefault?.();
      handlers.onAddGroup?.(formField(form, "rwGroupName")?.value || "");
      return;
    }
    if (form.getAttribute("data-rw-rename-form") != null) {
      event.preventDefault?.();
      handlers.onRenameGroup?.({
        id: form.getAttribute("data-rw-group"),
        name: formField(form, "rwRenameGroup")?.value || "",
      });
      return;
    }
    if (form.getAttribute("data-rw-member-add-form") != null) {
      event.preventDefault?.();
      handlers.onAddMember?.({
        groupId: form.getAttribute("data-rw-group"),
        ticker: formField(form, "rwMemberTicker")?.value || "",
      });
      return;
    }
    if (form.getAttribute("data-rw-member-form") != null) {
      event.preventDefault?.();
      handlers.onUpdateMember?.({
        groupId: form.getAttribute("data-rw-group"),
        ticker: form.getAttribute("data-rw-ticker"),
        identity: {
          name: formField(form, "rwIdentityName")?.value || "",
          sector: formField(form, "rwIdentitySector")?.value || "",
          industry: formField(form, "rwIdentityIndustry")?.value || "",
          exchange: formField(form, "rwIdentityExchange")?.value || "",
        },
        note: formField(form, "rwMemberNote")?.value || "",
      });
      return;
    }
    if (form.getAttribute("data-rw-evidence-form") != null) {
      event.preventDefault?.();
      handlers.onAddEvidence?.({
        groupId: form.getAttribute("data-rw-group"),
        ticker: form.getAttribute("data-rw-ticker"),
        label: formField(form, "rwEvidenceLabel")?.value || "",
        asOf: formField(form, "rwEvidenceAsOf")?.value || "",
        note: formField(form, "rwEvidenceNote")?.value || "",
      });
      return;
    }
    if (form.getAttribute("data-rw-import-form") != null) {
      event.preventDefault?.();
      handlers.onImportText?.(formField(form, "rwImportText")?.value || "");
      return;
    }
    if (form.getAttribute("data-rw-market-form") != null) {
      event.preventDefault?.();
      const asOf = normalizeMarketCutoff(formField(form, "rwMarketCutoff")?.value || "");
      handlers.onMarketCutoff?.(asOf);
      handlers.onRequestMarketData?.({ asOf });
    }
  };

  root.addEventListener("click", onClick);
  root.addEventListener("change", onChange);
  root.addEventListener("input", onInput);
  root.addEventListener("submit", onSubmit);
  const unbind = () => {
    root.removeEventListener?.("click", onClick);
    root.removeEventListener?.("change", onChange);
    root.removeEventListener?.("input", onInput);
    root.removeEventListener?.("submit", onSubmit);
    if (root._researchWatchlistsUnbind === unbind) root._researchWatchlistsUnbind = null;
  };
  root._researchWatchlistsUnbind = unbind;
  return unbind;
}

const MARKET_CLEAR_EVENTS = new Set([
  "selectGroup",
  "addGroup",
  "removeGroup",
  "addMember",
  "removeMember",
  "importReplace",
  "reset",
]);

export function createWatchlistSession(options = {}) {
  let state = createEmptyWatchlistCollection();
  let ui = createEmptyUiState();
  let marketGeneration = 0;
  const loadMarketData = typeof options.loadMarketData === "function" ? options.loadMarketData : null;

  const clearMarketPayload = () => {
    marketGeneration += 1;
    ui = { ...ui, marketPayload: null, marketError: "", marketRequest: null };
  };

  const setResult = (result, okStatus, eventType) => {
    state = result.state;
    if (result.ok && MARKET_CLEAR_EVENTS.has(eventType)) clearMarketPayload();
    ui = { ...ui, error: result.ok ? "" : result.error, status: result.ok ? okStatus : "" };
    return result;
  };

  const dispatch = (event, okStatus) => setResult(applyWatchlistEvent(state, event), okStatus, event?.type);

  return {
    getState: () => clone(state),
    getUi: () => clone(ui),
    dispatch,
    handlers() {
      return {
        onSelectGroup: (id) => dispatch({ type: "selectGroup", id }, "Group selected."),
        onAddGroup: (name) => dispatch({ type: "addGroup", name }, "Group added in memory."),
        onRenameGroup: ({ id, name }) => dispatch({ type: "renameGroup", id, name }, "Group renamed."),
        onRemoveGroup: (id) => dispatch({ type: "removeGroup", id }, "Group removed from memory."),
        onSelectMember: ({ groupId, ticker }) =>
          dispatch({ type: "selectMember", groupId, ticker }, "Name selected."),
        onAddMember: ({ groupId, ticker }) => dispatch({ type: "addMember", groupId, ticker }, "Name added in memory."),
        onUpdateMember: (payload) => dispatch({ type: "updateMember", ...payload }, "Name saved in memory."),
        onRemoveMember: ({ groupId, ticker }) =>
          dispatch({ type: "removeMember", groupId, ticker }, "Name removed from memory."),
        onAddEvidence: (payload) => {
          const selected = parseMemberKey(state.selectedMemberKey);
          dispatch(
            {
              type: "addEvidence",
              groupId: payload.groupId || selected?.groupId,
              ticker: payload.ticker || selected?.ticker,
              label: payload.label,
              asOf: payload.asOf,
              note: payload.note,
            },
            "Evidence row added in memory.",
          );
        },
        onRemoveEvidence: ({ evidenceId }) => {
          const selected = parseMemberKey(state.selectedMemberKey);
          if (!selected) return;
          dispatch(
            { type: "removeEvidence", groupId: selected.groupId, ticker: selected.ticker, evidenceId },
            "Evidence row removed.",
          );
        },
        onToggleCompare: ({ groupId, ticker }) =>
          dispatch({ type: "toggleCompare", groupId, ticker }, "Comparison set updated."),
        onFilterChange: (query) => {
          ui = { ...ui, filter: clipText(query, MAX_NAME_CHARS) };
        },
        onExport: () => {
          const exported = downloadWatchlistCollection(state);
          ui = { ...ui, error: "", status: exported.downloaded ? "JSON exported." : "JSON serialized." };
          return exported;
        },
        onImportText: (text) => {
          const parsed = parseWatchlistCollectionText(text);
          ui = {
            ...ui,
            importText: typeof text === "string" ? text.slice(0, MAX_IMPORT_CHARS) : "",
            importPreview: parsed.ok ? parsed.preview : null,
            importError: parsed.ok ? "" : parsed.error,
            error: parsed.ok ? "" : parsed.error,
            status: parsed.ok ? "Import preview ready. Confirm to replace memory." : "",
          };
          return parsed;
        },
        onImportConfirm: () => {
          if (!ui.importPreview) {
            ui = { ...ui, error: "Preview an import before confirming.", status: "" };
            return { ok: false, state, error: ui.error };
          }
          const result = dispatch({ type: "importReplace", payload: ui.importPreview }, "Imported into memory.");
          ui = { ...ui, importPreview: null, importError: "", importText: "" };
          return result;
        },
        onImportCancel: () => {
          ui = { ...ui, importPreview: null, importError: "", status: "Import cancelled. Memory unchanged." };
        },
        onMarketCutoff: (asOf) => {
          const typed = typeof asOf === "string" ? asOf.trim().slice(0, 10) : "";
          const normalized = normalizeMarketCutoff(typed);
          const nextCutoff = normalized || typed;
          if (nextCutoff !== (ui.marketCutoff || "")) {
            clearMarketPayload();
          }
          ui = { ...ui, marketCutoff: nextCutoff };
        },
        onRequestMarketData: async () => {
          const asOf = normalizeMarketCutoff(ui.marketCutoff);
          const requestTickers = watchlistMarketRequest(state).tickers;
          if (!asOf) {
            clearMarketPayload();
            ui = { ...ui, marketError: "Enter an exact YYYY-MM-DD cache cutoff.", marketPayload: null };
            return { ok: false, error: ui.marketError };
          }
          if (!requestTickers.length) {
            clearMarketPayload();
            ui = { ...ui, marketError: "Add a user-entered ticker first.", marketPayload: null };
            return { ok: false, error: ui.marketError };
          }
          if (!loadMarketData) {
            clearMarketPayload();
            ui = { ...ui, marketError: "Host has not injected a cache loader.", marketPayload: null };
            return { ok: false, error: ui.marketError };
          }
          marketGeneration += 1;
          const request = freezeMarketRequest({
            generation: marketGeneration,
            asOf,
            tickers: requestTickers,
          });
          ui = { ...ui, marketRequest: { generation: request.generation, asOf: request.asOf, tickers: [...request.tickers] } };
          try {
            const payload = await loadMarketData({
              tickers: [...request.tickers],
              asOf: request.asOf,
              generation: request.generation,
            });
            if (request.generation !== marketGeneration) {
              return { ok: false, error: "Discarded a stale cache response.", discarded: true };
            }
            if (normalizeMarketCutoff(ui.marketCutoff) !== request.asOf) {
              return { ok: false, error: "Discarded a stale cache response.", discarded: true };
            }
            if (!sameTickerList(watchlistMarketRequest(state).tickers, request.tickers)) {
              return { ok: false, error: "Discarded a stale cache response.", discarded: true };
            }
            const verified = verifyWatchlistMarketPayload(payload, request);
            if (!verified.ok) {
              ui = { ...ui, marketError: verified.error, marketPayload: null };
              return { ok: false, error: ui.marketError };
            }
            ui = { ...ui, marketPayload: payload, marketError: "", status: "Cached closes loaded from the host payload." };
            return { ok: true, payload };
          } catch {
            if (request.generation !== marketGeneration) {
              return { ok: false, error: "Discarded a stale cache response.", discarded: true };
            }
            ui = { ...ui, marketError: "Host cache loader failed.", marketPayload: null };
            return { ok: false, error: ui.marketError };
          }
        },
      };
    },
  };
}
