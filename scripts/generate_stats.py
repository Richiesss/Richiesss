#!/usr/bin/env python3
"""Generate self-hosted GitHub stats cards (stats / streak / top languages).

Replaces third-party card services (github-readme-stats, streak-stats), which
are frequently paused or rate-limited. Runs in GitHub Actions with GITHUB_TOKEN
and writes light/dark SVGs to assets/stats/.

Usage:
    GITHUB_TOKEN=... python scripts/generate_stats.py [--user Richiesss]
    python scripts/generate_stats.py --sample   # render with fake data
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import urllib.request
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

OUT_DIR = Path(__file__).resolve().parent.parent / "assets" / "stats"
TZ = ZoneInfo("Asia/Tokyo")
FONT = "'Segoe UI', Ubuntu, -apple-system, 'Helvetica Neue', Helvetica, Arial, sans-serif"

THEMES = {  # monochrome, matching the header/footer
    "light": {"title": "#18181B", "icon": "#3F3F46", "text": "#27272A",
              "muted": "#71717A", "ring": "#18181B", "line": "#18181B33",
              "ramp": ["#18181B", "#3F3F46", "#52525B", "#71717A",
                       "#A1A1AA", "#C4C4CA", "#D4D4D8", "#E4E4E7"]},
    "dark": {"title": "#FAFAFA", "icon": "#D4D4D8", "text": "#E4E4E7",
             "muted": "#A1A1AA", "ring": "#E4E4E7", "line": "#E4E4E740",
             "ramp": ["#FAFAFA", "#D4D4D8", "#A1A1AA", "#8B8B94",
                      "#71717A", "#5B5B63", "#46464D", "#3A3A40"]},
}

# --------------------------------------------------------------------------- data


def graphql(token: str, query: str, variables: dict) -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-stats-generator"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.load(resp)
    if body.get("errors"):
        raise RuntimeError(body["errors"])
    return body["data"]


PROFILE_QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    pullRequests { totalCount }
    issues { totalCount }
    repositoriesContributedTo(includeUserRepositories: true, contributionTypes: [COMMIT, PULL_REQUEST, ISSUE, PULL_REQUEST_REVIEW]) { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    contributionsCollection { contributionYears }
  }
}
"""

YEAR_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}
"""


def fetch(token: str, login: str) -> dict:
    user = graphql(token, PROFILE_QUERY, {"login": login})["user"]

    stars = 0
    langs: dict[str, dict] = {}
    for repo in user["repositories"]["nodes"]:
        stars += repo["stargazerCount"]
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            entry = langs.setdefault(name, {"size": 0, "color": edge["node"]["color"] or "#888888"})
            entry["size"] += edge["size"]

    commits = 0
    days: dict[str, int] = {}
    for year in user["contributionsCollection"]["contributionYears"]:
        cc = graphql(token, YEAR_QUERY, {
            "login": login,
            "from": f"{year}-01-01T00:00:00Z",
            "to": f"{year}-12-31T23:59:59Z",
        })["user"]["contributionsCollection"]
        commits += cc["totalCommitContributions"] + cc["restrictedContributionsCount"]
        for week in cc["contributionCalendar"]["weeks"]:
            for day in week["contributionDays"]:
                days[day["date"]] = day["contributionCount"]

    return {
        "stars": stars,
        "commits": commits,
        "prs": user["pullRequests"]["totalCount"],
        "issues": user["issues"]["totalCount"],
        "contributed_to": user["repositoriesContributedTo"]["totalCount"],
        "langs": langs,
        "days": days,
    }


def sample_data() -> dict:
    import random

    rnd = random.Random(0)
    today = dt.datetime.now(TZ).date()
    days = {}
    for i in range(800):
        d = today - dt.timedelta(days=i)
        days[d.isoformat()] = 0 if rnd.random() < 0.3 and i > 4 else rnd.randint(1, 12)
    return {
        "stars": 4, "commits": 1234, "prs": 210, "issues": 12, "contributed_to": 14,
        "langs": {
            "Python": {"size": 900_000, "color": "#3572A5"},
            "Jupyter Notebook": {"size": 300_000, "color": "#DA5B0B"},
            "TeX": {"size": 200_000, "color": "#3D6117"},
            "Java": {"size": 120_000, "color": "#b07219"},
            "R": {"size": 60_000, "color": "#198CE7"},
            "Shell": {"size": 20_000, "color": "#89e051"},
            "TypeScript": {"size": 15_000, "color": "#3178c6"},
            "C++": {"size": 9_000, "color": "#f34b7d"},
            "HTML": {"size": 5_000, "color": "#e34c26"},
        },
        "days": days,
    }


# ----------------------------------------------------------------------- streaks


def compute_streaks(days: dict[str, int]) -> dict:
    today = dt.datetime.now(TZ).date()
    dates = sorted(dt.date.fromisoformat(d) for d in days if dt.date.fromisoformat(d) <= today)
    total = sum(c for d, c in days.items() if dt.date.fromisoformat(d) <= today)
    active = [d for d in dates if days[d.isoformat()] > 0]
    first = active[0] if active else today

    longest = (0, None, None)
    run_start, run_len, prev = None, 0, None
    for d in dates:
        if days[d.isoformat()] > 0:
            if prev is not None and (d - prev).days == 1 and run_len > 0:
                run_len += 1
            else:
                run_start, run_len = d, 1
            if run_len > longest[0]:
                longest = (run_len, run_start, d)
        else:
            run_len = 0
        prev = d

    # Current streak: today may still be empty without breaking the streak.
    cursor = today if days.get(today.isoformat(), 0) > 0 else today - dt.timedelta(days=1)
    cur_end, cur_len = cursor, 0
    while days.get(cursor.isoformat(), 0) > 0:
        cur_len += 1
        cursor -= dt.timedelta(days=1)
    cur_start = cursor + dt.timedelta(days=1)

    return {
        "total": total, "first": first,
        "current": (cur_len, cur_start, cur_end),
        "longest": longest,
    }


def fmt_date(d: dt.date | None, with_year: bool = False) -> str:
    if d is None:
        return ""
    return d.strftime("%b %-d, %Y") if with_year else d.strftime("%b %-d")


def fmt_range(start, end) -> str:
    if not start:
        return "—"
    this_year = dt.datetime.now(TZ).year
    years = start.year != end.year or start.year != this_year
    if start == end:
        return fmt_date(start, years)
    return f"{fmt_date(start, years)} – {fmt_date(end, years)}"


def fmt_num(n: int) -> str:
    return f"{n / 1000:.1f}k" if n >= 10_000 else f"{n:,}"


# ------------------------------------------------------------------------ render

ICONS = {  # 16x16 octicons
    "star": "M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.751.751 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Z",
    "commit": "M11.93 8.5a4.002 4.002 0 0 1-7.86 0H.75a.75.75 0 0 1 0-1.5h3.32a4.002 4.002 0 0 1 7.86 0h3.32a.75.75 0 0 1 0 1.5Zm-1.43-.75a2.5 2.5 0 1 0-5 0 2.5 2.5 0 0 0 5 0Z",
    "pr": "M1.5 3.25a2.25 2.25 0 1 1 3 2.122v5.256a2.251 2.251 0 1 1-1.5 0V5.372A2.25 2.25 0 0 1 1.5 3.25Zm5.677-.177L9.573.677A.25.25 0 0 1 10 .854V2.5h1A2.5 2.5 0 0 1 13.5 5v5.628a2.251 2.251 0 1 1-1.5 0V5a1 1 0 0 0-1-1h-1v1.646a.25.25 0 0 1-.427.177L7.177 3.427a.25.25 0 0 1 0-.354ZM3.75 2.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Zm0 9.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Zm8.25.75a.75.75 0 1 0 1.5 0 .75.75 0 0 0-1.5 0Z",
    "issue": "M8 9.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3Z M8 0a8 8 0 1 1 0 16A8 8 0 0 1 8 0ZM1.5 8a6.5 6.5 0 1 0 13 0 6.5 6.5 0 0 0-13 0Z",
    "repo": "M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8ZM5 12.25a.25.25 0 0 1 .25-.25h3.5a.25.25 0 0 1 .25.25v3.25a.25.25 0 0 1-.4.2l-1.45-1.087a.249.249 0 0 0-.3 0L5.4 15.7a.25.25 0 0 1-.4-.2Z",
}

STYLE = """
  <style>
    text {{ font-family: {font}; }}
    .title {{ font-size: 18px; font-weight: 600; fill: {title}; }}
    .label {{ font-size: 14px; fill: {text}; }}
    .value {{ font-size: 14px; font-weight: 700; fill: {text}; }}
    .muted {{ font-size: 12px; fill: {muted}; }}
    .big {{ font-size: 28px; font-weight: 700; fill: {text}; }}
    .bigaccent {{ font-size: 28px; font-weight: 700; fill: {title}; }}
    .sub {{ font-size: 14px; fill: {text}; }}
    .subaccent {{ font-size: 14px; font-weight: 600; fill: {title}; }}
  </style>"""


def svg_open(w: int, h: int, theme: dict, label: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" role="img" aria-label="{escape(label)}">'
            + STYLE.format(font=FONT, **theme))


def render_stats(data: dict, t: dict) -> str:
    rows = [
        ("star", "Total Stars Earned", data["stars"]),
        ("commit", "Total Commits", data["commits"]),
        ("pr", "Total PRs", data["prs"]),
        ("issue", "Total Issues", data["issues"]),
        ("repo", "Contributed to", data["contributed_to"]),
    ]
    out = [svg_open(495, 195, t, "GitHub Stats"),
           '<text x="25" y="35" class="title">GitHub Stats</text>']
    for i, (icon, label, value) in enumerate(rows):
        y = 70 + i * 25
        out.append(
            f'<g transform="translate(25,{y - 12})">'
            f'<path d="{ICONS[icon]}" fill="{t["icon"]}"/>'
            f'<text x="25" y="12.5" class="label">{label}:</text>'
            f'<text x="220" y="12.5" class="value">{fmt_num(value)}</text></g>')
    out.append("</svg>")
    return "".join(out)


def render_streak(s: dict, t: dict) -> str:
    cur_len, cur_s, cur_e = s["current"]
    lon_len, lon_s, lon_e = s["longest"]
    cols = [
        (82, f"{s['total']:,}", "big", "Total Contributions", f"{fmt_date(s['first'], True)} – Present"),
        (247, str(cur_len), "bigaccent", "Current Streak", fmt_range(cur_s, cur_e) if cur_len else "—"),
        (412, str(lon_len), "big", "Longest Streak", fmt_range(lon_s, lon_e)),
    ]
    out = [svg_open(495, 195, t, "GitHub Streak")]
    for x in (165, 330):
        out.append(f'<line x1="{x}" y1="28" x2="{x}" y2="170" stroke="{t["line"]}" stroke-width="1"/>')
    # ring around current streak
    out.append(f'<circle cx="247" cy="71" r="40" fill="none" stroke="{t["ring"]}" stroke-width="5"/>')
    out.append(f'<g transform="translate(239,6)"><path d="M8 0c1 3 5 5 5 10a5 5 0 0 1-10 0c0-2 1-3 2-4 0 2 1 3 2 3 0-3-1-6 1-9Z" '
               f'fill="{t["title"]}" stroke="none"/></g>')
    for i, (x, big, cls, label, sub) in enumerate(cols):
        by, ly, sy = (82, 135, 157) if i == 1 else (73, 115, 140)
        label_cls = "subaccent" if i == 1 else "sub"
        out.append(f'<text x="{x}" y="{by}" text-anchor="middle" class="{cls}">{big}</text>'
                   f'<text x="{x}" y="{ly}" text-anchor="middle" class="{label_cls}">{label}</text>'
                   f'<text x="{x}" y="{sy}" text-anchor="middle" class="muted">{escape(sub)}</text>')
    out.append("</svg>")
    return "".join(out)


def render_langs(langs: dict, t: dict, count: int = 8) -> str:
    items = sorted(langs.items(), key=lambda kv: kv[1]["size"], reverse=True)[:count]
    total = sum(v["size"] for _, v in items) or 1
    width, bar_w = 460, 410
    rows = (len(items) + 1) // 2
    height = 90 + rows * 25
    out = [svg_open(width, height, t, "Most Used Languages"),
           '<text x="25" y="35" class="title">Most Used Languages</text>',
           f'<clipPath id="bar"><rect x="25" y="55" width="{bar_w}" height="8" rx="4"/></clipPath>',
           '<g clip-path="url(#bar)">']
    gap = 3  # separate adjacent grey segments
    x = 25.0
    for i, (_, v) in enumerate(items):
        w = bar_w * v["size"] / total
        out.append(f'<rect x="{x:.2f}" y="55" width="{max(w - gap, 1.5):.2f}" height="8" rx="1.5" fill="{t["ramp"][i]}"/>')
        x += w
    out.append("</g>")
    for i, (name, v) in enumerate(items):
        col, row = i % 2, i // 2
        lx, ly = 25 + col * 215, 90 + row * 25
        pct = 100 * v["size"] / total
        out.append('<g>'
                   f'<circle cx="{lx + 5}" cy="{ly - 5}" r="5" fill="{t["ramp"][i]}"/>'
                   f'<text x="{lx + 17}" y="{ly}" class="label">{escape(name)}</text>'
                   f'<text x="{lx + 195}" y="{ly}" text-anchor="end" class="muted">{pct:.1f}%</text></g>')
    out.append("</svg>")
    return "".join(out)


# -------------------------------------------------------------------------- main


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", default=os.environ.get("GITHUB_USER", "Richiesss"))
    ap.add_argument("--sample", action="store_true", help="render with fake data")
    ap.add_argument("--out", type=Path, default=OUT_DIR)
    args = ap.parse_args()

    if args.sample:
        data = sample_data()
    else:
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            print("GITHUB_TOKEN is required (or use --sample)", file=sys.stderr)
            return 1
        data = fetch(token, args.user)

    streaks = compute_streaks(data["days"])
    args.out.mkdir(parents=True, exist_ok=True)
    for mode, theme in THEMES.items():
        (args.out / f"stats-{mode}.svg").write_text(render_stats(data, theme))
        (args.out / f"streak-{mode}.svg").write_text(render_streak(streaks, theme))
        (args.out / f"langs-{mode}.svg").write_text(render_langs(data["langs"], theme))
    print(f"wrote cards to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
