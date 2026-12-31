from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out" / "earnings_calendar_ui"

TOKENS = {
    "light": {
        "ink": (0x1B, 0x22, 0x1E),
        "muted": (0x3F, 0x48, 0x42),
        "warn": (0x6A, 0x48, 0x10),
        "neg": (0x7A, 0x24, 0x24),
        "accent": (0x14, 0x35, 0x2C),
        "bg": (0xF6, 0xF3, 0xEB),
        "surface": (0xFF, 0xFD, 0xF8),
    },
    "dark": {
        "ink": (0xF3, 0xEE, 0xE4),
        "muted": (0xC9, 0xC2, 0xB4),
        "warn": (0xF0, 0xD7, 0xA0),
        "neg": (0xF0, 0xB0, 0xB0),
        "accent": (0xB7, 0xD7, 0xC6),
        "bg": (0x12, 0x16, 0x14),
        "surface": (0x1B, 0x21, 0x1E),
    },
}


def rel_lum(rgb: tuple[int, int, int]) -> float:
    chan = []
    for value in rgb:
        x = value / 255
        chan.append(x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4)
    return 0.2126 * chan[0] + 0.7152 * chan[1] + 0.0722 * chan[2]


def contrast(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    l1, l2 = rel_lum(a), rel_lum(b)
    hi, lo = (l1, l2) if l1 > l2 else (l2, l1)
    return (hi + 0.05) / (lo + 0.05)


def main() -> None:
    rows = []
    for theme, tokens in TOKENS.items():
        for fg_name in ("ink", "muted", "warn", "neg", "accent"):
            for bg_name in ("bg", "surface"):
                ratio = contrast(tokens[fg_name], tokens[bg_name])
                item = {
                    "theme": theme,
                    "fg": fg_name,
                    "bg": bg_name,
                    "contrast": round(ratio, 2),
                }
                rows.append(item)
                if ratio < 4.5:
                    raise SystemExit(f"contrast fail {item}")
    payload = {"min": min(row["contrast"] for row in rows), "rows": rows}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "contrast.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print("PASS contrast", payload["min"])


if __name__ == "__main__":
    main()
