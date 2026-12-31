/**
 * Frozen integration contract for the unmounted operator Brief.
 * Uses only report152 GET paths, schema ids, and existing section ids.
 * This module does not fetch and does not mount.
 */

export const REPORT152_ROOT = "D:/TradingBot_cio_preview_company_semicap_20261230";
export const FIXED_AS_OF = "2026-12-29";
export const DRIVER_FREQUENCY = "daily";
export const COMPANY_TICKER = "AAPL";
export const LOAD_CONCURRENCY = 2;
export const SLOW_MS = 2500;
export const REQUEST_TIMEOUT_MS = 12000;

export const OPERATOR_BRIEF_GETS = Object.freeze([
  {
    id: "alpha",
    wave: 1,
    path: "/api/research-desk/alpha-disposition-evidence",
    schema_id: "alpha_disposition_v1",
    engine_id: "alpha_disposition_v1",
  },
  {
    id: "prospective",
    wave: 1,
    path: "/api/research-desk/prospective-readiness-audit",
    schema_id: "edge_prospective_readiness_audit_v1",
  },
  {
    id: "dataRepair",
    wave: 1,
    path: "/api/research-desk/data-repair-readiness",
    schema_id: "research_data_repair_readiness_v1",
  },
  {
    id: "sources",
    wave: 2,
    path: "/api/research-desk/source-coverage",
    schema_id: "research_source_coverage_v1",
  },
  {
    id: "benchmark",
    wave: 2,
    path: `/api/research-desk/benchmark-qualification-evidence?as_of=${FIXED_AS_OF}`,
    schema_id: "research_benchmark_qualification_evidence_v1",
  },
  {
    id: "screener",
    wave: 3,
    path: `/api/research-desk/cached-screener?as_of=${FIXED_AS_OF}`,
    schema_id: "research_cached_screener_v1",
  },
  {
    id: "company",
    wave: 3,
    path: `/api/research-desk/company-operating-history?ticker=${COMPANY_TICKER}&as_of=${FIXED_AS_OF}`,
    schema_id: "research_company_operating_history_v1",
  },
  {
    id: "drivers",
    wave: 3,
    path: `/api/research-desk/driver-studies?frequency=${DRIVER_FREQUENCY}&view=summary`,
    schema_id: null,
  },
]);

export const OPERATOR_BRIEF_DEEP_LINKS = Object.freeze({
  screener: {
    href: "#researchCachedScreenerSection",
    section_id: "researchCachedScreenerSection",
    tab_id: "cioPreviewTabScreener",
    tab: "screener",
    label: "Screener",
  },
  company: {
    href: "#researchCompanyOperatingHistorySection",
    section_id: "researchCompanyOperatingHistorySection",
    tab_id: "cioPreviewTabCompanyHistory",
    tab: "company-history",
    label: "Company",
  },
  drivers: {
    href: "#researchDriverStudiesSection",
    section_id: "researchDriverStudiesSection",
    tab_id: "cioPreviewTabDrivers",
    tab: "drivers",
    label: "Drivers",
  },
  alpha: {
    href: "#researchAlphaDispositionHost",
    section_id: "researchAlphaDispositionHost",
    tab_id: "cioPreviewTabFoundations",
    tab: "foundations",
    label: "Alpha Evidence",
  },
  sources: {
    href: "#researchSourceCoverageSection",
    section_id: "researchSourceCoverageSection",
    tab_id: "cioPreviewTabSources",
    tab: "sources",
    label: "Data Sources",
  },
});

export const OPERATOR_BRIEF_HOST_CALLBACK = "selectPreviewTab";

export const ALPHA_COUNT_CATEGORIES = Object.freeze([
  "rejected",
  "data_blocked",
  "future_unmeasured",
  "diagnostic_not_actionable",
  "unknown",
]);

export const REPORT155_ROOT = "D:/TradingBot_cio_operator_brief_fixed_20261230";

export const REPORT155_PINS = Object.freeze({
  "report155_operator_brief_fixed.md": {
    sha256: "4aa6c48489f57466803716efce808a17aef6b84dab6dbfafe99842a7a5ae9225",
    bytes: 5457,
  },
  "operatorBrief.js": {
    sha256: "e27b876980c37349eca3f594d3409b893d3bb78a7b955c494c7c1f293710627b",
    bytes: 35314,
  },
});

export const REPORT154_PINS = Object.freeze({
  "report154_operator_brief.md": {
    sha256: "eba59e236d6632f13c21d4ff5a2caa2fa85f190f1bd7108428092448cfa7da57",
    bytes: 4877,
  },
  "operatorBrief.js": {
    sha256: "3f3431e9bf718220ae909357bcd7b8dbf22d9a1ce3c06de5224b874bde575d48",
    bytes: 22066,
  },
});

export const REPORT152_PINS = Object.freeze({
  "RELEASE_REPORT.md": {
    sha256: "6de16f2a97bef23d6c0902d2ad81c97da83acfd293365799d1a7b0bf59394ba8",
    bytes: 20683,
  },
  "preview.js": {
    sha256: "41ec4f8af39d7a26f6598e81502a63cc4b8e10d846f04b7081af7cb9fdde9295",
    bytes: 129115,
  },
  "index.html": {
    sha256: "51b9308fec3de97126b91bc993916f4504c59a4d3e3f6094fa988ea1b511dc08",
    bytes: 16381,
  },
  "preview_app.py": {
    sha256: "47d142a76c816b86eb71a6f5c75b5063a29b96965d9691fff423cb364c62baa8",
    bytes: 30851,
  },
});
