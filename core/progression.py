"""Levels, ranks and achievements. Levels count lifetime XP and never fall;
stats show current form and do."""

from datetime import timedelta
from typing import Dict, List

from core.models import STATS, DayResult

XP_STEP = 25  # level n to n+1 costs n * 25 XP

RANKS = [
    (1, "Novice"),
    (3, "Apprentice"),
    (6, "Adventurer"),
    (10, "Veteran"),
    (15, "Elite"),
    (22, "Master"),
    (30, "Legend"),
]


def level_for(total_xp: float) -> Dict:
    level, floor = 1, 0
    while total_xp >= floor + level * XP_STEP:
        floor += level * XP_STEP
        level += 1
    rank_index = max(i for i, (needed, _) in enumerate(RANKS) if level >= needed)
    following = RANKS[rank_index + 1] if rank_index + 1 < len(RANKS) else None
    return {
        "level": level,
        "xp_into_level": round(total_xp - floor, 1),
        "xp_for_level": level * XP_STEP,
        "total_xp": round(total_xp, 1),
        "rank": RANKS[rank_index][1],
        "rank_index": rank_index,
        "next_rank": {"level": following[0], "name": following[1]} if following else None,
    }


# id, name, description, target, metric
ACHIEVEMENTS = [
    ("first_entry", "First save", "Log your first day", 1, "days_logged"),
    ("logged_30", "Regular", "Log 30 days", 30, "days_logged"),
    ("logged_100", "Record keeper", "Log 100 days", 100, "days_logged"),
    ("logged_365", "Year one", "Log 365 days", 365, "days_logged"),
    ("streak_7", "Warmed up", "Reach a 7-day streak in any stat", 7, "best_streak"),
    ("streak_30", "Habit formed", "Reach a 30-day streak in any stat", 30, "best_streak"),
    ("streak_100", "Unbroken", "Reach a 100-day streak in any stat", 100, "best_streak"),
    ("all_round", "All-rounder", "Earn XP in all five stats within 7 days", 5, "stats_in_week"),
    ("quests_10", "Quest taker", "Complete 10 quests", 10, "quests_done"),
    ("quests_100", "Quest master", "Complete 100 quests", 100, "quests_done"),
    ("clean_10", "Said and done", "Finish every quest on 10 days with 3 or more", 10, "clean_days"),
    ("comeback", "Comeback", "Return to a stat after two weeks away", 1, "comebacks"),
    ("stat_60", "Getting strong", "Raise any stat to 60", 60, "best_stat"),
    ("stat_75", "Specialist", "Raise any stat to 75", 75, "best_stat"),
    ("stat_90", "Peak form", "Raise any stat to 90", 90, "best_stat"),
    ("balanced", "Balanced build", "Have all five stats at 60 or more", 60, "lowest_stat"),
    ("level_10", "Double digits", "Reach level 10", 10, "level"),
    ("level_22", "Mastery", "Reach level 22", 22, "level"),
]


def achievements(days: List[DayResult]) -> List[Dict]:
    """Every achievement with its best progress and the day it was earned."""
    metrics = {metric: 0 for *_, metric in ACHIEVEMENTS}
    unlocked: Dict[str, str] = {}
    last_xp_day: Dict[str, object] = {}
    total_xp = 0.0

    for day in days:
        total_xp += day.total_xp
        for stat in STATS:
            if day.xp[stat] > 0:
                last_xp_day[stat] = day.log_date
        week_ago = day.log_date - timedelta(days=7)

        metrics["days_logged"] += day.logged
        metrics["quests_done"] += day.quests_done
        metrics["clean_days"] += day.quests_total >= 3 and day.quests_done == day.quests_total
        metrics["comebacks"] += len(day.comebacks)
        for metric, value in (
            ("best_streak", max(day.streaks.values())),
            ("stats_in_week", sum(d > week_ago for d in last_xp_day.values())),
            ("best_stat", max(day.stats.values())),
            ("lowest_stat", min(day.stats.values())),
            ("level", level_for(total_xp)["level"]),
        ):
            metrics[metric] = max(metrics[metric], value)

        for key, _, _, target, metric in ACHIEVEMENTS:
            if key not in unlocked and metrics[metric] >= target:
                unlocked[key] = day.log_date.isoformat()

    return [
        {
            "id": key,
            "name": name,
            "description": description,
            "target": target,
            "progress": min(int(metrics[metric]), target),
            "unlocked_on": unlocked.get(key),
        }
        for key, name, description, target, metric in ACHIEVEMENTS
    ]
