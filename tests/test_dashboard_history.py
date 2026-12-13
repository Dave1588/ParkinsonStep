"""Event-history tables the dashboard shows, built from the live demo's event database."""

from src.dashboard.history import cue_table, session_table
from src.stream.messages import Decision
from src.stream.store import EventStore


def _decision(t_end_s, *, alarm, cue, fog_fraction, latency_s=0.01):
    return Decision(subject="S01", run=1, segment=1, t_end_s=t_end_s, probability=0.9 if alarm else 0.1,
                    smoothed=0.8 if alarm else 0.2, alarm=alarm, cue=cue, fog_fraction=fog_fraction,
                    sensed_at=1000.0, decided_at=1000.0 + latency_s)


def _store_with_two_sessions(path):
    store = EventStore(path)
    first = store.start_session("S01", speed=10.0, transport="mqtt", cue_mode="vibration")
    for d in [
        _decision(2.0, alarm=False, cue=False, fog_fraction=0.0),
        _decision(2.5, alarm=True, cue=True, fog_fraction=0.0, latency_s=0.02),   # cue 1 opens with no freeze...
        _decision(3.0, alarm=True, cue=False, fog_fraction=0.4),                  # ...but its alarm touches one
        _decision(3.5, alarm=False, cue=False, fog_fraction=0.0),
        _decision(4.0, alarm=True, cue=True, fog_fraction=0.0, latency_s=0.03),   # cue 2: a false alarm
    ]:
        store.record(first, d)
    store.end_session(first)
    second = store.start_session("S03", speed=1.0, transport="queue", cue_mode="voice")
    store.record(second, _decision(2.0, alarm=False, cue=False, fog_fraction=0.0))
    store.end_session(second)
    return store, first, second


def test_session_table_counts_correct_cues_and_false_alarms_per_session(tmp_path):
    store, first, second = _store_with_two_sessions(tmp_path / "events.db")
    with store:
        table = session_table(store.sessions(), store.cues())

    assert list(table["編號"]) == [second, first]  # newest first
    row = table.set_index("編號").loc[first]
    assert row["受試者"] == "S01"
    assert row["傳輸"] == "MQTT"
    assert row["提示方式"] == "震動"
    assert (row["視窗數"], row["提示數"], row["正確提示"], row["誤報"]) == (5, 2, 1, 1)
    assert row["延遲 max (ms)"] == 30.0
    quiet = table.set_index("編號").loc[second]
    assert (quiet["傳輸"], quiet["提示方式"], quiet["提示數"], quiet["正確提示"], quiet["誤報"]) == \
        ("in-process queue", "語音", 0, 0, 0)


def test_cue_table_labels_each_cue_and_when_its_alarm_ended(tmp_path):
    store, first, _ = _store_with_two_sessions(tmp_path / "events.db")
    with store:
        table = cue_table(store.cues(first))

    assert list(table["錄製時間 (s)"]) == [2.5, 4.0]
    assert list(table["警報持續到 (s)"]) == [3.0, 4.0]
    assert list(table["判定"]) == ["正確（警報期間有真實凍結）", "誤報"]
    assert list(table["延遲 (ms)"]) == [20.0, 30.0]
    assert list(table["提示方式"]) == ["震動", "震動"]


def test_empty_database_gives_empty_tables_with_headers(tmp_path):
    with EventStore(tmp_path / "events.db") as store:
        sessions, cues = session_table(store.sessions(), store.cues()), cue_table(store.cues())
    assert sessions.empty and "誤報" in sessions.columns
    assert cues.empty and "判定" in cues.columns
