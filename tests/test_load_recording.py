"""Parsing one Daphnet recording file into ankle-only, in-experiment samples."""

from src.daphnet import load_recording

# time, ankle(fwd, vert, lat), thigh x3, trunk x3, annotation
ROWS = """\
15 1 2 3 90 90 90 90 90 90 0
31 4 5 6 90 90 90 90 90 90 1
46 7 8 9 90 90 90 90 90 90 2
62 1 1 1 90 90 90 90 90 90 0
78 2 2 2 90 90 90 90 90 90 1
"""


def _load(tmp_path):
    path = tmp_path / "S03R02.txt"
    path.write_text(ROWS)
    return load_recording(path)


def test_subject_and_run_come_from_file_name(tmp_path):
    rec = _load(tmp_path)
    assert set(rec["subject"]) == {"S03"}
    assert set(rec["run"]) == {2}


def test_keeps_only_ankle_axes(tmp_path):
    rec = _load(tmp_path)
    assert rec[["ankle_fwd", "ankle_vert", "ankle_lat"]].values.tolist() == [[4, 5, 6], [7, 8, 9], [2, 2, 2]]
    assert not any("thigh" in c or "trunk" in c for c in rec.columns)


def test_drops_non_experiment_samples_and_flags_freezes(tmp_path):
    rec = _load(tmp_path)
    assert rec["time_ms"].tolist() == [31, 46, 78]
    assert rec["fog"].tolist() == [False, True, False]


def test_removed_stretch_starts_a_new_segment(tmp_path):
    rec = _load(tmp_path)
    # Samples 31 and 46 are contiguous; the label-0 sample at 62 splits off 78.
    segs = rec["segment"].tolist()
    assert segs[0] == segs[1] != segs[2]
