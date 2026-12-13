"""The event database: what the demo writes and the dashboard / caregiver agent read back."""

import pytest

from src.stream.messages import Decision
from src.stream.store import EventStore


def decision(t_end_s, *, alarm=False, cue=False, fog_fraction=0.0, latency_s=0.01, segment=1, smoothed=None):
    return Decision(subject="S01", run=1, segment=segment, t_end_s=t_end_s,
                    probability=0.9 if alarm else 0.1, smoothed=smoothed if smoothed is not None else (0.8 if alarm else 0.2),
                    alarm=alarm, cue=cue, fog_fraction=fog_fraction,
                    sensed_at=1.8e9 + t_end_s, decided_at=1.8e9 + t_end_s + latency_s)


@pytest.fixture
def store(tmp_path):
    with EventStore(tmp_path / "events.db") as s:
        yield s


def test_each_cue_is_an_event_with_its_latency_and_how_long_the_alarm_lasted(store):
    session = store.start_session("S01", speed=10.0, transport="mqtt", cue_mode="vibration")
    for d in [decision(2.0),
              decision(2.5, alarm=True, cue=True, latency_s=0.030, smoothed=0.6),
              decision(3.0, alarm=True),
              decision(3.5, alarm=True),
              decision(4.0),
              decision(4.5, alarm=True, cue=True, latency_s=0.050)]:
        store.record(session, d)

    cues = store.cues(session)
    assert cues["t_end_s"].tolist() == [2.5, 4.5]
    assert cues["alarm_until_t_s"].tolist() == [3.5, 4.5]
    assert cues["latency_ms"].tolist() == pytest.approx([30.0, 50.0])
    assert cues["smoothed"].tolist() == pytest.approx([0.6, 0.8])
    assert cues["cue_mode"].tolist() == ["vibration", "vibration"]
    assert cues["subject"].tolist() == ["S01", "S01"]
    assert cues["occurred_at"].notna().all()


def test_a_cue_is_marked_true_if_any_of_its_alarm_windows_touched_real_freezing(store):
    session = store.start_session("S01", speed=1.0, transport="queue", cue_mode="voice")
    for d in [decision(2.0, alarm=True, cue=True),               # false alarm
              decision(2.5),
              decision(3.0, alarm=True, cue=True),
              decision(3.5, alarm=True, fog_fraction=0.25)]:     # touched freezing later in the alarm
        store.record(session, d)
    assert store.cues(session)["touched_fog"].tolist() == [False, True]


def test_every_window_decision_is_kept_with_its_latency(store):
    session = store.start_session("S01", speed=1.0, transport="mqtt", cue_mode="vibration")
    for i in range(5):
        store.record(session, decision(2.0 + i / 2, latency_s=0.01 * (i + 1)))
    windows = store.windows(session)
    assert windows["t_end_s"].tolist() == [2.0, 2.5, 3.0, 3.5, 4.0]
    assert windows["latency_ms"].tolist() == pytest.approx([10, 20, 30, 40, 50])


def test_ending_a_session_summarises_latency_and_counts(store):
    session = store.start_session("S01", speed=10.0, transport="mqtt", cue_mode="vibration")
    latencies = [0.010, 0.020, 0.030, 0.040, 0.500]
    for i, latency in enumerate(latencies):
        store.record(session, decision(2.0 + i / 2, alarm=i == 1, cue=i == 1, latency_s=latency))
    summary = store.end_session(session)

    assert summary["n_windows"] == 5
    assert summary["n_cues"] == 1
    assert summary["latency_p50_ms"] == pytest.approx(30.0)
    assert summary["latency_max_ms"] == pytest.approx(500.0)
    assert summary["latency_p95_ms"] == pytest.approx(408.0)  # linear interpolation between 40 and 500
    sessions = store.sessions()
    assert sessions.loc[sessions["id"] == session, "ended_at"].notna().all()
    assert sessions.loc[sessions["id"] == session, "transport"].item() == "mqtt"


def test_cues_from_all_sessions_can_be_read_together(tmp_path):
    path = tmp_path / "events.db"
    with EventStore(path) as store:
        for subject in ["S01", "S02"]:
            session = store.start_session(subject, speed=1.0, transport="queue", cue_mode="voice")
            store.record(session, decision(2.0, alarm=True, cue=True))
            store.end_session(session)
    with EventStore(path) as reopened:
        assert len(reopened.cues()) == 2
        assert len(reopened.sessions()) == 2
