"""Daphnet Freezing of Gait dataset: download and parse.

Source: UCI Machine Learning Repository, https://doi.org/10.24432/C56K78
License: CC BY 4.0. Cite Bächlin et al., IEEE TITB 14(2), 2010, pp. 436-446.
"""

import hashlib
import re
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

URL = "https://archive.ics.uci.edu/static/public/245/daphnet+freezing+of+gait.zip"
SHA256 = "27c6173b3acee75a69284903756b9011a00766c1bbb743c37fc884c5dbc39399"
FS = 64  # Hz
_DATASET_SUBDIR = Path("dataset_fog_release") / "dataset"


def fetch_dataset(dest: Path, *, url: str = URL, sha256: str = SHA256) -> Path:
    """Download and unpack the Daphnet archive into `dest`; return the recordings folder.

    Skips the download when recordings are already there. Raises ValueError,
    leaving nothing unpacked, if the archive does not match `sha256`.
    """
    dest = Path(dest)
    dataset_dir = dest / _DATASET_SUBDIR
    if any(dataset_dir.glob("S*R*.txt")):
        return dataset_dir

    dest.mkdir(parents=True, exist_ok=True)
    archive = dest / "daphnet.zip"
    urllib.request.urlretrieve(url, archive)
    actual = hashlib.sha256(archive.read_bytes()).hexdigest()
    if actual != sha256:
        archive.unlink()
        raise ValueError(f"Daphnet archive checksum mismatch: expected {sha256}, got {actual}")

    with zipfile.ZipFile(archive) as zf:
        root = dest.resolve()
        for name in zf.namelist():  # refuse entries that would escape dest
            if not (root / name).resolve().is_relative_to(root):
                raise ValueError(f"Unsafe path in archive: {name}")
        zf.extractall(dest)
    archive.unlink()
    return dataset_dir

ANKLE_AXES = ["ankle_fwd", "ankle_vert", "ankle_lat"]
_COLUMNS = ["time_ms", *ANKLE_AXES,
            "thigh_fwd", "thigh_vert", "thigh_lat",
            "trunk_fwd", "trunk_vert", "trunk_lat", "annotation"]
_NOT_IN_EXPERIMENT, _FREEZE = 0, 2
_FILE_NAME = re.compile(r"(S\d{2})R(\d{2})")


def load_recording(path: Path) -> pd.DataFrame:
    """Parse one S<ss>R<rr>.txt file.

    Returns ankle-only samples that are part of the experiment, with columns
    subject, run, segment, time_ms, ankle_fwd, ankle_vert, ankle_lat, fog.
    `segment` increases wherever a not-in-experiment stretch was removed, so
    consecutive samples share a segment only if they were contiguous.
    """
    path = Path(path)
    subject, run = _FILE_NAME.search(path.stem).groups()
    raw = pd.read_csv(path, sep=r"\s+", header=None, names=_COLUMNS)

    in_experiment = raw["annotation"] != _NOT_IN_EXPERIMENT
    segment = (in_experiment & ~in_experiment.shift(fill_value=False)).cumsum()

    rec = raw.loc[in_experiment, ["time_ms", *ANKLE_AXES]].copy()
    rec.insert(0, "subject", subject)
    rec.insert(1, "run", int(run))
    rec.insert(2, "segment", segment[in_experiment].to_numpy())
    rec["fog"] = raw.loc[in_experiment, "annotation"].to_numpy() == _FREEZE
    return rec.reset_index(drop=True)
