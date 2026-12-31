import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { researchTailRiskEvidenceHtml } from "../../webapp/static/modules/researchTailRiskEvidence.js";

const here = dirname(fileURLToPath(import.meta.url));
const payload = JSON.parse(readFileSync(join(here, "fixtures", "five_name_payload.json"), "utf8"));
const css = readFileSync(join(here, "..", "..", "webapp", "static", "researchTailRiskEvidence.css"), "utf8");
const outDir = join(here, "offline");
mkdirSync(outDir, { recursive: true });

for (const theme of ["light", "dark"]) {
  const html = `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>CIO Tail Risk offline fixture — ${theme}</title>
  <style>
    html, body { margin: 0; background: ${theme === "dark" ? "#12161c" : "#f6f7f9"}; }
    body { padding: 12px; }
    ${css}
  </style>
</head>
<body data-rtr-theme="${theme}">
  <p>OFFLINE FIXTURE — NOT DEPLOYED. Actual report96 five-name payload. No live endpoint.</p>
  <div id="rtr-mount">
  ${researchTailRiskEvidenceHtml(payload, { theme })}
  </div>
</body>
</html>
`;
  writeFileSync(join(outDir, `five_name_${theme}.html`), html, "utf8");
}
