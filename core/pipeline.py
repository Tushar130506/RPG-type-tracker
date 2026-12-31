from datetime import date, timedelta
from typing import Dict, Iterable, List, Optional

from core.event_matching import EventMatcher
from core.models import STATS, DailyLog, DayResult, Quest
from core.segmentation import SegmentationAgent
from core.state import StateManager
from core.xp_engine import XPEngine


class DailyPipeline:

    def __init__(self, state: StateManager):
        self.state = state
        self.xp_engine = XPEngine()

    def process_day(
        self,
        day: date,
        log: Optional[DailyLog] = None,
        quests: Iterable[Quest] = (),
        finished: bool = True,
    ) -> DayResult:
        """Text and quests in, XP out, state moved on. Call it for every
        calendar day in order, including the empty ones."""
        quests = list(quests)
        completed = [q for q in quests if q.completed]

        segments = SegmentationAgent.segment(log.raw_text if log else "")
        events = EventMatcher.match_events(segments, completed)
        active = {e["category"] for e in events if e["type"] == "task_event"}

        comebacks = self.state.update_streaks(active, day, finished)
        events = self.xp_engine.calculate_xp(
            events, {s: self.state.get_consistency_multiplier(s) for s in STATS}
        )

        xp = {s: 0.0 for s in STATS}
        for event in events:
            if event["type"] == "task_event":
                xp[event["category"]] += event["xp"]
        xp = self.state.apply_weekly_caps(self.state.apply_daily_caps(xp))
        self.state.apply_xp(xp, day, finished)

        return DayResult(
            log_date=day,
            logged=bool(log and log.raw_text.strip()),
            events=events,
            xp=xp,
            stats=dict(self.state.stats),
            streaks=dict(self.state.streak_count),
            comebacks=comebacks,
            quests_done=len(completed),
            quests_total=len(quests),
        )


def replay(logs: List[DailyLog], quests: List[Quest], today: date) -> List[DayResult]:
    """Rebuild the whole history from what was written down.

    Only logs and quests are stored. Everything else is worked out from them,
    so editing an old day always gives the same result as having written it
    that way in the first place.
    """
    log_by_day = {l.log_date: l for l in logs if l.log_date <= today}
    quests_by_day: Dict[date, List[Quest]] = {}
    for q in quests:
        if q.log_date <= today:
            quests_by_day.setdefault(q.log_date, []).append(q)

    days = set(log_by_day) | set(quests_by_day)
    if not days:
        return []

    day = min(days)
    pipeline = DailyPipeline(StateManager(day))
    results = []
    while day <= today:
        results.append(pipeline.process_day(
            day, log_by_day.get(day), quests_by_day.get(day, ()), finished=day < today
        ))
        day += timedelta(days=1)
    return results
