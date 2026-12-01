#!/usr/bin/env python3
"""Generate the SVG assets of the GitHub profile README.

  python scripts/generate.py            # everything: stats (needs a token) + static assets
  python scripts/generate.py --static   # only the static assets (rocket, section rules)

The stats come from the GitHub GraphQL API (contribution calendar of the last
year). The token is read from GITHUB_TOKEN (set by GitHub Actions) or GH_TOKEN.
Only the Python standard library is used.
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

USER = os.environ.get("PROFILE_USER", "Louisdpsq")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets")

WIDTH = 830
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"

# Two themes: GitHub serves the matching one through <picture>.
THEMES = {
    "dark": {"fg": "#E6E6E6", "muted": "#8B8B8B", "faint": "#3A3A3A"},
    "light": {"fg": "#111111", "muted": "#6A6A6A", "faint": "#D4D4D4"},
}

ROCKET = r"""
                 /\
                /  \
               /    \
              /      \
             |  .--.  |
             | ( () ) |
             |  '--'  |
             |        |
             |        |
             |   ||   |
            /|   ||   |\
           / |   ||   | \
          /  |   ||   |  \
         /___|________|___\
             \________/
               \_  _/
                 ||
                .::.
               . :: .
              .  ::  .
                 ..
"""


def svg_open(w, h, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" role="img" aria-label="{escape(title)}">\n'
            f'<title>{escape(title)}</title>\n')


def write(name, content):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


# --------------------------------------------------------------------------- static
def rocket_svg(theme):
    c = THEMES[theme]
    lines = ROCKET.strip("\n").split("\n")
    size, lh = 13, 15
    h = len(lines) * lh + 10
    out = [svg_open(WIDTH, h, "ASCII rocket")]
    out.append(f'<g font-family="{MONO}" font-size="{size}" fill="{c["fg"]}" xml:space="preserve">\n')
    # centre the block on its widest line (monospace: 0.6 em per character)
    cw = size * 0.6
    block = max(len(l) for l in lines) * cw
    x0 = (WIDTH - block) / 2
    for i, line in enumerate(lines):
        # no-break spaces: plain spaces collapse when the SVG is shown as an <img>
        out.append(f'<text x="{x0:.1f}" y="{(i + 1) * lh:.0f}">{escape(line).replace(" ", chr(160))}</text>\n')
    out.append("</g>\n</svg>\n")
    return "".join(out)


def rule_svg(label, theme):
    c = THEMES[theme]
    size = 15
    tw = len(label) * size * 0.6
    out = [svg_open(WIDTH, 30, label)]
    out.append(f'<text x="0" y="20" font-family="{MONO}" font-size="{size}" font-weight="700" '
               f'fill="{c["fg"]}">{escape(label)}</text>\n')
    out.append(f'<line x1="{tw + 14:.1f}" y1="15.5" x2="{WIDTH}" y2="15.5" stroke="{c["faint"]}" stroke-width="1"/>\n')
    out.append("</svg>\n")
    return "".join(out)


def build_static():
    for theme in THEMES:
        write(f"rocket-{theme}.svg", rocket_svg(theme))
        for label in ("about", "stack", "projects"):
            write(f"rule-{label}-{theme}.svg", rule_svg(label, theme))


# --------------------------------------------------------------------------- stats
QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def fetch_calendar():
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN or GH_TOKEN is required to fetch the contribution calendar")
    body = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=body, headers={
        "Authorization": f"bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "profile-readme-stats",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors"):
        sys.exit(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def stats_svg(cal, theme):
    c = THEMES[theme]
    weeks = [[d["contributionCount"] for d in w["contributionDays"]] for w in cal["weeks"]]
    total = cal["totalContributions"]
    active = sum(1 for w in weeks for n in w if n > 0)
    weekly = [sum(w) for w in weeks]
    best = max(weekly) if weekly else 0
    today = dt.date.today().isoformat()

    h = 200
    out = [svg_open(WIDTH, h, f"{total} contributions in the last year, {active} active days, "
                              f"best week {best}")]
    out.append(f'<g font-family="{MONO}">\n')
    # left: total
    out.append(f'<text x="0" y="58" font-size="58" font-weight="700" fill="{c["fg"]}">{total}</text>\n')
    out.append(f'<text x="2" y="84" font-size="13" fill="{c["muted"]}">contributions in the last year</text>\n')
    # right: active days, best week
    for i, (val, lab) in enumerate(((active, "active days"), (best, "best week"))):
        y = 26 + i * 44
        out.append(f'<text x="{WIDTH}" y="{y}" font-size="20" font-weight="700" fill="{c["fg"]}" '
                   f'text-anchor="end">{val}</text>\n')
        out.append(f'<text x="{WIDTH}" y="{y + 16}" font-size="11" fill="{c["muted"]}" '
                   f'text-anchor="end">{lab}</text>\n')

    # line graph of weekly contributions
    gx0, gx1, gy0, gy1 = 2, WIDTH - 6, 112, 180
    out.append(f'<line x1="{gx0}" y1="{gy1}" x2="{gx1}" y2="{gy1}" stroke="{c["faint"]}" stroke-width="1"/>\n')
    if weekly:
        top = max(best, 1)
        n = len(weekly)
        pts = []
        for i, v in enumerate(weekly):
            x = gx0 + (gx1 - gx0) * (i / (n - 1) if n > 1 else 0)
            y = gy1 - (gy1 - gy0) * v / top
            pts.append((x, y))
        path = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        out.append(f'<path d="{path}" fill="none" stroke="{c["fg"]}" stroke-width="1.6" '
                   f'stroke-linejoin="round" stroke-linecap="round"/>\n')
        lx, ly = pts[-1]
        out.append(f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="3" fill="{c["fg"]}"/>\n')
    out.append(f'<text x="{WIDTH}" y="197" font-size="10" fill="{c["muted"]}" text-anchor="end">'
               f'updated {today}</text>\n')
    out.append("</g>\n</svg>\n")
    return "".join(out)


def build_stats():
    cal = fetch_calendar()
    for theme in THEMES:
        write(f"stats-{theme}.svg", stats_svg(cal, theme))


if __name__ == "__main__":
    build_static()
    if "--static" not in sys.argv:
        build_stats()
