"""Generate a navy-themed contribution graph (last 30 days) as an SVG."""
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

USERNAME = os.environ.get("USERNAME", "amr3a")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUTPUT = "profile-summary-card-output/contribution-graph.svg"
DAYS = 30

BG, BORDER = "#0A192F", "#1D4ED8"
LINE, POINT, AREA = "#3B82F6", "#DBEAFE", "#1D4ED8"
TITLE, TEXT, GRID = "#60A5FA", "#93C5FD", "#1E3A8A"

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def fetch_counts():
    now = datetime.now(timezone.utc)
    start = (now - timedelta(days=DAYS - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    payload = json.dumps({
        "query": QUERY,
        "variables": {
            "login": USERNAME,
            "from": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "to": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
    }).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    if "errors" in data or not data.get("data", {}).get("user"):
        print("GraphQL error:", data, file=sys.stderr)
        sys.exit(1)
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    counts = {}
    for week in weeks:
        for day in week["contributionDays"]:
            counts[day["date"]] = day["contributionCount"]
    first = start.date()
    days = []
    for i in range(DAYS):
        d = first + timedelta(days=i)
        days.append((d, counts.get(d.isoformat(), 0)))
    return days


def render(days):
    W, H = 900, 320
    left, right, top, bottom = 70, 30, 70, 60
    pw, ph = W - left - right, H - top - bottom
    values = [c for _, c in days]
    ymax = max(4, max(values))
    step = max(1, -(-ymax // 4))
    ymax = step * 4

    def x(i):
        return left + pw * i / (len(days) - 1)

    def y(v):
        return top + ph - ph * v / ymax

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'font-family="Segoe UI, Ubuntu, Helvetica, Arial, sans-serif">',
        f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="6" fill="{BG}" stroke="{BORDER}"/>',
        f'<text x="{W / 2}" y="34" text-anchor="middle" font-size="18" font-weight="600" fill="{TITLE}">'
        f'Contribution Graph</text>',
        f'<text x="{W / 2}" y="54" text-anchor="middle" font-size="12" fill="{TEXT}">'
        f'Last {DAYS} days</text>',
    ]
    for k in range(5):
        v = k * step
        yy = y(v)
        parts.append(f'<line x1="{left}" y1="{yy:.1f}" x2="{W - right}" y2="{yy:.1f}" stroke="{GRID}" stroke-width="1"/>')
        parts.append(f'<text x="{left - 10}" y="{yy + 4:.1f}" text-anchor="end" font-size="11" fill="{TEXT}">{v}</text>')

    pts = [(x(i), y(v)) for i, (_, v) in enumerate(days)]
    line = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
    area = f"{pts[0][0]:.1f},{y(0):.1f} {line} {pts[-1][0]:.1f},{y(0):.1f}"
    parts.append(f'<polygon points="{area}" fill="{AREA}" fill-opacity="0.25"/>')
    parts.append(f'<polyline points="{line}" fill="none" stroke="{LINE}" stroke-width="2.5" stroke-linejoin="round"/>')
    for (px, py), (d, v) in zip(pts, days):
        parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.5" fill="{POINT}" stroke="{LINE}" stroke-width="1.5">'
                     f'<title>{d.isoformat()}: {v}</title></circle>')
    for i, (d, _) in enumerate(days):
        if i % 2 == 0 or i == len(days) - 1:
            parts.append(f'<text x="{x(i):.1f}" y="{H - bottom + 20}" text-anchor="middle" font-size="10" fill="{TEXT}">{d.day}</text>')
    parts.append(f'<text x="{left + pw / 2}" y="{H - 14}" text-anchor="middle" font-size="12" fill="{TEXT}">Day of month</text>')
    parts.append(f'<text transform="translate(18 {top + ph / 2}) rotate(-90)" text-anchor="middle" font-size="12" fill="{TEXT}">Contributions</text>')
    parts.append("</svg>")
    return "\n".join(parts)


if __name__ == "__main__":
    days = fetch_counts()
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8") as f:
        f.write(render(days))
    print(f"Wrote {OUTPUT}")
