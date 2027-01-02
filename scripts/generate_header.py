#!/usr/bin/env python3
"""Generate the animated profile header and footer (assets/header.svg, footer.svg).

The name alternates between "Shimano Ryo" and "Richiesss" with a blur-in /
rise / tracking-in crossfade over a monochrome waving surface; the footer shares the same look.
Pure SVG + SMIL (one shared clock) so it animates inside GitHub's <img> sandbox.

    python scripts/generate_header.py
"""

from __future__ import annotations

import math
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "assets" / "header.svg"
FOOTER_OUT = OUT.with_name("footer.svg")

W, H = 900, 230
PERIOD = 450          # wave period; waves scroll by exactly one period to loop seamlessly
CYCLE = 8             # seconds for a full Ryo Shimano -> Richiesss -> Ryo Shimano loop
NAMES = ("Shimano Ryo", "Richiesss")
SUBTITLE = "Federated Learning Researcher · Osaka, Japan"
FONT = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Helvetica, Arial, sans-serif"


def wave_path(base: float, amp: float, phase: float) -> str:
    """Filled shape from the top edge down to a sine wave, spanning W + PERIOD."""
    pts = []
    for x in range(0, W + PERIOD + 1, 10):
        y = base + amp * math.sin(2 * math.pi * x / PERIOD + phase)
        pts.append(f"{x},{y:.1f}")
    return f"M0,0 L{' L'.join(pts)} L{W + PERIOD},0 Z"


def wave_line(base: float, amp: float, phase: float) -> str:
    """Just the wave edge (for the hairline highlight)."""
    pts = [f"{x},{base + amp * math.sin(2 * math.pi * x / PERIOD + phase):.1f}"
           for x in range(0, W + PERIOD + 1, 10)]
    return "M" + " L".join(pts)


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


# ------------------------------------------------------------------ hologram

HOLO_DEFS = """<linearGradient id="foil" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="420" y2="0"
        spreadMethod="reflect" gradientTransform="skewX(-28)">
      <stop offset="0" stop-color="#FFFFFF"/>
      <stop offset="0.22" stop-color="#C7CAD3"/>
      <stop offset="0.38" stop-color="#E3F6FF"/>
      <stop offset="0.5" stop-color="#FFFFFF"/>
      <stop offset="0.62" stop-color="#F4E6FF"/>
      <stop offset="0.8" stop-color="#B4B7C2"/>
      <stop offset="1" stop-color="#F2F2F5"/>
      <animateTransform attributeName="gradientTransform" type="translate" additive="sum"
        from="0 0" to="840 0" dur="6s" repeatCount="indefinite"/>
    </linearGradient>
    <pattern id="scan" width="6" height="4" patternUnits="userSpaceOnUse">
      <rect width="6" height="1.2" fill="#000" fill-opacity="0.22"/>
      <animateTransform attributeName="patternTransform" type="translate"
        from="0 0" to="0 8" dur="1.6s" repeatCount="indefinite"/>
    </pattern>"""


def glitch(dur: float, jumps: str, key_times: str) -> str:
    """Mostly still, with brief horizontal jolts (discrete steps)."""
    return (f'<animateTransform attributeName="transform" type="translate" calcMode="discrete" '
            f'values="{jumps}" keyTimes="{key_times}" dur="{dur}s" repeatCount="indefinite"/>')


def holo_text(name: str, begin: float) -> str:
    """Four stacked copies: cyan / magenta ghosts (chromatic split), foil body, scanlines."""
    def copy(cls: str, dx: float = 0) -> str:
        return (f'<text x="{W / 2 + dx}" y="104" text-anchor="middle" class="name {cls}" letter-spacing="14">'
                f'{smil("letter-spacing", "14;1;1;1;1", begin)}{name}</text>')

    flicker = ('<animate attributeName="opacity" calcMode="discrete" values="1;0.78;1;0.9;1;0.84;1" '
               'keyTimes="0;0.31;0.33;0.58;0.6;0.86;0.87" dur="4.7s" repeatCount="indefinite"/>')
    return (f'<g class="ghost">{glitch(5.3, "0 0;-6 0;2 0;0 0", "0;0.62;0.64;0.66")}{copy("cyan", -1.6)}</g>'
            f'<g class="ghost">{glitch(7.1, "0 0;5 0;-2 0;0 0", "0;0.41;0.43;0.45")}{copy("magenta", 1.6)}</g>'
            f'<g>{flicker}{copy("foil")}{copy("scanlines")}</g>')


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
            f'{holo_text(name, begin)}</g></g>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{NAMES[0]} / {NAMES[1]} — {SUBTITLE}">
  <title>{NAMES[0]} / {NAMES[1]}</title>
  <defs>
    {shared_defs(H)}
    {HOLO_DEFS}
    <mask id="waves" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}">{wave_layers("#fff")}</mask>
    <mask id="wavesFade" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}">{wave_layers("url(#vignette)")}</mask>
  </defs>
  <style>
    text {{ font-family: {FONT}; }}
    .name {{ font-size: 68px; font-weight: 700; }}
    .foil {{ fill: url(#foil); }}
    .scanlines {{ fill: url(#scan); }}
    .cyan {{ fill: #7FE9FF; fill-opacity: 0.38; }}
    .magenta {{ fill: #FF8AE6; fill-opacity: 0.32; }}
    .sub {{ font-size: 13px; font-weight: 600; fill: #A1A1AA; letter-spacing: 4px; }}
    .rule {{ stroke: #52525B; stroke-width: 1; }}
    @media (prefers-reduced-motion: reduce) {{
      .w0 {{ opacity: 1 !important; filter: none !important; }}
      .w0 text {{ letter-spacing: 1px !important; }}
      .w1 {{ display: none; }}
      .sheen, .ghost, .scanlines {{ display: none; }}
    }}
  </style>
  {surface(H)}
  {hairlines()}
  {''.join(words)}
  <line class="rule" x1="{W / 2 - 24}" y1="128" x2="{W / 2 + 24}" y2="128"/>
  <text x="{W / 2}" y="152" text-anchor="middle" class="sub">{SUBTITLE.upper()}</text>
</svg>
"""


# ---------------------------------------------------------------- shared look

def shared_defs(h: int) -> str:
    """Monochrome palette: graphite surface, faint dot grid, slow light sheen."""
    return f"""<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0A0A0B"/>
      <stop offset="0.55" stop-color="#18181B"/>
      <stop offset="1" stop-color="#2E2E33"/>
    </linearGradient>
    <radialGradient id="vignette" cx="0.5" cy="0.45" r="0.6">
      <stop offset="0" stop-color="#fff"/>
      <stop offset="1" stop-color="#000"/>
    </radialGradient>
    <pattern id="dots" width="18" height="18" patternUnits="userSpaceOnUse">
      <circle cx="1" cy="1" r="1" fill="#FFFFFF" fill-opacity="0.09"/>
    </pattern>
    <linearGradient id="sheenGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#fff" stop-opacity="0"/>
      <stop offset="0.5" stop-color="#fff" stop-opacity="0.07"/>
      <stop offset="1" stop-color="#fff" stop-opacity="0"/>
    </linearGradient>"""


BACK = (196, 11, 1.2, 11, True)   # base, amp, phase, scroll seconds, reverse
FRONT = (182, 14, 0.0, 7, False)


def wave_layers(fill: str) -> str:
    b, f = BACK, FRONT
    return (f'<g opacity="0.22"><path fill="{fill}" d="{wave_path(*b[:3])}">{scroll(b[3], b[4])}</path></g>'
            f'<path fill="{fill}" d="{wave_path(*f[:3])}">{scroll(f[3], f[4])}</path>')


def hairlines() -> str:
    """Thin light strokes on the wave edges so the shape reads on dark pages too."""
    out = []
    for (base, amp, phase, dur, rev), op in ((BACK, 0.10), (FRONT, 0.22)):
        out.append(f'<path d="{wave_line(base, amp, phase)}" fill="none" stroke="#FFFFFF" '
                   f'stroke-opacity="{op}" stroke-width="1.2">{scroll(dur, rev)}</path>')
    return "".join(out)


def surface(h: int) -> str:
    return (f'<rect width="{W}" height="{h}" fill="url(#bg)" mask="url(#waves)"/>'
            f'<rect width="{W}" height="{h}" fill="url(#dots)" mask="url(#wavesFade)"/>'
            f'<g mask="url(#waves)"><rect class="sheen" x="-300" y="0" width="300" height="{h}" '
            f'fill="url(#sheenGrad)" transform="skewX(-20)">'
            f'<animate attributeName="x" values="-300;{W + 300};{W + 300}" keyTimes="0;0.5;1" '
            f'dur="{CYCLE * 1.5}s" repeatCount="indefinite"/></rect></g>')


def build_footer() -> str:
    """Footer: same surface flipped vertically so the wave faces up."""
    h = 120
    flip = f'transform="translate(0,{h}) scale(1,-1)"'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" width="{W}" height="{h}" role="img" aria-label="footer">
  <defs>
    {shared_defs(h)}
    <mask id="waves" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{h}"><g {flip}><g transform="translate(0,-110)">{wave_layers("#fff")}</g></g></mask>
    <mask id="wavesFade" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{h}"><g {flip}><g transform="translate(0,-110)">{wave_layers("url(#vignette)")}</g></g></mask>
  </defs>
  <style>@media (prefers-reduced-motion: reduce) {{ .sheen {{ display: none; }} }}</style>
  {surface(h)}
  <g {flip}><g transform="translate(0,-110)">{hairlines()}</g></g>
</svg>
"""


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(build())
    FOOTER_OUT.write_text(build_footer())
    print(f"wrote {OUT} and {FOOTER_OUT}")
    import subprocess, sys
    subprocess.run([sys.executable, str(Path(__file__).with_name("update_asset_versions.py"))], check=True)
