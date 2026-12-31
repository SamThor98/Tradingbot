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
idx = text.find("All NYSE markets observe")
print(text[idx : idx + 2200] if idx >= 0 else "NO_TABLE")
print("---EARLY---")
idx = text.find("close early")
print(text[max(0, idx - 80) : idx + 400] if idx >= 0 else "NO_EARLY")
