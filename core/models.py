from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel

Stat = Literal[
    "strength", "intelligence", "lifestyle", "mental_health", "financial_health"
]
Difficulty = Literal["easy", "normal", "hard", "very_hard"]

STATS = (
    "strength",
    "intelligence",
    "lifestyle",
    "mental_health",
    "financial_health",
)


class DailyLog(BaseModel):
    log_date: date
    raw_text: str
    journaled_text: Optional[str] = None


class Quest(BaseModel):
    """A task planned for a day. It earns XP once completed."""

    id: Optional[int] = None
    log_date: date
    title: str
    stat: Stat
    difficulty: Difficulty = "normal"
    completed: bool = False
    repeat_id: Optional[int] = None


@dataclass
class DayResult:
    """Everything the engine worked out for one calendar day."""

    log_date: date
    logged: bool
    events: List[dict] = field(default_factory=list)
    xp: Dict[str, float] = field(default_factory=dict)
    stats: Dict[str, float] = field(default_factory=dict)
    streaks: Dict[str, int] = field(default_factory=dict)
    comebacks: List[str] = field(default_factory=list)
    quests_done: int = 0
    quests_total: int = 0

    @property
    def total_xp(self) -> float:
        return round(sum(self.xp.values()), 2)
