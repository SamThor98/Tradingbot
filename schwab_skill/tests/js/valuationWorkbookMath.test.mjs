import test from "node:test";
import assert from "node:assert/strict";
import {
  WORKBOOK_SCHEMA_VERSION,
  validateWorkbook,
  computeValuation,
  solveImpliedRevenueGrowth,
  sensitivityMatrix,
  endMarginSensitivityMatrix,
  createIllustrativeWorkbook,
  importWorkbook,
  exportWorkbook,
} from "../../webapp/static/modules/valuationWorkbookMath.js";

function baseWorkbook(overrides = {}) {
  const workbook = {
    schemaVersion: 1,
    kind: "valuation_workbook",
    illustrative: false,
    fictional: true,
    asOf: "2026-12-15",
    source: {
      entryMode: "manual",
      assumptionOrigin: "user_inside_view",
      sourceLabel: "Hand-entered test figures",
      labeledAsConsensus: false,
    },
    identity: { name: "Hand Fixture Mill", ticker: "HFM" },
    units: {
      moneyScale: "ones",
      shareScale: "ones",
      rateUnit: "decimal",
      priceUnit: "currency_per_share",
    },
    actuals: {
      baseRevenue: 100,
      operatingMargin: 0.10,
      pricePerShare: 12,
      dilutedShares: 10,
      debt: 20,
      cash: 5,
      otherClaims: 0,
    },
    marketCase: {
      revenueCagr: 0.10,
      horizonYears: 2,
      terminalMargin: 0.12,
      wacc: 0.10,
      terminalGrowth: 0.02,
      taxRate: 0.25,
      incrementalSalesToCapital: 2,
      terminalRoic: 0.10,
    },
    insideView: {
      revenueCagr: 0.10,
      horizonYears: 2,
      terminalMargin: 0.12,
      wacc: 0.10,
      terminalGrowth: 0.02,
      taxRate: 0.25,
      incrementalSalesToCapital: 2,
      terminalRoic: 0.10,
    },
    notes: "",
  };
  return { ...workbook, ...overrides };
}

function almostEqual(actual, expected, tol = 1e-9) {
  assert.ok(Number.isFinite(actual), `expected finite, got ${actual}`);
  assert.ok(Math.abs(actual - expected) <= tol, `${actual} != ${expected} (tol ${tol})`);
}

test("schema version is 1 and illustrative workbook validates", () => {
  assert.equal(WORKBOOK_SCHEMA_VERSION, 1);
  const example = createIllustrativeWorkbook();
  assert.equal(example.illustrative, true);
  assert.equal(example.fictional, true);
  assert.equal(example.source.labeledAsConsensus, false);
  assert.match(example.notes, /FICTIONAL/);
  const checked = validateWorkbook(example);
  assert.equal(checked.ok, true);
  assert.equal(example.marketCase.endMargin, 0.132);
  assert.equal(example.marketCase.terminalMargin, 0.125);
  assert.equal(example.insideView.endMargin, 0.148);
  assert.equal(example.insideView.terminalMargin, 0.138);
  const computed = computeValuation(example);
  assert.equal(computed.ok, true);
  assert.equal(computed.result.recommendation, null);
  assert.equal(computed.result.cases.insideView.assumptions.endMarginConvention, "explicit");
  assert.ok(Number.isFinite(computed.result.cases.insideView.impliedPricePerShare));
});

test("hand-computed two-year FCFF, terminal PV, and cash bridge", () => {
  // Year 1: rev 110, margin 0.11, EBIT 12.1, NOPAT 9.075, reinvestment 5, FCFF 4.075, PV 4.075/1.1
  // Year 2: rev 121, margin 0.12, EBIT 14.52, NOPAT 10.89, reinvestment 5.5, FCFF 5.39, PV 5.39/1.21
  // Terminal: rev 123.42, EBIT 14.8104, NOPAT 11.1078, FCFF 11.1078*(1-0.2)=8.88624
  // TV 8.88624/0.08=111.078, PV 111.078/1.21=91.8
  // EV 4.075/1.1 + 5.39/1.21 + 91.8; equity = EV - 20 + 5 - 0; price = equity/10
  const computed = computeValuation(baseWorkbook());
  assert.equal(computed.ok, true);
  const cse = computed.result.cases.insideView;
  almostEqual(cse.years[0].revenue, 110);
  almostEqual(cse.years[0].operatingMargin, 0.11);
  almostEqual(cse.years[0].ebit, 12.1);
  almostEqual(cse.years[0].nopat, 9.075);
  almostEqual(cse.years[0].reinvestment, 5);
  almostEqual(cse.years[0].fcff, 4.075);
  almostEqual(cse.years[0].presentValue, 4.075 / 1.1);
  almostEqual(cse.years[1].revenue, 121);
  almostEqual(cse.years[1].fcff, 5.39);
  almostEqual(cse.years[1].presentValue, 5.39 / 1.21);
  almostEqual(cse.terminal.nextRevenue, 123.42);
  almostEqual(cse.terminal.nextEbit, 14.8104);
  almostEqual(cse.terminal.nextNopat, 11.1078);
  almostEqual(cse.terminal.fcff, 8.88624);
  almostEqual(cse.terminal.terminalValue, 111.078);
  almostEqual(cse.terminal.presentValue, 91.8);
  const ev = 4.075 / 1.1 + 5.39 / 1.21 + 91.8;
  almostEqual(cse.enterpriseValue, ev);
  almostEqual(cse.equityBridge.equityValue, ev - 20 + 5);
  almostEqual(cse.impliedPricePerShare, (ev - 15) / 10);
  assert.equal(cse.impliedPriceFloored, false);
  almostEqual(cse.terminalDependence.value, 91.8 / ev);
});

test("zero cash is kept; null cash is rejected", () => {
  const zeroCash = baseWorkbook();
  zeroCash.actuals.cash = 0;
  const ok = validateWorkbook(zeroCash);
  assert.equal(ok.ok, true);
  assert.equal(ok.workbook.actuals.cash, 0);
  const computed = computeValuation(zeroCash);
  const ev = computed.result.cases.insideView.enterpriseValue;
  almostEqual(computed.result.cases.insideView.equityBridge.equityValue, ev - 20 + 0);

  const missing = baseWorkbook();
  missing.actuals.cash = null;
  const bad = validateWorkbook(missing);
  assert.equal(bad.ok, false);
  assert.ok(bad.errors.some((e) => e.path === "actuals.cash" && e.code === "null_not_zero"));
});

test("missing assumption fields are not filled with hidden defaults", () => {
  const incomplete = baseWorkbook();
  delete incomplete.insideView.wacc;
  const checked = validateWorkbook(incomplete);
  assert.equal(checked.ok, false);
  assert.ok(checked.errors.some((e) => e.path === "insideView.wacc"));
});

test("WACC must exceed terminal growth", () => {
  const equal = baseWorkbook();
  equal.insideView.wacc = 0.02;
  equal.insideView.terminalGrowth = 0.02;
  const a = validateWorkbook(equal);
  assert.equal(a.ok, false);
  assert.ok(a.errors.some((e) => e.code === "wacc_not_above_growth"));

  const below = baseWorkbook();
  below.marketCase.wacc = 0.01;
  below.marketCase.terminalGrowth = 0.03;
  const b = computeValuation(below);
  assert.equal(b.ok, false);
});

test("invalid shares and non-finite inputs fail closed", () => {
  const zeroShares = baseWorkbook();
  zeroShares.actuals.dilutedShares = 0;
  assert.equal(validateWorkbook(zeroShares).ok, false);

  const nanPrice = baseWorkbook();
  nanPrice.actuals.pricePerShare = Number.NaN;
  assert.equal(validateWorkbook(nanPrice).ok, false);

  const infDebt = baseWorkbook();
  infDebt.actuals.debt = Number.POSITIVE_INFINITY;
  assert.equal(validateWorkbook(infDebt).ok, false);

  const stringRev = baseWorkbook();
  stringRev.actuals.baseRevenue = "100";
  assert.equal(validateWorkbook(stringRev).ok, false);
});

test("revenue contraction does not release capital", () => {
  const wb = baseWorkbook();
  wb.insideView.revenueCagr = -0.10;
  wb.insideView.horizonYears = 1;
  wb.insideView.terminalMargin = 0.10;
  wb.insideView.terminalGrowth = 0;
  wb.marketCase = { ...wb.insideView };
  const computed = computeValuation(wb);
  assert.equal(computed.ok, true);
  const year = computed.result.cases.insideView.years[0];
  almostEqual(year.revenue, 90);
  almostEqual(year.deltaRevenue, -10);
  almostEqual(year.reinvestment, 0);
  almostEqual(year.capitalReleased, 0);
  almostEqual(year.nopat, 6.75);
  almostEqual(year.fcff, 6.75);
  // g=0: terminal FCFF = 6.75, TV = 67.5, PV_TV = 61.3636..., PV explicit = 6.13636..., EV = 67.5
  almostEqual(computed.result.cases.insideView.enterpriseValue, 67.5);
});

test("negative EBIT gets no automatic tax benefit", () => {
  const wb = baseWorkbook();
  wb.actuals.operatingMargin = -0.10;
  wb.insideView.horizonYears = 1;
  wb.insideView.revenueCagr = 0;
  wb.insideView.terminalMargin = -0.10;
  wb.insideView.terminalGrowth = 0;
  wb.marketCase = { ...wb.insideView };
  const computed = computeValuation(wb);
  const year = computed.result.cases.insideView.years[0];
  almostEqual(year.ebit, -10);
  almostEqual(year.nopat, -10);
  assert.equal(year.taxShieldApplied, false);
  almostEqual(computed.result.cases.insideView.terminal.nextNopat, -10);
});

test("negative EBIT denominator makes EV/EBIT unavailable", () => {
  const wb = baseWorkbook();
  wb.actuals.operatingMargin = -0.05;
  const computed = computeValuation(wb);
  assert.equal(computed.ok, true);
  assert.equal(computed.result.market.multiples.evToEbit.available, false);
  assert.equal(computed.result.market.multiples.evToEbit.value, null);
  assert.equal(computed.result.market.multiples.evToEbit.reason, "negative_denominator");
  assert.equal(computed.result.cases.insideView.multiples.evToEbit.available, false);
});

test("zero revenue makes EV/revenue unavailable", () => {
  const wb = baseWorkbook();
  wb.actuals.baseRevenue = 0;
  const computed = computeValuation(wb);
  assert.equal(computed.ok, true);
  assert.equal(computed.result.market.multiples.evToRevenue.available, false);
  assert.equal(computed.result.market.multiples.evToRevenue.reason, "zero_denominator");
});

test("negative implied price is reported without flooring", () => {
  const wb = baseWorkbook();
  wb.actuals.debt = 10000;
  wb.actuals.cash = 0;
  const computed = computeValuation(wb);
  const price = computed.result.cases.insideView.impliedPricePerShare;
  assert.ok(price < 0);
  assert.equal(computed.result.cases.insideView.impliedPriceFloored, false);
});

test("consensus label requires verified source", () => {
  const wb = baseWorkbook();
  wb.source.labeledAsConsensus = true;
  wb.source.assumptionOrigin = "user_entered_market_case";
  const bad = validateWorkbook(wb);
  assert.equal(bad.ok, false);
  assert.ok(bad.errors.some((e) => e.code === "consensus_unverified"));

  wb.source.assumptionOrigin = "user_provided_verified_source";
  wb.source.sourceLabel = "User-attached verified extract 2026-12-01";
  assert.equal(validateWorkbook(wb).ok, true);
});

test("reverse solve recovers the underwriting CAGR at the model price", () => {
  const computed = computeValuation(baseWorkbook());
  const modelPrice = computed.result.cases.insideView.impliedPricePerShare;
  const wb = baseWorkbook();
  wb.actuals.pricePerShare = modelPrice;
  const solved = solveImpliedRevenueGrowth(wb, {
    caseKey: "insideView",
    growthMin: -0.2,
    growthMax: 0.4,
  });
  assert.equal(solved.ok, true);
  assert.equal(solved.solved, true);
  almostEqual(solved.impliedRevenueCagr, 0.10, 1e-6);
});

test("reverse solve reports no solution without a sign bracket", () => {
  const wb = baseWorkbook();
  wb.actuals.pricePerShare = 1e9;
  const solved = solveImpliedRevenueGrowth(wb, {
    caseKey: "insideView",
    growthMin: -0.1,
    growthMax: 0.2,
  });
  assert.equal(solved.solved, false);
  assert.equal(solved.reason, "no_sign_bracket");
  assert.equal(solved.impliedRevenueCagr, null);
});

test("reverse solve requires explicit bounds", () => {
  const solved = solveImpliedRevenueGrowth(baseWorkbook(), { caseKey: "insideView" });
  assert.equal(solved.ok, false);
  assert.equal(solved.solved, false);
  assert.ok(solved.errors.some((e) => e.path === "options.growthMin" || e.path === "options.growthMax"));
});

test("non-monotone price path returns explicit no solution", () => {
  // Contraction does not reinvest, modest growth can raise value, then capital-heavy
  // growth can destroy value. Price vs CAGR is therefore not monotone on [-0.20, 0.50].
  const wb = baseWorkbook();
  wb.insideView.incrementalSalesToCapital = 0.5;
  wb.insideView.horizonYears = 8;
  wb.marketCase.incrementalSalesToCapital = 0.5;
  wb.marketCase.horizonYears = 8;
  const priceAt = (g) => {
    const trial = baseWorkbook();
    trial.insideView = { ...wb.insideView, revenueCagr: g };
    trial.marketCase = { ...wb.marketCase, revenueCagr: g };
    return computeValuation(trial).result.cases.insideView.impliedPricePerShare;
  };
  const pNeg = priceAt(-0.20);
  const pMid = priceAt(0.00);
  const pHigh = priceAt(0.50);
  assert.ok(pMid > pNeg);
  assert.ok(pHigh < pMid);
  const solved = solveImpliedRevenueGrowth(wb, {
    caseKey: "insideView",
    growthMin: -0.20,
    growthMax: 0.50,
  });
  assert.equal(solved.solved, false);
  assert.equal(solved.reason, "not_monotonic");
  assert.equal(solved.impliedRevenueCagr, null);
});

test("sensitivity grid returns implied growth or explicit unsolved cells", () => {
  const computed = computeValuation(baseWorkbook());
  const wb = baseWorkbook();
  wb.actuals.pricePerShare = computed.result.cases.insideView.impliedPricePerShare;
  const grid = sensitivityMatrix(wb, {
    caseKey: "insideView",
    growthMin: -0.2,
    growthMax: 0.4,
    waccValues: [0.09, 0.10, 0.11],
    terminalMarginValues: [0.11, 0.12],
  });
  assert.equal(grid.ok, true);
  assert.equal(grid.matrix.rows.length, 3);
  assert.equal(grid.matrix.rows[1].cells.length, 2);
  const center = grid.matrix.rows[1].cells[1];
  assert.equal(center.solved, true);
  almostEqual(center.impliedRevenueCagr, 0.10, 1e-5);

  const invalidWaccGrid = sensitivityMatrix(wb, {
    caseKey: "insideView",
    growthMin: -0.2,
    growthMax: 0.4,
    waccValues: [0.02],
    terminalMarginValues: [0.12],
  });
  assert.equal(invalidWaccGrid.ok, true);
  assert.equal(invalidWaccGrid.matrix.rows[0].cells[0].solved, false);
  assert.equal(invalidWaccGrid.matrix.rows[0].cells[0].impliedRevenueCagr, null);
});

test("import/export round trip and reject unexpected fields, URLs, and malformed JSON", () => {
  const exported = exportWorkbook(baseWorkbook());
  assert.equal(exported.ok, true);
  const imported = importWorkbook(exported.text);
  assert.equal(imported.ok, true);
  assert.equal(imported.workbook.actuals.baseRevenue, 100);

  const extra = { ...baseWorkbook(), unexpected: 1 };
  assert.equal(importWorkbook(extra).ok, false);
  assert.ok(importWorkbook(extra).errors.some((e) => e.code === "unexpected_field"));

  const urlNotes = baseWorkbook();
  urlNotes.notes = "see https://example.invalid/workbook";
  assert.equal(validateWorkbook(urlNotes).ok, false);

  assert.equal(importWorkbook("https://example.invalid/file.json").ok, false);
  assert.equal(importWorkbook("{not json").ok, false);
  assert.equal(importWorkbook("").ok, false);
});

test("percent-point rates are rejected by unit contract", () => {
  const wb = baseWorkbook();
  wb.units.rateUnit = "percent";
  assert.equal(validateWorkbook(wb).ok, false);
  const waccPct = baseWorkbook();
  waccPct.insideView.wacc = 10;
  assert.equal(validateWorkbook(waccPct).ok, false);
});

test("money and share scales convert to currency per share", () => {
  const ones = computeValuation(baseWorkbook()).result.cases.insideView.impliedPricePerShare;
  const scaled = baseWorkbook();
  scaled.units.moneyScale = "millions";
  scaled.units.shareScale = "millions";
  const computed = computeValuation(scaled);
  almostEqual(computed.result.cases.insideView.impliedPricePerShare, ones);
  almostEqual(
    computed.result.cases.insideView.enterpriseValue,
    computeValuation(baseWorkbook()).result.cases.insideView.enterpriseValue * 1e6,
    1e-6,
  );
});

test("absent endMargin uses disclosed same-margin convention without writing a new input", () => {
  const checked = validateWorkbook(baseWorkbook());
  assert.equal(checked.ok, true);
  assert.equal(Object.prototype.hasOwnProperty.call(checked.workbook.insideView, "endMargin"), false);
  const computed = computeValuation(baseWorkbook());
  const assumptions = computed.result.cases.insideView.assumptions;
  assert.equal(assumptions.endMarginConvention, "same_as_terminal_margin");
  almostEqual(assumptions.endMargin, assumptions.terminalMargin);
  almostEqual(computed.result.cases.insideView.years[1].operatingMargin, 0.12);
  assert.ok(computed.result.cases.insideView.caveats.some((line) => /same-margin convention/.test(line)));
  const exported = exportWorkbook(baseWorkbook());
  assert.equal(exported.ok, true);
  assert.equal(exported.text.includes("\"endMargin\""), false);
});

test("distinct end-period and mature margins change horizon NOPAT but not terminal margin", () => {
  // Same horizon as the legacy fixture, but endMargin 0.14 and mature terminalMargin 0.12.
  // Year 1 margin 0.12, EBIT 13.2, NOPAT 9.9, FCFF 4.9
  // Year 2 margin 0.14, EBIT 16.94, NOPAT 12.705, FCFF 7.205
  // Terminal still uses mature 0.12: FCFF 8.88624, PV_TV 91.8
  const wb = baseWorkbook();
  wb.marketCase.endMargin = 0.14;
  wb.insideView.endMargin = 0.14;
  const computed = computeValuation(wb);
  assert.equal(computed.ok, true);
  const cse = computed.result.cases.insideView;
  assert.equal(cse.assumptions.endMarginConvention, "explicit");
  almostEqual(cse.assumptions.endMargin, 0.14);
  almostEqual(cse.assumptions.terminalMargin, 0.12);
  almostEqual(cse.years[0].operatingMargin, 0.12);
  almostEqual(cse.years[0].ebit, 13.2);
  almostEqual(cse.years[0].nopat, 9.9);
  almostEqual(cse.years[0].fcff, 4.9);
  almostEqual(cse.years[1].operatingMargin, 0.14);
  almostEqual(cse.years[1].ebit, 16.94);
  almostEqual(cse.years[1].nopat, 12.705);
  almostEqual(cse.years[1].fcff, 7.205);
  almostEqual(cse.terminal.nextEbit, 14.8104);
  almostEqual(cse.terminal.presentValue, 91.8);
  const legacy = computeValuation(baseWorkbook()).result.cases.insideView;
  assert.ok(cse.enterpriseValue > legacy.enterpriseValue);
  almostEqual(cse.terminal.fcff, legacy.terminal.fcff);
});

test("invalid endMargin is rejected and is not coerced from null or strings", () => {
  const missingNull = baseWorkbook();
  missingNull.insideView.endMargin = null;
  const nullChecked = validateWorkbook(missingNull);
  assert.equal(nullChecked.ok, false);
  assert.ok(nullChecked.errors.some((e) => e.path === "insideView.endMargin" && e.code === "null_not_zero"));

  const asString = baseWorkbook();
  asString.marketCase.endMargin = "0.14";
  assert.equal(validateWorkbook(asString).ok, false);

  const tooWide = baseWorkbook();
  tooWide.insideView.endMargin = 2.5;
  const wide = validateWorkbook(tooWide);
  assert.equal(wide.ok, false);
  assert.ok(wide.errors.some((e) => e.path === "insideView.endMargin" && e.code === "unit_guard"));

  const zeroEnd = baseWorkbook();
  zeroEnd.insideView.endMargin = 0;
  zeroEnd.marketCase.endMargin = 0;
  const zeroChecked = validateWorkbook(zeroEnd);
  assert.equal(zeroChecked.ok, true);
  assert.equal(zeroChecked.workbook.insideView.endMargin, 0);
});

test("endMarginSensitivityMatrix varies end-period margin while mature terminalMargin stays fixed", () => {
  const wb = baseWorkbook();
  wb.marketCase.endMargin = 0.14;
  wb.insideView.endMargin = 0.14;
  const priced = computeValuation(wb);
  wb.actuals.pricePerShare = priced.result.cases.insideView.impliedPricePerShare;

  const grid = endMarginSensitivityMatrix(wb, {
    caseKey: "insideView",
    growthMin: -0.2,
    growthMax: 0.4,
    waccValues: [0.10],
    endMarginValues: [0.13, 0.14, 0.15],
  });
  assert.equal(grid.ok, true);
  assert.equal(grid.matrix.variedMargin, "endMargin");
  assert.equal(grid.matrix.matureTerminalMarginHeldFixed, true);
  almostEqual(grid.matrix.terminalMarginHeldFixed, 0.12);
  assert.deepEqual(grid.matrix.endMarginValues, [0.13, 0.14, 0.15]);
  const cells = grid.matrix.rows[0].cells;
  assert.equal(cells.length, 3);
  for (const cell of cells) {
    assert.equal(cell.variedMargin, "endMargin");
    almostEqual(cell.terminalMargin, 0.12);
    assert.equal(cell.solved, true);
  }
  almostEqual(cells[1].impliedRevenueCagr, 0.10, 1e-5);
  assert.ok(cells[0].impliedRevenueCagr > cells[2].impliedRevenueCagr);

  const viaOption = sensitivityMatrix(wb, {
    caseKey: "insideView",
    growthMin: -0.2,
    growthMax: 0.4,
    marginAxis: "endMargin",
    waccValues: [0.10],
    endMarginValues: [0.14],
  });
  assert.equal(viaOption.ok, true);
  assert.equal(viaOption.matrix.variedMargin, "endMargin");
  almostEqual(viaOption.matrix.rows[0].cells[0].impliedRevenueCagr, 0.10, 1e-5);
});

test("legacy terminalMargin sensitivity still varies mature margin and reports the axis", () => {
  const computed = computeValuation(baseWorkbook());
  const wb = baseWorkbook();
  wb.actuals.pricePerShare = computed.result.cases.insideView.impliedPricePerShare;
  const grid = sensitivityMatrix(wb, {
    caseKey: "insideView",
    growthMin: -0.2,
    growthMax: 0.4,
    waccValues: [0.10],
    terminalMarginValues: [0.12],
  });
  assert.equal(grid.ok, true);
  assert.equal(grid.matrix.variedMargin, "terminalMargin");
  assert.equal(grid.matrix.matureTerminalMarginHeldFixed, false);
  assert.deepEqual(grid.matrix.terminalMarginValues, [0.12]);
  almostEqual(grid.matrix.rows[0].cells[0].impliedRevenueCagr, 0.10, 1e-5);
});

test("export preserves explicit endMargin and still rejects unexpected fields", () => {
  const wb = baseWorkbook();
  wb.insideView.endMargin = 0.14;
  wb.marketCase.endMargin = 0.135;
  const exported = exportWorkbook(wb);
  assert.equal(exported.ok, true);
  const imported = importWorkbook(exported.text);
  assert.equal(imported.ok, true);
  assert.equal(imported.workbook.insideView.endMargin, 0.14);
  assert.equal(imported.workbook.marketCase.endMargin, 0.135);
  const extra = { ...wb, unexpected: 1 };
  assert.equal(importWorkbook(extra).ok, false);
});
