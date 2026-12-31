from datetime import date, timedelta

import pytest

from core.event_matching import EventMatcher
from core.models import STATS, DailyLog, Quest
from core.pipeline import replay
from core.progression import achievements, level_for
from core.reports import build_report
from core.segmentation import SegmentationAgent

D0 = date(2026, 3, 2)  # a Monday


def day(n):
    return D0 + timedelta(days=n)


def log(n, text):
    return DailyLog(log_date=day(n), raw_text=text)


def read(text):
    return [
        e.get("category") or e["type"]
        for e in EventMatcher.match_events(SegmentationAgent.segment(text))
    ]


@pytest.mark.parametrize("text, expected", [
    ("Went to gym. Felt distracted. Spent 200 on food. Walked in evening.",
     ["strength", "mental_event", "finance_event", "lifestyle"]),
    ("studied for 2 hours", ["intelligence"]),            # "hours" contains "rs"
    ("spent 2 hours studying", ["intelligence"]),
    ("spent the evening reading", ["intelligence"]),
    ("spent 1,200 rs on shoes", ["finance_event"]),
    ("gym, study, laundry", ["strength", "intelligence", "lifestyle"]),
    ("gym\nlaundry", ["strength", "lifestyle"]),
    ("coded for 2.5 hours", ["intelligence"]),
    ("didn't go to the gym", ["not_done_event"]),
    ("didn\u2019t study", ["not_done_event"]),
    ("skipped my workout but walked home", ["not_done_event", "lifestyle"]),
    ("will study tomorrow", ["not_done_event"]),
    ("bought gym shoes", ["finance_event"]),
    ("watched football", ["ignore_event"]),
    ("watched a python lecture", ["intelligence"]),
    ("ran out of milk", ["ignore_event"]),
    ("ran 5 km", ["strength"]),
    ("meditated", ["mental_health"]),
    ("did breathing exercises", ["mental_health"]),
    ("saved 500", ["financial_health"]),
    ("saved 2 hours", ["ignore_event"]),
    ("paid rent", ["financial_health"]),
    ("paid attention in class", ["intelligence"]),
    ("felt stressed", ["mental_event"]),
    ("", []),
])
def test_reading_a_log(text, expected):
    assert read(text) == expected


def test_longer_sessions_earn_more():
    xp = [replay([log(0, t)], [], D0)[0].xp["intelligence"]
          for t in ("studied 10 min", "studied 1 hour", "studied 2 hours", "studied 4 hours")]
    assert xp == [2.4, 3.0, 3.9, 4.8]


def test_only_repeats_are_worth_less():
    assert replay([log(0, "gym")], [], D0)[0].xp["strength"] == 3.0
    assert replay([log(0, "gym. ran 5 km")], [], D0)[0].xp["strength"] == 3.0 + 2.55


def test_quest_and_log_line_for_same_thing_count_once():
    quest = Quest(log_date=D0, title="Gym", stat="strength", completed=True)
    result = replay([log(0, "went to gym")], [quest], D0)[0]
    assert result.xp["strength"] == 3.0
    assert [e["type"] for e in result.events] == ["task_event", "covered_event"]


def test_unfinished_quest_earns_nothing():
    quest = Quest(log_date=D0, title="Gym", stat="strength")
    assert replay([], [quest], D0)[0].total_xp == 0


def test_daily_cap():
    text = ". ".join(["studied 4 hours"] * 60)
    assert replay([log(0, text)], [], D0)[0].xp["intelligence"] == 25


def test_streak_survives_one_rest_day_but_not_two():
    one = replay([log(0, "gym"), log(1, "gym"), log(3, "gym")], [], day(3))
    assert one[2].streaks["strength"] == 2
    assert one[3].streaks["strength"] == 3
    two = replay([log(0, "gym"), log(1, "gym"), log(4, "gym")], [], day(4))
    assert two[3].streaks["strength"] == 0
    assert two[4].streaks["strength"] == 1


def test_today_in_progress_breaks_nothing():
    days = replay([log(0, "gym"), log(1, "gym")], [], day(3))
    assert days[-1].streaks["strength"] == 2


def test_stats_slip_only_after_three_idle_days():
    days = replay([log(0, "gym")], [], day(6))
    values = [d.stats["strength"] for d in days]
    assert values[0] == values[1] == values[2] == values[3]
    assert values[4] == pytest.approx(values[3] - 0.3)
    assert values[6] == values[5]  # today is not over


def test_stats_stay_in_range():
    busy = replay([log(i, "gym 4 hours. ran 5 km. squats") for i in range(700)], [], day(700))
    assert 80 < busy[-1].stats["strength"] < 100
    assert busy[-1].stats["intelligence"] == 20


def test_editing_an_old_day_matches_writing_it_that_way():
    logs = [log(i, "gym") for i in range(5)]
    assert replay(logs, [], day(5)) == replay(list(reversed(logs)), [], day(5))


def test_levels():
    assert level_for(0)["level"] == 1
    assert level_for(24.9)["level"] == 1
    assert level_for(25)["level"] == 2
    assert level_for(75)["rank"] == "Apprentice"
    assert level_for(1_000_000)["next_rank"] is None


def test_achievements_record_the_day_they_were_earned():
    days = replay([log(i, "gym") for i in range(7)], [], day(10))
    earned = {a["id"]: a["unlocked_on"] for a in achievements(days)}
    assert earned["first_entry"] == day(0).isoformat()
    assert earned["streak_7"] == day(6).isoformat()
    assert earned["streak_30"] is None
    assert all(a["progress"] == 0 or a["target"] >= a["progress"] for a in achievements([]))


def test_report_compares_equal_stretches():
    logs = [log(i, "gym") for i in range(9)]  # one full week, then Mon and Tue
    report = build_report(replay(logs, [], day(8)), "week", day(8), day(8))
    assert report["elapsed_days"] == 2 and report["in_progress"]
    assert report["previous_total_xp"] == 3.0 + 3.6
    assert report["total_xp"] == 9.0
    assert report["insights"][0] == "XP is up 36% on the previous week (6.6 to 9)."


def test_report_with_no_data():
    report = build_report([], "month", D0, D0)
    assert report["insights"] == ["Nothing recorded this month."]
    assert len(report["daily"]) == 31
    future = build_report(replay([log(0, "gym")], [], D0), "week", day(30), D0)
    assert future["total_xp"] == 0 and len(future["stats"]) == len(STATS)
