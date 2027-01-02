#!/usr/bin/env python3
"""Append a content hash (?v=xxxxxxx) to self-hosted asset URLs in the READMEs.

Browsers cache raw.githubusercontent.com images, so an SVG updated under the
same URL can keep showing the old version. Changing the query string whenever
the file changes forces a fresh fetch. Stats cards are skipped: they change
daily and their 5-minute cache is fine.

    python scripts/update_asset_versions.py
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
READMES = [ROOT / "README.md", ROOT / "README.ja.md"]
PATTERN = re.compile(
    r"(https://raw\.githubusercontent\.com/Richiesss/Richiesss/main/(assets/(?!stats/)[\w./-]+\.svg))(\?v=[0-9a-f]+)?"
)


def version(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:7]


def main() -> None:
    for readme in READMES:
        text = readme.read_text()
        new = PATTERN.sub(lambda m: f"{m.group(1)}?v={version(m.group(2))}", text)
        if new != text:
            readme.write_text(new)
            print(f"updated {readme.name}")


if __name__ == "__main__":
    main()
