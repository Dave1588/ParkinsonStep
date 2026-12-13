"""SQLite event database written by the live demo, read by the dashboard and the caregiver agent.

Tables
- sessions: one row per demo run (subject, speed, transport, latency summary).
- windows:  every window verdict (probability, smoothed, alarm, truth, latency).
- cues:     one row per cue, i.e. per alarm episode: when it fired, its latency,
            until when the alarm lasted, and whether it touched real freezing
            (False = a false alarm under docs/adr/0002-evaluation-protocol.md).
`t_end_s` (end of the window that decided) is on the recording clock; `*_at` are local wall-clock ISO-8601.
"""

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from src.stream.messages import Decision

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY,
    subject TEXT NOT NULL,
    speed REAL NOT NULL,
    transport TEXT NOT NULL,
    cue_mode TEXT NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    n_windows INTEGER,
    n_cues INTEGER,
    latency_p50_ms REAL,
    latency_p95_ms REAL,
    latency_max_ms REAL
);
CREATE TABLE IF NOT EXISTS windows (
    session_id INTEGER NOT NULL REFERENCES sessions(id),
    subject TEXT NOT NULL,
    run INTEGER NOT NULL,
    segment INTEGER NOT NULL,
    t_end_s REAL NOT NULL,
    probability REAL NOT NULL,
    smoothed REAL NOT NULL,
    alarm INTEGER NOT NULL,
    fog_fraction REAL NOT NULL,
    latency_ms REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS cues (
    id INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES sessions(id),
    subject TEXT NOT NULL,
    run INTEGER NOT NULL,
    segment INTEGER NOT NULL,
    t_end_s REAL NOT NULL,
    occurred_at TEXT NOT NULL,
    smoothed REAL NOT NULL,
    latency_ms REAL NOT NULL,
    cue_mode TEXT NOT NULL,
    alarm_until_t_s REAL NOT NULL,
    touched_fog INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS windows_by_session ON windows(session_id);
CREATE INDEX IF NOT EXISTS cues_by_session ON cues(session_id);
"""


def _wall(timestamp: float | None = None) -> str:
    moment = datetime.now(timezone.utc) if timestamp is None else datetime.fromtimestamp(timestamp, timezone.utc)
    return moment.astimezone().isoformat(timespec="milliseconds")


class EventStore:
    """Thread-safe writer/reader of the event database (the detector writes from the bus thread)."""

    def __init__(self, path: Path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute("PRAGMA journal_mode=WAL")  # the dashboard can read while the demo writes
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._db.executescript(_SCHEMA)
        self._lock = threading.Lock()

    def start_session(self, subject: str, *, speed: float, transport: str, cue_mode: str) -> int:
        with self._lock, self._db:
            cursor = self._db.execute(
                "INSERT INTO sessions (subject, speed, transport, cue_mode, started_at) VALUES (?, ?, ?, ?, ?)",
                (subject, speed, transport, cue_mode, _wall()))
            return cursor.lastrowid

    def record(self, session_id: int, d: Decision) -> None:
        """Store one window verdict; a cue opens an event, later alarm windows extend it."""
        latency_ms = d.latency_s * 1000.0
        touched_fog = d.fog_fraction > 0
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO windows VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (session_id, d.subject, d.run, d.segment, d.t_end_s, d.probability, d.smoothed,
                 int(d.alarm), d.fog_fraction, latency_ms))
            if d.cue:
                cursor = self._db.execute(
                    "INSERT INTO cues (session_id, subject, run, segment, t_end_s, occurred_at, smoothed, latency_ms,"
                    " cue_mode, alarm_until_t_s, touched_fog)"
                    " SELECT ?, ?, ?, ?, ?, ?, ?, ?, cue_mode, ?, ? FROM sessions WHERE id = ?",
                    (session_id, d.subject, d.run, d.segment, d.t_end_s, _wall(d.decided_at), d.smoothed,
                     latency_ms, d.t_end_s, int(touched_fog), session_id))
                if cursor.rowcount == 0:
                    raise ValueError(f"no session {session_id}; call start_session first")
            elif d.alarm:
                # The detector opens every alarm with a cue, so this window belongs to the latest cue.
                self._db.execute(
                    "UPDATE cues SET alarm_until_t_s = ?, touched_fog = MAX(touched_fog, ?)"
                    " WHERE id = (SELECT MAX(id) FROM cues WHERE session_id = ?)",
                    (d.t_end_s, int(touched_fog), session_id))

    def end_session(self, session_id: int) -> dict:
        """Close the session and store its latency summary; returns the summary."""
        with self._lock:
            latencies = np.array([row[0] for row in self._db.execute(
                "SELECT latency_ms FROM windows WHERE session_id = ?", (session_id,))])
            n_cues = self._db.execute("SELECT COUNT(*) FROM cues WHERE session_id = ?", (session_id,)).fetchone()[0]
            # Percentiles use numpy's default linear interpolation.
            p50, p95, peak = (np.percentile(latencies, [50, 95, 100]).tolist() if len(latencies)
                              else (None, None, None))
            summary = {"n_windows": len(latencies), "n_cues": n_cues,
                       "latency_p50_ms": p50, "latency_p95_ms": p95, "latency_max_ms": peak}
            assignments = ", ".join(f"{column} = :{column}" for column in summary)
            with self._db:
                self._db.execute(f"UPDATE sessions SET ended_at = :ended_at, {assignments} WHERE id = :id",
                                 {**summary, "ended_at": _wall(), "id": session_id})
        return summary

    def _read(self, table: str, session_id: int | None, order: str) -> pd.DataFrame:
        where, params = ("WHERE session_id = ?", (session_id,)) if session_id is not None else ("", ())
        with self._lock:
            return pd.read_sql_query(f"SELECT * FROM {table} {where} ORDER BY {order}", self._db, params=params)

    def cues(self, session_id: int | None = None) -> pd.DataFrame:
        cues = self._read("cues", session_id, "id")
        cues["touched_fog"] = cues["touched_fog"].astype(bool)
        return cues

    def windows(self, session_id: int) -> pd.DataFrame:
        windows = self._read("windows", session_id, "rowid")
        windows["alarm"] = windows["alarm"].astype(bool)
        return windows

    def sessions(self) -> pd.DataFrame:
        with self._lock:
            return pd.read_sql_query("SELECT * FROM sessions ORDER BY id", self._db)

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
