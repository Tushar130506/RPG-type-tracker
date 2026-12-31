# Life RPG

A private life tracker that plays like a retro pixel game. Write what you did in
plain words, and it becomes XP, levels, streaks and honest reports. Everything
runs and stays on your computer.

## Start it

Needs Python 3.11 or newer.

```bash
pip install -r requirements.txt
```

```bash
python run.py
```

It opens at http://localhost:8000. Use `--port 9000` if that port is taken.

## What it does

- **Log**: write "went to the gym, studied for 2 hours, didn't cook". As you type
  you see how each part is read. Things you skipped or only plan to do earn nothing.
- **Quests**: plan tasks for today or any day ahead, tick them off, or copy the
  last set. They can repeat every day or on chosen weekdays; a repeat you miss
  counts as unfinished in reports. Writing about a quest you completed doesn't pay twice.
- **World map**: the ground is your last 12 weeks. Taller ground is more XP, a flag
  means every quest was done. Click a day to open it.
- **Reports**: weekly and monthly, with comparisons, patterns and adjustments.
- **Levels, ranks and trophies**: your character's gear changes with rank.

## Rules

| Rule | How it works |
|---|---|
| Effort | Strength and intelligence actions are worth 3, the other stats 2 |
| Difficulty | x0.8 to x1.6. Quests set their own; logged actions go by duration (under 20 min, under 90 min, under 3 h, longer) |
| Consistency | x1.0, x1.2 at a 2-day streak, x1.35 at 3, x1.5 at 5 |
| Streaks | Survive one missed day in a row, not two. Only active days are counted |
| Repeats | Each further action for the same stat that day is worth 15% less, down to 40% |
| Daily cap | XP over 18 in one stat counts 60%, with a maximum of 25 |
| Weekly cap | A day over 1.8 times your usual active day loses 30% of the excess |
| Stats | Start at 50 and show current form. After 3 idle days they slip 0.3 a day, never below 20 |
| Levels | Count lifetime XP and never fall. Level n to n+1 costs n x 25 XP |

Spending and moods are recognised and noted, but never scored. Private notes are
stored and never read by the engine.

## Your data

Everything is in one file, `life_rpg.db`, in this folder. Copy it to back up.
Set `LIFE_RPG_DB` to keep it somewhere else. The app only answers to this computer
and makes no outside requests.

Only your logs and quests are stored. XP, stats and trophies are recalculated from
them, so you can fix an old day at any time. It also means that changing a rule
changes past results.

## Code

| Path | What it holds |
|---|---|
| `core/segmentation.py` | Splits the log into single actions |
| `core/event_matching.py` | Recognises them. Add your own words to `ACTIVITIES` |
| `core/xp_engine.py`, `core/state.py` | XP, streaks, caps, decay |
| `core/pipeline.py` | One day from text to XP, and the replay of all days |
| `core/progression.py`, `core/reports.py` | Levels, trophies, reports |
| `app/` | FastAPI server and the pixel interface (no build step) |

```bash
pip install -r requirements-dev.txt
```

```bash
python -m pytest
```

## Philosophy

Consistency over intensity. Patterns over feelings. Data over motivation. No
inflated XP, no judgment, no spam rewards.

## Ideas for later

- Mood trends and spending totals
- Smarter reading of logs with a local language model

Fonts: Pixelify Sans, Silkscreen and Press Start 2P, under the SIL Open Font License
(see `app/static/fonts`).
