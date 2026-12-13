"""Window- and event-level evaluation of alarms against Daphnet annotations.

Conventions (docs/adr/0002-evaluation-protocol.md):
- A window's alarm is available at its end, t_start + window_s.
- A FoG event is a run of consecutive windows with fog_fraction > 0 that holds
  at least one FoG-labelled window. Its onset is where freezing enters the
  first window: t_start + window_s * (1 - fog_fraction).
- A false alarm is a run of consecutive alarms touching no freezing at all.
"""

import math

import numpy as np
import pandas as pd
import pytest

from src.evaluation import evaluate

WINDOW_S = 2.0


def recording(fog_fraction, subject="S01", segment=1, t0=0.0, step_s=1.0):
    ff = np.asarray(fog_fraction, dtype=float)
    return pd.DataFrame({
        "subject": subject, "run": 1, "segment": segment,
        "t_start_s": t0 + step_s * np.arange(len(ff)),
        "fog_fraction": ff, "label": (ff >= 0.5).astype(int),
    })


ONE_EVENT = [0, 0, 0.5, 1, 1, 1, 0.5, 0, 0, 0]  # freezing enters window 2 halfway: onset at 3 s


def test_latency_runs_from_event_onset_to_end_of_first_alarming_window():
    result = evaluate(recording(ONE_EVENT), [0, 0, 0, 0, 1, 1, 0, 0, 0, 0], window_s=WINDOW_S)
    event = result.events.iloc[0]
    assert len(result.events) == 1
    assert event["onset_s"] == pytest.approx(3.0)
    assert event["detected"]
    assert event["latency_s"] == pytest.approx(3.0)  # alarm of window 4 is ready at 4 + 2 s


def test_event_without_any_alarm_is_missed():
    result = evaluate(recording(ONE_EVENT), [0] * 10, window_s=WINDOW_S)
    assert not result.events.iloc[0]["detected"]
    assert math.isnan(result.events.iloc[0]["latency_s"])
    assert result.summary()["event_sensitivity"] == 0.0


def test_each_alarm_run_away_from_freezing_is_one_false_alarm():
    alarms = [1, 1, 0, 0, 0, 0, 1, 0, 0, 1]  # runs at 0-1 and 9 are false; the run at 6 touches the event
    result = evaluate(recording(ONE_EVENT), alarms, window_s=WINDOW_S)
    assert result.subjects.loc["S01", "false_alarms"] == 2
    # windows start at 0..9 s and last 2 s: 11 s of monitoring
    assert result.summary()["false_alarms_per_hour"] == pytest.approx(2 / (11 / 3600))


def test_alarm_run_that_overlaps_freezing_is_not_a_false_alarm():
    alarms = [0, 0, 0, 0, 0, 0, 1, 1, 0, 0]  # starts on the event's last window
    assert evaluate(recording(ONE_EVENT), alarms, window_s=WINDOW_S).subjects.loc["S01", "false_alarms"] == 0


def test_window_level_rates_compare_alarms_with_labels():
    rec = recording([0, 0, 1, 1, 0])
    s = evaluate(rec, [0, 1, 1, 0, 0], window_s=WINDOW_S).summary()  # tp 1, fp 1, fn 1, tn 2
    assert (s["sensitivity"], s["specificity"], s["precision"], s["f1"]) == pytest.approx((0.5, 2 / 3, 0.5, 0.5))


def test_subject_without_freezing_counts_only_towards_specificity_and_false_alarms():
    with_fog = recording([0, 1, 1, 0])
    no_fog = recording([0, 0, 0, 0], subject="S04")
    windows = pd.concat([with_fog, no_fog], ignore_index=True)
    result = evaluate(windows, [0, 1, 1, 0] + [1, 0, 0, 0], window_s=WINDOW_S)

    assert math.isnan(result.subjects.loc["S04", "sensitivity"])
    assert math.isnan(result.subjects.loc["S04", "f1"])  # no FoG to find: F1 is undefined, not 0
    s = result.summary()
    assert s["sensitivity"] == 1.0
    assert s["specificity"] == pytest.approx(5 / 6)  # tn 2 + 3, fp 1
    assert s["false_alarms"] == 1


def test_freezing_too_brief_to_label_a_window_is_neither_event_nor_false_alarm():
    result = evaluate(recording([0, 0.2, 0.2, 0]), [0, 1, 0, 0], window_s=WINDOW_S)
    assert result.events.empty
    assert result.subjects.loc["S01", "false_alarms"] == 0


def test_events_and_alarm_runs_do_not_continue_across_segments():
    first = recording([0, 1, 1], segment=1)
    second = recording([1, 1, 0], segment=2, t0=100.0)
    result = evaluate(pd.concat([first, second], ignore_index=True), [0, 0, 1, 1, 0, 0], window_s=WINDOW_S)
    assert len(result.events) == 2
    assert result.events["detected"].tolist() == [True, True]
    # 4 s per segment (3 windows starting 1 s apart, 2 s long)
    assert result.subjects.loc["S01", "hours"] == pytest.approx(8 / 3600)


def test_rows_out_of_time_order_are_aligned_with_their_alarms():
    rec = recording(ONE_EVENT)
    alarms = np.array([0, 0, 0, 0, 1, 1, 0, 0, 0, 0])
    order = np.random.default_rng(0).permutation(len(rec))
    shuffled = evaluate(rec.iloc[order], alarms[order], window_s=WINDOW_S)
    assert shuffled.events.iloc[0]["latency_s"] == pytest.approx(3.0)
