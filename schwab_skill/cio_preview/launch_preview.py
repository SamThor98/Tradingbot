"""Bootstrap the isolated preview after creating the asyncio loop.

Windows Python 3.12 builds the Proactor self-pipe with a loopback
socketpair. That must happen before preview guards deny new sockets.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

LOOP = asyncio.new_event_loop()
asyncio.set_event_loop(LOOP)

PREVIEW_ROOT = Path(__file__).resolve().parent
if str(PREVIEW_ROOT) not in sys.path:
    sys.path.insert(0, str(PREVIEW_ROOT))


def main() -> None:
    from preview_app import serve_with_loop

    serve_with_loop(LOOP)


if __name__ == "__main__":
    main()
