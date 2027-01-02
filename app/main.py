from datetime import date, timedelta
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints
from starlette.middleware.trustedhost import TrustedHostMiddleware

from core.event_matching import EventMatcher
from core.models import STATS, DailyLog, Difficulty, Quest, Stat
from core.pipeline import replay
from core.progression import achievements, level_for
from core.reports import build_report
from core.segmentation import SegmentationAgent
from db.database import make_session_factory
from db.schema import DailyLogTable, QuestTable, RepeatTable

STATIC = Path(__file__).parent / "static"
MAP_DAYS = 84

LogText = Annotated[str, StringConstraints(max_length=20_000)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class LogIn(BaseModel):
    raw_text: LogText = ""
    journaled_text: LogText = ""


class QuestIn(BaseModel):
    log_date: date
    title: Title
    stat: Stat
    difficulty: Difficulty = "normal"
    # Weekdays to repeat on, Monday is 0. Empty means just this once.
    repeat_on: set[Annotated[int, Field(ge=0, le=6)]] = set()


class QuestPatch(BaseModel):
    completed: bool


class TextIn(BaseModel):
    text: LogText


def _quest(row: QuestTable) -> Quest:
    return Quest(
        id=row.id, log_date=row.log_date, title=row.title, stat=row.stat,
        difficulty=row.difficulty, completed=row.completed,
        repeat_id=row.repeat_id,
    )


def create_app(db_path=None, today=date.today) -> FastAPI:
    app = FastAPI(title="Life RPG")
    # The app has no login, so only this computer's own addresses may reach it.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    Session = make_session_factory(db_path)

    handing_out = Lock()

    def hand_out_repeats(session):
        """Give every due day up to tomorrow its own copy of each repeating
        quest. Each day is handled once, so a removed copy stays removed."""
        until = today() + timedelta(days=1)
        with handing_out:
            for r in session.query(RepeatTable).filter(RepeatTable.next_date <= until).all():
                while r.next_date <= until:
                    if str(r.next_date.weekday()) in r.weekdays:
                        session.add(QuestTable(
                            log_date=r.next_date, title=r.title, stat=r.stat,
                            difficulty=r.difficulty, completed=False, repeat_id=r.id,
                        ))
                    r.next_date += timedelta(days=1)
            session.commit()

    def load(session):
        hand_out_repeats(session)
        logs = [
            DailyLog(log_date=r.log_date, raw_text=r.raw_text, journaled_text=r.journaled_text)
            for r in session.query(DailyLogTable)
        ]
        quests = [_quest(r) for r in session.query(QuestTable).order_by(QuestTable.id)]
        return logs, quests

    def day_view(session, day: date):
        now = today()
        logs, quests = load(session)
        days = replay(logs, quests, now)
        by_date = {d.log_date: d for d in days}
        latest = days[-1] if days else None
        shown = by_date.get(day)
        log = next((l for l in logs if l.log_date == day), None)
        month_ago = by_date.get(now - timedelta(days=30))

        stats = [
            {
                "stat": s,
                "value": round(latest.stats[s], 1) if latest else 50.0,
                "change": round(latest.stats[s] - month_ago.stats[s], 1) if month_ago else None,
                "streak": latest.streaks[s] if latest else 0,
            }
            for s in STATS
        ]
        return {
            "today": now,
            "date": day,
            "hero": {
                **level_for(sum(d.total_xp for d in days)),
                "ovr": round(sum(s["value"] for s in stats) / len(stats)),
            },
            "stats": stats,
            "log": {
                "raw_text": log.raw_text if log else "",
                "journaled_text": (log.journaled_text or "") if log else "",
            },
            "quests": [q for q in quests if q.log_date == day],
            "can_copy_quests": any(q.log_date < day and q.repeat_id is None for q in quests),
            "repeats": [
                {"id": r.id, "title": r.title, "weekdays": [int(d) for d in r.weekdays]}
                for r in session.query(RepeatTable).order_by(RepeatTable.id)
            ],
            "events": shown.events if shown else [],
            "xp": shown.xp if shown else {s: 0 for s in STATS},
            "map": [
                {
                    "date": d,
                    "xp": by_date[d].total_xp if d in by_date else 0,
                    "logged": d in by_date and by_date[d].logged,
                    "cleared": d in by_date
                    and by_date[d].quests_total > 0
                    and by_date[d].quests_done == by_date[d].quests_total,
                }
                for d in (now - timedelta(days=i) for i in range(MAP_DAYS - 1, -1, -1))
            ],
            "achievements": achievements(days),
        }

    def not_future(day: date):
        if day > today():
            raise HTTPException(422, "That day hasn't happened yet.")

    def get_quest(session, quest_id: int) -> QuestTable:
        row = session.get(QuestTable, quest_id)
        if row is None:
            raise HTTPException(404, "That quest no longer exists.")
        return row

    @app.get("/api/day/{day}")
    def read_day(day: date):
        with Session() as session:
            return day_view(session, day)

    @app.get("/api/today")
    def read_today():
        with Session() as session:
            return day_view(session, today())

    @app.put("/api/day/{day}/log")
    def save_log(day: date, body: LogIn):
        not_future(day)
        with Session() as session:
            row = session.query(DailyLogTable).filter_by(log_date=day).one_or_none()
            if not body.raw_text.strip() and not body.journaled_text.strip():
                if row:
                    session.delete(row)
            else:
                if row is None:
                    row = DailyLogTable(log_date=day)
                    session.add(row)
                row.raw_text = body.raw_text
                row.journaled_text = body.journaled_text
            session.commit()
            return day_view(session, day)

    @app.post("/api/parse")
    def parse(body: TextIn):
        """What the engine would make of this text, without saving it."""
        return EventMatcher.match_events(SegmentationAgent.segment(body.text))

    @app.post("/api/quests", status_code=201)
    def add_quest(body: QuestIn):
        with Session() as session:
            quest = body.model_dump(exclude={"repeat_on"})
            if body.repeat_on:
                start = quest.pop("log_date")
                weekdays = "".join(str(d) for d in sorted(body.repeat_on))
                session.add(RepeatTable(**quest, weekdays=weekdays, next_date=start))
            else:
                session.add(QuestTable(**quest, completed=False))
            session.commit()
            return day_view(session, body.log_date)

    @app.patch("/api/quests/{quest_id}")
    def update_quest(quest_id: int, body: QuestPatch):
        with Session() as session:
            row = get_quest(session, quest_id)
            if body.completed:
                not_future(row.log_date)
            row.completed = body.completed
            day = row.log_date
            session.commit()
            return day_view(session, day)

    @app.delete("/api/quests/{quest_id}")
    def delete_quest(quest_id: int):
        with Session() as session:
            row = get_quest(session, quest_id)
            day = row.log_date
            session.delete(row)
            session.commit()
            return day_view(session, day)

    @app.delete("/api/repeats/{repeat_id}")
    def stop_repeating(repeat_id: int, day: date):
        """Stop from tomorrow on. Today's copy and all past ones stay."""
        with Session() as session:
            row = session.get(RepeatTable, repeat_id)
            if row is None:
                raise HTTPException(404, "That quest has already stopped repeating.")
            copies = session.query(QuestTable).filter_by(repeat_id=repeat_id)
            copies.filter(QuestTable.log_date > today()).delete()
            copies.update({"repeat_id": None})
            session.delete(row)
            session.commit()
            return day_view(session, day)

    @app.post("/api/day/{day}/quests/copy")
    def copy_quests(day: date):
        """Bring over the one-off quests of the last day that had any.
        Repeating ones come back by themselves."""
        with Session() as session:
            last: Optional[QuestTable] = (
                session.query(QuestTable)
                .filter(QuestTable.log_date < day, QuestTable.repeat_id.is_(None))
                .order_by(QuestTable.log_date.desc()).first()
            )
            if last is None:
                raise HTTPException(404, "There are no earlier quests to copy.")
            existing = {q.title for q in session.query(QuestTable).filter_by(log_date=day)}
            source = session.query(QuestTable).filter_by(log_date=last.log_date, repeat_id=None).order_by(QuestTable.id)
            for q in source.all():
                if q.title not in existing:
                    session.add(QuestTable(
                        log_date=day, title=q.title, stat=q.stat,
                        difficulty=q.difficulty, completed=False,
                    ))
            session.commit()
            return day_view(session, day)

    @app.get("/api/report/{period}/{day}")
    def report(period: Literal["week", "month"], day: date):
        with Session() as session:
            return build_report(replay(*load(session), today()), period, day, today())

    app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
    return app
