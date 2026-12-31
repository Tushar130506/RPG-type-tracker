"""Weekly and monthly reports. Plain statements backed by numbers, no cheering."""

import calendar
from collections import Counter
from datetime import date, timedelta
from typing import Dict, List, Tuple

from core.models import STATS, DayResult

LABELS = {
    "strength": "Strength",
    "intelligence": "Intelligence",
    "lifestyle": "Lifestyle",
    "mental_health": "Mental health",
    "financial_health": "Financial health",
}


def bounds(period: str, day: date) -> Tuple[date, date]:
    if period == "week":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=6)
    last = calendar.monthrange(day.year, day.month)[1]
    return day.replace(day=1), day.replace(day=last)


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def build_report(days: List[DayResult], period: str, day: date, today: date) -> Dict:
    start, end = bounds(period, day)
    shown_until = min(end, today)
    by_date = {d.log_date: d for d in days}
    elapsed = max(0, (shown_until - start).days + 1)

    # Compare like with like: three days into a week, look at three days of
    # the week before.
    prev_start, prev_end = bounds(period, start - timedelta(days=1))
    prev_until = min(prev_end, prev_start + timedelta(days=elapsed - 1))

    current = [d for d in days if start <= d.log_date <= shown_until]
    previous = [d for d in days if prev_start <= d.log_date <= prev_until]
    has_previous = bool(days) and days[0].log_date <= prev_start and elapsed > 0
    before = by_date.get(start - timedelta(days=1))

    stats = []
    for stat in STATS:
        value = current[-1].stats[stat] if current else None
        baseline = before.stats[stat] if before else 50.0
        stats.append({
            "stat": stat,
            "xp": round(sum(d.xp[stat] for d in current), 1),
            "previous_xp": round(sum(d.xp[stat] for d in previous), 1) if has_previous else None,
            "active_days": sum(d.xp[stat] > 0 for d in current),
            "value": round(value, 1) if value is not None else None,
            "change": round(value - baseline, 1) if value is not None else None,
        })

    total = round(sum(s["xp"] for s in stats), 1)
    previous_total = round(sum(d.total_xp for d in previous), 1) if has_previous else None
    done = sum(d.quests_done for d in current)
    planned = sum(d.quests_total for d in current)
    activities = Counter(
        e["activity"] for d in current for e in d.events
        if e["type"] == "task_event" and e["activity"] != "quest"
    )

    insights, adjustments = _read(
        current, stats, total, previous_total, done, planned, elapsed, period
    )
    return {
        "period": period,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "elapsed_days": elapsed,
        "in_progress": start <= today <= end,
        "total_xp": total,
        "previous_total_xp": previous_total,
        "days_logged": sum(d.logged for d in current),
        "quests_done": done,
        "quests_total": planned,
        "stats": stats,
        "top_activities": [{"name": n, "count": c} for n, c in activities.most_common(5)],
        "daily": [
            {"date": x.isoformat(), "xp": by_date[x].total_xp if x in by_date else 0,
             "future": x > today}
            for x in (start + timedelta(days=i) for i in range((end - start).days + 1))
        ],
        "insights": insights,
        "adjustments": adjustments,
    }


def _read(current, stats, total, previous_total, done, planned, elapsed, period):
    if total == 0:
        return (
            [f"No XP earned this {period}."] if current else [f"Nothing recorded this {period}."],
            ["Log one action, however small. There is nothing to compare until then."],
        )

    insights, adjustments = [], []

    if previous_total:
        change = round((total - previous_total) / previous_total * 100)
        if abs(change) < 10:
            insights.append(f"XP held steady against the previous {period} ({total:g} and {previous_total:g}).")
        else:
            word = "up" if change > 0 else "down"
            insights.append(f"XP is {word} {abs(change)}% on the previous {period} ({previous_total:g} to {total:g}).")

    top = max(stats, key=lambda s: s["xp"])
    share = round(top["xp"] / total * 100)
    if share >= 50:
        insights.append(f"{LABELS[top['stat']]} made up {share}% of all XP.")
    else:
        insights.append(f"{LABELS[top['stat']]} led with {top['xp']:g} XP over {_plural(top['active_days'], 'active day')}.")

    best = max(current, key=lambda d: d.total_xp)
    if best.total_xp >= total * 0.5 and elapsed >= 4:
        insights.append(f"Half or more of the XP came from one day, {best.log_date:%A} {best.log_date.day} {best.log_date:%B}.")
        adjustments.append("Spread effort over more days. Streaks pay more than one big push.")

    if period == "month" and elapsed >= 21:
        by_weekday: Dict[int, List[float]] = {}
        for d in current:
            by_weekday.setdefault(d.log_date.weekday(), []).append(d.total_xp)
        averages = {w: sum(v) / len(v) for w, v in by_weekday.items() if len(v) >= 3}
        if len(averages) == 7:
            low = min(averages, key=averages.get)
            if averages[low] < sum(averages.values()) / 7 * 0.5:
                name = calendar.day_name[low]
                insights.append(f"{name}s are the weakest day, averaging {averages[low]:.1f} XP.")
                adjustments.append(f"Plan one easy quest for {name}s, or accept them as rest days.")

    if planned:
        rate = round(done / planned * 100)
        insights.append(f"{done} of {_plural(planned, 'planned quest')} completed ({rate}%).")
        if planned >= 5 and rate < 50:
            adjustments.append("Plan fewer quests. More than half went unfinished.")

    slipping = [s for s in stats if s["change"] is not None and s["change"] <= -0.3]
    if slipping:
        worst = min(slipping, key=lambda s: s["change"])
        insights.append(f"{LABELS[worst['stat']]} slipped {abs(worst['change']):g} points.")
        adjustments.append(f"One {LABELS[worst['stat']].lower()} action every three days stops the slide.")

    logged = sum(d.logged for d in current)
    if elapsed >= 5 and logged < elapsed * 0.5:
        insights.append(f"Only {logged} of {elapsed} days have a log, so this report may miss things.")

    if not adjustments:
        adjustments.append("No change needed. Keep the current pace.")
    return insights, adjustments
