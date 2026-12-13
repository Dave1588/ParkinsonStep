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


def test_interrupted_unpack_is_redone(tmp_path, archive):
    path, digest = archive
    partial = tmp_path / "raw" / "dataset_fog_release" / "dataset"
    partial.mkdir(parents=True)
    (partial / "S01R01.txt").write_text("truncated")  # left behind, no completion marker
    dataset_dir = fetch_dataset(tmp_path / "raw", url=path.as_uri(), sha256=digest)
    assert (dataset_dir / "S01R01.txt").read_text() == "15 1 2 3 0 0 0 0 0 0 1\n"


def test_rejected_archive_is_not_left_on_disk(tmp_path):
    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil, "w") as zf:
        zf.writestr("../escaped.txt", "x")
    digest = hashlib.sha256(evil.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="Unsafe"):
        fetch_dataset(tmp_path / "raw", url=evil.as_uri(), sha256=digest)
    assert not (tmp_path / "escaped.txt").exists()
    assert not list((tmp_path / "raw").iterdir())
