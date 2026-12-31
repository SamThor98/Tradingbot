"""Merge exact GDP/ECI/G19 host assets onto the pinned current23 runtime."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_registry23_nav_combined_20261230")
GDP = Path(r"D:/TradingBot_cio_bea_gdp_host_20261230")
ECI = Path(r"D:/TradingBot_cio_eci_host_20261230")
G19 = Path(r"D:/TradingBot_cio_g19_host_20261230")
PROV = Path(r"D:/TradingBot_cio_registry26_provisional_20261230")

HOST_COPIES = (
    (GDP, "researchBeaGdp.mjs"),
    (GDP, "beaGdpCanonical.mjs"),
    (GDP, "researchBeaGdp.css"),
    (GDP, "bea_gdp_route.py"),
    (GDP, "bea_gdp_static.py"),
    (GDP, "data/bea_gdp_payload.json"),
    (GDP, "data/parsed.json"),
    (GDP, "data/receipt.json"),
    (GDP, "data/PUBLIC_INDEPENDENT_VALIDATION.json"),
    (ECI, "researchEci.mjs"),
    (ECI, "eciCanonical.mjs"),
    (ECI, "researchEci.css"),
    (ECI, "eci_evidence/__init__.py"),
    (ECI, "eci_evidence/eci_route.py"),
    (ECI, "eci_evidence/eci_static.py"),
    (ECI, "eci_evidence/data/eci_payload.json"),
    (ECI, "eci_evidence/data/SANITIZED_ECI.json"),
    (ECI, "eci_evidence/data/RECEIPT.json"),
    (ECI, "eci_evidence/data/INDEPENDENT_VALIDATION.json"),
    (ECI, "eci_evidence/data/TEST_COUNTS.json"),
    (ECI, "eci_evidence/data/PUBLIC_TRANSFER_MANIFEST.json"),
    (G19, "researchG19.mjs"),
    (G19, "g19Canonical.mjs"),
    (G19, "researchG19.css"),
    (G19, "g19_evidence/__init__.py"),
    (G19, "g19_evidence/g19_route.py"),
    (G19, "g19_evidence/g19_static.py"),
    (G19, "g19_evidence/data/g19_payload.json"),
    (G19, "g19_evidence/data/SANITIZED_G19.json"),
    (G19, "g19_evidence/data/RECEIPT.json"),
    (G19, "g19_evidence/data/INDEPENDENT_VALIDATION.json"),
    (G19, "g19_evidence/data/VALIDATION.json"),
    (G19, "g19_evidence/data/PUBLIC_TRANSFER_MANIFEST.json"),
)


def sha(path: Path) -> tuple[str, int]:
    data = path.read_bytes()
    return hashlib.sha256(data).hexdigest(), len(data)


def copy_hosts() -> None:
    for src_root, rel in HOST_COPIES:
        src = src_root / rel
        dst = ROOT / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not src.exists() and rel.endswith("__init__.py"):
            dst.write_text("", encoding="utf-8")
            continue
        shutil.copy2(src, dst)
        if sha(src) != sha(dst):
            raise SystemExit(f"host copy drift {rel}")


def replace_once(text: str, old: str, new: str, label: str) -> str:
    if old not in text:
        raise SystemExit(f"missing anchor {label}")
    if text.count(old) != 1:
        raise SystemExit(f"ambiguous anchor {label} count={text.count(old)}")
    return text.replace(old, new, 1)


def patch_preview_app() -> None:
    path = ROOT / "preview_app.py"
    text = path.read_text(encoding="utf-8")
    text = replace_once(
        text,
        "from bea_evidence.bea_pce_route import research_bea_pce  # noqa: E402\n",
        "from bea_evidence.bea_pce_route import research_bea_pce  # noqa: E402\n"
        "from bea_gdp_route import research_bea_gdp  # noqa: E402\n"
        "from eci_evidence.eci_route import research_eci  # noqa: E402\n"
        "from g19_evidence.g19_route import research_g19  # noqa: E402\n",
        "imports",
    )
    text = replace_once(
        text,
        '        "/api/research-desk/jolts",\n',
        '        "/api/research-desk/jolts",\n'
        '        "/api/research-desk/bea-gdp-release",\n'
        '        "/api/research-desk/bls-eci-table-a",\n'
        '        "/api/research-desk/fed-g19-release",\n',
        "safe get",
    )
    static_block = (
        '    "/jolts/researchJolts.css": PREVIEW_ROOT / "jolts" / "researchJolts.css",\n'
    )
    static_add = (
        static_block
        + '    "/researchBeaGdp.mjs": PREVIEW_ROOT / "researchBeaGdp.mjs",\n'
        + '    "/beaGdpCanonical.mjs": PREVIEW_ROOT / "beaGdpCanonical.mjs",\n'
        + '    "/researchBeaGdp.css": PREVIEW_ROOT / "researchBeaGdp.css",\n'
        + '    "/researchEci.mjs": PREVIEW_ROOT / "researchEci.mjs",\n'
        + '    "/eciCanonical.mjs": PREVIEW_ROOT / "eciCanonical.mjs",\n'
        + '    "/researchEci.css": PREVIEW_ROOT / "researchEci.css",\n'
        + '    "/researchG19.mjs": PREVIEW_ROOT / "researchG19.mjs",\n'
        + '    "/g19Canonical.mjs": PREVIEW_ROOT / "g19Canonical.mjs",\n'
        + '    "/researchG19.css": PREVIEW_ROOT / "researchG19.css",\n'
    )
    text = replace_once(text, static_block, static_add, "static allowlist")
    roots_block = '        "/jolts/researchJolts.css": PREVIEW_ROOT,\n'
    roots_add = (
        roots_block
        + '        "/researchBeaGdp.mjs": PREVIEW_ROOT,\n'
        + '        "/beaGdpCanonical.mjs": PREVIEW_ROOT,\n'
        + '        "/researchBeaGdp.css": PREVIEW_ROOT,\n'
        + '        "/researchEci.mjs": PREVIEW_ROOT,\n'
        + '        "/eciCanonical.mjs": PREVIEW_ROOT,\n'
        + '        "/researchEci.css": PREVIEW_ROOT,\n'
        + '        "/researchG19.mjs": PREVIEW_ROOT,\n'
        + '        "/g19Canonical.mjs": PREVIEW_ROOT,\n'
        + '        "/researchG19.css": PREVIEW_ROOT,\n'
    )
    text = replace_once(text, roots_block, roots_add, "static roots")
    text = replace_once(
        text,
        '@app.get("/jolts/researchJolts.css")\n',
        '@app.get("/jolts/researchJolts.css")\n'
        '@app.get("/researchBeaGdp.mjs")\n'
        '@app.get("/beaGdpCanonical.mjs")\n'
        '@app.get("/researchBeaGdp.css")\n'
        '@app.get("/researchEci.mjs")\n'
        '@app.get("/eciCanonical.mjs")\n'
        '@app.get("/researchEci.css")\n'
        '@app.get("/researchG19.mjs")\n'
        '@app.get("/g19Canonical.mjs")\n'
        '@app.get("/researchG19.css")\n',
        "static routes",
    )
    text = replace_once(
        text,
        '@app.get("/api/research-desk/jolts", response_model=ApiResponse)\n',
        '@app.get("/api/research-desk/bea-gdp-release", response_model=ApiResponse)\n'
        "def preview_bea_gdp(request: Request) -> ApiResponse:\n"
        "    operator = request.client is not None and request.client.host == HOST\n"
        "    return ApiResponse(**research_bea_gdp(request, operator_authorized=operator))\n"
        "\n"
        "\n"
        '@app.get("/api/research-desk/bls-eci-table-a", response_model=ApiResponse)\n'
        "def preview_eci(request: Request) -> ApiResponse:\n"
        "    operator = request.client is not None and request.client.host == HOST\n"
        "    return ApiResponse(**research_eci(request, operator_authorized=operator))\n"
        "\n"
        "\n"
        '@app.get("/api/research-desk/fed-g19-release", response_model=ApiResponse)\n'
        "def preview_g19(request: Request) -> ApiResponse:\n"
        "    operator = request.client is not None and request.client.host == HOST\n"
        "    return ApiResponse(**research_g19(request, operator_authorized=operator))\n"
        "\n"
        "\n"
        '@app.get("/api/research-desk/jolts", response_model=ApiResponse)\n',
        "api routes",
    )
    text = replace_once(
        text,
        '    ("jolts/out/jolts.json", "8f13840728ade394626c4706c5805d89f1d73fc7de93315201a62d601ee49215", 89421),\n'
        ")\n",
        '    ("jolts/out/jolts.json", "8f13840728ade394626c4706c5805d89f1d73fc7de93315201a62d601ee49215", 89421),\n'
        ")\n"
        "_THREE_MOUNT_SOURCE_PINS = (\n"
        '    ("data/bea_gdp_payload.json", "ab6e4307c52644fb2e65fdda0a2fd0ea77f067ff14da3d5ca3f4f039987f18d4", 3557),\n'
        '    ("eci_evidence/data/eci_payload.json", "72426be7686ea56a0d9060d7e34f9dd06320066d84044a7647022bc5e1b5d8c7", 4708),\n'
        '    ("g19_evidence/data/g19_payload.json", "d0f96b7f6c3d3c622594925a99d3387377f92886c2268036222b41d0fb05dadc", 30530),\n'
        ")\n",
        "three pins",
    )
    text = replace_once(
        text,
        "def _mounted_five_source_pins() -> tuple[bool, bool]:\n"
        "    matched = [\n"
        "        _bounded_mount_pin_match(rel, digest, size) for rel, digest, size in _FIVE_MOUNT_SOURCE_PINS\n"
        "    ]\n"
        "    four = all(matched[:4])\n"
        "    five = four and matched[4]\n"
        "    return four, five\n",
        "def _mounted_five_source_pins() -> tuple[bool, bool]:\n"
        "    matched = [\n"
        "        _bounded_mount_pin_match(rel, digest, size) for rel, digest, size in _FIVE_MOUNT_SOURCE_PINS\n"
        "    ]\n"
        "    four = all(matched[:4])\n"
        "    five = four and matched[4]\n"
        "    return four, five\n"
        "\n"
        "\n"
        "def _mounted_three_source_pins() -> bool:\n"
        "    return all(\n"
        "        _bounded_mount_pin_match(rel, digest, size) for rel, digest, size in _THREE_MOUNT_SOURCE_PINS\n"
        "    )\n",
        "three pin fn",
    )
    text = text.replace(
        "all_five_hosts_verified=False,\n",
        "all_five_hosts_verified=False,\n            all_three_hosts_verified=False,\n",
    )
    text = replace_once(
        text,
        "    four, five = _mounted_five_source_pins()\n"
        "    return research_source_registry(\n"
        "        request,\n"
        "        operator_authorized=True,\n"
        "        all_four_hosts_verified=four,\n"
        "        all_five_hosts_verified=five,\n"
        "    )\n",
        "    four, five = _mounted_five_source_pins()\n"
        "    three = five and _mounted_three_source_pins()\n"
        "    return research_source_registry(\n"
        "        request,\n"
        "        operator_authorized=True,\n"
        "        all_four_hosts_verified=four,\n"
        "        all_five_hosts_verified=five,\n"
        "        all_three_hosts_verified=three,\n"
        "    )\n",
        "registry gate",
    )
    path.write_text(text, encoding="utf-8")


HOST_JS = r'''
let _gdpGen = 0;
let _gdpPayload = null;
let _gdpResizeObserver = null;
let _eciGen = 0;
let _eciPayload = null;
let _g19Gen = 0;
let _g19Payload = null;

function gdpTerrainActive() {
  const section = host("researchMarketTerrainSection");
  return _previewActiveTab === "terrain" && Boolean(section && !section.hidden) && !_earningsCalendarOpen && !_alphabetIssuerOpen && !_companyFinancingOpen;
}

function eciTerrainActive() {
  return gdpTerrainActive();
}

function g19TerrainActive() {
  return gdpTerrainActive();
}

function disposeGdpTerrain() {
  ++_gdpGen;
  _gdpPayload = null;
  _gdpResizeObserver?.disconnect();
  _gdpResizeObserver = null;
  host("researchMarketTerrainBody")?.querySelector("#researchBeaGdpHost")?.remove();
}

function disposeEci() {
  ++_eciGen;
  _eciPayload = null;
  host("researchMarketTerrainBody")?.querySelector("#researchEciHost")?.remove();
}

function disposeG19() {
  ++_g19Gen;
  _g19Payload = null;
  host("researchMarketTerrainBody")?.querySelector("#researchG19Host")?.remove();
}

function disposeJoint26Hosts() {
  disposeGdpTerrain();
  disposeEci();
  disposeG19();
}

function mountGdpTerrainHost() {
  if (!gdpTerrainActive()) return;
  const body = host("researchMarketTerrainBody");
  if (!body) return;
  let node = body.querySelector("#researchBeaGdpHost");
  if (!node) {
    node = document.createElement("div");
    node.id = "researchBeaGdpHost";
    node.tabIndex = -1;
    node.style.minWidth = "0";
    const anchor = body.querySelector("#researchBeaG17Host") || body.querySelector("#researchMacroSourcesHost");
    if (anchor) anchor.after(node); else body.append(node);
  }
  _gdpResizeObserver?.disconnect();
  _gdpResizeObserver = null;
  node.innerHTML = researchBeaGdpHtml(_gdpPayload);
  const table = node.querySelector(".bea-gdp-table");
  const cue = node.querySelector(".bea-gdp-scroll-cue");
  if (table && cue) {
    const syncCue = () => {
      const narrow = table.clientWidth <= 500;
      const grid = table.querySelector("table");
      if (grid) {
        grid.style.minWidth = narrow ? "34rem" : "";
        grid.style.tableLayout = narrow ? "fixed" : "";
        for (const cell of grid.querySelectorAll("tr > th:first-child")) {
          Object.assign(cell.style, narrow ? {
            position: "sticky", left: "0", zIndex: cell.closest("thead") ? "20" : "1", width: "10.5rem",
            whiteSpace: "normal", textTransform: "none", overflowWrap: "normal",
            background: cell.closest("thead") ? "var(--cio-op-surface-2)" : "var(--cio-op-surface)", boxShadow: "1px 0 var(--cio-op-surface-2)",
          } : {position:"",left:"",zIndex:"",width:"",whiteSpace:"",textTransform:"",overflowWrap:"",background:"",boxShadow:""});
        }
      }
      cue.style.display = table.scrollWidth > table.clientWidth + 1 ? "block" : "none";
    };
    syncCue();
    const observer = new ResizeObserver(syncCue);
    observer.observe(table);
    _gdpResizeObserver = observer;
  }
}

function mountEciHost() {
  if (!eciTerrainActive()) return;
  const body = host("researchMarketTerrainBody");
  if (!body) return;
  let node = body.querySelector("#researchEciHost");
  if (!node) {
    node = document.createElement("div");
    node.id = "researchEciHost";
    node.tabIndex = -1;
    for (const [name,value] of Object.entries({"--eci-fg":"var(--cio-op-ink)","--eci-border":"var(--cio-op-line)","--eci-surface-2":"var(--cio-op-surface-2)","--eci-heading":"var(--cio-op-ink)","--eci-link":"var(--cio-op-accent)"})) node.style.setProperty(name,value);
    const anchor = body.querySelector("#researchLaborMacroHost") || body.querySelector("#researchMacroSourcesHost");
    if (anchor) anchor.after(node); else body.append(node);
  }
  const focused = node.contains(document.activeElement);
  const nextMarkup = researchEciHtml(_eciPayload);
  if (node.innerHTML !== nextMarkup) node.innerHTML = nextMarkup;
  for (const header of node.querySelectorAll(".eci-table thead th:first-child")) header.style.setProperty("width","34%");
  for (const cell of node.querySelectorAll(".eci-table td")) {
    cell.style.setProperty("white-space","nowrap");
    cell.style.setProperty("font-size","12px","important");
    cell.style.setProperty("min-width","0");
    cell.style.setProperty("padding-inline",".2rem");
    cell.style.setProperty("overflow-wrap","normal");
    cell.style.setProperty("word-break","normal");
  }
  if (focused) (node.querySelector("a") || node).focus({preventScroll:true});
}

function mountG19Host() {
  if (!g19TerrainActive()) return;
  const body = host("researchMarketTerrainBody");
  if (!body) return;
  let node = body.querySelector("#researchG19Host");
  if (!node) {
    node = document.createElement("div");
    node.id = "researchG19Host";
    node.tabIndex = -1;
    for (const [name,value] of Object.entries({"--g19-fg":"var(--cio-op-ink)","--g19-border":"var(--cio-op-line)","--g19-surface-2":"var(--cio-op-surface-2)","--g19-heading":"var(--cio-op-ink)","--g19-link":"var(--cio-op-accent)"})) node.style.setProperty(name,value);
    const anchor = body.querySelector("#researchRetailSalesHost") || body.querySelector("#researchMacroSourcesHost");
    if (anchor) anchor.after(node); else body.append(node);
  }
  if (node._g19Rendered && node._g19RenderedPayload === _g19Payload) return;
  const focused = node.contains(document.activeElement);
  node.innerHTML = researchG19Html(_g19Payload);
  node._g19Rendered = true;
  node._g19RenderedPayload = _g19Payload;
  const terms = node.querySelector('.g19-group[aria-label="Terms of credit — not seasonally adjusted"]');
  if (terms) {
    const note = document.createElement("p");
    note.textContent = "Terms subgroup/product mapping context was not preserved in the sanitized receipt. Literal printed row labels and units only; no loan-product identification is inferred.";
    note.dataset.g19TermsScope = "1";
    terms.querySelector("h3")?.after(note);
  }
  for (const wrap of node.querySelectorAll(".g19-table")) {
    const table = wrap.querySelector("table");
    if (table) table.style.minWidth = wrap.closest("details") ? "34rem" : "28rem";
    wrap.style.setProperty("overflow-x","auto");
    if (!wrap.closest("details")) {
      const cue = document.createElement("p");
      cue.className = "g19-cue";
      cue.textContent = "If needed, scroll horizontally or focus the table and use the arrow keys.";
      wrap.before(cue);
    }
    for (const cell of wrap.querySelectorAll("td")) {
      cell.style.setProperty("white-space","nowrap");
      cell.style.setProperty("font-size","12px","important");
      cell.style.setProperty("overflow-wrap","normal");
      cell.style.setProperty("word-break","normal");
    }
  }
  if (focused) node.focus({preventScroll:true});
}

async function loadGdpTerrain() {
  const gen = ++_gdpGen;
  _gdpPayload = null;
  mountGdpTerrainHost();
  let out;
  try { out = await apiGet("/api/research-desk/bea-gdp-release"); } catch { out = null; }
  if (gen !== _gdpGen || !gdpTerrainActive()) return;
  _gdpPayload = out?.ok === true ? out.data : null;
  mountGdpTerrainHost();
}

async function loadEci() {
  const gen = ++_eciGen;
  _eciPayload = null;
  mountEciHost();
  let out;
  try { out = await apiGet("/api/research-desk/bls-eci-table-a"); } catch { out = null; }
  if (gen !== _eciGen || !eciTerrainActive()) return;
  _eciPayload = out?.ok === true ? out.data : null;
  mountEciHost();
}

async function loadG19() {
  const gen = ++_g19Gen;
  _g19Payload = null;
  mountG19Host();
  let out;
  try { out = await apiGet("/api/research-desk/fed-g19-release"); } catch { out = null; }
  if (gen !== _g19Gen || !g19TerrainActive()) return;
  _g19Payload = out?.ok === true ? out.data : null;
  mountG19Host();
}
'''


def patch_preview_js() -> None:
    path = ROOT / "preview.js"
    text = path.read_text(encoding="utf-8")
    text = replace_once(
        text,
        'import { html as researchFedG17Html } from "/researchFedG17.mjs";\n',
        'import { html as researchFedG17Html } from "/researchFedG17.mjs";\n'
        'import { html as researchBeaGdpHtml } from "/researchBeaGdp.mjs";\n'
        'import { html as researchEciHtml } from "/researchEci.mjs";\n'
        'import { html as researchG19Html } from "/researchG19.mjs";\n',
        "js imports",
    )
    text = replace_once(
        text,
        '  "/api/research-desk/jolts",\n]);',
        '  "/api/research-desk/jolts",\n'
        '  "/api/research-desk/bea-gdp-release",\n'
        '  "/api/research-desk/bls-eci-table-a",\n'
        '  "/api/research-desk/fed-g19-release",\n]);',
        "js allow",
    )
    text = replace_once(
        text,
        "  mountJoltsHost();\n}\n",
        "  mountJoltsHost();\n  mountGdpTerrainHost();\n  mountEciHost();\n  mountG19Host();\n}\n",
        "mount hosts",
    )
    text = replace_once(
        text,
        '  if (anchor === "researchJoltsHost") return Boolean(document.querySelector("#researchJoltsHost")?.innerText.includes("7739"));\n  return false;\n',
        '  if (anchor === "researchJoltsHost") return Boolean(document.querySelector("#researchJoltsHost")?.innerText.includes("7739"));\n'
        '  if (anchor === "researchBeaGdpHost") return Boolean(document.querySelector("#researchBeaGdpHost")?.innerText.includes("4.3"));\n'
        '  if (anchor === "researchEciHost") return Boolean(document.querySelector("#researchEciHost")?.innerText.includes("September 2026"));\n'
        '  if (anchor === "researchG19Host") return Boolean(document.querySelector("#researchG19Host")?.innerText.includes("5224.4"));\n'
        "  return false;\n",
        "anchor ready",
    )
    text = replace_once(
        text,
        "  if (housingTerrainActive()) void loadJolts();\n  return _terrainPayload;\n",
        "  if (housingTerrainActive()) void loadJolts();\n"
        "  if (gdpTerrainActive()) void loadGdpTerrain();\n"
        "  if (eciTerrainActive()) void loadEci();\n"
        "  if (g19TerrainActive()) void loadG19();\n"
        "  return _terrainPayload;\n",
        "load hosts",
    )
    text = replace_once(
        text,
        "async function loadFutureMacro() {\n",
        HOST_JS + "\nasync function loadFutureMacro() {\n",
        "host js",
    )
    text = replace_once(
        text,
        '  if (tab !== "terrain") disposeFutureMacro();\n',
        '  if (tab !== "terrain") { disposeFutureMacro(); disposeJoint26Hosts(); }\n',
        "refresh dispose",
    )
    text = text.replace("  disposeFutureMacro();\n", "  disposeFutureMacro();\n  disposeJoint26Hosts();\n")
    text = replace_once(
        text,
        '  if (key !== "terrain") { disposeHousingRendered(); disposeTreasuryCurve(); disposeJoltsHost(); _registryAnchorPending = ""; _registryAnchorGen += 1; }\n',
        '  if (key !== "terrain") { disposeHousingRendered(); disposeTreasuryCurve(); disposeJoltsHost(); disposeJoint26Hosts(); _registryAnchorPending = ""; _registryAnchorGen += 1; }\n',
        "tab dispose",
    )
    path.write_text(text, encoding="utf-8")


def patch_index() -> None:
    path = ROOT / "index.html"
    text = path.read_text(encoding="utf-8")
    text = replace_once(
        text,
        '    <link rel="stylesheet" href="/researchFedG17.css" />\n',
        '    <link rel="stylesheet" href="/researchFedG17.css" />\n'
        '    <link rel="stylesheet" href="/researchBeaGdp.css" />\n'
        '    <link rel="stylesheet" href="/researchEci.css" />\n'
        '    <link rel="stylesheet" href="/researchG19.css" />\n',
        "css links",
    )
    path.write_text(text, encoding="utf-8")


def canonical_bytes(payload: dict) -> bytes:
    return json.dumps(
        {k: v for k, v in payload.items() if k != "payload_digest"},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode()


def build_registry() -> dict:
    current = json.loads((PARENT / "out" / "source_registry.json").read_text(encoding="utf-8"))
    provisional = json.loads((PROV / "out" / "source_registry_provisional26.json").read_text(encoding="utf-8"))
    if current["sources"] != json.loads((ROOT / "out" / "source_registry.json").read_text(encoding="utf-8"))["sources"]:
        raise SystemExit("copied 23 sources drifted")
    new_rows = []
    for row in provisional["sources"][23:]:
        item = dict(row)
        item["kind"] = "staged_reviewed_research_product"
        item["navigation_enabled"] = True
        item["status"] = "partial"
        item["note"] = item["note"].replace("Reviewed isolated host, not live.", "Reviewed isolated host mounted in this staged joint candidate, not live.")
        new_rows.append(item)
    if [row["id"] for row in new_rows] != ["bea_gdp_release", "bls_eci_table_a", "fed_g19_release"]:
        raise SystemExit("new row ids")
    payload = dict(current)
    payload["sources"] = list(current["sources"]) + new_rows
    payload["registered_rows"] = 26
    payload["staged_candidate_rows"] = 8
    payload["required_mount_ids"] = list(current["required_mount_ids"]) + [
        "bea_gdp_release",
        "bls_eci_table_a",
        "fed_g19_release",
    ]
    payload["reason"] = "staged_registry_expansion_requires_eight_host_mounts"
    payload["current23_deployment_verified"] = False
    payload["activation_approved"] = False
    caveats = list(current["caveats"])
    caveats.append(
        "23 prior registry row objects and existing 16-source catalog are preserved exactly. Three independently reviewed additional products are staged in this joint candidate, not asserted present on deployed preview. Current23 final seal and independent 26 acceptance remain pending. No additive receipt-count inflation."
    )
    payload["caveats"] = caveats
    payload["payload_digest"] = hashlib.sha256(canonical_bytes(payload)).hexdigest()
    raw = json.dumps(payload, indent=2, ensure_ascii=True) + "\n"
    (ROOT / "out" / "source_registry.json").write_text(raw, encoding="utf-8")
    return payload


def write_registry_runtime(payload: dict) -> None:
    digest = payload["payload_digest"]
    raw = (ROOT / "out" / "source_registry.json").read_bytes()
    sha256 = hashlib.sha256(raw).hexdigest()
    size = len(raw)
    ids = tuple(row["id"] for row in payload["sources"])
    mounts = tuple(payload["required_mount_ids"])
    (ROOT / "source_registry_static.py").write_text(
        '"""Staged source registry: trusted operator host plus eight verified mounts."""\n'
        "from pathlib import Path\n"
        "import json,hashlib,stat\n"
        "ROOT=Path(__file__).resolve().parent\n"
        f"SHA={sha256!r}\n"
        f"SIZE={size}\n"
        f"DIGEST={digest!r}\n"
        'SCHEMA="research_source_registry_v1"\n'
        f"SOURCE_IDS={ids!r}\n"
        f"MOUNTS={mounts!r}\n"
        "\n"
        "def closed(reason):\n"
        '    return {"schema_id":SCHEMA,"as_of":"2026-12-29","audience":"operator","status":"unavailable","reason":reason,"authorized":False,"promotion":False,"qualification":False,"alpha_claim":False,"sources":[],"registered_rows":0,"payload_digest":None}\n'
        "\n"
        "def canonical(payload):\n"
        '    return json.dumps({k:v for k,v in payload.items() if k!="payload_digest"},sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()\n'
        "\n"
        "def matches(payload):\n"
        '    return isinstance(payload,dict) and payload.get("schema_id")==SCHEMA and payload.get("as_of")=="2026-12-29" and payload.get("audience")=="operator" and payload.get("authorized") is True and payload.get("promotion") is False and payload.get("qualification") is False and payload.get("alpha_claim") is False and payload.get("registered_rows")==26 and payload.get("deployed_registered_rows")==18 and payload.get("staged_candidate_rows")==8 and payload.get("existing_catalog_sources")==16 and payload.get("new_products_live_availability_claim") is False and payload.get("present_on_deployed_parent") is False and payload.get("staged_until_root_activates") is True and tuple(payload.get("required_mount_ids",[]))==MOUNTS and tuple(row.get("id") for row in payload.get("sources",[]) if isinstance(row,dict))==SOURCE_IDS and payload.get("payload_digest")==DIGEST and hashlib.sha256(canonical(payload)).hexdigest()==DIGEST\n'
        "\n"
        "def bounded_read():\n"
        '    path=ROOT/"out"/"source_registry.json"\n'
        "    try:\n"
        "        if path.resolve()!=path.absolute():return None\n"
        "        for part in (path,*path.parents):\n"
        "            s=part.lstat()\n"
        '            if stat.S_ISLNK(s.st_mode) or getattr(s,"st_file_attributes",0)&1024:return None\n'
        "        if not path.is_file() or path.stat().st_size!=SIZE:return None\n"
        '        with path.open("rb") as handle:\n'
        "            raw=handle.read(SIZE+1)\n"
        "        return raw if len(raw)==SIZE and hashlib.sha256(raw).hexdigest()==SHA else None\n"
        "    except (OSError,RuntimeError):\n"
        "        return None\n"
        "\n"
        "def load_canonical_payload(*, operator_authorized=False, all_four_hosts_verified=False, all_five_hosts_verified=False, all_three_hosts_verified=False, trusted=None, incoming=None):\n"
        "    del trusted,incoming\n"
        "    if operator_authorized is not True or all_four_hosts_verified is not True or all_five_hosts_verified is not True or all_three_hosts_verified is not True:\n"
        "        return None\n"
        "    raw=bounded_read()\n"
        "    if raw is None:return None\n"
        "    try:\n"
        '        payload=json.loads(raw.decode("utf-8"))\n'
        "        return payload if matches(payload) else None\n"
        "    except (ValueError,TypeError,AttributeError,UnicodeError):\n"
        "        return None\n",
        encoding="utf-8",
    )
    (ROOT / "source_registry_route.py").write_text(
        '"""Host-scoped staged registry replacement only after four foundation, five prior, and three new mounts verified."""\n'
        "from starlette.responses import JSONResponse\n"
        "from source_registry_static import load_canonical_payload,closed\n"
        'ROUTE_PATH="/api/research-desk/source-registry"\n'
        "\n"
        "def research_source_registry(request, *, operator_authorized=False, all_four_hosts_verified=False, all_five_hosts_verified=False, all_three_hosts_verified=False):\n"
        '    def answer(data):return JSONResponse({"ok":True,"data":data})\n'
        "    if operator_authorized is not True:\n"
        '        return answer(closed("operator_authorization_required"))\n'
        "    if list(request.query_params.multi_items()):\n"
        '        return answer(closed("unexpected_query_parameter"))\n'
        "    if all_four_hosts_verified is not True:\n"
        '        return answer(closed("four_staged_mounts_not_verified"))\n'
        "    if all_five_hosts_verified is not True:\n"
        '        return answer(closed("five_staged_mounts_not_verified"))\n'
        "    if all_three_hosts_verified is not True:\n"
        '        return answer(closed("three_staged_mounts_not_verified"))\n'
        "    payload=load_canonical_payload(operator_authorized=True,all_four_hosts_verified=True,all_five_hosts_verified=True,all_three_hosts_verified=True)\n"
        '    return answer(payload if payload is not None else closed("unavailable"))\n',
        encoding="utf-8",
    )
    js = (ROOT / "researchSourceRegistry.js").read_text(encoding="utf-8")
    js = js.replace(
        '  "bls_jolts",\n]);',
        '  "bls_jolts",\n  "bea_gdp_release",\n  "bls_eci_table_a",\n  "fed_g19_release",\n]);',
    )
    js = js.replace(
        '  bls_jolts: Object.freeze({ tab: "terrain", label: "Open BLS JOLTS", anchor: "researchJoltsHost" }),\n});',
        '  bls_jolts: Object.freeze({ tab: "terrain", label: "Open BLS JOLTS", anchor: "researchJoltsHost" }),\n'
        '  bea_gdp_release: Object.freeze({ tab: "terrain", label: "Open BEA Q3 GDP", anchor: "researchBeaGdpHost" }),\n'
        '  bls_eci_table_a: Object.freeze({ tab: "terrain", label: "Open BLS ECI Table A", anchor: "researchEciHost" }),\n'
        '  fed_g19_release: Object.freeze({ tab: "terrain", label: "Open Federal Reserve G.19", anchor: "researchG19Host" }),\n});',
    )
    js = js.replace('payload.sources.length !== 23', 'payload.sources.length !== 26')
    js = js.replace(
        "payload.registered_rows !== 23 || payload.deployed_registered_rows !== 18 ||\n"
        "      payload.staged_candidate_rows !== 5 || payload.existing_catalog_sources !== 16 ||",
        "payload.registered_rows !== 26 || payload.deployed_registered_rows !== 18 ||\n"
        "      payload.staged_candidate_rows !== 8 || payload.existing_catalog_sources !== 16 ||",
    )
    js = js.replace(
        "18 prior registered rows plus 5 staged candidate rows. The five additions require host acceptance;",
        "23 prior registered rows plus 3 staged candidate rows. The three additions require host acceptance;",
    )
    (ROOT / "researchSourceRegistry.js").write_text(js, encoding="utf-8")
    original = (PARENT / "sourceRegistryCanonical.js").read_text(encoding="utf-8")
    prefix = original.split("export const SOURCE_REGISTRY_CANONICAL", 1)[0]
    helper = original[original.index("function deepFreeze") :]
    (ROOT / "sourceRegistryCanonical.js").write_text(
        prefix.replace(
            "6fe795ac8ab0267bcb280e01e02c98a10da64f22576ac95d6c2792f5872ce491",
            digest,
        )
        + "export const SOURCE_REGISTRY_CANONICAL = deepFreeze("
        + json.dumps(payload, indent=2, ensure_ascii=True)
        + ");\n\n"
        + helper,
        encoding="utf-8",
    )


def main() -> None:
    snapshot_js = (
        "1f143ce72fbeb03116cb9dcb73c227b0c6b2cbd07ce4a4334aede57c4ee9aadc",
        215225,
    )
    latest_parent_js = (
        "ad4e3f8b4afd8593e4702fbe2995d3f5d832b33d85e96bb6c3ec59ab806dab7a",
        215351,
    )
    if sha(ROOT / "preview.js") != snapshot_js:
        raise SystemExit("copied snapshot preview.js drifted; stop")
    parent_js = sha(PARENT / "preview.js")
    if parent_js not in {snapshot_js, latest_parent_js}:
        raise SystemExit("current23 preview.js changed further; rebase only after exact parent accepted")
    if sha(PARENT / "preview_app.py") != (
        "c144ea5c9bd6bd5b273e5b31a80100a6372166cde1450a48c58e4c426b71d8cf",
        57831,
    ):
        raise SystemExit("current23 preview_app.py changed; stop and rebase later")
    pins = ROOT / "pins"
    pins.mkdir(exist_ok=True)
    snapshot_path = pins / "snapshot_preview.js"
    if not snapshot_path.exists():
        snapshot_path.write_bytes((ROOT / "preview.js").read_bytes())
    if sha(snapshot_path) != snapshot_js:
        raise SystemExit("preserved snapshot pin mismatch")
    copy_hosts()
    patch_preview_app()
    patch_preview_js()
    patch_index()
    payload = build_registry()
    write_registry_runtime(payload)
    print(json.dumps({"ok": True, "digest": payload["payload_digest"], "rows": 26}))


if __name__ == "__main__":
    main()
