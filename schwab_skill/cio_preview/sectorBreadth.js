export const SECTOR_SHA="45a3e9b2fb290ddc233842aa59ed5eeaceeb495ac33b55d6f31e91789e38cea7";
export const SECTOR_BYTES=26954;
const branded=new WeakSet();
const mounts=new WeakMap();
const nativeDigest=globalThis.crypto?.subtle?.digest.bind(globalThis.crypto.subtle);
const hex=bytes=>Array.from(new Uint8Array(bytes),n=>n.toString(16).padStart(2,"0")).join("");
function deepFreeze(value){
  if(value!==null&&typeof value==="object"){
    for(const item of Object.values(value))deepFreeze(item);
    Object.freeze(value);
  }
  return value;
}
const CANONICAL = Object.freeze({
  schema_id: "research_current_sector_breadth_v1",
  as_of: "2026-12-29",
  payload_digest: "c3ddecb95fc72e04c6ffe188b4f90bb8ce77f30ce06e080ad158b30a459245f3",
  classified_rows: 1452,
  unknown_sector_rows: 17,
  accepted_rows: 1469,
});

export async function decodeSectorBreadth(bytes){
  if(!(bytes instanceof Uint8Array)||bytes.length!==SECTOR_BYTES||!nativeDigest)return null;
  try{
    // Use the same private copy for hashing and parsing.
    const own=new Uint8Array(bytes);
    if(hex(await nativeDigest("SHA-256",own))!==SECTOR_SHA)return null;
    const p=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(own));
    if(p.schema_id!==CANONICAL.schema_id||p.as_of!==CANONICAL.as_of||
       p.payload_digest!==CANONICAL.payload_digest||p.accepted_rows!==1469||
       p.classified_rows!==1452||p.unknown_sector_rows!==17||
       p.classification_source!=="gics_today"||p.classification_time!=="Unknown"||
       p.sic_blended!==false||p.historical_gics_inferred!==false||
       p.current_membership_only!==true||p.backtest!==false||p.alpha_claim!==false||
       p.promotion!==false||p.qualification!==false||p.audience!=="operator"||
       p.authorized!==true||p.parent?.source_id!=="cio_final_registry_complete_20261230"||Object.hasOwn(p.parent,"sibling")||!Array.isArray(p.sectors)||p.sectors.length!==12||
       p.metric_coverage.ret_20_measured!==1469||p.metric_coverage.ret_63_measured!==1467)return null;
    deepFreeze(p);branded.add(p);return p;
  }catch{return null;}
}
export function isVerifiedSectorBreadth(p){return branded.has(p);}
export function createSectorBreadthRequestGate(){
  let generation=0;
  return Object.freeze({
    invalidate(){generation++;},
    async request(readBytes,commit){
      const ticket=++generation;
      let p=null;
      try{
        const raw=await readBytes();
        if(ticket!==generation)return false;
        p=await decodeSectorBreadth(raw);
      }catch{p=null;}
      if(ticket!==generation)return false;
      commit(p);
      return branded.has(p);
    }
  });
}

function fmt(value, digits = 2) {
  if (value === null || value === undefined) return "Unknown";
  return Number(value).toFixed(digits);
}

function cell(doc, label, text) {
  const td = doc.createElement("td");
  td.dataset.label = label;
  td.textContent = text;
  return td;
}

function signedTriple(block) {
  return `${block.positive} / ${block.negative} / ${block.zero}`;
}

export function renderSectorBreadth(card,payload) {
  const status = card.querySelector("#sector-breadth-status");
  const summary = card.querySelector("#sector-breadth-summary");
  const body = card.querySelector("#sector-breadth-body");
  const unknown = card.querySelector("#sector-breadth-unknown");
  const caveats = card.querySelector("#sector-breadth-caveats");
  if(!status||!summary||!body||!unknown||!caveats)return false;
  const doc=card.ownerDocument;
  if (!branded.has(payload)) {
    summary.replaceChildren();body.replaceChildren();unknown.replaceChildren();caveats.replaceChildren();
    card.dataset.sectorBreadthState = "unavailable";
    status.textContent = "Sealed sector breadth is unavailable.";
    return false;
  }
  card.dataset.sectorBreadthState = "ready";
  status.textContent =
    `Cached membership cross-section. Observation cutoff ${payload.as_of}. Classification time ${payload.classification_time}. Not a live feed or a backtest.`;
  const items = [
    ["Accepted names", String(payload.accepted_rows)],
    ["Classified gics_today", String(payload.classified_rows)],
    ["Unknown sector", String(payload.unknown_sector_rows)],
    ["20-session measured", String(payload.metric_coverage.ret_20_measured)],
    ["63-session measured", String(payload.metric_coverage.ret_63_measured)],
    ["63-session missing", String(payload.metric_coverage.ret_63_missing)],
    ["Classification time", payload.classification_time],
    ["SIC blended", "No"],
  ];
  summary.replaceChildren();
  for (const [label, value] of items) {
    const wrap = doc.createElement("div");
    const dt = doc.createElement("dt");
    const dd = doc.createElement("dd");
    dt.textContent = label;
    dd.textContent = value;
    wrap.append(dt, dd);
    summary.append(wrap);
  }
  body.replaceChildren();
  for (const row of payload.sectors) {
    const tr = doc.createElement("tr");
    if (row.sector === "UNKNOWN") tr.dataset.unknown = "true";
    const th = doc.createElement("th");
    th.scope = "row";
    th.textContent = `${row.label} (${row.sector})`;
    tr.append(
      th,
      cell(doc, "Names", String(row.n)),
      cell(doc, "20-session measured", String(row.ret_20.measured)),
      cell(doc, "20 + / − / 0", signedTriple(row.ret_20)),
      cell(doc, "20 median %", fmt(row.ret_20.median_pct)),
      cell(doc, "20 breadth %", fmt(row.ret_20.breadth_positive_pct, 1)),
      cell(doc, "63-session measured", String(row.ret_63.measured)),
      cell(doc, "63 + / − / 0", signedTriple(row.ret_63)),
      cell(doc, "63 median %", fmt(row.ret_63.median_pct)),
      cell(doc, "63 breadth %", fmt(row.ret_63.breadth_positive_pct, 1)),
    );
    body.append(tr);
  }
  unknown.replaceChildren();
  for (const row of payload.unknown_sector_tickers) {
    const li = doc.createElement("li");
    li.textContent = `${row.ticker}: ${row.reason}; unused map ETF ${row.etf_on_map_not_used || "none"}; unused SIC ${row.sic_on_map_not_used || "none"}`;
    unknown.append(li);
  }
  caveats.replaceChildren();
  for (const note of payload.caveats) {
    const li = doc.createElement("li");
    li.textContent = note;
    caveats.append(li);
  }
  return true;
}

export function mountSectorBreadth(card,readBytes){
  mounts.get(card)?.invalidate();
  const gate=createSectorBreadthRequestGate();
  mounts.set(card,gate);
  const load=()=>{
    if(mounts.get(card)!==gate)return Promise.resolve(false);
    return gate.request(readBytes,p=>{if(mounts.get(card)===gate)renderSectorBreadth(card,p);});
  };
  const cleanup=()=>{gate.invalidate();if(mounts.get(card)===gate)mounts.delete(card);};
  return Object.freeze({load,cleanup});
}
