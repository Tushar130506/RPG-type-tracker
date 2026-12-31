import re
from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass(frozen=True)
class Activity:
    name: str
    stat: str
    pattern: re.Pattern
    timed: bool = True  # does "for 2 hours" say how hard it was?


def _activity(name, stat, pattern, timed=True):
    return Activity(name, stat, re.compile(rf"\b(?:{pattern})\b"), timed)


MONEY = r"(?:₹|\$|€|£|\brs\.?\s?\d|\d+\s?(?:rs|rupees|bucks|dollars|euros|pounds)\b)"
TIME = r"(?:hours?|hrs?|h|minutes?|mins?|m)"
_AN_AMOUNT_OF_TIME = rf"(?:[\d.]+|an?|half|the|some|few|couple)\b.*?\b(?:{TIME}|day|morning|afternoon|evening|night|time)\b"


class EventMatcher:
    """Decides what each fragment of the log was about. Keyword-based (v2)."""

    # Add vocabulary here. Whole words only, so "hours" never matches "rs".
    ACTIVITIES = [
        # Strength
        _activity("workout", "strength",
                  r"gym|work(?:ed|ing)? out|work-?outs?|(?<!breathing )exercis(?:e|es|ed|ing)|trained|training"),
        _activity("lifting", "strength",
                  r"lift(?:ed|ing)|weights|deadlifts?|squats?|bench press(?:ed)?|push[- ]?ups?|pull[- ]?ups?|planks?"),
        _activity("cardio", "strength",
                  r"ran(?! (?:out|into|late|errands))|running(?! (?:out|late|low|errands))|(?:a|km|morning|evening) run|jog(?:ged|ging)?|cycled|cycling|swam|swim|swimming|hiked?|hiking|cardio|hiit"),
        _activity("sport", "strength",
                  r"played (?:football|basketball|cricket|badminton|tennis|volleyball|squash)|football|basketball|cricket|badminton|tennis|volleyball|boxing|climbing"),
        # Intelligence
        _activity("study", "intelligence",
                  r"study|studied|studying|revis(?:ed|ing|ion)|homework|assignments?|lectures?|class(?:es)?"),
        _activity("coding", "intelligence",
                  r"code|coded|coding|programm(?:ed|ing)|python|javascript|leetcode|debugg(?:ed|ing)"),
        _activity("reading", "intelligence",
                  r"(?:read|reading)(?! (?:(?:a|my|some|the) )?(?:texts?|messages?|emails?))"),
        _activity("learning", "intelligence",
                  r"learn|learnt|learned|learning|courses?|tutorials?|practi[cs](?:ed|ing)"),
        _activity("project", "intelligence", r"projects?|wrote|writing"),
        # Lifestyle
        _activity("cleaning", "lifestyle",
                  r"cleaned|cleaning|laundry|organi[sz](?:ed|ing)|tid(?:ied|ying)|vacuum(?:ed|ing)?|dishes|declutter(?:ed|ing)?|errands"),
        _activity("cooking", "lifestyle", r"cook|cooked|cooking|meal prep(?:ped|ping)?|baked"),
        _activity("walk", "lifestyle", r"walk|walked|walking|walks"),
        _activity("routine", "lifestyle", r"routine|woke up early|stretch(?:ed|ing)", timed=False),
        # Mental health: things done, never feelings. Feelings are not scored.
        _activity("meditation", "mental_health", r"meditat(?:e|ed|ing|ion)|breathing exercises?"),
        _activity("journaling", "mental_health", r"journal(?:l?ed|l?ing)?|gratitude"),
        _activity("rest", "mental_health",
                  r"slept (?:well|early|(?:for )?[789] hours)|therapy|nap|napped|digital detox", timed=False),
        _activity("connection", "mental_health",
                  r"time with (?:my )?(?:friends?|family|parents)|met (?:my )?(?:a )?friends?|called (?:my )?(?:mom|mum|dad|parents|friends?|family)", timed=False),
        # Financial health
        _activity("budgeting", "financial_health",
                  r"budget(?:ed|ing)?|(?:tracked|reviewed) (?:my )?(?:spending|expenses|finances)", timed=False),
        _activity("debt", "financial_health",
                  r"paid off|(?:cleared|repaid) (?:my |a |the )?(?:debt|loan|credit card)|paid (?:my |the )?(?:rent|bills?|emi|loan|credit card)", timed=False),
        _activity("saving", "financial_health",
                  r"saved (?:some |up )?money|money (?:in|into) savings|(?:in|into|to) (?:my )?savings|invested|investing", timed=False),
    ]
    SAVED_AMOUNT = re.compile(rf"\bsaved (?:(?:about|around) )?(?:₹|\$|€|£|rs\b|[\d.,]+(?! ?(?:{TIME}|files?|%)))")

    # Wanting to, or failing to, is not doing.
    NOT_DONE = re.compile(
        r"\b(?:didn'?t|did not|don'?t|couldn'?t|could not|wasn'?t able|haven'?t|hadn'?t|never|skipp?(?:ed|ing)?|"
        r"missed|forgot|avoided|cancell?ed|should have|should've|supposed to|instead of|too (?:tired|lazy|busy) (?:to|for)|"
        r"(?:want|wanted|need|needed|plan|planned|planning|hope|hoping|going|meant) to|will|tomorrow|no (?:gym|workout|exercise|"
        r"study|studying|coding|reading|walk|cleaning|cooking|training))\b"
    )
    WATCHED = re.compile(r"\bwatch(?:ed|ing)\b")
    SPENDING = re.compile(
        rf"\bspent\b(?! (?:about |around |nearly |almost )?{_AN_AMOUNT_OF_TIME})|\b(?:bought|paid)\b(?! attention)|{MONEY}"
    )
    MOOD = re.compile(
        r"\b(?:anxious|anxiety|stress(?:ed|ful)?|tired|exhausted|overwhelmed|mood|sad|angry|happy|calm|"
        r"distracted|lonely|motivated|great|good|bad|low|felt|feeling)\b"
    )

    HOURS = re.compile(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)\b")
    MINUTES = re.compile(r"(\d+)\s*(?:minutes?|mins?|m)\b")

    @classmethod
    def is_meaningful(cls, text: str) -> bool:
        return any(e["type"] != "ignore_event" for e in cls.classify_segment(text))

    @classmethod
    def find_activities(cls, text: str) -> List[Activity]:
        text = text.lower()
        found = [a for a in cls.ACTIVITIES if a.pattern.search(text)]
        if cls.SAVED_AMOUNT.search(text) and not any(a.name == "saving" for a in found):
            found.append(next(a for a in cls.ACTIVITIES if a.name == "saving"))
        return found

    @classmethod
    def minutes(cls, text: str) -> Optional[float]:
        total = sum(float(h) * 60 for h in cls.HOURS.findall(text))
        total += sum(float(m) for m in cls.MINUTES.findall(text))
        if total:
            return total
        if re.search(r"\bhalf an hour\b", text):
            return 30
        if re.search(r"\ban hour\b", text):
            return 60
        return None

    @classmethod
    def classify_segment(cls, segment: str) -> List[Dict]:
        """One fragment gives one event per stat it touched, or a single
        finance, mental, not_done or ignore event that earns nothing."""
        text = segment.lower().replace("\u2019", "'")
        activities = cls.find_activities(text)
        if cls.WATCHED.search(text):  # watching sport is not playing it
            activities = [a for a in activities if a.stat != "strength"]

        if activities and cls.NOT_DONE.search(text):
            return [{"type": "not_done_event", "raw": segment}]

        if cls.SPENDING.search(text):
            # "bought gym shoes" is spending; "paid rent" is good housekeeping.
            activities = [a for a in activities if a.stat == "financial_health"]
            if not activities:
                return [{"type": "finance_event", "raw": segment}]

        if activities:
            events, seen = [], set()
            for a in activities:
                if a.stat not in seen:
                    seen.add(a.stat)
                    events.append({
                        "type": "task_event",
                        "category": a.stat,
                        "activity": a.name,
                        "minutes": cls.minutes(text) if a.timed else None,
                        "raw": segment,
                    })
            return events

        if cls.MOOD.search(text):
            return [{"type": "mental_event", "raw": segment}]
        return [{"type": "ignore_event", "raw": segment}]

    @classmethod
    def match_events(cls, segments: List[str], completed_quests=()) -> List[Dict]:
        """Events for the whole day. Doing a quest and also writing about it
        counts once: the quest pays, the written line does not."""
        events, covered = [], set()
        for quest in completed_quests:
            events.append({
                "type": "task_event",
                "category": quest.stat,
                "activity": "quest",
                "difficulty": quest.difficulty,
                "raw": quest.title,
                "quest_id": quest.id,
            })
            covered |= {a.name for a in cls.find_activities(quest.title)}

        for segment in segments:
            for event in cls.classify_segment(segment):
                if event.get("activity") in covered:
                    event["type"] = "covered_event"
                events.append(event)
        return events
