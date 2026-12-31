from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path

HTML = Path(__file__).resolve().parent / "nyse_hours_calendars.html"


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if text:
            self.parts.append(text)


parser = TextExtractor()
parser.feed(HTML.read_text(encoding="utf-8", errors="replace"))
text = "\n".join(parser.parts)
for needle in (
    "9:30",
    "4:00 p.m.",
    "1:00 p.m.",
    "Core Trading",
    "January 1",
    "December 24",
    "November 26",
    "2026",
    "2027",
):
    print("HOURS_HAS", needle, needle in text)
idx = text.find("Core")
print(text[idx : idx + 800] if idx >= 0 else "NO_CORE")
idx = text.find("Holiday")
print("---HOLIDAY---")
print(text[idx : idx + 1800] if idx >= 0 else "NO_HOLIDAY")
