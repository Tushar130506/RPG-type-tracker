from collections import Counter
from typing import Dict, List


class XPEngine:

    DIFFICULTY_MULTIPLIER = {
        "easy": 0.8,
        "normal": 1.0,
        "hard": 1.3,
        "very_hard": 1.6,
    }

    EFFORT = {
        "strength": 3,
        "intelligence": 3,
        "lifestyle": 2,
        "mental_health": 2,
        "financial_health": 2,
    }

    def get_difficulty(self, event: Dict) -> str:
        """Quests carry their own difficulty. Logged actions are judged by how
        long they took, when the log says so."""
        if event.get("difficulty"):
            return event["difficulty"]

        minutes = event.get("minutes")
        if minutes is not None:
            if minutes < 20:
                return "easy"
            if minutes < 90:
                return "normal"
            if minutes < 180:
                return "hard"
            return "very_hard"

        return "easy" if event["category"] == "lifestyle" else "normal"

    @staticmethod
    def decay(times_already_done: int) -> float:
        """Each further action for the same stat on the same day is worth 15%
        less, down to 40%."""
        return max(0.4, 1 - times_already_done * 0.15)

    def calculate_xp(self, events: List[Dict], multipliers: Dict[str, float]) -> List[Dict]:
        """Returns the events, each with its XP and how it was reached."""
        done = Counter()
        scored = []
        for event in events:
            if event["type"] != "task_event":
                scored.append({**event, "xp": 0})
                continue
            stat = event["category"]
            difficulty = self.get_difficulty(event)
            xp = (
                self.EFFORT[stat]
                * self.DIFFICULTY_MULTIPLIER[difficulty]
                * multipliers.get(stat, 1.0)
                * self.decay(done[stat])
            )
            done[stat] += 1
            scored.append({**event, "difficulty": difficulty, "xp": round(xp, 2)})
        return scored
