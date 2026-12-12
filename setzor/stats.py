"""Generate Fields of Mistria-inspired retro parchment GitHub stats cards."""

from __future__ import annotations

import json
import os
import shutil
import urllib.request
from datetime import date, datetime, timedelta, timezone

ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")

# Fields of Mistria pastoral parchment palette
INK = "4A3327"
WOOD = "8C6249"
BEVEL = "C9AE8B"
PARCHMENT = "FAF2E1"
LINEN = "F2E4C9"
RULE = "DEC9A4"
TEXT_SUB = "6E5241"
MUTED = "8E705C"
SAGE = "5E8E64"
SAGE_LIGHT = "8EB889"
SKY = "5688AC"
GOLD = "C88A36"
GOLD_BRIGHT = "E6B45C"
ROSE = "B86B5E"

# Legacy-friendly alias used as fallback language color
ACCENT = SAGE

CARD_WIDTH = 420
CARD_HEIGHT = 224
WIDE_WIDTH = 856
WIDE_HEIGHT = 166
CARD_RADIUS = 9

SERIF = "Georgia, 'Palatino Linotype', 'Book Antiqua', serif"
MONO = "'JetBrains Mono', 'SFMono-Regular', ui-monospace, Menlo, Consolas, monospace"

# Warm muted palette for the 28-day seasonal meadow strip
SEASON_LEVELS = ("E9DEC7", "C5DDBB", "95BE8E", "68986C", "47704D")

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
    if not days:
        return 0, 0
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
            raw_color = edge["node"]["color"] or ACCENT
            entry = totals.setdefault(name, {"name": name, "size": 0, "color": raw_color.lstrip("#")})
            entry["size"] += edge["size"]
    ranked = sorted(totals.values(), key=lambda item: item["size"], reverse=True)[:limit]
    grand_total = sum(item["size"] for item in ranked) or 1
    for item in ranked:
        item["percent"] = round(item["size"] / grand_total * 100, 1)
    return ranked


def _escape(value: object) -> str:
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _hex(color: str) -> str:
    return f"#{color.lstrip('#')}"


def _card(width: int, height: int, title: str, subtitle: str, accent: str) -> list[str]:
    """Open a Fields of Mistria parchment & chestnut-wood framed RPG almanac card."""
    safe_title = _escape(title)
    safe_sub = _escape(subtitle)
    ac = _hex(accent)
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{safe_title}">',
        f'<rect x="4" y="5" width="{width - 6}" height="{height - 6}" rx="{CARD_RADIUS + 1}" fill="#{INK}" opacity="0.16"/>',
        f'<rect x="1.5" y="1.5" width="{width - 6}" height="{height - 7}" rx="{CARD_RADIUS}" fill="#{PARCHMENT}" stroke="#{INK}" stroke-width="2.5"/>',
        f'<rect x="6" y="6" width="{width - 15}" height="{height - 16}" rx="6" fill="none" stroke="#{BEVEL}" stroke-width="1.2"/>',
        f'<path d="M8 12 Q8 8 12 8 L{width - 15} 8 Q{width - 11} 8 {width - 11} 12 L{width - 11} 45 L8 45 Z" fill="#{LINEN}"/>',
        f'<line x1="8" y1="45" x2="{width - 11}" y2="45" stroke="#{RULE}" stroke-width="1.2"/>',
        # Corner pixel rivets
        f'<g shape-rendering="crispEdges" fill="{ac}">'
        f'<rect x="11" y="11" width="3" height="3"/>'
        f'<rect x="{width - 17}" y="11" width="3" height="3"/>'
        f'<rect x="11" y="{height - 18}" width="3" height="3"/>'
        f'<rect x="{width - 17}" y="{height - 18}" width="3" height="3"/>'
        "</g>",
        # Header pixel diamond emblem
        f'<g shape-rendering="crispEdges">'
        f'<rect x="22" y="21" width="4" height="4" fill="{ac}"/>'
        f'<rect x="19" y="24" width="10" height="4" fill="{ac}"/>'
        f'<rect x="22" y="27" width="4" height="4" fill="{ac}"/>'
        f'<rect x="22" y="24" width="4" height="4" fill="#{PARCHMENT}"/>'
        "</g>",
        f'<text x="36" y="31" font-family="{SERIF}" font-size="15.5" font-weight="700" fill="#{INK}">{safe_title}</text>',
        f'<text x="{width - 22}" y="30" font-family="{MONO}" font-size="10" text-anchor="end" fill="#{MUTED}">{safe_sub}</text>',
    ]


def _mono(
    x: float,
    y: float,
    content: str,
    fill: str,
    size: float = 12,
    bold: bool = False,
    anchor: str = "start",
) -> str:
    weight = ' font-weight="700"' if bold else ""
    align = f' text-anchor="{anchor}"' if anchor != "start" else ""
    return (
        f'<text x="{x}" y="{y}" font-family="{MONO}" font-size="{size}"{weight}{align} '
        f'fill="{_hex(fill)}">{_escape(content)}</text>'
    )


def render_stats_card(user: dict, width: int = CARD_WIDTH, height: int = CARD_HEIGHT) -> str:
    """Render the Field Log card: stars, commits, PRs, issues, reviews, total contributions."""
    collection = user["contributionsCollection"]
    stars = sum(repo["stargazerCount"] for repo in user["repositories"]["nodes"])
    rows = [
        ("stars earned", stars, GOLD),
        ("commits", collection["totalCommitContributions"], SAGE),
        ("pull requests", collection["totalPullRequestContributions"], SKY),
        ("issues", collection["totalIssueContributions"], ROSE),
        ("reviews", collection["totalPullRequestReviewContributions"], WOOD),
        ("total contributions", collection["contributionCalendar"]["totalContributions"], INK),
    ]
    lines = _card(width, height, "Field Log", "yearly ledger", GOLD_BRIGHT)
    y = 70
    for idx, (label, value, dot) in enumerate(rows):
        lines.append(
            f'<rect x="22" y="{y - 8}" width="6" height="6" fill="{_hex(dot)}" shape-rendering="crispEdges"/>'
        )
        lines.append(_mono(36, y, label, TEXT_SUB, size=12))
        lines.append(_mono(width - 24, y, f"{value:,}", INK, size=12.5, bold=True, anchor="end"))
        if idx < len(rows) - 1:
            lines.append(
                f'<line x1="22" y1="{y + 8}" x2="{width - 24}" y2="{y + 8}" '
                f'stroke="#{RULE}" stroke-width="1" stroke-dasharray="2 3"/>'
            )
        y += 24
    lines.append("</svg>")
    return "\n".join(lines)


def _season_color(count: int) -> str:
    if count <= 0:
        return SEASON_LEVELS[0]
    if count == 1:
        return SEASON_LEVELS[1]
    if count <= 3:
        return SEASON_LEVELS[2]
    if count <= 6:
        return SEASON_LEVELS[3]
    return SEASON_LEVELS[4]


def render_streak_card(user: dict, width: int = CARD_WIDTH, height: int = CARD_HEIGHT) -> str:
    """Render the Daily Rhythm card: streak tiles + 28-day seasonal meadow strip."""
    days = contribution_days(user)
    current, longest = compute_streaks(days)
    total = user["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    columns = [
        ("current", f"{current}d", GOLD),
        ("longest", f"{longest}d", SAGE),
        ("this year", f"{total:,}", SKY),
    ]
    lines = _card(width, height, "Daily Rhythm", "28-day season", SAGE)

    # Three recessed parchment tiles
    gap = 10
    pad_x = 20
    tile_w = (width - pad_x * 2 - gap * 2 - 4) // 3
    tile_y = 58
    tile_h = 84
    for idx, (label, value, color) in enumerate(columns):
        tx = pad_x + idx * (tile_w + gap)
        lines.append(
            f'<rect x="{tx}" y="{tile_y}" width="{tile_w}" height="{tile_h}" rx="6" '
            f'fill="#{LINEN}" stroke="#{BEVEL}" stroke-width="1.2"/>'
        )
        lines.append(
            f'<rect x="{tx + 10}" y="{tile_y + 10}" width="{tile_w - 20}" height="3" rx="1.5" fill="{_hex(color)}"/>'
        )
        lines.append(_mono(tx + tile_w / 2, tile_y + 50, value, color, size=24, bold=True, anchor="middle"))
        lines.append(_mono(tx + tile_w / 2, tile_y + 70, label, MUTED, size=10.5, anchor="middle"))

    # 28-day Mistria-season meadow activity strip
    recent = sorted(days, key=lambda d: d["date"])[-28:]
    if len(recent) < 28:
        recent = [{"date": "", "contributionCount": 0}] * (28 - len(recent)) + recent
    strip_y = 166
    lines.append(_mono(pad_x, strip_y - 6, "past 28 days", MUTED, size=10))
    active_recent = sum(1 for d in recent if d["contributionCount"] > 0)
    lines.append(_mono(width - 24, strip_y - 6, f"{active_recent}/28 active", TEXT_SUB, size=10, anchor="end"))

    cell = 11
    cell_gap = 2.4
    strip_w = int(28 * cell + 27 * cell_gap)
    start_x = (width - 4 - strip_w) / 2
    lines.append(
        f'<rect x="{start_x - 4:.1f}" y="{strip_y}" width="{strip_w + 8}" height="{cell + 8}" '
        f'rx="4" fill="#{LINEN}" stroke="#{BEVEL}" stroke-width="1"/>'
    )
    for i, day in enumerate(recent):
        cx = start_x + i * (cell + cell_gap)
        fill = _season_color(day["contributionCount"])
        lines.append(
            f'<rect x="{cx:.1f}" y="{strip_y + 4}" width="{cell}" height="{cell}" rx="2" '
            f'fill="#{fill}" stroke="#{INK}" stroke-opacity="0.18" stroke-width="0.7"/>'
        )

    lines.append("</svg>")
    return "\n".join(lines)


def render_langs_card(languages: list[dict], width: int = WIDE_WIDTH, height: int = WIDE_HEIGHT) -> str:
    """Render the Craft & Tools card with a stacked meadow bar and 2x4 retro legend."""
    lines = _card(width, height, "Craft & Tools", "languages by codebase", SKY)

    bar_x = 22
    bar_y = 60
    bar_w = width - 48
    bar_h = 16

    # Stacked segmented proportion bar inside a crisp chestnut pixel frame
    lines.append(
        f'<rect x="{bar_x - 1}" y="{bar_y - 1}" width="{bar_w + 2}" height="{bar_h + 2}" '
        f'rx="4" fill="#{LINEN}" stroke="#{INK}" stroke-width="1.6"/>'
    )
    if languages:
        clip_id = "langbar-clip"
        lines.insert(
            1,
            f'<defs><clipPath id="{clip_id}">'
            f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="3"/>'
            "</clipPath></defs>",
        )
        cursor = float(bar_x)
        total_pct = sum(item["percent"] for item in languages) or 100.0
        segs = []
        for idx, item in enumerate(languages):
            color = _hex(item["color"] or ACCENT)
            if idx == len(languages) - 1:
                seg_w = max(2.0, bar_x + bar_w - cursor)
            else:
                seg_w = max(3.0, bar_w * (item["percent"] / total_pct))
            segs.append(
                f'<rect x="{cursor:.1f}" y="{bar_y}" width="{seg_w:.1f}" height="{bar_h}" fill="{color}"/>'
            )
            cursor += seg_w
        lines.append(f'<g clip-path="url(#{clip_id})">{"".join(segs)}</g>')

    # 2-row x 4-column legend below bar (never clips, generous spacing)
    cols = 4
    col_gap = 24
    col_w = (bar_w - col_gap * (cols - 1)) / cols
    for idx, item in enumerate(languages[:8]):
        row = idx // cols
        col = idx % cols
        lx = bar_x + col * (col_w + col_gap)
        ly = 104 + row * 28
        color = _hex(item["color"] or ACCENT)
        lines.append(
            f'<rect x="{lx:.1f}" y="{ly - 9}" width="10" height="10" rx="2" '
            f'fill="{color}" stroke="#{INK}" stroke-width="1.1"/>'
        )
        lines.append(_mono(lx + 16, ly, item["name"], INK, size=11.5, bold=True))
        lines.append(_mono(lx + col_w, ly, f'{item["percent"]}%', MUTED, size=11, anchor="end"))

    if not languages:
        lines.append(_mono(width / 2, 114, "no language data yet", MUTED, size=12, anchor="middle"))

    lines.append("</svg>")
    return "\n".join(lines)


def otter_variant(active: bool) -> str:
    """Pick the pixel otter portrait: sunlit happy after a commit this week, quiet twilight otherwise."""
    return "otter-happy.png" if active else "otter-quiet.png"


def write_otter(user: dict, assets_dir: str = ASSETS_DIR) -> str:
    """Copy the mood-appropriate pixel-art otter portrait into assets/otter.png."""
    os.makedirs(assets_dir, exist_ok=True)
    active = user.get("recentCommits", {}).get("totalCommitContributions", 0) > 0
    src = os.path.join(assets_dir, otter_variant(active))
    dst = os.path.join(assets_dir, "otter.png")
    shutil.copyfile(src, dst)
    return dst


def write_cards(user: dict, assets_dir: str = ASSETS_DIR) -> list[str]:
    """Render all cards and write them into the assets directory."""
    os.makedirs(assets_dir, exist_ok=True)
    cards = {
        "stats.svg": render_stats_card(user, CARD_WIDTH, CARD_HEIGHT),
        "streak.svg": render_streak_card(user, CARD_WIDTH, CARD_HEIGHT),
        "top-langs.svg": render_langs_card(aggregate_languages(user), WIDE_WIDTH, WIDE_HEIGHT),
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
    """Fetch stats for the profile owner and regenerate the SVG cards and otter."""
    token = os.environ.get("GITHUB_TOKEN", "")
    login = os.environ.get("GITHUB_REPOSITORY", "").split("/")[0] or "setzor"
    user = load_user(login, token)
    paths = write_cards(user)
    for path in paths:
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
