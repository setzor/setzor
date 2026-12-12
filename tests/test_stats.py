import os
import re
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from setzor import stats


def _day(offset, count):
    from datetime import date, timedelta

    return {"date": (date(2026, 12, 3) - timedelta(days=offset)).isoformat(), "contributionCount": count}


def test_compute_streaks_counts_back_from_latest_day():
    days = [_day(0, 5), _day(1, 3), _day(2, 0), _day(3, 2), _day(4, 1), _day(5, 0), _day(6, 4), _day(7, 1), _day(8, 1)]
    current, longest = stats.compute_streaks(days)
    assert current == 2
    assert longest == 3


def test_compute_streaks_allows_empty_today():
    days = [_day(0, 0), _day(1, 2), _day(2, 2)]
    current, longest = stats.compute_streaks(days)
    assert current == 2
    assert longest == 2


def test_aggregate_languages_ranks_and_percents():
    user = {
        "repositories": {
            "nodes": [
                {"languages": {"edges": [{"size": 60, "node": {"name": "Python", "color": "#3572A5"}}, {"size": 40, "node": {"name": "Rust", "color": None}}]}},
                {"languages": {"edges": [{"size": 40, "node": {"name": "Python", "color": "#3572A5"}}]}},
            ]
        }
    }
    ranked = stats.aggregate_languages(user)
    assert ranked[0]["name"] == "Python"
    assert ranked[0]["size"] == 100
    assert ranked[0]["percent"] == 71.4
    assert ranked[1]["name"] == "Rust"
    assert ranked[1]["percent"] == 28.6
    assert ranked[1]["color"] == stats.ACCENT


def test_render_cards_produce_parchment_themed_svg():
    user = {
        "followers": {"totalCount": 10},
        "repositories": {
            "nodes": [
                {
                    "stargazerCount": 6,
                    "languages": {
                        "edges": [
                            {"size": 70, "node": {"name": "Python", "color": "#3572A5"}},
                            {"size": 30, "node": {"name": "Rust", "color": "#dea584"}},
                        ]
                    },
                }
            ]
        },
        "contributionsCollection": {
            "totalCommitContributions": 468,
            "totalIssueContributions": 83,
            "totalPullRequestContributions": 179,
            "totalPullRequestReviewContributions": 9,
            "contributionCalendar": {
                "totalContributions": 748,
                "weeks": [{"contributionDays": [_day(i, i % 4) for i in range(28)]}],
            },
        },
    }
    stats_svg = stats.render_stats_card(user)
    streak_svg = stats.render_streak_card(user)
    langs_svg = stats.render_langs_card(stats.aggregate_languages(user))
    for svg in (stats_svg, streak_svg, langs_svg):
        assert svg.startswith("<svg")
        assert svg.endswith("</svg>")
        assert f'fill="#{stats.PARCHMENT}"' in svg
        assert f'stroke="#{stats.INK}"' in svg
        # Catch unprefixed 6-hex fills like fill="FFD97D"
        assert not re.search(r'fill="[0-9A-Fa-f]{6}"', svg)
    assert "Field Log" in stats_svg
    assert "748" in stats_svg
    assert "Daily Rhythm" in streak_svg
    assert "past 28 days" in streak_svg
    assert "Craft &amp; Tools" in langs_svg
    assert "Python" in langs_svg


def test_otter_variant_matches_commit_activity():
    assert stats.otter_variant(True) == "otter-happy.png"
    assert stats.otter_variant(False) == "otter-quiet.png"


def test_write_otter_copies_the_active_variant(tmp_path):
    import shutil

    for name in ("otter-happy.png", "otter-quiet.png"):
        shutil.copyfile(os.path.join(stats.ASSETS_DIR, name), tmp_path / name)
    user = {"recentCommits": {"totalCommitContributions": 5}}
    out = stats.write_otter(user, str(tmp_path))
    with open(out, "rb") as handle:
        assert handle.read() == (tmp_path / "otter-happy.png").read_bytes()
    user = {"recentCommits": {"totalCommitContributions": 0}}
    out = stats.write_otter(user, str(tmp_path))
    with open(out, "rb") as handle:
        assert handle.read() == (tmp_path / "otter-quiet.png").read_bytes()


def test_side_by_side_and_wide_card_dimensions():
    user = {
        "followers": {"totalCount": 1},
        "repositories": {"nodes": [{"stargazerCount": 1, "languages": {"edges": []}}]},
        "contributionsCollection": {
            "totalCommitContributions": 1,
            "totalIssueContributions": 1,
            "totalPullRequestContributions": 1,
            "totalPullRequestReviewContributions": 1,
            "contributionCalendar": {
                "totalContributions": 1,
                "weeks": [{"contributionDays": [_day(0, 1)]}],
            },
        },
    }
    stats_svg = stats.render_stats_card(user)
    streak_svg = stats.render_streak_card(user)
    langs_svg = stats.render_langs_card(stats.aggregate_languages(user))
    for svg in (stats_svg, streak_svg):
        assert f'width="{stats.CARD_WIDTH}" height="{stats.CARD_HEIGHT}"' in svg
    assert f'width="{stats.WIDE_WIDTH}" height="{stats.WIDE_HEIGHT}"' in langs_svg
