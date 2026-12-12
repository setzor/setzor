"""Generate pixel-style GitHub stats SVG cards for the profile README."""

from __future__ import annotations

import json
import os
import urllib.request
from datetime import date, datetime, timedelta, timezone

ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")

BG = "1B1630"
TITLE = "FFD97D"
TEXT = "F2E9D8"
ACCENT = "FF9F68"
MUTED = "9F8AA8"

CARD_WIDTH = 495
CARD_HEIGHT = 165
CARD_RADIUS = 16

FONT = "'Segoe UI', Helvetica, Arial, sans-serif"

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
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        '<defs><linearGradient id="cardbg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="#2A1E4A"/><stop offset="1" stop-color="#171130"/></linearGradient></defs>',
        f'<rect width="{width}" height="{height}" rx="{CARD_RADIUS}" fill="url(#cardbg)" stroke="#{ACCENT}" stroke-opacity="0.35" stroke-width="1.5"/>',
        f'<text x="24" y="36" font-family="{FONT}" font-size="19" font-weight="700" fill="#{TITLE}">{title}</text>',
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
    y = 62
    for label, value in rows:
        lines.append(f'<rect x="24" y="{y - 10}" width="8" height="8" rx="4" fill="#{ACCENT}"/>')
        lines.append(_text(42, y, label, TEXT))
        lines.append(_text(width - 24, y, str(value), ACCENT, bold=True, anchor="end"))
        y += 18
    lines.append("</svg>")
    return "\n".join(lines)


def render_streak_card(user: dict, width: int = CARD_WIDTH, height: int = CARD_HEIGHT) -> str:
    """Render the streak card: current streak, longest streak, total contributions."""
    days = contribution_days(user)
    current, longest = compute_streaks(days)
    total = user["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    columns = [
        ("current streak", current, ACCENT),
        ("longest streak", longest, TITLE),
        ("total contributions", total, TEXT),
    ]
    lines = _card(width, height, "streak log")
    slot = (width - 48) // 3
    for index, (label, value, color) in enumerate(columns):
        x = 24 + index * slot
        lines.append(_text(x, 92, str(value), color, size=30, bold=True))
        lines.append(_text(x, 118, label, MUTED, size=12))
    lines.append("</svg>")
    return "\n".join(lines)


def render_langs_card(languages: list[dict], width: int = CARD_WIDTH, height: int = CARD_HEIGHT) -> str:
    """Render the top languages card with one full-width bar per language."""
    lines = _card(width, height, "top languages")
    bar_x = 150
    bar_max = width - bar_x - 80
    y = 56
    for item in languages:
        color = (item["color"] or ACCENT).lstrip("#")
        bar_width = max(2, int(bar_max * item["percent"] / 100))
        lines.append(_text(24, y, _escape(item["name"]), TEXT, size=11))
        lines.append(f'<rect x="{bar_x}" y="{y - 8}" width="{bar_width}" height="7" rx="3" fill="#{color}"/>')
        lines.append(_text(width - 24, y, f'{item["percent"]}%', MUTED, size=11, anchor="end"))
        y += 14
    lines.append("</svg>")
    return "\n".join(lines)


def otter_variant(active: bool) -> str:
    """Pick the otter image variant: smiling after a commit this week, plain otherwise."""
    return "otter-happy.png" if active else "otter-bored.png"


def write_otter(user: dict, assets_dir: str = ASSETS_DIR) -> str:
    """Copy the mood-appropriate otter PNG into assets/otter.png."""
    os.makedirs(assets_dir, exist_ok=True)
    active = user.get("recentCommits", {}).get("totalCommitContributions", 0) > 0
    src = os.path.join(assets_dir, otter_variant(active))
    dst = os.path.join(assets_dir, "otter.png")
    with open(src, "rb") as handle:
        data = handle.read()
    with open(dst, "wb") as handle:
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
