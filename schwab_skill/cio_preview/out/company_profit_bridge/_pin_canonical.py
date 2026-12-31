from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "companyProfitBridgeCanonical.js"


def main() -> None:
    pins = {}
    for ticker in ("AAPL", "NVDA", "CVX"):
        payload = json.loads(
            (ROOT / "out" / "company_profit_bridge" / f"company-profit-bridge-{ticker}.json").read_text(
                encoding="utf-8"
            )
        )
        pins[ticker] = payload["data"]
    blob = json.dumps(pins, indent=2, ensure_ascii=True)
    OUT.write_text(
        "/** Hard-pinned company profit-bridge payloads from reviewed ASGI dumps. */\n"
        "function deepFreeze(value) {\n"
        "  if (!value || typeof value !== \"object\") return value;\n"
        "  Object.freeze(value);\n"
        "  for (const key of Object.keys(value)) deepFreeze(value[key]);\n"
        "  return value;\n"
        "}\n"
        f"export const COMPANY_PROFIT_BRIDGE_CANONICAL = deepFreeze({blob});\n",
        encoding="utf-8",
    )
    print("wrote", OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main()
