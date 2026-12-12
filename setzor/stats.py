"""Generate pixel-style GitHub stats SVG cards for the profile README."""

from __future__ import annotations

import json
import os
import urllib.request
from datetime import date, datetime, timedelta, timezone

ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")

BG = "150D2B"
TITLE = "FFD97D"
TEXT = "F4EEFA"
ACCENT = "C792EA"
ACCENT_SOFT = "7FD1E8"
MUTED = "9F8FB8"

CARD_WIDTH = 495
CARD_HEIGHT = 165
CARD_RADIUS = 18

FONT = "'Inter', 'Segoe UI Variable', 'Segoe UI', 'Helvetica Neue', Helvetica, Arial, sans-serif"

GRAPHQL_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100, orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalIssueContributions
      totalPullRequestContributions
      totalPullRequestReviewContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount weekday } }
      }
    }
    recentCommits: contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
    }
  }
}
"""


def fetch_stats(login: str, token: str) -> dict:
    """Fetch profile stats from the GitHub GraphQL API."""
    to = datetime.now(timezone.utc)
    variables = {
        "login": login,
        "from": (to - timedelta(days=7)).isoformat().replace("+00:00", "Z"),
        "to": to.isoformat().replace("+00:00", "Z"),
    }
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": variables}).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "setzor-profile-stats",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if "errors" in body:
        raise RuntimeError(body["errors"])
    return body["data"]["user"]


def contribution_days(user: dict) -> list[dict]:
    """Flatten the contribution calendar into a list of day entries."""
    calendar = user["contributionsCollection"]["contributionCalendar"]
    return [day for week in calendar["weeks"] for day in week["contributionDays"]]


def compute_streaks(days: list[dict]) -> tuple[int, int]:
    """Return (current streak, longest streak) from contribution day entries."""
    counts = {day["date"]: day["contributionCount"] for day in days}
    longest = 0
    run = 0
    for stamp in sorted(counts):
        run = run + 1 if counts[stamp] > 0 else 0
        longest = max(longest, run)
    current = 0
    cursor = date.fromisoformat(sorted(counts)[-1])
    if counts[cursor.isoformat()] == 0:
        cursor -= timedelta(days=1)
    while counts.get(cursor.isoformat(), 0) > 0:
        current += 1
        cursor -= timedelta(days=1)
    return current, longest


def aggregate_languages(user: dict, limit: int = 8) -> list[dict]:
    """Aggregate language byte sizes across the user's own non-fork repos."""
    totals: dict[str, dict] = {}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            entry = totals.setdefault(name, {"name": name, "size": 0, "color": edge["node"]["color"] or ACCENT})
            entry["size"] += edge["size"]
    ranked = sorted(totals.values(), key=lambda item: item["size"], reverse=True)[:limit]
    grand_total = sum(item["size"] for item in ranked) or 1
    for item in ranked:
        item["percent"] = round(item["size"] / grand_total * 100, 1)
    return ranked


def _card(width: int, height: int, title: str) -> list[str]:
    """Open a glassy card: plum gradient base, corner glow, frosted inner panel."""
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        "<defs>",
        '<linearGradient id="cardbg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#3A2566"/><stop offset="0.55" stop-color="#251748"/><stop offset="1" stop-color="#150D2B"/></linearGradient>',
        '<linearGradient id="sheen" x1="0" y1="0" x2="0.9" y2="1">'
        '<stop offset="0" stop-color="#FFFFFF" stop-opacity="0.16"/>'
        '<stop offset="0.45" stop-color="#FFFFFF" stop-opacity="0.03"/>'
        '<stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/></linearGradient>',
        '<radialGradient id="glow" cx="0.1" cy="0" r="1.2">'
        f'<stop offset="0" stop-color="#{ACCENT}" stop-opacity="0.35"/>'
        f'<stop offset="1" stop-color="#{ACCENT}" stop-opacity="0"/></radialGradient>',
        '<filter id="soft" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="16"/></filter>',
        "</defs>",
        f'<rect width="{width}" height="{height}" rx="{CARD_RADIUS}" fill="url(#cardbg)"/>',
        f'<ellipse cx="{width * 0.16}" cy="{-height * 0.2}" rx="{width * 0.55}" ry="{height * 0.75}" fill="#{ACCENT}" opacity="0.3" filter="url(#soft)"/>',
        f'<rect x="9" y="9" width="{width - 18}" height="{height - 18}" rx="{CARD_RADIUS - 6}" fill="url(#sheen)" stroke="#FFFFFF" stroke-opacity="0.16" stroke-width="1"/>',
        f'<text x="26" y="37" font-family="{FONT}" font-size="19" font-weight="700" letter-spacing="0.4" fill="#{TITLE}">{title}</text>',
        f'<rect x="26" y="46" width="36" height="3" rx="1.5" fill="#{ACCENT}" opacity="0.9"/>',
    ]
    return lines


def _text(x: int, y: int, content: str, fill: str, size: int = 14, bold: bool = False, anchor: str = "start") -> str:
    weight = ' font-weight="700"' if bold else ""
    end = ' text-anchor="end"' if anchor == "end" else ""
    return f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}"{weight}{end} fill="#{fill}">{content}</text>'


def _escape(value: object) -> str:
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render_stats_card(user: dict, width: int = CARD_WIDTH, height: int = CARD_HEIGHT) -> str:
    """Render the adventurer's log card: stars, commits, PRs, issues, reviews, contributions."""
    collection = user["contributionsCollection"]
    stars = sum(repo["stargazerCount"] for repo in user["repositories"]["nodes"])
    rows = [
        ("stars earned", stars),
        ("commits", collection["totalCommitContributions"]),
        ("pull requests", collection["totalPullRequestContributions"]),
        ("issues", collection["totalIssueContributions"]),
        ("reviews", collection["totalPullRequestReviewContributions"]),
        ("total contributions", collection["contributionCalendar"]["totalContributions"]),
    ]
    lines = _card(width, height, "adventurer's log")
    y = 66
    for label, value in rows:
        lines.append(f'<circle cx="30" cy="{y - 4}" r="3.5" fill="#{ACCENT}"/>')
        lines.append(_text(42, y, label, TEXT))
        lines.append(_text(width - 24, y, str(value), TITLE, bold=True, anchor="end"))
        y += 17
    lines.append("</svg>")
    return "\n".join(lines)


def render_streak_card(user: dict, width: int = CARD_WIDTH, height: int = CARD_HEIGHT) -> str:
    """Render the streak card: current streak, longest streak, total contributions."""
    days = contribution_days(user)
    current, longest = compute_streaks(days)
    total = user["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    columns = [
        ("current streak", current, TITLE),
        ("longest streak", longest, ACCENT),
        ("total contributions", total, ACCENT_SOFT),
    ]
    lines = _card(width, height, "streak log")
    slot = (width - 48) // 3
    for index, (label, value, color) in enumerate(columns):
        x = 24 + index * slot
        lines.append(f'<circle cx="{x + 3}" cy="70" r="3.5" fill="{color}" opacity="0.9"/>')
        lines.append(_text(x, 106, str(value), color, size=30, bold=True))
        lines.append(_text(x, 128, label, MUTED, size=12))
    lines.append("</svg>")
    return "\n".join(lines)


def render_langs_card(languages: list[dict], width: int = CARD_WIDTH, height: int = CARD_HEIGHT) -> str:
    """Render the top languages card with one full-width bar per language."""
    lines = _card(width, height, "top languages")
    bar_x = 150
    bar_max = width - bar_x - 80
    y = 62
    for item in languages:
        color = (item["color"] or ACCENT).lstrip("#")
        bar_width = max(2, int(bar_max * item["percent"] / 100))
        lines.append(_text(24, y, _escape(item["name"]), TEXT, size=11))
        lines.append(f'<rect x="{bar_x}" y="{y - 9}" width="{bar_max}" height="7" rx="3.5" fill="#FFFFFF" opacity="0.08"/>')
        lines.append(f'<rect x="{bar_x}" y="{y - 9}" width="{bar_width}" height="7" rx="3.5" fill="#{color}"/>')
        lines.append(_text(width - 24, y, f'{item["percent"]}%', MUTED, size=11, anchor="end"))
        y += 14
    lines.append("</svg>")
    return "\n".join(lines)


def otter_variant(active: bool) -> str:
    """Pick the otter image variant: smiling after a commit this week, plain otherwise."""
    return "otter-happy.svg" if active else "otter-bored.svg"


def write_otter(user: dict, assets_dir: str = ASSETS_DIR) -> str:
    """Copy the mood-appropriate stained-glass otter SVG into assets/otter.svg."""
    os.makedirs(assets_dir, exist_ok=True)
    active = user.get("recentCommits", {}).get("totalCommitContributions", 0) > 0
    src = os.path.join(assets_dir, otter_variant(active))
    dst = os.path.join(assets_dir, "otter.svg")
    with open(src, encoding="utf-8") as handle:
        data = handle.read()
    with open(dst, "w", encoding="utf-8") as handle:
        handle.write(data)
    return dst


def write_cards(user: dict, assets_dir: str = ASSETS_DIR) -> list[str]:
    """Render all cards and write them into the assets directory."""
    os.makedirs(assets_dir, exist_ok=True)
    cards = {
        "stats.svg": render_stats_card(user, CARD_WIDTH, CARD_HEIGHT),
        "streak.svg": render_streak_card(user, CARD_WIDTH, CARD_HEIGHT),
        "top-langs.svg": render_langs_card(aggregate_languages(user), CARD_WIDTH, CARD_HEIGHT),
    }
    paths = []
    for name, svg in cards.items():
        path = os.path.join(assets_dir, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(svg + "\n")
        paths.append(path)
    paths.append(write_otter(user, assets_dir))
    return paths


def load_user(login: str, token: str) -> dict:
    """Load stats from a cached JSON file when set, otherwise query the API."""
    cache = os.environ.get("SETZOR_STATS_FILE")
    if cache:
        with open(cache, encoding="utf-8") as handle:
            return json.load(handle)["data"]["user"]
    return fetch_stats(login, token)


def main() -> None:
    """Fetch stats for the profile owner and regenerate the SVG cards."""
    token = os.environ.get("GITHUB_TOKEN", "")
    login = os.environ.get("GITHUB_REPOSITORY", "").split("/")[0] or "setzor"
    user = load_user(login, token)
    paths = write_cards(user)
    for path in paths:
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
