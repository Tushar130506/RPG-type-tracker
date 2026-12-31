import sqlite3
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

TODAY = date(2026, 3, 10)
YESTERDAY, TOMORROW = TODAY - timedelta(days=1), TODAY + timedelta(days=1)


@pytest.fixture
def db(tmp_path):
    return tmp_path / "test.db"


@pytest.fixture
def api(db):
    return TestClient(create_app(db, lambda: TODAY), base_url="http://localhost")


def add(api, day=TODAY, title="Workout", **extra):
    body = {"log_date": str(day), "title": title, "stat": "strength", **extra}
    return api.post("/api/quests", json=body)


def test_empty_start(api):
    view = api.get("/api/today").json()
    assert view["hero"]["level"] == 1 and view["hero"]["ovr"] == 50
    assert len(view["map"]) == 84
    assert "Life RPG" in api.get("/").text


def test_log_survives_restart(api, db):
    api.put(f"/api/day/{TODAY}/log", json={"raw_text": "went to gym", "journaled_text": "ok"})
    again = TestClient(create_app(db, lambda: TODAY), base_url="http://localhost")
    view = again.get(f"/api/day/{TODAY}").json()
    assert view["log"] == {"raw_text": "went to gym", "journaled_text": "ok"}
    assert view["xp"]["strength"] == 3.0


def test_saving_twice_does_not_pay_twice_and_clearing_removes_it(api):
    for _ in range(2):
        view = api.put(f"/api/day/{TODAY}/log", json={"raw_text": "gym"}).json()
    assert view["hero"]["total_xp"] == 3.0
    view = api.put(f"/api/day/{TODAY}/log", json={"raw_text": " "}).json()
    assert view["hero"]["total_xp"] == 0


def test_quest_lifecycle(api):
    quest = add(api).json()["quests"][0]
    assert api.patch(f"/api/quests/{quest['id']}", json={"completed": True}).json()["hero"]["total_xp"] == 3.0
    assert api.patch(f"/api/quests/{quest['id']}", json={"completed": False}).json()["hero"]["total_xp"] == 0
    assert api.delete(f"/api/quests/{quest['id']}").json()["quests"] == []
    assert api.delete(f"/api/quests/{quest['id']}").status_code == 404


def test_tomorrow_can_be_planned_but_not_done(api):
    quest = add(api, TOMORROW).json()["quests"][0]
    assert api.patch(f"/api/quests/{quest['id']}", json={"completed": True}).status_code == 422
    assert api.put(f"/api/day/{TOMORROW}/log", json={"raw_text": "gym"}).status_code == 422
    assert api.get("/api/today").json()["hero"]["total_xp"] == 0


def test_copy_quests_skips_ones_already_there(api):
    assert api.post(f"/api/day/{TODAY}/quests/copy").status_code == 404
    add(api, YESTERDAY, "Workout")
    add(api, YESTERDAY, "Read", stat="intelligence")
    add(api, TODAY, "Workout")
    quests = api.post(f"/api/day/{TODAY}/quests/copy").json()["quests"]
    assert [q["title"] for q in quests] == ["Workout", "Read"]


def test_bad_input_is_refused(api):
    assert add(api, title="  ").status_code == 422
    assert add(api, stat="luck").status_code == 422
    assert api.get("/api/report/year/2026-03-10").status_code == 422


def test_other_hosts_are_refused(api):
    assert api.get("/api/today", headers={"host": "evil.example"}).status_code == 400


def test_parse_saves_nothing(api):
    assert api.post("/api/parse", json={"text": "gym"}).json()[0]["category"] == "strength"
    assert api.get("/api/today").json()["hero"]["total_xp"] == 0


def test_reports(api):
    api.put(f"/api/day/{TODAY}/log", json={"raw_text": "gym"})
    for period in ("week", "month"):
        assert api.get(f"/api/report/{period}/{TODAY}").json()["total_xp"] == 3.0


DAILY = [0, 1, 2, 3, 4, 5, 6]


def titles(api, day):
    return [q["title"] for q in api.get(f"/api/day/{day}").json()["quests"]]


@pytest.fixture
def clock(db):
    """An app whose date can be moved: clock(day) gives a client on that day."""
    now = [TODAY]
    client = TestClient(create_app(db, lambda: now[0]), base_url="http://localhost")

    def at(day):
        now[0] = day
        return client

    return at


def test_repeat_shows_once_a_day_and_fills_days_the_app_was_closed(clock):
    add(clock(TODAY), repeat_on=DAILY)
    later = clock(TODAY + timedelta(days=5))
    for n in range(7):
        assert titles(later, TODAY + timedelta(days=n)) == ["Workout"]
    assert titles(later, YESTERDAY) == []
    report = later.get(f"/api/report/month/{TODAY}").json()
    assert (report["quests_done"], report["quests_total"]) == (0, 6)


def test_repeat_on_chosen_days(clock):  # TODAY is a Tuesday
    add(clock(TODAY), repeat_on=[0, 3])
    api = clock(TODAY + timedelta(days=7))
    due = [n for n in range(8) if titles(api, TODAY + timedelta(days=n))]
    assert due == [2, 6]
    assert add(api, repeat_on=[7]).status_code == 422


def test_copies_are_independent(clock):
    quest = add(clock(TODAY), repeat_on=DAILY).json()["quests"][0]
    clock(TODAY).patch(f"/api/quests/{quest['id']}", json={"completed": True})
    api = clock(TOMORROW)
    copy = api.get(f"/api/day/{TOMORROW}").json()["quests"][0]
    assert not copy["completed"]
    api.delete(f"/api/quests/{copy['id']}")
    assert titles(api, TOMORROW) == []  # and it is not handed out again
    assert titles(api, TOMORROW + timedelta(days=1)) == ["Workout"]


def test_stop_repeating_keeps_today_and_history(clock):
    add(clock(YESTERDAY), YESTERDAY, repeat_on=DAILY)
    api = clock(TODAY)
    repeat = api.get("/api/today").json()["repeats"][0]
    view = api.delete(f"/api/repeats/{repeat['id']}?day={TODAY}").json()
    assert view["repeats"] == [] and len(view["quests"]) == 1
    assert titles(api, YESTERDAY) == ["Workout"]
    assert titles(clock(TOMORROW), TOMORROW) == []
    assert api.delete(f"/api/repeats/{repeat['id']}?day={TODAY}").status_code == 404


def test_copy_leaves_repeats_alone(clock):
    add(clock(TODAY), repeat_on=DAILY)
    add(clock(TODAY), title="Read")
    api = clock(TOMORROW)
    api.post(f"/api/day/{TOMORROW}/quests/copy")
    assert sorted(titles(api, TOMORROW)) == ["Read", "Workout"]


def test_older_database_still_opens(db):
    with sqlite3.connect(db) as old:
        old.execute(
            "CREATE TABLE quests (id INTEGER PRIMARY KEY, log_date DATE NOT NULL, title VARCHAR NOT NULL,"
            " stat VARCHAR NOT NULL, difficulty VARCHAR NOT NULL, completed BOOLEAN NOT NULL)"
        )
        old.execute("INSERT INTO quests VALUES (1, '2026-03-10', 'Old', 'strength', 'normal', 1)")
    api = TestClient(create_app(db, lambda: TODAY), base_url="http://localhost")
    assert titles(api, TODAY) == ["Old"]
    assert add(api, repeat_on=DAILY).status_code == 201
