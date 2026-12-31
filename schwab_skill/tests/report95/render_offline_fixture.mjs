import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { researchRelationshipStudyHtml } from "../../webapp/static/modules/researchRelationshipStudy.js";

const here = dirname(fileURLToPath(import.meta.url));
const payload = JSON.parse(readFileSync(join(here, "fixtures", "six_name_payload.json"), "utf8"));
const css = readFileSync(join(here, "..", "..", "webapp", "static", "researchRelationshipStudy.css"), "utf8");
const outDir = join(here, "offline");
mkdirSync(outDir, { recursive: true });

const payloadJson = JSON.stringify(payload).replace(/</g, "\\u003c");

for (const theme of ["light", "dark"]) {
  const html = `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>CIO Relationships offline fixture — ${theme}</title>
  <style>
    html, body { margin: 0; background: ${theme === "dark" ? "#12161c" : "#f6f7f9"}; }
    body { padding: 12px; }
    ${css}
  </style>
</head>
<body data-rrs-theme="${theme}" data-color-theme="${theme}">
  <p>OFFLINE FIXTURE — NOT DEPLOYED. Actual report95 six-name payload. No live endpoint.</p>
  <div id="rrs-mount">
  ${researchRelationshipStudyHtml(payload, { left: "NVDA", right: "CAT", metric: "raw", theme })}
  </div>
  <script type="application/json" id="rrs-payload">${payloadJson}</script>
  <script type="module">
    import { bindResearchRelationshipStudy } from "/webapp/static/modules/researchRelationshipStudy.js";
    const payload = JSON.parse(document.getElementById("rrs-payload").textContent);
    const mount = document.getElementById("rrs-mount");
    bindResearchRelationshipStudy(mount, payload, { metric: "raw", left: "NVDA", right: "CAT", theme: "${theme}" });
  </script>
</body>
</html>
`;
  writeFileSync(join(outDir, `six_name_${theme}.html`), html, "utf8");
}
