"""Refresh public GitHub profile assets. Standard library only."""
import datetime as dt
import html
import json
import os
import re
import urllib.request
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "generated"
USER = "shivdhiksh"
PUBLIC_PROJECTS = {
    "spidy-ai", "medsafe", "medsafe-mobile", "sentinel-boot-tracker",
    "nexus-careeros", "portfolio", "gestura", "strands-agent-build-beyond-limits-2.0",
    "meridian_shivadhikshith_yashwanth", "react_shiva-dhikshith", "youtube---clone", "amazon",
}
API = "https://api.github.com"
BG, CYAN, BLUE, RED, WHITE = "#07101d", "#16ddff", "#2778ff", "#ff416c", "#d6f5ff"
COLORS = ["#132238", "#15455e", "#12768e", "#16b4d3", "#77f2ff"]


def request(path, payload=None):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-telemetry"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(API + path, headers=headers,
                                 data=json.dumps(payload).encode() if payload else None)
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)


def pages(path):
    out = []
    for page in range(1, 101):
        result = request(path + ("&" if "?" in path else "?") + f"per_page=100&page={page}")
        out.extend(result)
        if len(result) < 100:
            return out
    raise RuntimeError("Pagination limit exceeded")


def esc(value):
    return html.escape(str(value), quote=True)


def text(x, y, value, size=16, fill=WHITE, anchor="start"):
    return f'<text x="{x}" y="{y}" font-family="monospace" font-size="{size}" fill="{fill}" text-anchor="{anchor}">{esc(value)}</text>'


def svg(name, title, width, height, body):
    content = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">'
               f'<title>{esc(title)}</title><rect x="1" y="1" width="{width-2}" height="{height-2}" rx="14" fill="{BG}" stroke="#20536e"/>'
               + body + '</svg>\n')
    OUT.mkdir(exist_ok=True)
    (OUT / f"{name}.svg").write_text(content, encoding="utf-8")


def calendar():
    query = """query($name:String!){user(login:$name){contributionsCollection{
      contributionCalendar{totalContributions weeks{contributionDays{date contributionCount weekday}}}
    }}}"""
    response = request("/graphql", {"query": query, "variables": {"name": USER}})
    if response.get("errors"):
        raise RuntimeError("Contribution calendar query failed")
    return response["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def rect(x, y, w, h, color, radius=2):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{color}"/>'


def level(n, maximum):
    return 0 if n == 0 else min(4, 1 + int(4 * (n - 1) / max(1, maximum)))


def streak(days):
    current = best = 0
    for d in days:
        current = current + 1 if d["contributionCount"] else 0
        best = max(best, current)
    if days and not days[-1]["contributionCount"]:
        current = 0
        for d in reversed(days[:-1]):
            if not d["contributionCount"]:
                break
            current += 1
    return current, best


def render_overview(repos, cal, user, days):
    current, best = streak(days)
    items = [("PUBLIC PROJECTS", len(repos)), ("STARS", sum(r["stargazers_count"] for r in repos)),
             ("FOLLOWERS", user["followers"]), ("YEAR CONTRIBUTIONS", cal["totalContributions"]),
             ("CURRENT STREAK", f"{current} days"), ("LONGEST STREAK", f"{best} days")]
    body = text(24, 34, "PUBLIC GITHUB TELEMETRY", 21, CYAN)
    for i, (label, value) in enumerate(items):
        x, y = 24 + (i % 3) * 382, 54 + (i // 3) * 82
        body += rect(x, y, 366, 70, "#11243a", 8)
        body += text(x + 14, y + 23, label, 14, "#91b4cf") + text(x + 14, y + 54, value, 25, WHITE)
    body += text(24, 239, "Calendar window: trailing year · Selected public repositories only", 13, "#91b4cf")
    svg("overview", "Public GitHub telemetry", 1200, 254, body)


def render_languages(repos):
    counts = Counter()
    for r in repos:
        counts.update(request("/repos/" + r["full_name"] + "/languages"))
    top = counts.most_common(8)
    total = sum(counts.values())
    body = text(24, 35, "PUBLIC CODE LANGUAGE DISTRIBUTION", 21, CYAN)
    for i, (name, n) in enumerate(top):
        y = 66 + i * 29
        body += text(24, y + 14, name, 15)
        body += rect(240, y, 780, 17, "#132238")
        body += rect(240, y, round(780 * n / total, 2), 17, CYAN if i % 2 == 0 else BLUE)
        body += text(1170, y + 14, f"{n / total:.1%}", 15, WHITE, "end")
    body += text(24, 83 + len(top) * 29, "Share of code bytes, not coding time or proficiency.", 13, "#91b4cf")
    svg("languages", "Selected public repository language distribution", 1200, 100 + len(top) * 29, body)


def render_activity(weeks):
    values = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]
    maximum = max(values + [1])
    width = 1120 / max(1, len(values))
    body = text(24, 35, "WEEKLY CONTRIBUTION SIGNAL", 21, CYAN)
    for i, value in enumerate(values):
        h = 150 * value / maximum
        body += rect(round(40 + i * width, 2), round(210 - h, 2), round(width - 2, 2), round(h, 2), CYAN)
    body += text(40, 236, "Oldest") + text(1160, 236, "Latest", anchor="end")
    body += text(1160, 35, f"Peak: {maximum}/week", 15, WHITE, "end")
    svg("activity", "Weekly contribution activity", 1200, 252, body)


def render_arcade(weeks, name):
    maximum = max([d["contributionCount"] for w in weeks for d in w["contributionDays"]] + [1])
    positions = [(wi, d["weekday"], d["contributionCount"]) for wi, w in enumerate(weeks) for d in w["contributionDays"]]
    route = sorted(positions, key=lambda p: (p[0], p[1] if p[0] % 2 == 0 else -p[1]))
    body = text(24, 30, "CONTRIBUTION SNAKE" if name == "snake" else "CONTRIBUTION ARCADE", 20, CYAN)
    body += text(1170, 30, "CALENDAR REPLAY", 13, RED, "end")
    n = max(1, len(route))
    duration = 36
    points = [(52 + x * 20, 56 + y * 20) for x, y, _ in route]
    for i, ((x, y), (_, _, count)) in enumerate(zip(points, route)):
        color = COLORS[level(count, maximum)]
        t = (i + 1) / (n + 1)
        anim = f'<animate attributeName="fill" values="{color};#132238" keyTimes="0;{t:.6f}" calcMode="discrete" dur="{duration}s" repeatCount="indefinite"/>' if count else ""
        body += f'<rect x="{x-8}" y="{y-8}" width="16" height="16" rx="3" fill="{color}">{anim}</rect>'
    if points:
        path = "M" + " L".join(f"{x},{y}" for x,y in points)
        head = '<path d="M0 0L8 -5A9 9 0 1 0 8 5Z" fill="#fbd34d"/>' if name == "pacman" else '<rect x="-11" y="-7" width="22" height="14" rx="7" fill="#ff416c"/><circle cx="6" cy="-2" r="2" fill="#fff"/>'
        if name == "snake":
            for j in range(4, 0, -1):
                body += f'<g opacity="{1-j*.13}"><circle r="{8-j*.6}" fill="#ff416c"/><animateMotion path="{path}" dur="{duration}s" begin="{j*.12}s" repeatCount="indefinite"/></g>'
        body += '<g>' + head + f'<animateMotion path="{path}" dur="{duration}s" repeatCount="indefinite" rotate="auto"/></g>' 
    body += text(24, 211, "Actual GitHub calendar cells · Animation loops", 14, "#91b4cf")
    svg(name, name + " animated calendar", 1200, 226, body)


def render_isometric(weeks):
    maxn = max([d["contributionCount"] for w in weeks for d in w["contributionDays"]] + [1])
    body = text(24, 33, "ISOMETRIC CONTRIBUTION TERRAIN", 21, CYAN)
    for wi, week in enumerate(weeks):
        for d in sorted(week["contributionDays"], key=lambda d: -d["weekday"]):
            x, y = 90 + wi * 20 - d["weekday"] * 8, 134 + d["weekday"] * 13 + wi * 1.5
            n = d["contributionCount"]
            h = min(65, 4 + 61 * n / maxn) if n else 2
            top = y - h
            c = COLORS[level(n, maxn)]
            body += f'<path d="M{x},{top}l16,-5 8,9 -16,5Z" fill="{c}"><title>{esc(d["date"])}: {n}</title></path>'
            body += f'<path d="M{x},{top}l8,9 0,{h} -8,-9Z" fill="#123a58"/><path d="M{x+8},{top+9}l16,-5 0,{h} -16,5Z" fill="#0d526e"/>'
    body += text(24, 333, "Height and color represent daily contributions", 14, "#91b4cf")
    svg("isometric", "Isometric contribution calendar", 1200, 350, body)


def markdown_cell(s):
    return str(s or "").replace("|", "\\|").replace("\n", " ").replace("\r", " ").replace("<", "&lt;").replace(">", "&gt;")


def update_readme(repos, events):
    rows = ["| Date (UTC) | Public event | Repository |", "| --- | --- | --- |"]
    eligible = {r["full_name"] for r in repos}
    for event in events:
        name = event["repo"]["name"]
        if name not in eligible or not event.get("public") or len(rows) >= 9:
            continue
        kind = re.sub(r"Event$", "", event["type"])
        label = re.sub(r"(?<!^)(?=[A-Z])", " ", kind)
        rows.append(f'| {event["created_at"][:10]} | {markdown_cell(label)} | [{name.split("/")[-1]}](https://github.com/{name}) |')
    if len(rows) == 2:
        rows.append("| — | No recent eligible public events | — |")
    projects = ["| Project | Language | Last updated (UTC) |", "| --- | --- | --- |"]
    for r in sorted(repos, key=lambda r: r["pushed_at"] or "", reverse=True)[:8]:
        projects.append(f'| [{r["name"]}]({r["html_url"]}) | {markdown_cell(r["language"] or "—")} | {(r["pushed_at"] or "—")[:10]} |')
    path = ROOT / "README.md"
    data = path.read_text(encoding="utf-8")
    for marker, lines in [("ACTIVITY", rows), ("PROJECTS", projects)]:
        pattern = f"<!-- {marker}:START -->.*?<!-- {marker}:END -->"
        replacement = f"<!-- {marker}:START -->\n" + "\n".join(lines) + f"\n<!-- {marker}:END -->"
        data, count = re.subn(pattern, lambda _: replacement, data, flags=re.S)
        if count != 1:
            raise RuntimeError(f"Invalid README marker: {marker}")
    path.write_text(data, encoding="utf-8")


def main():
    repos = [r for r in pages(f"/users/{USER}/repos?type=owner") if not r["private"] and r["name"].lower() in PUBLIC_PROJECTS]
    user = request(f"/users/{USER}")
    events = request(f"/users/{USER}/events/public?per_page=100")
    cal = calendar()
    weeks = cal["weeks"]
    days = sorted([d for w in weeks for d in w["contributionDays"]], key=lambda d: d["date"])
    render_overview(repos, cal, user, days)
    render_languages(repos)
    render_activity(weeks)
    render_isometric(weeks)
    render_arcade(weeks, "snake")
    render_arcade(weeks, "pacman")
    update_readme(repos, events)


if __name__ == "__main__":
    main()
