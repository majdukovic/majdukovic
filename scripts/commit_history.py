"""Draw a cumulative contributions chart from START onwards, as light and dark SVGs.

Reads GitHub's contribution calendar (needs GITHUB_TOKEN). Standard library only.
"""
import json
import os
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

LOGIN = "majdukovic"
START = date(2026, 1, 1)
OUT = Path(__file__).resolve().parent.parent / "assets"

W, H = 840, 380
LEFT, RIGHT, TOP, BOTTOM = 64, 72, 84, 44
THEMES = {
    "light": dict(bg="#ffffff", ink="#191919", muted="#666666", grid="#e7e7e7", line="#257de0"),
    "dark": dict(bg="#191919", ink="#efefef", muted="#9c9c9c", grid="#303030", line="#338ced"),
}
QUERY = """query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){
contributionsCollection(from:$from,to:$to){contributionCalendar{weeks{
contributionDays{date contributionCount}}}}}}"""


def fetch(token, today):
    """Daily counts from START to today. The API allows one year per request."""
    days = {}
    for year in range(START.year, today.year + 1):
        first, last = max(START, date(year, 1, 1)), min(today, date(year, 12, 31))
        body = json.dumps({"query": QUERY, "variables": {
            "login": LOGIN, "from": f"{first}T00:00:00Z", "to": f"{last}T23:59:59Z"}})
        request = urllib.request.Request(
            "https://api.github.com/graphql", body.encode(),
            {"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
        if data.get("errors"):
            sys.exit(f"GitHub API error: {data['errors']}")
        calendar = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
        for week in calendar["weeks"]:
            for day in week["contributionDays"]:
                when = date.fromisoformat(day["date"])
                if first <= when <= last:
                    days[when] = day["contributionCount"]
    return days


def cumulative(days, today):
    points, total, when = [], 0, START
    while when <= today:
        total += days.get(when, 0)
        points.append((when, total))
        when += timedelta(days=1)
    return points


def y_step(top):
    """Smallest round step that covers `top` in at most five gridlines."""
    size = 1
    while True:
        for factor in (1, 2, 5):
            if factor * size * 5 >= top:
                return factor * size
        size *= 10


def x_ticks(today):
    months = (today.year - START.year) * 12 + today.month
    every = next((n for n in (1, 2, 3, 6) if months / n <= 13), 12)
    for index in range(0, months, every):
        year, month = START.year + index // 12, index % 12 + 1
        when = date(year, month, 1)
        yield when, str(year) if month == 1 else when.strftime("%b")


def draw(points, theme):
    c, today, total = THEMES[theme], points[-1][0], points[-1][1]
    step = y_step(max(total, 5))
    ceiling = step * max(1, -(-total // step))
    span = max((today - START).days, 1)
    base = H - BOTTOM

    def x(when):
        return LEFT + (when - START).days / span * (W - LEFT - RIGHT)

    def y(value):
        return base - value / ceiling * (base - TOP)

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
        f'aria-label="{total:,} GitHub contributions by {LOGIN} since January {START.year}" '
        'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">',
        f'<rect width="{W}" height="{H}" rx="8" fill="{c["bg"]}"/>',
        f'<text x="24" y="36" font-size="18" font-weight="600" fill="{c["ink"]}">'
        f'GitHub contributions since January {START.year}</text>',
        f'<text x="24" y="58" font-size="13" fill="{c["muted"]}">Running total, public and private</text>',
    ]
    for value in range(0, ceiling + 1, step):
        out.append(f'<path d="M{LEFT} {y(value):.1f}H{W - RIGHT}" stroke="{c["grid"]}"/>')
        out.append(f'<text x="{LEFT - 10}" y="{y(value) + 4:.1f}" font-size="12" text-anchor="end" '
                   f'fill="{c["muted"]}">{value:,}</text>')
    for when, label in x_ticks(today):
        if x(when) <= W - RIGHT - 12:
            out.append(f'<text x="{x(when):.1f}" y="{base + 24}" font-size="12" text-anchor="middle" '
                       f'fill="{c["muted"]}">{label}</text>')
    line = "L".join(f"{x(when):.1f} {y(value):.1f}" for when, value in points)
    end_x, end_y = x(today), y(total)
    out += [
        f'<path d="M{line}L{end_x:.1f} {base}L{LEFT} {base}Z" fill="{c["line"]}" fill-opacity="0.1"/>',
        f'<path d="M{line}" fill="none" stroke="{c["line"]}" stroke-width="2" '
        'stroke-linejoin="round" stroke-linecap="round"/>',
        f'<circle cx="{end_x:.1f}" cy="{end_y:.1f}" r="5" fill="{c["line"]}" stroke="{c["bg"]}" stroke-width="2"/>',
        f'<text x="{end_x + 12:.1f}" y="{end_y + 5:.1f}" font-size="14" font-weight="600" '
        f'fill="{c["ink"]}">{total:,}</text>',
        "</svg>",
    ]
    return "\n".join(out) + "\n"


def main():
    token = os.environ.get("GITHUB_TOKEN") or sys.exit("GITHUB_TOKEN is not set")
    today = datetime.now(timezone.utc).date()
    points = cumulative(fetch(token, today), today)
    OUT.mkdir(exist_ok=True)
    for theme in THEMES:
        (OUT / f"commit-history-{theme}.svg").write_text(draw(points, theme), encoding="utf-8")
    print(f"{points[-1][1]:,} contributions from {START} to {today}")


if __name__ == "__main__":
    main()
