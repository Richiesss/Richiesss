#!/usr/bin/env python3
"""Generate monochrome Tech Stack icon rows from skillicons.dev.

skillicons.dev has no monochrome mode, so this downloads each row (light and
dark themes), greys each icon out on a uniform tile, writing
assets/tech/<row>-<theme>.svg. Re-run after changing ROWS.

    python scripts/generate_icons.py
"""

from __future__ import annotations

import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "tech"

ROWS = {
    "ml": "python,pytorch,tensorflow,sklearn,js",
    "tools": "docker,kubernetes,linux,git,github,vscode",
}

TILE = {"light": "#ECECEE", "dark": "#1C1C1F"}   # uniform tile background per theme

# Tone curve after desaturating: darken greys on light tiles, lift them on dark tiles.
GAMMA = {"light": 1.7, "dark": 0.55}


def defs(theme: str) -> str:
    g = GAMMA[theme]
    curve = "".join(f'<feFunc{c} type="gamma" exponent="{g}"/>' for c in "RGB")
    return ('<defs><filter id="mono" color-interpolation-filters="sRGB">'
            '<feColorMatrix type="saturate" values="0"/>'
            f'<feComponentTransfer>{curve}</feComponentTransfer></filter>'
            '<filter id="inv" color-interpolation-filters="sRGB">'
            '<feColorMatrix type="matrix" values="-1 0 0 0 1  0 -1 0 0 1  0 0 -1 0 1  0 0 0 1 0"/></filter></defs>')


# Icons whose glyph would blend into the uniform tile after greying out, so
# the glyph is inverted (checked visually; original tile colours vary a lot).
INVERT = {
    ("docker", "light"), ("kubernetes", "light"), ("git", "light"),   # white glyphs
    ("js", "dark"), ("sklearn", "dark"),                              # black glyphs
}

ICON_RE = re.compile(r'(<svg\b[^>]*viewBox="0 0 256 256"[^>]*>)(.*?)</svg>', re.S)
TILE_RE = re.compile(r'<rect\b(?=[^>]*width="256")(?=[^>]*height="256")[^>]*/>')


def fetch(icons: str, theme: str) -> str:
    n = len(icons.split(","))
    url = f"https://skillicons.dev/icons?i={icons}&theme={theme}&perline={n}"
    req = urllib.request.Request(url, headers={"User-Agent": "profile-icons-generator"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        svg = resp.read().decode()
    if re.search(r"<script|<foreignObject|\son\w+\s*=", svg, re.I):
        raise RuntimeError(f"unexpected active content in {url}")
    return svg


def desaturate(svg: str, theme: str, names: list[str]) -> str:
    """Grey out every icon and put it on a uniform tile for the theme."""
    target = TILE[theme]
    icons = iter(names)

    def fix(m: re.Match) -> str:
        name = next(icons)
        body = m.group(2)
        tile = TILE_RE.search(body)
        if not tile:
            raise RuntimeError(f"{name}: no tile background")
        glyph = body[tile.end():]
        if (name, theme) in INVERT:
            glyph = f'<g filter="url(#inv)">{glyph}</g>'
        return (f'{m.group(1)}<rect width="256" height="256" fill="{target}" rx="60"/>'
                f'<g filter="url(#mono)">{glyph}</g></svg>')

    svg, n = ICON_RE.subn(fix, svg)
    if n != len(names):
        raise RuntimeError(f"expected {len(names)} icons, found {n}")
    root = re.search(r"<svg\b[^>]*>", svg)
    return svg[:root.end()] + defs(theme) + svg[root.end():]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for row, icons in ROWS.items():
        for theme in ("light", "dark"):
            (OUT / f"{row}-{theme}.svg").write_text(desaturate(fetch(icons, theme), theme, icons.split(",")))
    print(f"wrote icons to {OUT}")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "update_asset_versions.py")], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
