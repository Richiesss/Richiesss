#!/usr/bin/env python3
"""Generate the animated profile header (assets/header.svg).

The name alternates between "Ryo Shimano" and "Richiesss" with a blur-in /
rise / tracking-in crossfade over a waving gradient, matching the footer.
Pure SVG + SMIL (one shared clock) so it animates inside GitHub's <img> sandbox.

    python scripts/generate_header.py
"""

from __future__ import annotations

import math
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "assets" / "header.svg"

W, H = 900, 230
PERIOD = 450          # wave period; waves scroll by exactly one period to loop seamlessly
CYCLE = 8             # seconds for a full Ryo Shimano -> Richiesss -> Ryo Shimano loop
NAMES = ("Ryo Shimano", "Richiesss")
SUBTITLE = "Federated Learning Researcher · Osaka, Japan"
FONT = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Helvetica, Arial, sans-serif"


def wave_path(base: float, amp: float, phase: float) -> str:
    """Filled shape from the top edge down to a sine wave, spanning W + PERIOD."""
    pts = []
    for x in range(0, W + PERIOD + 1, 10):
        y = base + amp * math.sin(2 * math.pi * x / PERIOD + phase)
        pts.append(f"{x},{y:.1f}")
    return f"M0,0 L{' L'.join(pts)} L{W + PERIOD},0 Z"


def scroll(dur: float, reverse: bool = False) -> str:
    frm, to = (f"-{PERIOD} 0", "0 0") if reverse else ("0 0", f"-{PERIOD} 0")
    return (f'<animateTransform attributeName="transform" type="translate" '
            f'from="{frm}" to="{to}" dur="{dur}s" repeatCount="indefinite"/>')


# Timeline of one name within the cycle (fractions of CYCLE):
#   enter 0 -> 0.12 (blur-in, rise, tracking-in), hold -> 0.43, exit -> 0.51, hidden -> 1.
KEY_TIMES = "0;0.12;0.43;0.51;1"
SPLINES = "0.33 1 0.68 1;0 0 1 1;0.32 0 0.67 0;0 0 1 1"   # ease-out-cubic in, ease-in-cubic out


def smil(attr: str, values: str, begin: float, transform: bool = False) -> str:
    tag = "animateTransform" if transform else "animate"
    extra = ' type="translate"' if transform else ""
    return (f'<{tag} attributeName="{attr}"{extra} values="{values}" keyTimes="{KEY_TIMES}" '
            f'calcMode="spline" keySplines="{SPLINES}" dur="{CYCLE}s" begin="{begin}s" '
            f'repeatCount="indefinite"/>')


def build() -> str:
    half = CYCLE / 2
    words = []
    for i, name in enumerate(NAMES):
        begin = i * half   # second name starts half a cycle later
        words.append(
            f'<filter id="blur{i}" x="-20%" y="-60%" width="140%" height="220%">'
            f'<feGaussianBlur stdDeviation="8">{smil("stdDeviation", "8;0;0;6;6", begin)}</feGaussianBlur></filter>'
            f'<g class="word w{i}" opacity="0" filter="url(#blur{i})">'
            f'{smil("opacity", "0;1;1;0;0", begin)}'
            f'<g>{smil("transform", "0 16;0 0;0 0;0 -10;0 -10", begin, transform=True)}'
            f'<text x="{W / 2}" y="104" text-anchor="middle" class="name" letter-spacing="14">'
            f'{smil("letter-spacing", "14;1;1;1;1", begin)}{name}</text></g></g>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{NAMES[0]} / {NAMES[1]} — {SUBTITLE}">
  <title>{NAMES[0]} / {NAMES[1]}</title>
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#7F7FD5"/>
      <stop offset="0.5" stop-color="#86A8E7"/>
      <stop offset="1" stop-color="#91EAE4"/>
    </linearGradient>
    <linearGradient id="ink" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#FFFFFF"/>
      <stop offset="1" stop-color="#EEF3FF"/>
    </linearGradient>
    <mask id="waves" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}">
      <g opacity="0.45"><path fill="#fff" d="{wave_path(196, 11, 1.2)}">{scroll(11, reverse=True)}</path></g>
      <path fill="#fff" d="{wave_path(182, 14, 0)}">{scroll(7)}</path>
    </mask>
  </defs>
  <style>
    text {{ font-family: {FONT}; }}
    .name {{ font-size: 66px; font-weight: 800; fill: url(#ink); }}
    .sub {{ font-size: 18px; font-weight: 500; fill: #FFFFFF; opacity: 0.92; letter-spacing: 0.5px; }}
    @media (prefers-reduced-motion: reduce) {{
      .w0 {{ opacity: 1 !important; filter: none !important; }}
      .w0 text {{ letter-spacing: 1px !important; }}
      .w1 {{ display: none; }}
    }}
  </style>
  <rect width="{W}" height="{H}" fill="url(#bg)" mask="url(#waves)"/>
  {''.join(words)}
  <text x="{W / 2}" y="146" text-anchor="middle" class="sub">{SUBTITLE}</text>
</svg>
"""


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(build())
    print(f"wrote {OUT}")
