from datetime import date
from typing import Dict, Iterable, List

from core.models import STATS


class StateManager:
    """The character's running state, advanced one calendar day at a time."""

    START_STAT = 50.0
    STAT_FLOOR = 20.0
    STAT_GAIN = 0.10        # stat points per XP at 50; shrinks towards 100

    GRACE_DAYS = 3          # idle days before a stat starts to slip
    DECAY_PER_DAY = 0.3
    REST_DAYS = 1           # missed days in a row that a streak survives
    COMEBACK_DAYS = 14

    def __init__(self, start_date: date):
        self.start_date = start_date
        self.stats = {s: self.START_STAT for s in STATS}
        self.streak_count = {s: 0 for s in STATS}
        self.last_active_day = {s: None for s in STATS}
        self.weekly_xp: Dict[str, List[float]] = {s: [] for s in STATS}

    # --- Streaks ---------------------------------------------------------

    def update_streaks(self, active: Iterable[str], day: date, finished=True) -> List[str]:
        """Advance streaks. Returns stats picked up again after a long break.
        `finished` is False for today: a day still in progress breaks nothing."""
        comebacks = []
        for stat in STATS:
            last = self.last_active_day[stat]
            missed = (day - last).days - 1 if last else 0
            if stat in active:
                if last and missed <= self.REST_DAYS:
                    self.streak_count[stat] += 1
                else:
                    self.streak_count[stat] = 1
                if missed >= self.COMEBACK_DAYS:
                    comebacks.append(stat)
                self.last_active_day[stat] = day
            elif last and missed + (1 if finished else 0) > self.REST_DAYS:
                self.streak_count[stat] = 0
        return comebacks

    def get_consistency_multiplier(self, stat: str) -> float:
        streak = self.streak_count[stat]
        if streak >= 5:
            return 1.5
        if streak >= 3:
            return 1.35
        if streak == 2:
            return 1.2
        return 1.0

    # --- Caps ------------------------------------------------------------

    def apply_daily_caps(self, xp: Dict[str, float]) -> Dict[str, float]:
        """Over 18 XP in a stat counts 60%, and 25 a day is the limit."""
        return {
            s: round(min(18 + (v - 18) * 0.6, 25) if v > 18 else v, 2)
            for s, v in xp.items()
        }

    def apply_weekly_caps(self, xp: Dict[str, float]) -> Dict[str, float]:
        """A day far above the past week's usual (1.8 times) loses 30% of the
        excess. Only active days set the usual, and it takes three of them."""
        adjusted = {}
        for stat, amount in xp.items():
            active = [v for v in self.weekly_xp[stat] if v > 0]
            if len(active) >= 3:
                threshold = sum(active) / len(active) * 1.8
                if amount > threshold:
                    amount -= (amount - threshold) * 0.30
            adjusted[stat] = round(amount, 2)
        return adjusted

    # --- Stats -----------------------------------------------------------

    def apply_xp(self, xp: Dict[str, float], day: date, finished=True):
        for stat, amount in xp.items():
            if amount > 0:
                headroom = (100 - self.stats[stat]) / 50
                self.stats[stat] += amount * self.STAT_GAIN * headroom
            elif finished:
                last = self.last_active_day[stat]
                idle = (day - last).days if last else (day - self.start_date).days + 1
                if idle > self.GRACE_DAYS:
                    self.stats[stat] = max(self.STAT_FLOOR, self.stats[stat] - self.DECAY_PER_DAY)
            self.weekly_xp[stat] = (self.weekly_xp[stat] + [amount])[-7:]
