"""Prepare what the live demo needs on a fresh machine (e.g. Streamlit Community Cloud).

The Daphnet recordings (data/raw) and the trained detector (models/fog_detector.joblib) are not committed.
`ensure_demo_inputs` downloads the dataset (SHA-256 checked) and trains only the final model with the same
settings as `python -m experiments.run_all`; the LOSO experiments and sweeps are not rerun (results/ is committed).
Does nothing when both already exist.
"""

from pathlib import Path

from src.dashboard import paths


def demo_inputs_ready() -> bool:
    return paths.MODEL_PATH.exists() and paths.DATASET_DIR.exists()


def ensure_demo_inputs() -> Path:
    """Download Daphnet and train the final detector if missing; return the model path."""
    if demo_inputs_ready():
        return paths.MODEL_PATH
    from experiments.run_all import STEP_S, WINDOW_S, train_final_model  # heavy imports only when needed
    from src.daphnet import FS, fetch_dataset, load_all
    from src.features import extract_windows

    dataset_dir = fetch_dataset(paths.ROOT / "data" / "raw")
    if not paths.MODEL_PATH.exists():
        windows = extract_windows(load_all(dataset_dir), FS, window_s=WINDOW_S, step_s=STEP_S)
        train_final_model(windows)
    return paths.MODEL_PATH


if __name__ == "__main__":
    print(ensure_demo_inputs())
