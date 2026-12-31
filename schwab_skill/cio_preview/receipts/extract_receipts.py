from __future__ import annotations

import hashlib
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
for path in sorted(ROOT.iterdir()):
    if path.suffix.lower() not in {".pdf", ".html"}:
        continue
    data = path.read_bytes()
    print("FILE", path.name, hashlib.sha256(data).hexdigest(), len(data))

pdf = PdfReader(str(ROOT / "nyse_2026_yearly_trading_calendar.pdf"))
print("PDF_PAGES", len(pdf.pages))
for i, page in enumerate(pdf.pages):
    text = page.extract_text() or ""
    print("--- PAGE", i + 1, "---")
    print(text)

html = (ROOT / "ice_nyse_holiday_calendar_2026_2028.html").read_text(encoding="utf-8", errors="replace")
for needle in (
    "January 1",
    "December 24",
    "December 25",
    "November 27",
    "November 26",
    "July 3",
    "early",
    "2026",
    "2027",
):
    print("ICE_HAS", needle, needle in html)
