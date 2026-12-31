"""In-memory ASGI bridge for browser QA. No sockets bind."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import test_preview as tp


def handle(request: dict[str, object]) -> dict[str, object]:
    method = str(request.get("method") or "GET")
    url = str(request.get("url") or "/")
    parsed = urlsplit(url)
    path = parsed.path or "/"
    query = parsed.query
    target = f"{path}?{query}" if query else path
    response = tp.asgi_request(method, target)
    headers = dict(response["headers"])
    body = response["body"]
    return {
        "status": response["status"],
        "headers": headers,
        "body_b64": __import__("base64").b64encode(body).decode("ascii"),
    }


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        if line == "QUIT":
            break
        try:
            payload = json.loads(line)
            result = handle(payload)
        except Exception as exc:  # noqa: BLE001
            result = {"status": 500, "headers": {}, "error": str(exc), "body_b64": ""}
        sys.stdout.write(json.dumps(result) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
