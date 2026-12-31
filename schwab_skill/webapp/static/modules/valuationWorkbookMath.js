/**
 * Deterministic browser-side revenue-driven FCFF underwriting math.
 *
 * Pure functions only: no fetch, no storage, no DOM, no order logic.
 * Existing Quick Check FCF-growth DCF is a separate model and is not used here.
 *
 * UI coordination exports:
 *   validateWorkbook, computeValuation, solveImpliedRevenueGrowth,
 *   sensitivityMatrix, endMarginSensitivityMatrix, createIllustrativeWorkbook,
 *   importWorkbook, exportWorkbook
 *
 * Margin contract:
 *   endMargin (optional) is the explicit-horizon end-period operating margin.
 *   terminalMargin is the mature margin used for terminal-year NOPAT.
 *   If endMargin is absent, the same-margin convention sets endMargin equal to
 *   terminalMargin and computeValuation discloses that convention.
 */

export const WORKBOOK_SCHEMA_VERSION = 1;
export const WORKBOOK_KIND = "valuation_workbook";

const MONEY_SCALES = Object.freeze({
  ones: 1,
  thousands: 1e3,
  millions: 1e6,
  billions: 1e9,
});

const CASE_KEYS = Object.freeze(["marketCase", "insideView"]);

const TOP_KEYS = Object.freeze([
  "schemaVersion",
  "kind",
  "illustrative",
  "fictional",
  "asOf",
  "source",
  "identity",
  "units",
  "actuals",
  "marketCase",
  "insideView",
  "notes",
]);

const SOURCE_KEYS = Object.freeze([
  "entryMode",
  "assumptionOrigin",
  "sourceLabel",
  "labeledAsConsensus",
]);

const IDENTITY_KEYS = Object.freeze(["name", "ticker"]);
const UNITS_KEYS = Object.freeze(["moneyScale", "shareScale", "rateUnit", "priceUnit"]);
const ACTUAL_KEYS = Object.freeze([
  "baseRevenue",
  "operatingMargin",
  "pricePerShare",
  "dilutedShares",
  "debt",
  "cash",
  "otherClaims",
]);
const CASE_FIELD_KEYS = Object.freeze([
  "revenueCagr",
  "horizonYears",
  "endMargin",
  "terminalMargin",
  "wacc",
  "terminalGrowth",
  "taxRate",
  "incrementalSalesToCapital",
  "terminalRoic",
]);

const MARGIN_AXES = Object.freeze(["endMargin", "terminalMargin"]);

const ASSUMPTION_ORIGINS = Object.freeze([
  "user_inside_view",
  "user_entered_market_case",
  "user_provided_verified_source",
]);

const URL_LIKE = /(?:[a-z][a-z0-9+.-]*:\/\/|javascript:|data:)/i;
const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

function err(path, code, message) {
  return { path, code, message };
}

function isPlainObject(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function ownKeys(value) {
  return Object.keys(value);
}

function rejectUnexpected(value, allowed, path, errors) {
  for (const key of ownKeys(value)) {
    if (!allowed.includes(key)) {
      errors.push(err(path ? `${path}.${key}` : key, "unexpected_field", `Unexpected field '${key}'.`));
    }
  }
}

function rejectUrlLike(value, path, errors) {
  if (typeof value === "string" && URL_LIKE.test(value)) {
    errors.push(err(path, "url_rejected", "URL-like strings are not accepted in workbook fields."));
  }
}

function requireFiniteNumber(value, path, errors) {
  if (value === null) {
    errors.push(err(path, "null_not_zero", "Value is null; enter a finite number. Null is not treated as zero."));
    return null;
  }
  if (value === undefined || value === "") {
    errors.push(err(path, "missing", "Required numeric field is missing."));
    return null;
  }
  if (typeof value !== "number" || !Number.isFinite(value)) {
    errors.push(err(path, "not_finite_number", "Value must be a finite number, not a string, NaN, or Infinity."));
    return null;
  }
  return value;
}

function requireString(value, path, errors, { allowEmpty = false, maxLen = 240 } = {}) {
  if (value === null || value === undefined) {
    errors.push(err(path, "missing", "Required text field is missing."));
    return null;
  }
  if (typeof value !== "string") {
    errors.push(err(path, "not_string", "Value must be a string."));
    return null;
  }
  rejectUrlLike(value, path, errors);
  if (!allowEmpty && value.trim() === "") {
    errors.push(err(path, "empty", "Text field must not be empty."));
    return null;
  }
  if (value.length > maxLen) {
    errors.push(err(path, "too_long", `Text field exceeds ${maxLen} characters.`));
    return null;
  }
  return value;
}

function scaleFactor(name) {
  return MONEY_SCALES[name];
}

function afterTaxOperatingProfit(ebit, taxRate) {
  if (ebit < 0) return ebit;
  return ebit * (1 - taxRate);
}

function linearMargin(startMargin, endMargin, year, horizonYears) {
  return startMargin + (endMargin - startMargin) * (year / horizonYears);
}

function hasOwn(obj, key) {
  return Object.prototype.hasOwnProperty.call(obj, key);
}

function resolveEndMargin(caseObj) {
  if (hasOwn(caseObj, "endMargin")) {
    return {
      endMargin: caseObj.endMargin,
      endMarginConvention: "explicit",
    };
  }
  return {
    endMargin: caseObj.terminalMargin,
    endMarginConvention: "same_as_terminal_margin",
  };
}

function cloneJson(value) {
  return JSON.parse(JSON.stringify(value));
}

function validateUnits(units, errors) {
  if (!isPlainObject(units)) {
    errors.push(err("units", "missing", "units object is required; scales are not defaulted."));
    return;
  }
  rejectUnexpected(units, UNITS_KEYS, "units", errors);
  if (!Object.prototype.hasOwnProperty.call(MONEY_SCALES, units.moneyScale)) {
    errors.push(err("units.moneyScale", "invalid_unit", "moneyScale must be ones, thousands, millions, or billions."));
  }
  if (!Object.prototype.hasOwnProperty.call(MONEY_SCALES, units.shareScale)) {
    errors.push(err("units.shareScale", "invalid_unit", "shareScale must be ones, thousands, millions, or billions."));
  }
  if (units.rateUnit !== "decimal") {
    errors.push(err("units.rateUnit", "invalid_unit", "rateUnit must be 'decimal' (0.08 means 8%). Percent points are rejected."));
  }
  if (units.priceUnit !== "currency_per_share") {
    errors.push(err("units.priceUnit", "invalid_unit", "priceUnit must be 'currency_per_share'."));
  }
}

function validateSource(source, errors) {
  if (!isPlainObject(source)) {
    errors.push(err("source", "missing", "source object is required."));
    return;
  }
  rejectUnexpected(source, SOURCE_KEYS, "source", errors);
  if (source.entryMode !== "manual") {
    errors.push(err("source.entryMode", "manual_only", "entryMode must be 'manual'. Fetched or external inputs are not accepted."));
  }
  if (!ASSUMPTION_ORIGINS.includes(source.assumptionOrigin)) {
    errors.push(err(
      "source.assumptionOrigin",
      "invalid_origin",
      "assumptionOrigin must be user_inside_view, user_entered_market_case, or user_provided_verified_source.",
    ));
  }
  if (typeof source.labeledAsConsensus !== "boolean") {
    errors.push(err("source.labeledAsConsensus", "missing", "labeledAsConsensus must be an explicit boolean."));
  }
  const label = source.sourceLabel;
  if (label !== null && label !== undefined) {
    requireString(label, "source.sourceLabel", errors, { allowEmpty: true, maxLen: 240 });
  }
  if (source.labeledAsConsensus === true) {
    if (source.assumptionOrigin !== "user_provided_verified_source") {
      errors.push(err(
        "source.labeledAsConsensus",
        "consensus_unverified",
        "Consensus labeling requires a user-provided verified source.",
      ));
    }
    if (typeof label !== "string" || label.trim() === "") {
      errors.push(err(
        "source.sourceLabel",
        "consensus_unverified",
        "Consensus labeling requires a non-empty verified source label.",
      ));
    }
  }
}

function validateIdentity(identity, errors) {
  if (!isPlainObject(identity)) {
    errors.push(err("identity", "missing", "identity object is required."));
    return;
  }
  rejectUnexpected(identity, IDENTITY_KEYS, "identity", errors);
  requireString(identity.name, "identity.name", errors, { maxLen: 120 });
  if (identity.ticker !== null && identity.ticker !== undefined && identity.ticker !== "") {
    requireString(identity.ticker, "identity.ticker", errors, { maxLen: 16 });
  }
}

function validateActuals(actuals, errors) {
  if (!isPlainObject(actuals)) {
    errors.push(err("actuals", "missing", "actuals object is required."));
    return;
  }
  rejectUnexpected(actuals, ACTUAL_KEYS, "actuals", errors);
  const revenue = requireFiniteNumber(actuals.baseRevenue, "actuals.baseRevenue", errors);
  const margin = requireFiniteNumber(actuals.operatingMargin, "actuals.operatingMargin", errors);
  const price = requireFiniteNumber(actuals.pricePerShare, "actuals.pricePerShare", errors);
  const shares = requireFiniteNumber(actuals.dilutedShares, "actuals.dilutedShares", errors);
  const debt = requireFiniteNumber(actuals.debt, "actuals.debt", errors);
  const cash = requireFiniteNumber(actuals.cash, "actuals.cash", errors);
  const claims = requireFiniteNumber(actuals.otherClaims, "actuals.otherClaims", errors);
  if (revenue !== null && revenue < 0) {
    errors.push(err("actuals.baseRevenue", "negative_revenue", "baseRevenue must be >= 0."));
  }
  if (price !== null && price < 0) {
    errors.push(err("actuals.pricePerShare", "negative_price", "pricePerShare must be >= 0."));
  }
  if (shares !== null && shares <= 0) {
    errors.push(err("actuals.dilutedShares", "invalid_shares", "dilutedShares must be > 0."));
  }
  if (debt !== null && debt < 0) {
    errors.push(err("actuals.debt", "negative_claim", "debt must be >= 0."));
  }
  if (cash !== null && cash < 0) {
    errors.push(err("actuals.cash", "negative_cash", "cash must be >= 0. Enter 0 for no cash; do not use null."));
  }
  if (claims !== null && claims < 0) {
    errors.push(err("actuals.otherClaims", "negative_claim", "otherClaims must be >= 0."));
  }
  if (margin !== null && Math.abs(margin) > 2) {
    errors.push(err("actuals.operatingMargin", "unit_guard", "operatingMargin magnitude exceeds 2; confirm decimal units."));
  }
}

function validateCase(caseObj, path, errors) {
  if (!isPlainObject(caseObj)) {
    errors.push(err(path, "missing", `${path} assumption object is required; no hidden defaults are applied.`));
    return;
  }
  rejectUnexpected(caseObj, CASE_FIELD_KEYS, path, errors);
  const cagr = requireFiniteNumber(caseObj.revenueCagr, `${path}.revenueCagr`, errors);
  const horizon = requireFiniteNumber(caseObj.horizonYears, `${path}.horizonYears`, errors);
  const terminalMargin = requireFiniteNumber(caseObj.terminalMargin, `${path}.terminalMargin`, errors);
  let endMargin = null;
  if (hasOwn(caseObj, "endMargin")) {
    endMargin = requireFiniteNumber(caseObj.endMargin, `${path}.endMargin`, errors);
  }
  const wacc = requireFiniteNumber(caseObj.wacc, `${path}.wacc`, errors);
  const g = requireFiniteNumber(caseObj.terminalGrowth, `${path}.terminalGrowth`, errors);
  const tax = requireFiniteNumber(caseObj.taxRate, `${path}.taxRate`, errors);
  const stc = requireFiniteNumber(caseObj.incrementalSalesToCapital, `${path}.incrementalSalesToCapital`, errors);
  const roic = requireFiniteNumber(caseObj.terminalRoic, `${path}.terminalRoic`, errors);

  if (horizon !== null && (!Number.isInteger(horizon) || horizon < 1 || horizon > 30)) {
    errors.push(err(`${path}.horizonYears`, "invalid_horizon", "horizonYears must be an integer from 1 to 30."));
  }
  if (cagr !== null && (cagr <= -1 || Math.abs(cagr) > 2)) {
    errors.push(err(`${path}.revenueCagr`, "invalid_cagr", "revenueCagr must be > -1 and within decimal unit guards."));
  }
  if (terminalMargin !== null && Math.abs(terminalMargin) > 2) {
    errors.push(err(`${path}.terminalMargin`, "unit_guard", "terminalMargin magnitude exceeds 2; confirm decimal units."));
  }
  if (endMargin !== null && Math.abs(endMargin) > 2) {
    errors.push(err(`${path}.endMargin`, "unit_guard", "endMargin magnitude exceeds 2; confirm decimal units."));
  }
  if (tax !== null && (tax < 0 || tax > 1)) {
    errors.push(err(`${path}.taxRate`, "invalid_tax", "taxRate must be a decimal in [0, 1]."));
  }
  if (stc !== null && stc <= 0) {
    errors.push(err(`${path}.incrementalSalesToCapital`, "invalid_sales_to_capital", "incrementalSalesToCapital must be > 0."));
  }
  if (roic !== null && roic <= 0) {
    errors.push(err(`${path}.terminalRoic`, "invalid_roic", "terminalRoic must be > 0."));
  }
  if (g !== null && (g <= -1 || g >= 1)) {
    errors.push(err(`${path}.terminalGrowth`, "invalid_terminal_growth", "terminalGrowth must be a decimal in (-1, 1)."));
  }
  if (wacc !== null && (wacc <= -1 || wacc > 1)) {
    errors.push(err(`${path}.wacc`, "invalid_wacc", "wacc must be a decimal in (-1, 1]."));
  }
  if (wacc !== null && g !== null && !(wacc > g)) {
    errors.push(err(`${path}.wacc`, "wacc_not_above_growth", "WACC must be strictly greater than terminal growth."));
  }
}

function canonicalWorkbook(input) {
  const identity = {
    name: input.identity.name,
    ticker: input.identity.ticker ? String(input.identity.ticker) : "",
  };
  const pickCase = (src) => {
    const picked = {
      revenueCagr: src.revenueCagr,
      horizonYears: src.horizonYears,
      terminalMargin: src.terminalMargin,
      wacc: src.wacc,
      terminalGrowth: src.terminalGrowth,
      taxRate: src.taxRate,
      incrementalSalesToCapital: src.incrementalSalesToCapital,
      terminalRoic: src.terminalRoic,
    };
    if (hasOwn(src, "endMargin")) picked.endMargin = src.endMargin;
    return picked;
  };
  return {
    schemaVersion: WORKBOOK_SCHEMA_VERSION,
    kind: WORKBOOK_KIND,
    illustrative: input.illustrative === true,
    fictional: input.fictional === true,
    asOf: input.asOf,
    source: {
      entryMode: "manual",
      assumptionOrigin: input.source.assumptionOrigin,
      sourceLabel: input.source.sourceLabel == null ? "" : String(input.source.sourceLabel),
      labeledAsConsensus: input.source.labeledAsConsensus === true,
    },
    identity,
    units: {
      moneyScale: input.units.moneyScale,
      shareScale: input.units.shareScale,
      rateUnit: "decimal",
      priceUnit: "currency_per_share",
    },
    actuals: {
      baseRevenue: input.actuals.baseRevenue,
      operatingMargin: input.actuals.operatingMargin,
      pricePerShare: input.actuals.pricePerShare,
      dilutedShares: input.actuals.dilutedShares,
      debt: input.actuals.debt,
      cash: input.actuals.cash,
      otherClaims: input.actuals.otherClaims,
    },
    marketCase: pickCase(input.marketCase),
    insideView: pickCase(input.insideView),
    notes: input.notes == null ? "" : String(input.notes),
  };
}

/**
 * Validate a workbook object. Missing values stay missing; 0 is kept as 0.
 * @param {unknown} input
 * @returns {{ ok: boolean, errors: Array<{path: string, code: string, message: string}>, workbook: object|null }}
 */
export function validateWorkbook(input) {
  const errors = [];
  if (!isPlainObject(input)) {
    return { ok: false, errors: [err("", "malformed", "Workbook must be a plain object.")], workbook: null };
  }
  rejectUnexpected(input, TOP_KEYS, "", errors);
  if (input.schemaVersion !== WORKBOOK_SCHEMA_VERSION) {
    errors.push(err("schemaVersion", "schema_version", `schemaVersion must be ${WORKBOOK_SCHEMA_VERSION}.`));
  }
  if (input.kind !== WORKBOOK_KIND) {
    errors.push(err("kind", "kind", `kind must be '${WORKBOOK_KIND}'.`));
  }
  if (input.illustrative !== undefined && typeof input.illustrative !== "boolean") {
    errors.push(err("illustrative", "not_boolean", "illustrative must be a boolean when present."));
  }
  if (input.fictional !== undefined && typeof input.fictional !== "boolean") {
    errors.push(err("fictional", "not_boolean", "fictional must be a boolean when present."));
  }
  if (typeof input.asOf !== "string" || !ISO_DATE.test(input.asOf)) {
    errors.push(err("asOf", "invalid_as_of", "asOf must be an explicit YYYY-MM-DD date."));
  } else {
    rejectUrlLike(input.asOf, "asOf", errors);
  }
  validateSource(input.source, errors);
  validateIdentity(input.identity, errors);
  validateUnits(input.units, errors);
  validateActuals(input.actuals, errors);
  validateCase(input.marketCase, "marketCase", errors);
  validateCase(input.insideView, "insideView", errors);
  if (input.notes !== undefined && input.notes !== null) {
    requireString(input.notes, "notes", errors, { allowEmpty: true, maxLen: 2000 });
  }
  if (errors.length) {
    return { ok: false, errors, workbook: null };
  }
  return { ok: true, errors: [], workbook: canonicalWorkbook(input) };
}

function unavailableMultiple(reason) {
  return { available: false, value: null, reason };
}

function availableMultiple(value) {
  return { available: true, value, reason: null };
}

function ratioOrUnavailable(numerator, denominator, denomCode) {
  if (!Number.isFinite(numerator) || !Number.isFinite(denominator)) {
    return unavailableMultiple("non_finite");
  }
  if (denominator === 0) {
    return unavailableMultiple("zero_denominator");
  }
  if (denominator < 0) {
    return unavailableMultiple(denomCode || "negative_denominator");
  }
  return availableMultiple(numerator / denominator);
}

function absoluteMoney(workbook) {
  const money = scaleFactor(workbook.units.moneyScale);
  const shares = scaleFactor(workbook.units.shareScale);
  const a = workbook.actuals;
  return {
    money,
    sharesAbs: a.dilutedShares * shares,
    revenueAbs: a.baseRevenue * money,
    debtAbs: a.debt * money,
    cashAbs: a.cash * money,
    claimsAbs: a.otherClaims * money,
    price: a.pricePerShare,
  };
}

function projectCase(workbook, caseKey, overrides = {}) {
  const assumptions = { ...workbook[caseKey], ...overrides };
  const abs = absoluteMoney(workbook);
  const startMargin = workbook.actuals.operatingMargin;
  const taxRate = assumptions.taxRate;
  const horizon = assumptions.horizonYears;
  const cagr = assumptions.revenueCagr;
  const stc = assumptions.incrementalSalesToCapital;
  const wacc = assumptions.wacc;
  const g = assumptions.terminalGrowth;
  const roic = assumptions.terminalRoic;
  const terminalMargin = assumptions.terminalMargin;
  const resolvedEnd = resolveEndMargin(assumptions);
  const endMargin = resolvedEnd.endMargin;
  const endMarginConvention = resolvedEnd.endMarginConvention;

  const years = [];
  let revenue = abs.revenueAbs;
  let pvExplicit = 0;
  for (let year = 1; year <= horizon; year += 1) {
    const priorRevenue = revenue;
    revenue = priorRevenue * (1 + cagr);
    const margin = linearMargin(startMargin, endMargin, year, horizon);
    const ebit = revenue * margin;
    const nopat = afterTaxOperatingProfit(ebit, taxRate);
    const deltaRevenue = revenue - priorRevenue;
    const reinvestment = deltaRevenue > 0 ? deltaRevenue / stc : 0;
    const fcff = nopat - reinvestment;
    const discountFactor = 1 / ((1 + wacc) ** year);
    const presentValue = fcff * discountFactor;
    pvExplicit += presentValue;
    years.push({
      year,
      revenue,
      operatingMargin: margin,
      ebit,
      nopat,
      deltaRevenue,
      reinvestment,
      capitalReleased: 0,
      fcff,
      discountFactor,
      presentValue,
      taxShieldApplied: ebit >= 0,
    });
  }

  const nextRevenue = revenue * (1 + g);
  const nextEbit = nextRevenue * terminalMargin;
  const nextNopat = afterTaxOperatingProfit(nextEbit, taxRate);
  const terminalReinvestmentRate = g > 0 ? g / roic : 0;
  const terminalFcff = nextNopat * (1 - terminalReinvestmentRate);
  const terminalValue = terminalFcff / (wacc - g);
  const pvTerminal = terminalValue / ((1 + wacc) ** horizon);
  const enterpriseValue = pvExplicit + pvTerminal;
  const equityValue = enterpriseValue - abs.debtAbs + abs.cashAbs - abs.claimsAbs;
  const impliedPricePerShare = equityValue / abs.sharesAbs;
  const terminalDependence = enterpriseValue === 0
    ? { available: false, value: null, reason: "zero_enterprise_value" }
    : availableMultiple(pvTerminal / enterpriseValue);

  const caveats = [
    "End-of-year discounting; cash flows are not mid-year adjusted.",
    "Loss-making EBIT receives no automatic tax benefit.",
    "Revenue contraction does not release capital; reinvestment is floored at zero.",
    "Terminal value uses after-tax EBIT times (1 - g/ROIC) when g > 0; non-positive g does not release capital.",
    "Explicit-horizon operating margin converges linearly from the current margin to endMargin; terminal-year NOPAT uses mature terminalMargin.",
    "Market-case figures are user-entered assumptions, not labeled consensus unless a verified source is supplied.",
    "Outputs are underwriting arithmetic only and are not a buy, sell, or hold recommendation.",
  ];
  if (terminalDependence.available && Math.abs(terminalDependence.value) >= 0.75) {
    caveats.push("At least 75% of enterprise value sits in the discounted terminal value.");
  }
  if (impliedPricePerShare < 0) {
    caveats.push("Implied equity value is negative; the implied price is reported without flooring at zero.");
  }
  if (g > 0 && roic < wacc) {
    caveats.push("Terminal ROIC is below WACC; growth may destroy value under the stable-growth identity.");
  }
  if (endMarginConvention === "same_as_terminal_margin") {
    caveats.push("endMargin was not entered; explicit horizon converges to terminalMargin under the disclosed same-margin convention.");
  } else if (endMargin !== terminalMargin) {
    caveats.push("endMargin and mature terminalMargin are distinct; horizon year-N margin is endMargin, terminal NOPAT uses terminalMargin.");
  }

  return {
    caseKey,
    assumptions: {
      revenueCagr: cagr,
      horizonYears: horizon,
      endMargin,
      endMarginConvention,
      terminalMargin,
      wacc,
      terminalGrowth: g,
      taxRate,
      incrementalSalesToCapital: stc,
      terminalRoic: roic,
      startOperatingMargin: startMargin,
    },
    years,
    terminal: {
      nextRevenue,
      nextEbit,
      nextNopat,
      reinvestmentRate: terminalReinvestmentRate,
      fcff: terminalFcff,
      terminalValue,
      presentValue: pvTerminal,
    },
    pvExplicit,
    enterpriseValue,
    equityBridge: {
      enterpriseValue,
      minusDebt: abs.debtAbs,
      plusCash: abs.cashAbs,
      minusOtherClaims: abs.claimsAbs,
      equityValue,
      dilutedSharesAbsolute: abs.sharesAbs,
    },
    impliedPricePerShare,
    impliedPriceFloored: false,
    multiples: {
      evToRevenue: ratioOrUnavailable(enterpriseValue, abs.revenueAbs, "negative_revenue"),
      evToEbit: ratioOrUnavailable(
        enterpriseValue,
        abs.revenueAbs * startMargin,
        "negative_denominator",
      ),
    },
    terminalDependence,
    caveats,
  };
}

function marketSnapshot(workbook) {
  const abs = absoluteMoney(workbook);
  const equityValue = abs.price * abs.sharesAbs;
  const enterpriseValue = equityValue + abs.debtAbs - abs.cashAbs + abs.claimsAbs;
  const ebit = abs.revenueAbs * workbook.actuals.operatingMargin;
  return {
    pricePerShare: abs.price,
    equityValue,
    enterpriseValue,
    multiples: {
      evToRevenue: ratioOrUnavailable(enterpriseValue, abs.revenueAbs, "negative_revenue"),
      evToEbit: ratioOrUnavailable(enterpriseValue, ebit, "negative_denominator"),
    },
  };
}

/**
 * Compute both assumption cases from a validated or raw workbook.
 * @param {unknown} input
 */
export function computeValuation(input) {
  const checked = validateWorkbook(input);
  if (!checked.ok) {
    return { ok: false, errors: checked.errors, result: null };
  }
  const workbook = checked.workbook;
  const marketCase = projectCase(workbook, "marketCase");
  const insideView = projectCase(workbook, "insideView");
  const market = marketSnapshot(workbook);
  return {
    ok: true,
    errors: [],
    result: {
      schemaVersion: WORKBOOK_SCHEMA_VERSION,
      asOf: workbook.asOf,
      source: workbook.source,
      identity: workbook.identity,
      units: workbook.units,
      illustrative: workbook.illustrative,
      fictional: workbook.fictional,
      market,
      cases: { marketCase, insideView },
      comparison: {
        insideMinusMarketImpliedPrice: insideView.impliedPricePerShare - marketCase.impliedPricePerShare,
        insideMinusObservedPrice: insideView.impliedPricePerShare - workbook.actuals.pricePerShare,
        marketCaseMinusObservedPrice: marketCase.impliedPricePerShare - workbook.actuals.pricePerShare,
      },
      recommendation: null,
    },
  };
}

function priceAtGrowth(workbook, caseKey, growth) {
  return projectCase(workbook, caseKey, { revenueCagr: growth }).impliedPricePerShare;
}

function requireSolverOptions(options, errors) {
  if (!isPlainObject(options)) {
    errors.push(err("options", "missing", "Solver options with explicit growthMin and growthMax are required."));
    return null;
  }
  if (!CASE_KEYS.includes(options.caseKey)) {
    errors.push(err("options.caseKey", "invalid_case", "caseKey must be marketCase or insideView."));
  }
  const growthMin = requireFiniteNumber(options.growthMin, "options.growthMin", errors);
  const growthMax = requireFiniteNumber(options.growthMax, "options.growthMax", errors);
  if (growthMin !== null && growthMax !== null && !(growthMin < growthMax)) {
    errors.push(err("options.growthMax", "invalid_bounds", "growthMax must be greater than growthMin."));
  }
  if (growthMin !== null && growthMin <= -1) {
    errors.push(err("options.growthMin", "invalid_bounds", "growthMin must be > -1."));
  }
  if (growthMax !== null && Math.abs(growthMax) > 2) {
    errors.push(err("options.growthMax", "invalid_bounds", "growthMax exceeds the decimal unit guard."));
  }
  return { growthMin, growthMax };
}

function monotonicSample(fn, lo, hi, samples = 17) {
  const values = [];
  for (let i = 0; i < samples; i += 1) {
    const x = lo + ((hi - lo) * i) / (samples - 1);
    const y = fn(x);
    if (!Number.isFinite(y)) {
      return { ok: false, reason: "non_finite_price", values };
    }
    values.push({ x, y });
  }
  let sign = 0;
  for (let i = 1; i < values.length; i += 1) {
    const delta = values[i].y - values[i - 1].y;
    if (Math.abs(delta) <= 1e-12) continue;
    const next = delta > 0 ? 1 : -1;
    if (sign === 0) sign = next;
    else if (next !== sign) {
      return { ok: false, reason: "not_monotonic", values };
    }
  }
  return { ok: true, reason: null, values, sign };
}

/**
 * Reverse-solve implied revenue CAGR so model price matches the entered share price.
 * Bounds are required. No silent search defaults.
 */
export function solveImpliedRevenueGrowth(input, options) {
  const checked = validateWorkbook(input);
  const optionErrors = [];
  const bounds = requireSolverOptions(options, optionErrors);
  if (!checked.ok || optionErrors.length) {
    return {
      ok: false,
      solved: false,
      reason: "invalid_input",
      errors: [...checked.errors, ...optionErrors],
      impliedRevenueCagr: null,
    };
  }
  const workbook = checked.workbook;
  const caseKey = options.caseKey;
  const target = workbook.actuals.pricePerShare;
  const lo = bounds.growthMin;
  const hi = bounds.growthMax;
  const fn = (g) => priceAtGrowth(workbook, caseKey, g) - target;
  const mono = monotonicSample((g) => priceAtGrowth(workbook, caseKey, g), lo, hi);
  if (!mono.ok) {
    return {
      ok: false,
      solved: false,
      reason: mono.reason,
      errors: [err("solve", mono.reason, "Implied growth is unavailable because the price path is not a usable monotone bracket.")],
      impliedRevenueCagr: null,
      bracket: { growthMin: lo, growthMax: hi },
    };
  }
  const fLo = fn(lo);
  const fHi = fn(hi);
  if (!Number.isFinite(fLo) || !Number.isFinite(fHi)) {
    return {
      ok: false,
      solved: false,
      reason: "non_finite_price",
      errors: [err("solve", "non_finite_price", "Model price is not finite at the search bounds.")],
      impliedRevenueCagr: null,
    };
  }
  const tol = typeof options.priceTolerance === "number" && Number.isFinite(options.priceTolerance)
    ? Math.abs(options.priceTolerance)
    : 1e-8;
  if (Math.abs(fLo) <= tol) {
    return {
      ok: true,
      solved: true,
      reason: null,
      impliedRevenueCagr: lo,
      modelPrice: target + fLo,
      iterations: 0,
      bracket: { growthMin: lo, growthMax: hi, fMin: fLo, fMax: fHi },
    };
  }
  if (Math.abs(fHi) <= tol) {
    return {
      ok: true,
      solved: true,
      reason: null,
      impliedRevenueCagr: hi,
      modelPrice: target + fHi,
      iterations: 0,
      bracket: { growthMin: lo, growthMax: hi, fMin: fLo, fMax: fHi },
    };
  }
  if (fLo * fHi > 0) {
    return {
      ok: false,
      solved: false,
      reason: "no_sign_bracket",
      errors: [err("solve", "no_sign_bracket", "No solution: model prices at the bounds do not bracket the entered share price.")],
      impliedRevenueCagr: null,
      bracket: { growthMin: lo, growthMax: hi, fMin: fLo, fMax: fHi },
    };
  }

  let left = lo;
  let right = hi;
  let mid = lo;
  let fMid = fLo;
  const maxIter = Number.isInteger(options.maxIterations) && options.maxIterations > 0
    ? options.maxIterations
    : 80;
  let iterations = 0;
  for (; iterations < maxIter; iterations += 1) {
    mid = 0.5 * (left + right);
    fMid = fn(mid);
    if (!Number.isFinite(fMid)) {
      return {
        ok: false,
        solved: false,
        reason: "non_finite_price",
        errors: [err("solve", "non_finite_price", "Model price became non-finite during bisection.")],
        impliedRevenueCagr: null,
      };
    }
    if (Math.abs(fMid) <= tol || Math.abs(right - left) <= 1e-12) {
      return {
        ok: true,
        solved: true,
        reason: null,
        impliedRevenueCagr: mid,
        modelPrice: target + fMid,
        iterations: iterations + 1,
        bracket: { growthMin: lo, growthMax: hi, fMin: fLo, fMax: fHi },
      };
    }
    if (fLo * fMid <= 0) {
      right = mid;
    } else {
      left = mid;
    }
  }
  return {
    ok: true,
    solved: true,
    reason: null,
    impliedRevenueCagr: mid,
    modelPrice: target + fMid,
    iterations,
    bracket: { growthMin: lo, growthMax: hi, fMin: fLo, fMax: fHi },
  };
}

function requireGrid(values, path, errors) {
  if (!Array.isArray(values) || values.length === 0) {
    errors.push(err(path, "missing", `${path} must be a non-empty array of finite numbers.`));
    return null;
  }
  const out = [];
  values.forEach((value, index) => {
    const n = requireFiniteNumber(value, `${path}[${index}]`, errors);
    if (n !== null) out.push(n);
  });
  return out;
}

function resolveMarginAxis(options, errors) {
  const hasEndGrid = Array.isArray(options.endMarginValues);
  const hasTerminalGrid = Array.isArray(options.terminalMarginValues);
  let axis = options.marginAxis;
  if (axis !== undefined && axis !== null && !MARGIN_AXES.includes(axis)) {
    errors.push(err("options.marginAxis", "invalid_margin_axis", "marginAxis must be endMargin or terminalMargin."));
    return null;
  }
  if (!axis) {
    if (hasEndGrid && hasTerminalGrid) {
      errors.push(err("options.marginAxis", "ambiguous_margin_axis", "Specify marginAxis when both endMarginValues and terminalMarginValues are provided."));
      return null;
    }
    axis = hasEndGrid ? "endMargin" : "terminalMargin";
  }
  return axis;
}

/**
 * Sensitivity of reverse-solved implied revenue growth to WACC and one margin axis.
 * Legacy callers that pass only terminalMarginValues keep varying mature terminalMargin.
 * Pass marginAxis: "endMargin" with endMarginValues to vary end-period margin while
 * holding mature terminalMargin fixed.
 */
export function sensitivityMatrix(input, options) {
  const checked = validateWorkbook(input);
  const errors = [...checked.errors];
  if (!isPlainObject(options)) {
    errors.push(err("options", "missing", "sensitivity options are required."));
  } else {
    if (!CASE_KEYS.includes(options.caseKey)) {
      errors.push(err("options.caseKey", "invalid_case", "caseKey must be marketCase or insideView."));
    }
    requireFiniteNumber(options.growthMin, "options.growthMin", errors);
    requireFiniteNumber(options.growthMax, "options.growthMax", errors);
  }
  const waccValues = options && isPlainObject(options) ? requireGrid(options.waccValues, "options.waccValues", errors) : null;
  const marginAxis = options && isPlainObject(options) ? resolveMarginAxis(options, errors) : null;
  const marginValues = options && isPlainObject(options) && marginAxis === "endMargin"
    ? requireGrid(options.endMarginValues, "options.endMarginValues", errors)
    : options && isPlainObject(options)
      ? requireGrid(options.terminalMarginValues, "options.terminalMarginValues", errors)
      : null;
  if (errors.length) {
    return { ok: false, errors, matrix: null };
  }
  const heldMatureMargin = checked.workbook[options.caseKey].terminalMargin;
  const rows = [];
  for (const wacc of waccValues) {
    const cells = [];
    for (const marginValue of marginValues) {
      const trial = cloneJson(checked.workbook);
      const nextCase = {
        ...trial[options.caseKey],
        wacc,
      };
      if (marginAxis === "endMargin") {
        nextCase.endMargin = marginValue;
        nextCase.terminalMargin = heldMatureMargin;
      } else {
        nextCase.terminalMargin = marginValue;
      }
      trial[options.caseKey] = nextCase;
      const solved = solveImpliedRevenueGrowth(trial, {
        caseKey: options.caseKey,
        growthMin: options.growthMin,
        growthMax: options.growthMax,
        priceTolerance: options.priceTolerance,
      });
      cells.push({
        wacc,
        variedMargin: marginAxis,
        marginValue,
        endMargin: marginAxis === "endMargin" ? marginValue : (hasOwn(nextCase, "endMargin") ? nextCase.endMargin : marginValue),
        terminalMargin: nextCase.terminalMargin,
        solved: solved.solved === true,
        impliedRevenueCagr: solved.solved ? solved.impliedRevenueCagr : null,
        reason: solved.solved ? null : solved.reason,
      });
    }
    rows.push({ wacc, cells });
  }
  const matrix = {
    caseKey: options.caseKey,
    observedPrice: checked.workbook.actuals.pricePerShare,
    growthMin: options.growthMin,
    growthMax: options.growthMax,
    waccValues,
    variedMargin: marginAxis,
    matureTerminalMarginHeldFixed: marginAxis === "endMargin",
    rows,
  };
  if (marginAxis === "endMargin") {
    matrix.endMarginValues = marginValues;
    matrix.terminalMarginHeldFixed = heldMatureMargin;
  } else {
    matrix.terminalMarginValues = marginValues;
  }
  return {
    ok: true,
    errors: [],
    matrix,
  };
}

/**
 * Reference sensitivity grid: vary end-period endMargin and WACC while mature
 * terminalMargin stays at the workbook value.
 */
export function endMarginSensitivityMatrix(input, options) {
  if (!isPlainObject(options)) {
    return sensitivityMatrix(input, options);
  }
  return sensitivityMatrix(input, {
    ...options,
    marginAxis: "endMargin",
    endMarginValues: options.endMarginValues,
  });
}

/**
 * Optional fictional workbook. Values are original and made up.
 * UI must treat this as a labeled example for manual entry, not as fetched actuals.
 */
export function createIllustrativeWorkbook() {
  return {
    schemaVersion: WORKBOOK_SCHEMA_VERSION,
    kind: WORKBOOK_KIND,
    illustrative: true,
    fictional: true,
    asOf: "2026-12-15",
    source: {
      entryMode: "manual",
      assumptionOrigin: "user_inside_view",
      sourceLabel: "Fictional classroom figures; not a filing, quote, or consensus extract",
      labeledAsConsensus: false,
    },
    identity: {
      name: "Northline Kilnworks (fictional)",
      ticker: "NLKW",
    },
    units: {
      moneyScale: "millions",
      shareScale: "millions",
      rateUnit: "decimal",
      priceUnit: "currency_per_share",
    },
    actuals: {
      baseRevenue: 486.0,
      operatingMargin: 0.118,
      pricePerShare: 27.4,
      dilutedShares: 41.5,
      debt: 132.0,
      cash: 28.6,
      otherClaims: 6.2,
    },
    marketCase: {
      revenueCagr: 0.045,
      horizonYears: 6,
      endMargin: 0.132,
      terminalMargin: 0.125,
      wacc: 0.091,
      terminalGrowth: 0.024,
      taxRate: 0.23,
      incrementalSalesToCapital: 1.65,
      terminalRoic: 0.112,
    },
    insideView: {
      revenueCagr: 0.062,
      horizonYears: 6,
      endMargin: 0.148,
      terminalMargin: 0.138,
      wacc: 0.088,
      terminalGrowth: 0.022,
      taxRate: 0.23,
      incrementalSalesToCapital: 1.82,
      terminalRoic: 0.124,
    },
    notes: "ILLUSTRATIVE FICTIONAL EXAMPLE. Enter figures manually. These numbers are invented for arithmetic demonstration and are not market data.",
  };
}

function parseImportPayload(raw, errors) {
  if (typeof raw === "string") {
    const trimmed = raw.trim();
    if (!trimmed) {
      errors.push(err("", "malformed", "Import text is empty."));
      return null;
    }
    if (URL_LIKE.test(trimmed) && !trimmed.startsWith("{")) {
      errors.push(err("", "url_rejected", "Import payload must be JSON, not a URL."));
      return null;
    }
    try {
      return JSON.parse(trimmed);
    } catch {
      errors.push(err("", "malformed", "Import text is not valid JSON."));
      return null;
    }
  }
  if (isPlainObject(raw)) return raw;
  errors.push(err("", "malformed", "Import payload must be a JSON object or JSON text."));
  return null;
}

/**
 * Safe import: parse, reject unexpected fields/URLs, then validate.
 */
export function importWorkbook(raw) {
  const errors = [];
  const parsed = parseImportPayload(raw, errors);
  if (!parsed) {
    return { ok: false, errors, workbook: null };
  }
  return validateWorkbook(parsed);
}

/**
 * Safe export of a validated workbook as deterministic JSON text.
 */
export function exportWorkbook(input) {
  const checked = validateWorkbook(input);
  if (!checked.ok) {
    return { ok: false, errors: checked.errors, text: null, workbook: null };
  }
  return {
    ok: true,
    errors: [],
    workbook: checked.workbook,
    text: `${JSON.stringify(checked.workbook, null, 2)}\n`,
  };
}
