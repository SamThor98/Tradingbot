from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out" / "mobile_hold_fix"
REPORT = OUT / "hold_fix_report.json"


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


def sample_box(image: Image.Image, box: dict[str, float], *, light_text: bool):
    x0 = max(0, int(box["x"]))
    y0 = max(0, int(box["y"]))
    x1 = min(image.width, int(box["x"] + box["w"]))
    y1 = min(image.height, int(box["y"] + box["h"]))
    crop = image.crop((x0, y0, x1, y1)).convert("RGB")
    pixels = list(crop.getdata())
    if not pixels:
        raise SystemExit(f"empty crop {box}")
    buckets: dict[tuple[int, int, int], int] = {}
    for pixel in pixels:
        key = (pixel[0] // 8 * 8, pixel[1] // 8 * 8, pixel[2] // 8 * 8)
        buckets[key] = buckets.get(key, 0) + 1
    bg = max(buckets, key=buckets.get)
    fg = max(pixels, key=rel_lum) if light_text else min(pixels, key=rel_lum)
    return fg, bg, contrast(fg, bg)


def main() -> None:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    rows = []
    seen = set()
    for row in report["rows"]:
        key = (row["width"], row["theme"], row["tab"])
        if key in seen:
            continue
        seen.add(key)
        path = OUT / f"{row['tab']}_{row['width']}_{row['theme']}.png"
        image = Image.open(path)
        line_fg, line_bg, line_c = sample_box(image, row["lineBox"], light_text=True)
        chip_box = {
            "x": row["chipBox"]["x"] + 6,
            "y": row["chipBox"]["y"] + 4,
            "w": max(1, row["chipBox"]["w"] - 12),
            "h": max(1, row["chipBox"]["h"] - 8),
        }
        chip_fg, chip_bg, chip_c = sample_box(image, chip_box, light_text=False)
        item = {
            "tab": row["tab"],
            "width": row["width"],
            "theme": row["theme"],
            "linePixelContrast": round(line_c, 2),
            "chipPixelContrast": round(chip_c, 2),
            "lineFg": line_fg,
            "lineBg": line_bg,
            "chipFg": chip_fg,
            "chipBg": chip_bg,
        }
        rows.append(item)
        print(item)
        if line_c < 4.5 or chip_c < 4.5:
            raise SystemExit(f"pixel contrast fail {item}")
        if chip_fg[0] <= chip_fg[1] or chip_fg[0] <= chip_fg[2]:
            raise SystemExit(f"chip text is not the intended dark brown fill {item}")
    out = OUT / "pixel_fill_contrast.json"
    out.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print("PASS pixel fill contrast", len(rows))


if __name__ == "__main__":
    main()
