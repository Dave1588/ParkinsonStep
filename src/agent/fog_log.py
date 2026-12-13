"""The caregiver-facing freezing log: four simulated weeks of freezes, in the `fog_log` table of the event database.

Why simulated: the live demo replays minutes of Daphnet at up to 20x, so its cues all fall within a few minutes of
wall-clock time, and Daphnet has no labels for where freezing happened. A week-level report needs dates, times of
day and situations, so this module generates them with a fixed seed. Every row carries `source = 'simulated'` and
every answer built on it cites it as simulated. The assumptions, all stated here:

- Freezes per day ~ Poisson(DAILY_RATE); one day of the last week (ANOMALY_DAY_OFFSET days before the end) is a
  bad day (e.g. a missed dose) with Poisson(ANOMALY_RATE) freezes lasting longer.
- Time of day: more freezes in the early morning and evening, when medication tends to wear off (card 03,
  `knowledge/03-fog-medication.md`, describes freezing as more common in the off state).
- Situations: turning, doorways, starting to walk, narrow spaces and dual tasks, the triggers in card 02
  (`knowledge/02-fog-triggers.md`); proportions are an assumption, not a measurement.
- Duration: log-normal, median about 5 s (most freezes are brief, card 01); clipped to 1-60 s.
- Cued: whether the insole cued it, with probability CUE_RATE = the share of freezing events the full system
  detected at least once in the LOSO experiment (`results/summary.md`).

Run: python -m src.agent.simulate  (writes data/events.db; replaces any earlier simulated log).
"""

import sqlite3
from datetime import date, datetime, time, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

EVENTS_DB = Path(__file__).resolve().parents[2] / "data" / "events.db"
SEED = 42
DAYS = 28
DAILY_RATE = 5.0
ANOMALY_RATE = 14.0
ANOMALY_DAY_OFFSET = 3
CUE_RATE = 0.764

CONTEXTS = {"轉身": 0.30, "通過門口": 0.20, "起步": 0.20, "狹窄空間": 0.12, "雙重任務": 0.10, "直線行走": 0.08}
# (first hour, last hour exclusive, weight): early morning and evening weigh more (wearing-off).
_HOUR_BANDS = [(6, 8, 0.30), (8, 12, 0.20), (12, 17, 0.15), (17, 21, 0.30), (21, 23, 0.05)]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS fog_log (
    occurred_at TEXT NOT NULL,
    context TEXT NOT NULL,
    duration_s REAL NOT NULL,
    cued INTEGER NOT NULL,
    source TEXT NOT NULL
);
"""


def simulate_log(end: date | None = None, *, days: int = DAYS, seed: int = SEED) -> pd.DataFrame:
    """`days` days of freezes ending on `end` (default today), sorted by time."""
    end = end or date.today()
    rng = np.random.default_rng(seed)
    bands = np.array([w for *_, w in _HOUR_BANDS])
    rows = []
    for i in range(days):
        day = end - timedelta(days=days - 1 - i)
        bad = i == days - 1 - ANOMALY_DAY_OFFSET
        for _ in range(rng.poisson(ANOMALY_RATE if bad else DAILY_RATE)):
            first, last, _w = _HOUR_BANDS[rng.choice(len(_HOUR_BANDS), p=bands / bands.sum())]
            moment = datetime.combine(day, time(int(rng.integers(first, last)), int(rng.integers(0, 60))))
            duration = float(np.clip(rng.lognormal(np.log(5.0) + (0.8 if bad else 0.0), 0.6), 1.0, 60.0))
            rows.append((moment, str(rng.choice(list(CONTEXTS), p=list(CONTEXTS.values()))),
                         round(duration, 1), bool(rng.random() < CUE_RATE)))
    log = pd.DataFrame(rows, columns=["occurred_at", "context", "duration_s", "cued"])
    return log.assign(source="simulated").sort_values("occurred_at", kind="stable").reset_index(drop=True)


def save_log(log: pd.DataFrame, path: Path = EVENTS_DB) -> None:
    """Replace the `fog_log` table with `log`."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as db:
        db.executescript(_SCHEMA)
        db.execute("DELETE FROM fog_log")
        db.executemany("INSERT INTO fog_log VALUES (?, ?, ?, ?, ?)",
                       [(f"{r.occurred_at:%Y-%m-%d %H:%M}", r.context, float(r.duration_s), int(r.cued), r.source)
                        for r in log.itertuples()])
    # sqlite3's context manager commits but does not close.
    db.close()


def load_log(path: Path = EVENTS_DB) -> pd.DataFrame:
    """The `fog_log` table; empty (with the right columns) when the database or table does not exist yet."""
    columns = ["occurred_at", "context", "duration_s", "cued", "source"]
    if not Path(path).exists():
        return _typed(pd.DataFrame(columns=columns))
    db = sqlite3.connect(path)
    try:
        db.executescript(_SCHEMA)
        log = pd.read_sql_query("SELECT * FROM fog_log ORDER BY occurred_at", db)
    finally:
        db.close()
    return _typed(log)


def _typed(log: pd.DataFrame) -> pd.DataFrame:
    return log.astype({"context": str, "duration_s": float, "source": str}).assign(
        occurred_at=pd.to_datetime(log["occurred_at"]), cued=log["cued"].astype(bool))
