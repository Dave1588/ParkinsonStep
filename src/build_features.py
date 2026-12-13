"""Download Daphnet (if needed) and write the window feature table.

Usage:  python -m src.build_features [--window-s 2] [--step-s 0.5] [--fog-threshold 0.5]
"""

import argparse
from pathlib import Path

import pandas as pd

from src.daphnet import FS, fetch_dataset, load_recording
from src.features import extract_windows

ROOT = Path(__file__).resolve().parents[1]


def main(argv=None) -> Path:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw-dir", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "processed" / "features.csv")
    parser.add_argument("--window-s", type=float, default=2.0)
    parser.add_argument("--step-s", type=float, default=0.5)
    parser.add_argument("--fog-threshold", type=float, default=0.5)
    args = parser.parse_args(argv)

    dataset_dir = fetch_dataset(args.raw_dir)
    recording = pd.concat([load_recording(p) for p in sorted(dataset_dir.glob("S*R*.txt"))], ignore_index=True)
    windows = extract_windows(recording, FS, window_s=args.window_s, step_s=args.step_s,
                              fog_threshold=args.fog_threshold)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    windows.to_csv(args.out, index=False)

    summary = windows.groupby("subject")["label"].agg(windows="size", fog_windows="sum")
    print(summary.to_string())
    print(f"\n{len(windows)} windows ({windows['label'].sum()} FoG) x {windows.shape[1]} columns -> {args.out}")
    return args.out


if __name__ == "__main__":
    main()
