"""Write the repo-owned alpha-disposition envelope and companion pin.

Quotes stored study files. Does not recompute returns, promote, or fetch.
Default output is data/cio_evidence/alpha_disposition/ (or
TRADINGBOT_CIO_ALPHA_DISPOSITION_DIR). Use --output-dir for tests.

Run from schwab_skill/:

    python scripts/build_alpha_disposition_evidence.py
    python scripts/build_alpha_disposition_evidence.py --output-dir DIR
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from core.alpha_disposition_builder import (
    FailClosed,
    build_alpha_disposition_envelope,
    default_output_dir,
    write_envelope_bundle,
)
from core.cio_evidence_paths import evidence_dir, validation_artifacts_dir


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=None, help="Directory for envelope and pin")
    parser.add_argument("--skill-dir", type=Path, default=None, help="Override schwab_skill root")
    parser.add_argument("--alpha-dir", type=Path, default=None, help="Override alpha evidence root")
    parser.add_argument("--validation-dir", type=Path, default=None, help="Override validation_artifacts root")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    output_dir = args.output_dir or default_output_dir()
    try:
        envelope = build_alpha_disposition_envelope(
            skill_dir=args.skill_dir,
            alpha_dir=args.alpha_dir or evidence_dir("alpha_evidence"),
            validation_dir=args.validation_dir or validation_artifacts_dir(),
        )
        envelope_path, pin_path, digest = write_envelope_bundle(output_dir, envelope)
    except FailClosed as exc:
        print(f"fail_closed {exc}", file=sys.stderr)
        return 1
    print(f"ok {digest} {envelope_path} {pin_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
