from sqlalchemy import Boolean, Column, Date, Integer, String, Text

from db.database import Base

# Only what the user entered is stored. XP, stats, streaks and achievements are
# worked out from it (see core.pipeline.replay).


class DailyLogTable(Base):
    __tablename__ = "daily_log"

    id = Column(Integer, primary_key=True)
    log_date = Column(Date, unique=True, nullable=False)
    raw_text = Column(Text, nullable=False)
    journaled_text = Column(Text)


class QuestTable(Base):
    __tablename__ = "quests"

    id = Column(Integer, primary_key=True)
    log_date = Column(Date, nullable=False, index=True)
    title = Column(String, nullable=False)
    stat = Column(String, nullable=False)
    difficulty = Column(String, nullable=False, default="normal")
    completed = Column(Boolean, nullable=False, default=False)
