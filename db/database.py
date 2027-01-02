import os
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "life_rpg.db"

Base = declarative_base()


def make_session_factory(path=None):
    """Open (and create if needed) the database, by default life_rpg.db in the
    project folder. Set LIFE_RPG_DB to keep it elsewhere."""
    import db.schema  # noqa: F401  registers the tables

    path = path or os.environ.get("LIFE_RPG_DB") or DEFAULT_PATH
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    # Databases from before repeating quests lack this column.
    if "repeat_id" not in {c["name"] for c in inspect(engine).get_columns("quests")}:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE quests ADD COLUMN repeat_id INTEGER"))
    return sessionmaker(bind=engine)
