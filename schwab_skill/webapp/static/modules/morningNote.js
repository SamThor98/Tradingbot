/**
 * Short Today morning note.
 * Blocked scans collapse to one cash line. Empty names stay hidden.
 */

function clean(value) {
  if (value === null || value === undefined) return "";
  const text = String(value).trim();
  return text === "—" ? "" : text;
}

function allowance({ killSwitch, schwabDisconnected, scanBlocked }) {
  if (killSwitch) return "Trading halt";
  if (schwabDisconnected) return "Schwab disconnected";
  if (scanBlocked) return "Cash — IWM below 200d";
  return "";
}

function skipRisk(row = {}) {
  if (row.used_fallback_data) return "Fallback data";
  const status = clean(row._filter_status || "kept").toLowerCase();
  if (status && status !== "kept") {
    return status.replace(/[_-]+/g, " ");
  }
  const eventRisk = row.event_risk && typeof row.event_risk === "object" ? row.event_risk : null;
  if (eventRisk?.flagged) return "Event risk";
  const sec = clean(row.sec_risk_tag).toLowerCase();
  if (sec === "high" || sec === "medium") {
    return `${sec} SEC risk`;
  }
  const flags = Array.isArray(row.forensic_flags) ? row.forensic_flags.map((flag) => String(flag)) : [];
  if (flags.includes("beneish_manipulator")) return "Beneish flag";
  if (flags.includes("altman_distress")) return "Altman distress";
  if (flags.includes("sloan_high")) return "High Sloan";
  if (row.breakout_confirmed === false) return "Breakout unconfirmed";
  const confidence = clean(
    (row.advisory || {}).confidence_bucket || row.confidence_bucket || row.advisory_confidence,
  ).toLowerCase();
  if (!confidence || confidence === "unknown") return "";
  if (confidence === "low") return "Low confidence";
  return "";
}

function cleanReason(row = {}, strategyLabel = "") {
  const strategy = clean(strategyLabel);
  const named = strategy && !["unknown", "n/a"].includes(strategy.toLowerCase());
  const sma = Number(row.sma_200);
  const price = Number(row.price ?? row.current_price);
  let stopBit = "";
  if (Number.isFinite(sma) && sma > 0) stopBit = "Stop 3% under 200d";
  else if (Number.isFinite(price) && price > 0) stopBit = "Stop 7% under price";
  if (named && stopBit) return `${strategy} · ${stopBit}`;
  if (named) return strategy;
  return stopBit;
}

export function morningNoteCopy({
  statusChecked = false,
  statusTimedOut = false,
  statusFailed = false,
  signedOut = false,
  killSwitch = false,
  schwabDisconnected = false,
  scanBlocked = false,
  scanRunning = false,
  row = null,
  strategyLabel = "",
} = {}) {
  if (statusTimedOut && !statusChecked) {
    return { allow: "Scan timed out", name: "", risk: "" };
  }
  if (signedOut) {
    return { allow: "Sign in", name: "", risk: "" };
  }
  if (statusFailed && !statusChecked) {
    return { allow: "Scan status failed", name: "", risk: "" };
  }
  if (!statusChecked) {
    return { allow: "", name: "", risk: "" };
  }
  const allow = allowance({ killSwitch, schwabDisconnected, scanBlocked });
  const ticker = clean(row?.ticker || row?.symbol).toUpperCase();
  if (scanRunning) {
    return {
      allow,
      name: ticker || "",
      risk: "Scan running",
    };
  }
  if (!row || !ticker) {
    return { allow, name: "", risk: "" };
  }
  return {
    allow,
    name: ticker,
    risk: skipRisk(row) || cleanReason(row, strategyLabel),
  };
}
