#!/usr/bin/env python3
"""Build the Ravens dashboard's objective weekly snapshot.

The script uses free, keyless nflverse schedule, play-by-play and Next Gen Stats
releases plus ESPN's Total QBR, win-rate pages, SumerSports' public receiver table
and Filmstudy's written OL scoring.
It keeps prior weekly snapshots in the
generated JSON so the Jekyll dashboard can show real week-over-week movement.
Availability and editorial assessments stay in _data/ravens_dashboard.yml so
dated official club reports can be reviewed before health context is published.

Usage:
  python scripts/update_ravens_dashboard.py
  python scripts/update_ravens_dashboard.py --as-of 2026-09-03

Requires pandas and pyarrow. A failed download leaves the existing JSON intact.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pandas as pd
import efficiency_model as efficiency
import special_teams
from ravens_receiving import SOURCE_URL as SUMER_RECEIVERS_URL, refresh_yprr
from efficiency_dashboard import (
    SOURCE as EFFICIENCY_SOURCE, apply_model, calibration,
    preserve_published_history, sidebar_payload,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "_data" / "ravens_dashboard_stats.json"
EFFICIENCY_OUTPUT = ROOT / "_data" / "dual_eights_efficiency.json"
TEAM = "BAL"
SCHEDULE_URL = "https://github.com/nflverse/nflverse-data/releases/download/schedules/games.csv"
PBP_URL = "https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{season}.parquet"
PBP_DOCS_URL = "https://nflreadr.nflverse.com/articles/nflverse_data_schedule.html"
NGS_URL = "https://github.com/nflverse/nflverse-data/releases/download/nextgen_stats/ngs_{stat_type}.parquet"
NGS_DOCS_URL = "https://nflreadr.nflverse.com/reference/load_nextgen_stats.html"
ESPN_QBR_API_URL = "https://site.web.api.espn.com/apis/fitt/v3/sports/football/nfl/qbr"
ESPN_QBR_PAGE_URL = "https://www.espn.com/nfl/qbr/_/season/{season}/seasontype/2"
ESPN_WIN_RATE_PAGE_URL = "https://www.espn.com/nfl/story/_/id/49742016/2026-win-rates-team-player-rankings-pass-rush-run-stop-blocking"
LAMAR_ESPN_ID = "3916387"
FILMSTUDY_API_URL = "https://www.filmstudybaltimore.com/wp-json/wp/v2/posts"
FILMSTUDY_URL = "https://www.filmstudybaltimore.com/"
OL_NAMES = {
    "Stanley": "Ronnie Stanley", "Simpson": "John Simpson", "Gwyn": "Jovaughn Gwyn",
    "Ioane": "Vega Ioane", "Rosengarten": "Roger Rosengarten", "Vinson": "Carson Vinson",
    "Vorhees": "Andrew Vorhees", "Pocic": "Ethan Pocic", "Jones": "Emery Jones Jr.",
    "Hergel": "Kyle Hergel", "James": "Andre James", "Pinter": "Danny Pinter",
    "Jurgens": "Cam Jurgens", "Edoga": "Chuma Edoga",
}
FILMSTUDY_GRADE_POINTS = {
    "A+": 4.33, "A": 4.00, "A-": 3.67, "B+": 3.33, "B": 3.00, "B-": 2.67,
    "C+": 2.33, "C": 2.00, "C-": 1.67, "D+": 1.33, "D": 1.00, "D-": 0.67,
    "F": 0.00,
}
FILMSTUDY_GRADE_SCALE = tuple(FILMSTUDY_GRADE_POINTS.items())


def filmstudy_letter_grade(points):
    """Round a weighted published Filmstudy grade to the nearest letter band."""
    return min(FILMSTUDY_GRADE_SCALE, key=lambda item: abs(item[1] - points))[0]


def filmstudy_report_rows(content, scoring_label="Scoring"):
    """Extract explicit points/snaps, never infer scoring from narrative blocks."""
    paragraphs = re.findall(r"<p\b[^>]*>(.*?)</p>", content, re.I | re.S)
    player = None
    rows = []
    for paragraph in paragraphs:
        text = html.unescape(re.sub(r"<[^>]+>", " ", paragraph))
        text = re.sub(r"\s+", " ", text).strip()
        heading = re.match(r"([A-Z][A-Za-z'-]+)(?:,\s*[A-Z]\.)?\s*:\s", text)
        if heading and not text.startswith("Scoring"):
            player = heading.group(1)
        if not re.match(rf"{re.escape(scoring_label)}(?:\s*\([^)]*\))?:", text):
            continue
        score = re.search(r":\s*(\d+) plays,.*?(-?\d+(?:\.\d+)?) points", text)
        if not score or not player:
            # Retrospective notes sometimes give DNP or an ungraded sub-20-snap
            # appearance without points. Neither is an invented game grade.
            if scoring_label != "Scoring" and (
                text.endswith(": DNP") or
                re.search(r":\s*(\d+) plays", text) and
                int(re.search(r":\s*(\d+) plays", text)[1]) < 20
            ):
                continue
            raise ValueError("Filmstudy scoring paragraph has no player, snaps or points")
        snaps, points = int(score[1]), float(score[2])
        if snaps <= 0 or not -snaps <= points <= snaps:
            raise ValueError("Filmstudy scoring is outside expected points-per-snap bounds")
        grade = re.search(r"(?:That(?:[’'\ufffd]s| is))\s+(?:an?\s+)?([ABCDF][+-]?)(?=\s|\.)", text)
        rows.append({"player": OL_NAMES.get(player, player), "snaps": snaps,
                     "points": points, "grade": grade[1] if grade else None})
    if len(rows) < 5 or len({row["player"] for row in rows}) != len(rows):
        raise ValueError("Filmstudy report must score at least five distinct linemen")
    return rows


def aggregate_filmstudy(posts, season, current_week, as_of, opponent_weeks=None, played_weeks=None):
    """Rank Ravens linemen by their snap-weighted Filmstudy letter grades."""
    reports_by_week = {}
    retrospective_reports = []
    for post in posts:
        match = re.fullmatch(rf"offensiveline-notes-{season}-w(\d+)", post.get("slug", ""))
        if not match or not 1 <= int(match[1]) <= current_week:
            continue
        if date.fromisoformat(post["date"][:10]) > as_of:
            continue
        week = int(match[1])
        content = post["content"]["rendered"]
        reports_by_week[week] = {"week": week, "url": post["link"],
                                 "published": post["date"][:10],
                                 "rows": filmstudy_report_rows(content)}
        for opponent in set(re.findall(r"Scoring vs ([A-Za-z]+)", content)):
            candidates = [number for number in (opponent_weeks or {}).get(opponent, []) if number < week]
            if len(candidates) != 1:
                raise ValueError(f"Filmstudy retrospective opponent has no unique prior game: {opponent}")
            retrospective_reports.append({"week": candidates[0], "url": post["link"],
                                           "published": post["date"][:10],
                                           "rows": filmstudy_report_rows(content, f"Scoring vs {opponent}")})
    # A standalone report takes precedence if it is later published for a week
    # initially covered inside another report.
    for report in retrospective_reports:
        reports_by_week.setdefault(report["week"], report)
    reports = list(reports_by_week.values())
    reports.sort(key=lambda report: report["week"])
    weeks = [report["week"] for report in reports]
    # A bye has no report. Require every played game through the last published report.
    expected = range(1, current_week + 1) if played_weeks is None else played_weeks
    if not weeks or weeks != sorted(week for week in expected if week <= weeks[-1]):
        raise ValueError("Filmstudy season aggregation requires reports for every played game")
    players = {}
    for report in reports:
        for row in report["rows"]:
            if row["grade"] is not None and row["grade"] not in FILMSTUDY_GRADE_POINTS:
                raise ValueError("Filmstudy scored player has no recognizable adjusted letter grade")
            total = players.setdefault(row["player"], {"player": row["player"], "scored_snaps": 0, "graded_snaps": 0,
                                                       "weighted_grade_points": 0, "weeks": []})
            total["scored_snaps"] += row["snaps"]
            if row["grade"] is not None:
                total["graded_snaps"] += row["snaps"]
                total["weighted_grade_points"] += row["snaps"] * FILMSTUDY_GRADE_POINTS[row["grade"]]
            total["weeks"].append(report["week"])
            total["latest_week"] = report["week"]
            total["latest_grade"] = row["grade"]
            total["latest_url"] = report["url"]
    qualified = [row for row in players.values() if row["graded_snaps"] >= 20]
    qualified.sort(key=lambda row: (-row["weighted_grade_points"] / row["graded_snaps"], row["player"]))
    for row in qualified:
        row["grade_average"] = row["weighted_grade_points"] / row["graded_snaps"]
    for row in qualified:
        row["rank"] = 1 + sum(other["grade_average"] > row["grade_average"] for other in qualified)
        row["aggregate_grade"] = filmstudy_letter_grade(row["grade_average"])
    for row in qualified:
        del row["weighted_grade_points"]
        del row["grade_average"]
    latest = reports[-1]
    return {
        "source_label": "Filmstudy · Ken McKusick", "source_url": latest["url"],
        "season": season, "week": latest["week"], "published": latest["published"],
        "period_label": f"Written reports through Week {latest['week']}",
        "methodology": "Dual Eights aggregation: each published Filmstudy adjusted game letter "
                       "grade is converted to a standard grade-point scale, weighted by the player's "
                       "scored snaps, then rounded to the nearest letter grade. Ranks compare Ravens "
                       "linemen only, with at least 20 graded snaps. Only explicitly published grades "
                       "count; missing appearances are not estimated.",
        "players": qualified,
        "unranked_players": [{"player": row["player"], "snaps": row["scored_snaps"]}
                             for row in players.values() if row["graded_snaps"] < 20],
        "reports": [{key: report[key] for key in ("week", "url", "published")} for report in reports],
    }


def fetch_filmstudy(season, current_week, as_of, ravens_games=None):
    query = urlencode({"search": "Scoring", "per_page": 100, "orderby": "date", "order": "desc",
                       "after": f"{season}-01-01T00:00:00", "_fields": "slug,date,link,content"})
    request = Request(f"{FILMSTUDY_API_URL}?{query}", headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=30) as response:
        posts = json.load(response)
    opponent_weeks = {}
    if ravens_games is None:
        games = completed_games(pd.read_csv(SCHEDULE_URL), season, as_of)
        ravens_games = games[(games["home_team"] == TEAM) | (games["away_team"] == TEAM)]
    for _, game in ravens_games.iterrows():
        opponent = game["away_team"] if game["home_team"] == TEAM else game["home_team"]
        opponent_weeks.setdefault(TEAM_NAMES[opponent].split()[-1], []).append(int(game["week"]))
    return aggregate_filmstudy(posts, season, current_week, as_of, opponent_weeks, ravens_games["week"].astype(int))


def refresh_filmstudy(existing, season, current_week, as_of, ravens_games=None):
    stored = existing.get("offensive_line_filmstudy")
    if stored and stored.get("season") != season:
        stored = None
    try:
        fresh = fetch_filmstudy(season, current_week, as_of, ravens_games)
        if stored and fresh["week"] < stored["week"]:
            raise ValueError("Filmstudy feed regressed to an older reporting week")
        return fresh
    except Exception as error:
        print(f"Filmstudy unavailable; keeping the last good report: {error}", file=sys.stderr)
        return stored

PBP_COLUMNS = [
    "game_id",
    "season_type",
    "week",
    "posteam",
    "defteam",
    "play_type",
    "pass_attempt",
    "epa",
    "cpoe",
    "success",
    "yards_gained",
    "interception",
    "fumble_lost",
    "fumbled_1_team",
    "yardline_100",
    "fixed_drive",
    "touchdown",
    "td_team",
    "qb_kneel",
    "qb_spike",
    "two_point_attempt",
    "play_deleted",
    "aborted_play",
    "sack",
]
PBP_COLUMNS = list(dict.fromkeys(PBP_COLUMNS + efficiency.EXTRA_COLUMNS + special_teams.EXTRA_COLUMNS))

TEAM_NAMES = {
    "ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons", "BAL": "Baltimore Ravens",
    "BUF": "Buffalo Bills", "CAR": "Carolina Panthers", "CHI": "Chicago Bears",
    "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns", "DAL": "Dallas Cowboys",
    "DEN": "Denver Broncos", "DET": "Detroit Lions", "GB": "Green Bay Packers",
    "HOU": "Houston Texans", "IND": "Indianapolis Colts", "JAX": "Jacksonville Jaguars",
    "KC": "Kansas City Chiefs", "LA": "Los Angeles Rams", "LAC": "Los Angeles Chargers",
    "LV": "Las Vegas Raiders", "MIA": "Miami Dolphins", "MIN": "Minnesota Vikings",
    "NE": "New England Patriots", "NO": "New Orleans Saints", "NYG": "New York Giants",
    "NYJ": "New York Jets", "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers",
    "SEA": "Seattle Seahawks", "SF": "San Francisco 49ers", "TB": "Tampa Bay Buccaneers",
    "TEN": "Tennessee Titans", "WAS": "Washington Commanders",
}

TEAM_SHORT_NAMES = {
    "ARI": "Cardinals", "ATL": "Falcons", "BAL": "Ravens", "BUF": "Bills",
    "CAR": "Panthers", "CHI": "Bears", "CIN": "Bengals", "CLE": "Browns",
    "DAL": "Cowboys", "DEN": "Broncos", "DET": "Lions", "GB": "Packers",
    "HOU": "Texans", "IND": "Colts", "JAX": "Jaguars", "KC": "Chiefs",
    "LA": "Rams", "LAC": "Chargers", "LV": "Raiders", "MIA": "Dolphins",
    "MIN": "Vikings", "NE": "Patriots", "NO": "Saints", "NYG": "Giants",
    "NYJ": "Jets", "PHI": "Eagles", "PIT": "Steelers", "SEA": "Seahawks",
    "SF": "49ers", "TB": "Buccaneers", "TEN": "Titans", "WAS": "Commanders",
}

METRICS = {
    "overall_efficiency": {"direction": "higher", "source": "Dual Eights index from nflverse play-by-play"},
    "point_differential": {"direction": "higher", "source": "nflverse schedules"},
    "turnover_differential": {"direction": "higher", "source": "nflverse play-by-play"},
    "offensive_epa_per_play": {"direction": "higher", "source": "nflverse play-by-play"},
    "offensive_success_rate": {"direction": "higher", "source": "nflverse play-by-play"},
    "explosive_play_rate": {"direction": "higher", "source": "nflverse play-by-play"},
    "red_zone_td_rate": {"direction": "higher", "source": "nflverse play-by-play"},
    "defensive_epa_per_play": {"direction": "lower", "source": "nflverse play-by-play"},
    "defensive_success_rate": {"direction": "lower", "source": "nflverse play-by-play"},
    "explosive_play_rate_allowed": {"direction": "lower", "source": "nflverse play-by-play"},
    "opponent_red_zone_td_rate": {"direction": "lower", "source": "nflverse play-by-play"},
}


def finite_number(value, digits=None):
    if value is None or pd.isna(value) or not math.isfinite(float(value)):
        return None
    number = float(value)
    if digits is None:
        return int(round(number))
    return round(number, digits)


def signed_text(value, digits, suffix=""):
    number = finite_number(value, digits)
    if number is None:
        return None
    return f"{number:+.{digits}f}{suffix}"


def fetch_espn_qbr(season, qualified=True):
    """Fetch ESPN's regular-season Total QBR table."""
    query = urlencode({
        "region": "us",
        "lang": "en",
        "qbrType": "seasons",
        "seasontype": 2,
        "isqualified": "true" if qualified else "false",
        **({} if qualified else {"limit": 200}),
        "sort": "schedAdjQBR:desc",
        "season": season,
    })
    request = Request(
        f"{ESPN_QBR_API_URL}?{query}",
        headers={
            "Accept": "application/json",
            "User-Agent": "Dual-Eights-Ravens-Dashboard/1.0",
        },
    )
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def espn_qbr_metric(data, season, completed_week=None, qualified=True):
    """Return Lamar Jackson's Total QBR and rank when he qualifies."""
    categories = data.get("categories") or []
    if not categories:
        return None
    names = categories[0].get("names") or []
    try:
        qbr_index = names.index("schedAdjQBR")
    except ValueError:
        return None

    player = next(
        (
            row for row in data.get("athletes", [])
            if str(row.get("athlete", {}).get("id")) == LAMAR_ESPN_ID
        ),
        None,
    )
    if not player or not player.get("categories"):
        return None
    totals = player["categories"][0].get("totals") or []
    ranks = player["categories"][0].get("ranks") or []
    if qbr_index >= len(totals) or (qualified and qbr_index >= len(ranks)):
        return None
    try:
        value = float(totals[qbr_index])
        rank = int(float(ranks[qbr_index])) if qualified else None
    except (TypeError, ValueError):
        return None

    week = data.get("requestedSeason", {}).get("type", {}).get("week", {}).get("number")
    if week and completed_week:
        week = min(int(week), int(completed_week))
    period_label = f"Through Week {int(week)}" if week else f"{season} regular season"
    metric = {
        "source_label": "ESPN",
        "source_url": ESPN_QBR_PAGE_URL.format(season=season),
        "period_label": period_label,
        "label": "Jackson QBR",
        "value": f"{value:.1f}",
        "rank": rank,
        "rank_group": "NFL",
    }
    if not qualified:
        metric["sample_note"] = "Below ESPN's qualification minimum."
    return metric


def existing_qbr_metric(existing):
    """Preserve the last good ESPN value when its optional feed is unavailable."""
    for metric in existing.get("unit_analytics", {}).get("Quarterback", []):
        if metric.get("label") == "Jackson QBR" and metric.get("source_label") == "ESPN":
            return metric
    return None


def espn_table_rows(page, caption):
    """Read one labeled ESPN leaderboard, without depending on its CSS classes."""
    heading = re.search(
        rf'<h2 class="table-caption">{re.escape(caption)}</h2>\s*(<table\b.*?</table>)',
        page,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not heading:
        raise ValueError(f"ESPN win-rate table missing: {caption}")
    rows = []
    for row in re.findall(r"<tr\b[^>]*>.*?</tr>", heading.group(1), flags=re.IGNORECASE | re.DOTALL):
        cells = re.findall(r"<td\b[^>]*>(.*?)</td>", row, flags=re.IGNORECASE | re.DOTALL)
        if cells:
            rows.append([html.unescape(re.sub(r"<[^>]+>", "", cell)).strip() for cell in cells])
    return rows


def espn_win_rate_metric(week, label, cell, group):
    match = re.fullmatch(r"(\d+)%\s*\((\d+)\)", cell)
    if not match:
        raise ValueError(f"Unexpected ESPN win-rate cell for {label}: {cell}")
    value, rank = map(int, match.groups())
    if not 0 <= value <= 100 or not 1 <= rank <= 32:
        raise ValueError(f"ESPN win-rate cell out of range for {label}: {cell}")
    return {
        "source_label": "ESPN",
        "source_url": ESPN_WIN_RATE_PAGE_URL,
        "period_label": f"Through Week {week}",
        "label": label,
        "value": f"{value}%",
        "rank": rank,
        "rank_group": group,
    }


def espn_player_win_rate(week, rows, label, group):
    ravens = next((row for row in rows if len(row) >= 6 and row[2] == TEAM), None)
    if not ravens:
        return None
    rank = int(ravens[0])
    value = ravens[5]
    if not 1 <= rank <= 32 or not re.fullmatch(r"\d+%", value):
        raise ValueError(f"Unexpected ESPN {group} player row: {ravens}")
    return {
        "source_label": "ESPN",
        "source_url": ESPN_WIN_RATE_PAGE_URL,
        "period_label": f"Through Week {week}",
        "label": f"{ravens[1].split()[-1]} {label}",
        "value": value,
        "rank": rank,
        "rank_group": group,
    }


def fetch_espn_win_rates(current_week):
    """Return the latest published Ravens trench metrics, dated to ESPN's week."""
    request = Request(
        ESPN_WIN_RATE_PAGE_URL,
        headers={"Accept": "text/html", "User-Agent": "Mozilla/5.0"},
    )
    with urlopen(request, timeout=30) as response:
        page = response.read().decode("utf-8")
    stamp = re.search(r"Last updated:\s*Through Week\s+(\d+)\s+games", page)
    if not stamp:
        raise ValueError("ESPN win-rate update week is missing")
    week = int(stamp.group(1))
    if not 1 <= week <= current_week:
        raise ValueError(f"ESPN win-rate week {week} is outside the current season")

    team_rows = espn_table_rows(page, "NFL team win rate rankings")
    ravens = next((row for row in team_rows if len(row) == 5 and row[0] == "Baltimore Ravens"), None)
    if not ravens:
        raise ValueError("Ravens row missing from ESPN team win-rate table")
    _, prwr, rswr, pbwr, rbwr = ravens
    result = {
        "Offensive line": [
            espn_win_rate_metric(week, "Team PBWR", pbwr, "NFL"),
            espn_win_rate_metric(week, "Team RBWR", rbwr, "NFL"),
        ],
        "Defensive line": [espn_win_rate_metric(week, "Team RSWR", rswr, "NFL")],
        "Edge rushers": [espn_win_rate_metric(week, "Team PRWR", prwr, "NFL")],
    }
    dt_player = espn_player_win_rate(
        week, espn_table_rows(page, "DT run stop win rate rankings"), "RSWR", "DT"
    ) or espn_player_win_rate(
        week, espn_table_rows(page, "DT pass rush win rate rankings"), "PRWR", "DT"
    )
    edge_player = espn_player_win_rate(
        week, espn_table_rows(page, "Edge pass rush win rate rankings"), "PRWR", "EDGE"
    )
    if dt_player:
        result["Defensive line"].append(dt_player)
    if edge_player:
        result["Edge rushers"].append(edge_player)
    return result


def existing_espn_win_rates(existing):
    stored = existing.get("unit_analytics", {})
    units = ("Offensive line", "Defensive line", "Edge rushers")
    if all(stored.get(unit) and all(metric.get("source_label") == "ESPN" for metric in stored[unit]) for unit in units):
        return {unit: stored[unit] for unit in units}
    return {}


def ngs_player_metric(data, season, position, volume_column, metric_column, label, digits, suffix=""):
    """Return the Ravens' volume leader and his rank among NGS qualifiers at the position."""
    eligible = data[
        (data["season"] == season)
        & (data["season_type"] == "REG")
        & (data["week"] == 0)
        & (data["player_position"] == position)
        & data[metric_column].notna()
    ].copy()
    ravens = eligible[eligible["team_abbr"] == TEAM].sort_values(volume_column, ascending=False)
    if ravens.empty:
        return None
    eligible["metric_rank"] = eligible[metric_column].rank(method="min", ascending=False).astype(int)
    player = eligible.loc[ravens.index[0]]
    last_name = str(player["player_last_name"])
    return {
        "source_label": "NFL NGS",
        "source_url": NGS_DOCS_URL,
        "period_label": f"Through available Week {int(data.loc[data['season'] == season, 'week'].max())} games",
        "label": f"{last_name} {label}",
        "value": signed_text(player[metric_column], digits, suffix),
        "rank": int(player["metric_rank"]),
        "rank_group": position,
    }


def secondary_cpoe_metric(pbp, valid_game_ids, week):
    """Use opponent CPOE as a current, team-level coverage result for the secondary."""
    attempts = pbp[
        (pbp["season_type"] == "REG")
        & pbp["game_id"].isin(valid_game_ids)
        & (pbp["pass_attempt"].fillna(0) == 1)
        & pbp["cpoe"].notna()
        & (pbp["qb_spike"].fillna(0) != 1)
        & (pbp["two_point_attempt"].fillna(0) != 1)
        & (pbp["play_deleted"].fillna(0) != 1)
        & (pbp["aborted_play"].fillna(0) != 1)
    ]
    if attempts.empty:
        return None
    values = attempts.groupby("defteam")["cpoe"].mean()
    if TEAM not in values.index:
        return None
    ranks = values.rank(method="min", ascending=True).astype(int)
    return {
        "source_label": "nflverse",
        "source_url": PBP_DOCS_URL,
        "period_label": f"Through available Week {week} games",
        "label": "Opp. CPOE",
        "value": signed_text(values.loc[TEAM], 1, "%"),
        "rank": int(ranks.loc[TEAM]),
        "rank_group": "NFL",
    }


def unit_analytics_payload(season, week, current_games, current_pbp, ngs_data, qbr_metric=None, trench_metrics=None, receiving_metric=None):
    analytics = {}
    specs = [
        ("Quarterback", "passing", "QB", "attempts", "completion_percentage_above_expectation", "CPOE", 1, "%"),
        ("Running backs", "rushing", "RB", "rush_attempts", "rush_yards_over_expected_per_att", "RYOE/att", 2, ""),
        ("Wide receivers", "receiving", "WR", "targets", "avg_yac_above_expectation", "YACOE", 2, ""),
        ("Tight ends", "receiving", "TE", "targets", "avg_yac_above_expectation", "YACOE", 2, ""),
    ]
    for unit_name, stat_type, position, volume, metric, label, digits, suffix in specs:
        result = ngs_player_metric(ngs_data[stat_type], season, position, volume, metric, label, digits, suffix)
        if result:
            analytics[unit_name] = [result]

    if qbr_metric:
        analytics.setdefault("Quarterback", []).append(qbr_metric)

    if receiving_metric:
        analytics.setdefault("Wide receivers", []).insert(0, receiving_metric)

    analytics.update(trench_metrics or {})

    coverage = secondary_cpoe_metric(current_pbp, current_games["game_id"].tolist(), week)
    if coverage:
        analytics["Secondary"] = [coverage]
    return analytics


def read_existing(path):
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def comparable_payload(payload):
    """Drop retrieval-only fields so scheduled runs do not create empty commits."""
    clean = json.loads(json.dumps(payload))
    clean.pop("generated_at", None)
    clean.pop("as_of", None)
    clean.get("sources", {}).pop("retrieved_at", None)
    return clean


def completed_games(schedule, season, as_of):
    games = schedule[
        (schedule["season"] == season)
        & (schedule["game_type"] == "REG")
        & (pd.to_datetime(schedule["gameday"]).dt.date <= as_of)
        & schedule["home_score"].notna()
        & schedule["away_score"].notna()
    ].copy()
    return games


def team_records(games):
    rows = []
    for _, game in games.iterrows():
        home_margin = float(game["home_score"] - game["away_score"])
        for team, margin in ((game["home_team"], home_margin), (game["away_team"], -home_margin)):
            rows.append({
                "team": team,
                "wins": int(margin > 0),
                "losses": int(margin < 0),
                "ties": int(margin == 0),
                "point_differential": margin,
            })
    if not rows:
        return pd.DataFrame(columns=["wins", "losses", "ties", "point_differential"])
    return pd.DataFrame(rows).groupby("team", as_index=True).sum()


def last_fully_covered_week(games, pbp):
    """Return the latest consecutive completed week with eligible plays for both teams in every game."""
    if games.empty:
        return 0
    plays = eligible_scrimmage_plays(pbp, set(games["game_id"]))
    actual = set(zip(plays["game_id"], plays["posteam"]))
    last_week = 0
    for week in sorted(games["week"].dropna().astype(int).unique()):
        week_games = games[games["week"].astype(int) == week]
        expected = {
            (game.game_id, team)
            for game in week_games.itertuples()
            for team in (game.home_team, game.away_team)
        }
        if not expected.issubset(actual):
            break
        last_week = int(week)
    return last_week


def eligible_scrimmage_plays(pbp, valid_game_ids):
    valid = pbp[
        (pbp["season_type"] == "REG")
        & pbp["game_id"].isin(valid_game_ids)
        & pbp["play_type"].isin(["run", "pass"])
        & pbp["epa"].notna()
        & (pbp["qb_kneel"].fillna(0) != 1)
        & (pbp["qb_spike"].fillna(0) != 1)
        & (pbp["two_point_attempt"].fillna(0) != 1)
        & (pbp["play_deleted"].fillna(0) != 1)
        & (pbp["aborted_play"].fillna(0) != 1)
    ].copy()
    valid["explosive"] = (
        ((valid["play_type"] == "run") & (valid["yards_gained"] >= 10))
        | ((valid["play_type"] == "pass") & (valid["yards_gained"] >= 20))
    )
    return valid


def red_zone_rates(plays, team_column):
    rows = plays[
        plays[team_column].notna()
        & plays["fixed_drive"].notna()
    ].copy()
    if rows.empty:
        return pd.Series(dtype=float)
    rows["reached_red_zone"] = rows["yardline_100"].notna() & (rows["yardline_100"] <= 20)
    rows["drive_td"] = (rows["touchdown"].fillna(0) == 1) & (rows["td_team"] == rows["posteam"])
    drives = rows.groupby([team_column, "game_id", "fixed_drive"], as_index=False)[["reached_red_zone", "drive_td"]].max()
    drives = drives[drives["reached_red_zone"]]
    return drives.groupby(team_column)["drive_td"].mean() * 100


def team_turnovers(plays):
    valid = plays[(plays["play_deleted"].fillna(0) != 1) & (plays["two_point_attempt"].fillna(0) != 1)]
    interceptions = valid[valid["interception"] == 1]
    fumbles = valid[valid["fumble_lost"] == 1]
    # On return plays posteam may be the kicking team even when the returner fumbles.
    fumble_lost_by = fumbles["fumbled_1_team"].fillna(fumbles["posteam"])
    fumble_won_by = fumbles["defteam"].where(fumble_lost_by == fumbles["posteam"], fumbles["posteam"])
    giveaways = interceptions["posteam"].value_counts().add(fumble_lost_by.value_counts(), fill_value=0)
    takeaways = interceptions["defteam"].value_counts().add(fumble_won_by.value_counts(), fill_value=0)
    return giveaways, takeaways


def compute_league_metrics(schedule_games, pbp):
    records = team_records(schedule_games)
    if schedule_games.empty:
        return records, pd.DataFrame(columns=METRICS.keys())

    plays = eligible_scrimmage_plays(pbp, set(schedule_games["game_id"]))
    teams = sorted(set(records.index) | set(plays["posteam"].dropna()) | set(plays["defteam"].dropna()))
    table = pd.DataFrame(index=teams)
    table["point_differential"] = records["point_differential"]

    turnover_plays = pbp[(pbp["season_type"] == "REG") & pbp["game_id"].isin(schedule_games["game_id"])]
    giveaways, takeaways = team_turnovers(turnover_plays)
    table["turnover_differential"] = takeaways.sub(giveaways, fill_value=0).reindex(teams, fill_value=0)

    offense = plays.groupby("posteam")
    defense = plays.groupby("defteam")
    table["offensive_epa_per_play"] = offense["epa"].mean()
    table["offensive_success_rate"] = offense["success"].mean() * 100
    table["explosive_play_rate"] = offense["explosive"].mean() * 100
    table["defensive_epa_per_play"] = defense["epa"].mean()
    table["defensive_success_rate"] = defense["success"].mean() * 100
    table["explosive_play_rate_allowed"] = defense["explosive"].mean() * 100
    table["red_zone_td_rate"] = red_zone_rates(plays, "posteam")
    table["opponent_red_zone_td_rate"] = red_zone_rates(plays, "defteam")

    # A transparent, non-opponent-adjusted team efficiency index.
    # Each component contributes equally after conversion to a league percentile.
    components = pd.concat([
        table["offensive_epa_per_play"].rank(method="average", pct=True, ascending=True) * 100,
        table["offensive_success_rate"].rank(method="average", pct=True, ascending=True) * 100,
        table["defensive_epa_per_play"].rank(method="average", pct=True, ascending=False) * 100,
        table["defensive_success_rate"].rank(method="average", pct=True, ascending=False) * 100,
    ], axis=1)
    table["overall_efficiency"] = components.mean(axis=1)

    return records, table


def metric_payload(table, team):
    payload = {}
    for metric_id, definition in METRICS.items():
        values = table[metric_id].dropna() if metric_id in table else pd.Series(dtype=float)
        value = table.at[team, metric_id] if team in table.index and metric_id in table else None
        rank = None
        if value is not None and not pd.isna(value):
            ascending = definition["direction"] == "lower"
            ranks = values.rank(method="min", ascending=ascending)
            rank = int(ranks.loc[team]) if team in ranks.index else None
        digits = 2 if "epa_per_play" in metric_id else (1 if "rate" in metric_id or metric_id == "overall_efficiency" else None)
        payload[metric_id] = {
            "value": finite_number(value, digits),
            "rank": rank,
            "source": EFFICIENCY_SOURCE if metric_id == "overall_efficiency" and table.attrs.get("model_version") == efficiency.VERSION else definition["source"],
        }
    return payload


def record_text(records, team):
    if team not in records.index:
        return "0-0"
    row = records.loc[team]
    base = f"{int(row['wins'])}-{int(row['losses'])}"
    return f"{base}-{int(row['ties'])}" if int(row["ties"]) else base


def recent_record(sequence):
    if not sequence:
        return None
    record = f"{sequence.count('W')}-{sequence.count('L')}"
    return f"{record}-{sequence.count('T')}" if "T" in sequence else record


def efficiency_rankings_payload(season, as_of, records, table):
    """Publish the same league-wide index used by the Ravens scorecard."""
    week = int(table.attrs.get("week", 0))
    if week == 0 or "overall_efficiency" not in table:
        return {
            "label": f"{season} preseason",
            "sample_note": "Rankings begin after Week 1",
            "teams": [],
        }

    values = table["overall_efficiency"].dropna()
    ranks = values.rank(method="min", ascending=False).astype(int)
    ordered = values.sort_values(ascending=False, kind="stable")
    teams = []
    for abbreviation, value in ordered.items():
        teams.append({
            "rank": int(ranks.loc[abbreviation]),
            "abbr": abbreviation,
            "name": TEAM_SHORT_NAMES.get(abbreviation, TEAM_NAMES.get(abbreviation, abbreviation)),
            "full_name": TEAM_NAMES.get(abbreviation, abbreviation),
            "record": record_text(records, abbreviation),
            "value": finite_number(value, 1),
        })
        adjusted = table.attrs.get("adjusted_units")
        if adjusted is not None:
            units = {
                "offense": adjusted[["offense_epa", "offense_success"]].mean(axis=1),
                "defense": adjusted[["defense_epa", "defense_success"]].mean(axis=1),
                "special_teams": adjusted.special_teams,
            }
            teams[-1]["unrounded_value"] = float(value)
            for unit, strengths in units.items():
                teams[-1][unit + "_rank"] = int(strengths.rank(method="min", ascending=False).loc[abbreviation])

    return {
        "label": f"Games through {as_of.strftime('%B')} {as_of.day}",
        "sample_note": "Completed regular-season games; early-season sample",
        "teams": teams,
    }


def format_next_game(schedule, season, as_of):
    upcoming = schedule[
        (schedule["season"] == season)
        & (schedule["game_type"] == "REG")
        & ((schedule["home_team"] == TEAM) | (schedule["away_team"] == TEAM))
        & (pd.to_datetime(schedule["gameday"]).dt.date >= as_of)
        & schedule["home_score"].isna()
    ].sort_values(["gameday", "gametime"])
    if upcoming.empty:
        return None
    game = upcoming.iloc[0]
    is_home = game["home_team"] == TEAM
    opponent = game["away_team"] if is_home else game["home_team"]
    game_date = pd.to_datetime(game["gameday"])
    raw_time = str(game.get("gametime") or "")
    try:
        time_display = datetime.strptime(raw_time, "%H:%M").strftime("%-I:%M %p")
    except (TypeError, ValueError):
        try:
            time_display = datetime.strptime(raw_time, "%H:%M").strftime("%I:%M %p").lstrip("0")
        except (TypeError, ValueError):
            time_display = "Time TBD"
    date_display = f"{game_date.strftime('%b')} {game_date.day}"
    return {
        "week": int(game["week"]),
        "opponent": TEAM_NAMES.get(opponent, opponent),
        "opponent_abbr": opponent,
        "location": "home" if is_home else "away",
        "date": game_date.date().isoformat(),
        "display": f"{'vs.' if is_home else 'at'} {TEAM_NAMES.get(opponent, opponent)} · {date_display} · {time_display} ET",
        "venue": game.get("stadium") if pd.notna(game.get("stadium")) else None,
        "source": "nflverse schedules",
    }


def completed_ravens_games_payload(schedule_games):
    games = schedule_games[(schedule_games["home_team"] == TEAM) | (schedule_games["away_team"] == TEAM)]
    games = games.sort_values(["gameday", "week"], ascending=False)
    payload = []
    for _, game in games.iterrows():
        is_home = game["home_team"] == TEAM
        team_score = int(game["home_score"] if is_home else game["away_score"])
        opp_score = int(game["away_score"] if is_home else game["home_score"])
        opponent = game["away_team"] if is_home else game["home_team"]
        result = "W" if team_score > opp_score else ("L" if team_score < opp_score else "T")
        result_word = {"W": "defeated", "L": "lost to", "T": "tied"}[result]
        payload.append({
            "game_id": game["game_id"],
            "week": f"Week {int(game['week'])}",
            "date": str(game["gameday"]),
            "location": "home" if is_home else "away",
            "opponent": TEAM_NAMES.get(opponent, opponent),
            "result": result,
            "ravens_score": team_score,
            "opponent_score": opp_score,
            "takeaway": f"The Ravens {result_word} the {TEAM_NAMES.get(opponent, opponent)} {team_score}–{opp_score}.",
        })
    return payload


def team_metric(table, team, metric_id):
    if team not in table.index or metric_id not in table or pd.isna(table.at[team, metric_id]):
        return {"value": None, "rank": None}
    definition = METRICS[metric_id]
    values = table[metric_id].dropna()
    ranks = values.rank(method="min", ascending=definition["direction"] == "lower")
    digits = 2 if "epa_per_play" in metric_id else 1
    return {"value": finite_number(table.at[team, metric_id], digits), "rank": int(ranks.loc[team])}


def matchup_payload(table, opponent, label):
    pairs = [
        ("When the Ravens have the ball", "EPA / play", "offensive_epa_per_play", "defensive_epa_per_play"),
        ("The Ravens' big-play test", "Explosive rate", "explosive_play_rate", "explosive_play_rate_allowed"),
        ("When the opponent has the ball", "EPA / play", "defensive_epa_per_play", "offensive_epa_per_play"),
        ("The red-zone matchup", "TD rate", "opponent_red_zone_td_rate", "red_zone_td_rate"),
    ]
    return {
        "label": label,
        "items": [
            {
                "title": title,
                "stat": stat,
                "ravens": team_metric(table, TEAM, ravens_metric),
                "opponent": team_metric(table, opponent, opponent_metric),
            }
            for title, stat, ravens_metric, opponent_metric in pairs
        ],
    }


def last_game_payload(recent_games, pbp):
    if not recent_games:
        return None
    game = dict(recent_games[0])
    game_rows = pbp[pbp["game_id"] == game["game_id"]]
    plays = eligible_scrimmage_plays(game_rows, {game["game_id"]})
    yardage_rows = game_rows[
        game_rows["posteam"].notna()
        & game_rows["play_type"].isin(["run", "pass"])
        & (game_rows["play_deleted"].fillna(0) != 1)
        & (game_rows["two_point_attempt"].fillna(0) != 1)
        & (game_rows["aborted_play"].fillna(0) != 1)
    ].copy()
    opponent = game_rows.loc[game_rows["posteam"].notna() & (game_rows["posteam"] != TEAM), "posteam"]
    opponent_abbr = opponent.mode().iloc[0] if not opponent.empty else None

    def side_rows(team):
        return plays[plays["posteam"] == team]

    def yardage_side_rows(team):
        return yardage_rows[yardage_rows["posteam"] == team]

    giveaways, _ = team_turnovers(game_rows)
    ravens_plays = side_rows(TEAM)
    opponent_plays = side_rows(opponent_abbr)
    ravens_yardage = yardage_side_rows(TEAM)
    opponent_yardage = yardage_side_rows(opponent_abbr)
    game["type_label"] = "Regular season"
    game["opponent_abbr"] = opponent_abbr
    game["key_stats"] = [
        {"label": "Scrimmage yards", "value": f"{int(ravens_yardage['yards_gained'].fillna(0).sum())}–{int(opponent_yardage['yards_gained'].fillna(0).sum())}", "detail": "Ravens–opponent"},
        {"label": "EPA / play", "value": f"{ravens_plays['epa'].mean():.2f} / {opponent_plays['epa'].mean():.2f}", "detail": "Ravens / opponent"},
        {"label": "Success rate", "value": f"{ravens_plays['success'].mean() * 100:.1f}% / {opponent_plays['success'].mean() * 100:.1f}%", "detail": "Ravens / opponent"},
        {"label": "Turnovers", "value": f"{int(giveaways.get(TEAM, 0))}–{int(giveaways.get(opponent_abbr, 0))}", "detail": "Ravens–opponent"},
    ]
    game["source"] = "nflverse play-by-play"
    return game


def streak_text(recent_games):
    if not recent_games:
        return "—"
    result = recent_games[0]["result"]
    length = 0
    for game in recent_games:
        if game["result"] != result:
            break
        length += 1
    return f"{result}{length}"


def build_snapshot(season, records, table):
    games_played = int(records.loc[TEAM, ["wins", "losses", "ties"]].sum()) if TEAM in records.index else 0
    week = int(table.attrs.get("week", 0))
    snapshot_id = f"{season}-week-{week:02d}" if games_played else f"{season}-preseason"
    return {
        "id": snapshot_id,
        "model_version": table.attrs.get("model_version", "1"),
        "week": week,
        "label": f"Through available Week {week} games" if games_played else f"{season} preseason",
        "previous_snapshot": None,
        "sample_note": f"{games_played} regular-season game{'s' if games_played != 1 else ''}" if games_played else "No 2026 regular-season games yet",
        "record": record_text(records, TEAM),
        "metrics": metric_payload(table, TEAM) if games_played else {
            metric_id: {"value": None, "rank": None, "source": definition["source"]}
            for metric_id, definition in METRICS.items()
        },
    }


def merge_snapshots(existing, current):
    snapshots = [s for s in existing.get("snapshots", []) if s.get("id") != current["id"]]
    prior = [s for s in snapshots if s.get("week", -1) < current["week"]]
    if prior:
        current["previous_snapshot"] = sorted(prior, key=lambda s: s.get("week", -1))[-1]["id"]
    snapshots.append(current)
    return sorted(snapshots, key=lambda s: (s.get("week", -1), s.get("id", "")))


def schedule_only_payload(existing, current_games, ravens_games, next_game, last_game, args):
    """Merge schedule-backed postgame fields while preserving all published stats."""
    if not existing:
        raise ValueError("Schedule-only refresh needs an existing validated dashboard")
    if not ravens_games:
        raise ValueError("No completed Ravens game is available for schedule-only refresh")
    recent_games = ravens_games[:5]
    sequence = [game["result"] for game in reversed(recent_games)]
    recent_margin = sum(game["ravens_score"] - game["opponent_score"] for game in recent_games)
    updated = json.loads(json.dumps(existing))
    updated["as_of"] = args.as_of.isoformat()
    updated["generated_at"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    updated["header"]["record"] = record_text(team_records(current_games), TEAM)
    updated["header"]["division_standing"] = "AFC North"
    updated["header"]["streak"] = streak_text(ravens_games)
    updated["header"]["next_game"] = next_game
    updated["recent_games"] = recent_games
    updated["recent_form"] = {
        "sequence": sequence,
        "record": recent_record(sequence),
        "point_differential": recent_margin if sequence else None,
    }
    updated["last_game"] = last_game
    current_snapshot = next(
        (snapshot for snapshot in updated.get("snapshots", [])
         if snapshot.get("id") == updated.get("current_snapshot")),
        {},
    )
    recent_week = recent_games[0]["week"]
    updated["schedule_update"] = {
        "source": "nflverse schedules",
        "period_label": f"{recent_week} final · {args.as_of.isoformat()}",
        "metrics_period": (
            f"{current_snapshot.get('label', 'Previously published metrics')} "
            f"({current_snapshot.get('sample_note', 'published sample')})"
        ),
        "note": "Schedule-backed results refreshed while the current-season play-by-play release is incomplete; published efficiency snapshots and unit analytics are preserved.",
    }
    return updated


def schedule_only_postgame_refresh(args, error):
    """Refresh schedule-backed fields without publishing partial league metrics.

    This opt-in fallback is for a completed Ravens game whose schedule score is
    final while nflverse play-by-play is still missing one or more other games.
    Published efficiency snapshots, league rankings, and unit analytics remain
    untouched; the next-game comparison uses the latest fully covered 2026 week.
    """
    output = args.output.resolve()
    existing = read_existing(output)
    if not existing:
        raise ValueError("Schedule-only refresh needs an existing validated dashboard")

    schedule = pd.read_csv(SCHEDULE_URL)
    current_games = completed_games(schedule, args.season, args.as_of)
    ravens_games = current_games[
        (current_games["home_team"] == TEAM) | (current_games["away_team"] == TEAM)
    ]
    if ravens_games.empty:
        raise ValueError("No completed Ravens game is available for schedule-only refresh")

    current_pbp = pd.read_parquet(PBP_URL.format(season=args.season), columns=PBP_COLUMNS)
    complete_week = last_fully_covered_week(current_games, current_pbp)
    if complete_week < 1:
        raise ValueError("No fully covered 2026 week is available for a current-season matchup baseline")
    metrics_games = current_games[current_games["week"].astype(int) <= complete_week]
    _, metrics_table = compute_league_metrics(metrics_games, current_pbp)
    if len(metrics_table.index) != 32:
        raise ValueError(
            f"Week {complete_week} matchup baseline contains {len(metrics_table.index)} teams, not 32"
        )

    ravens_games = completed_ravens_games_payload(current_games)
    next_game = format_next_game(schedule, args.season, args.as_of)
    if next_game:
        latest_schedule_week = int(current_games["week"].max())
        next_game["matchup"] = matchup_payload(
            metrics_table,
            next_game["opponent_abbr"],
            f"{args.season} through Week {complete_week} · Week {latest_schedule_week} update pending",
        )

    # The last game's detailed play-by-play is optional here; the final score is
    # still useful when that team's rows have not landed in the release yet.
    last_game = dict(ravens_games[0])
    last_game.update({"type_label": "Regular season", "source": "nflverse schedules"})
    try:
        last_game = last_game_payload(ravens_games, current_pbp)
    except Exception as detail_error:
        print(f"Last-game play-by-play unavailable; showing the final score only: {detail_error}", file=sys.stderr)

    updated = schedule_only_payload(existing, current_games, ravens_games, next_game, last_game, args)

    if comparable_payload(existing) == comparable_payload(updated):
        print("No postgame football-data changes; keeping the published dashboard unchanged.")
        return 0

    temporary = output.with_suffix(output.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(updated, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    os.replace(temporary, output)
    print(
        f"Updated schedule-backed Ravens postgame fields: {updated['header']['record']}; "
        f"preserved {updated['current_snapshot']} pending complete play-by-play. Original updater error: {error}"
    )
    return 0


def nfl_season(as_of):
    """January and February games belong to the season that began the previous year."""
    return as_of.year - 1 if as_of.month <= 2 else as_of.year


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--season", type=int, help="NFL season year (defaults to the season for --as-of)")
    parser.add_argument("--benchmark-season", type=int, default=None)
    parser.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--allow-schedule-only-postgame",
        action="store_true",
        help="On incomplete play-by-play, refresh schedule-backed postgame fields and preserve published metrics.",
    )
    args = parser.parse_args()
    if args.season is None:
        args.season = nfl_season(args.as_of)
    benchmark_season = args.benchmark_season or args.season - 1

    try:
        schedule = pd.read_csv(SCHEDULE_URL)
        current_games = completed_games(schedule, args.season, args.as_of)
        benchmark_games = completed_games(schedule, benchmark_season, args.as_of)
        # A current-season release may not exist before the first regular-season
        # game. In that state the schedule is authoritative and the metrics stay
        # null; do not turn a missing preseason PBP file into a false zero.
        if current_games.empty:
            current_pbp = pd.DataFrame(columns=PBP_COLUMNS)
            ngs_data = {}
        else:
            current_pbp = pd.read_parquet(PBP_URL.format(season=args.season), columns=PBP_COLUMNS)
            ngs_data = {
                stat_type: pd.read_parquet(NGS_URL.format(stat_type=stat_type))
                for stat_type in ("passing", "rushing", "receiving")
            }
        benchmark_pbp = pd.read_parquet(PBP_URL.format(season=benchmark_season), columns=PBP_COLUMNS)

        current_records, current_table = compute_league_metrics(current_games, current_pbp)
        benchmark_records, benchmark_table = compute_league_metrics(benchmark_games, benchmark_pbp)
        anchors = calibration(args.season)
        if benchmark_season != anchors["season"]:
            raise ValueError("Benchmark season must match the frozen efficiency calibration season")
        current_table = apply_model(current_table, current_pbp, current_games, eligible_scrimmage_plays, anchors)
        benchmark_table = apply_model(benchmark_table, benchmark_pbp, benchmark_games, eligible_scrimmage_plays, anchors)
        ravens_schedule = current_games[(current_games["home_team"] == TEAM) | (current_games["away_team"] == TEAM)]
        current_table.attrs["week"] = int(current_games["week"].max()) if not current_games.empty else 0
        benchmark_ravens = benchmark_games[(benchmark_games["home_team"] == TEAM) | (benchmark_games["away_team"] == TEAM)]
        benchmark_table.attrs["week"] = int(benchmark_ravens["week"].max()) if not benchmark_ravens.empty else 18

        current = build_snapshot(args.season, current_records, current_table)
        benchmark = build_snapshot(benchmark_season, benchmark_records, benchmark_table)
        benchmark["id"] = f"{benchmark_season}-final"
        benchmark["label"] = f"{benchmark_season} final benchmark"
        benchmark["previous_snapshot"] = None

        output = args.output.resolve()
        existing = read_existing(output)
        preserve_published_history(existing, read_existing(EFFICIENCY_OUTPUT))
        snapshots = merge_snapshots(existing, current)
        ravens_games = completed_ravens_games_payload(current_games)
        recent_games = ravens_games[:5]
        next_game = format_next_game(schedule, args.season, args.as_of)
        if next_game:
            if current["week"] > 0:
                matchup_table = current_table
                matchup_label = f"{args.season} through available Week {current['week']} games"
            else:
                matchup_table = benchmark_table
                matchup_label = f"{benchmark_season} regular-season baseline"
            next_game["matchup"] = matchup_payload(matchup_table, next_game["opponent_abbr"], matchup_label)
        sequence = [game["result"] for game in reversed(recent_games)]
        recent_margin = sum(game["ravens_score"] - game["opponent_score"] for game in recent_games)
        qbr_metric = None
        trench_metrics = {}
        receiving_metric = None
        if current["week"] > 0:
            try:
                qualified_qbr = fetch_espn_qbr(args.season)
                qbr_metric = espn_qbr_metric(qualified_qbr, args.season, current["week"])
                qualified_players = qualified_qbr.get("athletes") or []
                jackson_qualified = any(
                    str(row.get("athlete", {}).get("id")) == LAMAR_ESPN_ID for row in qualified_players
                )
                if qualified_players and not jackson_qualified:
                    qbr_metric = espn_qbr_metric(
                        fetch_espn_qbr(args.season, qualified=False), args.season, current["week"], qualified=False
                    )
            except Exception as error:
                print(f"ESPN QBR unavailable; keeping the last good value: {error}", file=sys.stderr)
            qbr_metric = qbr_metric or existing_qbr_metric(existing)
            try:
                trench_metrics = fetch_espn_win_rates(current["week"])
            except Exception as error:
                print(f"ESPN win rates unavailable; keeping the last good values: {error}", file=sys.stderr)
            trench_metrics = trench_metrics or existing_espn_win_rates(existing)
            games_by_team = current_games["home_team"].value_counts().add(
                current_games["away_team"].value_counts(), fill_value=0
            ).astype(int).to_dict()
            receiving_metric = refresh_yprr(existing, args.season, games_by_team)
        unit_analytics = (
            unit_analytics_payload(
                args.season,
                current["week"],
                current_games,
                current_pbp,
                ngs_data,
                qbr_metric,
                trench_metrics,
                receiving_metric,
            )
            if current["week"] > 0 else {}
        )
        filmstudy = (
            refresh_filmstudy(existing, args.season, current["week"], args.as_of, ravens_schedule)
            if current["week"] else None
        )
        now = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        payload = {
            "generated_at": now,
            "as_of": args.as_of.isoformat(),
            "season": args.season,
            "benchmark_season": benchmark_season,
            "efficiency_model": efficiency.model_metadata(anchors),
            "current_snapshot": current["id"],
            "snapshots": snapshots,
            "benchmark_snapshot": benchmark,
            "league_efficiency_rankings": efficiency_rankings_payload(
                args.season,
                args.as_of,
                current_records,
                current_table,
            ),
            "header": {
                "record": current["record"],
                "division_standing": "Standings begin after Week 1" if current["week"] == 0 else "AFC North",
                "streak": streak_text(ravens_games),
                "next_game": next_game,
            },
            "last_game": last_game_payload(recent_games, current_pbp),
            "unit_analytics": unit_analytics,
            "offensive_line_filmstudy": filmstudy,
            "recent_form": {
                "sequence": sequence,
                "record": recent_record(sequence),
                "point_differential": recent_margin if sequence else None,
            },
            "recent_games": recent_games,
            "sources": {
                "schedule": {"label": "nflverse schedules", "url": SCHEDULE_URL},
                "play_by_play": {"label": "nflverse play-by-play", "url": PBP_URL.format(season=args.season)},
                "next_gen_stats": {"label": "NFL Next Gen Stats via nflverse", "url": NGS_DOCS_URL},
                "sumer_receiving": {"label": "SumerSports public receiver table", "url": SUMER_RECEIVERS_URL},
                "espn_qbr": {"label": "ESPN Total QBR", "url": ESPN_QBR_PAGE_URL.format(season=args.season)},
                "espn_win_rates": {"label": "ESPN Analytics Win Rate Rankings", "url": ESPN_WIN_RATE_PAGE_URL},
                "filmstudy": {"label": "Filmstudy offensive line scoring", "url": FILMSTUDY_URL},
                "methodology": {"label": "nflverse data update schedule", "url": PBP_DOCS_URL},
                "license": "CC BY 4.0",
                "retrieved_at": now,
            },
        }

        board = sidebar_payload(payload["league_efficiency_rankings"], args.season, current["week"], args.as_of)
        board_changed = output == DEFAULT_OUTPUT.resolve() and comparable_payload(read_existing(EFFICIENCY_OUTPUT)) != comparable_payload(board)
        if existing and comparable_payload(existing) == comparable_payload(payload) and not board_changed:
            print(f"No football-data changes; keeping {output.relative_to(ROOT)} unchanged.")
            return 0

        output.parent.mkdir(parents=True, exist_ok=True)
        temporary = output.with_suffix(output.suffix + ".tmp")
        with temporary.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False, allow_nan=False)
            handle.write("\n")
        os.replace(temporary, output)
        if board_changed:
            board_temporary = EFFICIENCY_OUTPUT.with_suffix(".json.tmp")
            with board_temporary.open("w", encoding="utf-8") as handle:
                json.dump(board, handle, indent=2, ensure_ascii=False, allow_nan=False)
                handle.write("\n")
            os.replace(board_temporary, EFFICIENCY_OUTPUT)
        print(f"Updated {output.relative_to(ROOT)}: {current['label']} ({current['record']}); benchmark {benchmark_season} loaded.")
        return 0
    except Exception as error:
        if args.allow_schedule_only_postgame and "Missing eligible play-by-play" in str(error):
            try:
                return schedule_only_postgame_refresh(args, error)
            except Exception as fallback_error:
                print(f"Schedule-only Ravens dashboard refresh failed: {fallback_error}", file=sys.stderr)
                return 1
        print(f"Ravens dashboard update failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
