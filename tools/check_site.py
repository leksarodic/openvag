#!/usr/bin/env python3
"""Validate the static GitHub Pages site and its local assets."""
from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
REQUIRED = [
    DOCS / "index.html",
    DOCS / "assets/site.css",
    DOCS / "images/openvag-assembled.png",
    DOCS / "images/openvag-enclosure.png",
    DOCS / "images/openvag-pcb-top.png",
    DOCS / "images/openvag-ui-overview.png",
    DOCS / "images/openvag-schematic-detail.png",
]


class Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.urls: list[str] = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        for key in ("src", "href"):
            if key in values:
                self.urls.append(values[key])


def main() -> int:
    errors = []
    for path in REQUIRED:
        if not path.exists():
            errors.append(f"missing {path.relative_to(ROOT)}")
    parser = Links()
    parser.feed((DOCS / "index.html").read_text(encoding="utf-8"))
    checked = 0
    for url in parser.urls:
        if url.startswith(("http://", "https://", "#", "mailto:", "data:")):
            continue
        target = (DOCS / url.split("#")[0]).resolve()
        checked += 1
        if not target.exists():
            errors.append(f"broken local link: {url}")
    if errors:
        for error in errors:
            print(f"FAIL {error}")
        return 1
    print(f"site OK: {checked} local links/assets, {len(REQUIRED)} required files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
