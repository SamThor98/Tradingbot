from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import test_preview as tp

OUT = Path(__file__).resolve().parent
for ticker in ("GOOG", "GOOGL"):
    status, body = tp.asgi_json(
        "GET",
        f"/api/research-desk/alphabet-profit-bridge?ticker={ticker}&as_of=2026-12-29",
    )
    assert status == 200
    (OUT / f"alphabet-profit-bridge-{ticker}.json").write_text(
        json.dumps(body, indent=2) + "\n", encoding="utf-8"
    )
    print(ticker, body["data"]["status"], body["data"]["payload_digest"])
