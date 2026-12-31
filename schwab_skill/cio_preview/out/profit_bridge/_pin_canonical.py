from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "profitBridgeCanonical.js"


def main() -> None:
    pins = {}
    for ticker in ("GOOG", "GOOGL"):
        payload = json.loads(
            (ROOT / "out" / "profit_bridge" / f"alphabet-profit-bridge-{ticker}.json").read_text(
                encoding="utf-8"
            )
        )
        pins[ticker] = payload["data"]
    blob = json.dumps(pins, indent=2, ensure_ascii=True)
    OUT.write_text(
        "/** Hard-pinned previously verified Alphabet profit-bridge payloads. */\n"
        f"export const PROFIT_BRIDGE_CANONICAL = Object.freeze({blob});\n",
        encoding="utf-8",
    )
    print("wrote", OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main()
