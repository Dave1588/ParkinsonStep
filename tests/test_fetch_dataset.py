"""Downloading and unpacking the Daphnet archive, verified by checksum."""

import hashlib
import zipfile

import pytest

from src.daphnet import fetch_dataset


@pytest.fixture
def archive(tmp_path):
    """A tiny stand-in for the UCI zip, with the same internal layout."""
    path = tmp_path / "source" / "daphnet.zip"
    path.parent.mkdir()
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("dataset_fog_release/dataset/S01R01.txt", "15 1 2 3 0 0 0 0 0 0 1\n")
        zf.writestr("dataset_fog_release/README", "readme\n")
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


def test_downloads_and_unpacks_recordings(tmp_path, archive):
    path, digest = archive
    dataset_dir = fetch_dataset(tmp_path / "raw", url=path.as_uri(), sha256=digest)
    assert [p.name for p in dataset_dir.glob("S*R*.txt")] == ["S01R01.txt"]


def test_rejects_archive_with_wrong_checksum(tmp_path, archive):
    path, _ = archive
    with pytest.raises(ValueError, match="checksum"):
        fetch_dataset(tmp_path / "raw", url=path.as_uri(), sha256="0" * 64)
    assert not list((tmp_path / "raw").rglob("*.txt"))


def test_second_call_reuses_existing_data_without_downloading(tmp_path, archive):
    path, digest = archive
    first = fetch_dataset(tmp_path / "raw", url=path.as_uri(), sha256=digest)
    path.unlink()  # the source is gone; a re-download would fail
    assert fetch_dataset(tmp_path / "raw", url=path.as_uri(), sha256=digest) == first
