"""The cloud demo prepares the dataset and model only when they are missing."""

from src.dashboard import bootstrap, paths


def test_nothing_is_downloaded_or_trained_when_inputs_exist(tmp_path, monkeypatch):
    model = tmp_path / "models" / "fog_detector.joblib"
    dataset = tmp_path / "data" / "raw" / "dataset"
    model.parent.mkdir(parents=True)
    model.write_bytes(b"model")
    dataset.mkdir(parents=True)
    monkeypatch.setattr(paths, "MODEL_PATH", model)
    monkeypatch.setattr(paths, "DATASET_DIR", dataset)

    assert bootstrap.demo_inputs_ready()
    assert bootstrap.ensure_demo_inputs() == model  # returns before importing the training code
    assert model.read_bytes() == b"model"


def test_missing_model_means_not_ready(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "MODEL_PATH", tmp_path / "missing.joblib")
    monkeypatch.setattr(paths, "DATASET_DIR", tmp_path)
    assert not bootstrap.demo_inputs_ready()
