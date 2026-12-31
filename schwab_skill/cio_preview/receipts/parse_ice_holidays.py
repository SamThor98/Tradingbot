from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

HTML = Path(__file__).resolve().parent / "ice_nyse_holiday_calendar_2026_2028.html"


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
print(text[text.find("HOLIDAY") : text.find("About Intercontinental")][:4000])
print("---EARLY---")
for match in re.finditer(r".{0,80}close early.{0,160}", text, flags=re.I):
    print(match.group(0))
