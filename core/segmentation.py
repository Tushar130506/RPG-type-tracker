import re
from typing import List

from core.event_matching import EventMatcher


class SegmentationAgent:
    """Splits free text into small fragments, one action each. Rule-based."""

    # Commas and full stops inside numbers (1,200 or 2.5) are not boundaries.
    BOUNDARY = re.compile(
        r"[!?;\n]+|(?<!\d)[.,]|[.,](?!\d)|\b(?:and then|and|but|then)\b"
    )
    FEELING_WORDS = {"felt", "feel", "am", "was", "got", "became"}

    @classmethod
    def segment(cls, text: str) -> List[str]:
        if not text:
            return []

        text = text.lower().replace("\u2019", "'").replace("\r", "\n")
        parts = [p.strip(" \t-*\u2022") for p in cls.BOUNDARY.split(text)]

        merged: List[str] = []
        for part in parts:
            if not part:
                continue
            # A tiny fragment belongs to the one before it, unless it means
            # something on its own ("gym, study" is two actions).
            standalone = (
                len(part.split()) > 2
                or cls.FEELING_WORDS & set(part.split())
                or EventMatcher.is_meaningful(part)
            )
            if merged and not standalone:
                merged[-1] += " " + part
            else:
                merged.append(part)
        return merged
