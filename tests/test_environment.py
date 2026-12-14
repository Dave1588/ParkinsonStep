"""Ticket 01 acceptance: the environment and repo skeleton are in place."""

import importlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

# requirements.txt distribution name -> import name
IMPORT_NAMES = {
    "scikit-learn": "sklearn",
    "paho-mqtt": "paho.mqtt",
    "google-genai": "google.genai",
    "python-dotenv": "dotenv",
    "python-pptx": "pptx",
}


REQUIREMENTS = ROOT / "requirements.txt"


def _requirements():
    """Return (distribution, pinned_version) pairs; version is None if unpinned."""
    if not REQUIREMENTS.exists():
        return []
    pairs = []
    for line in REQUIREMENTS.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            dist, _, version = line.partition("==")
            pairs.append((dist.strip(), version.strip() or None))
    return pairs


def test_python_is_3_12():
    assert sys.version_info[:2] == (3, 12)


def test_requirements_are_pinned():
    reqs = _requirements()
    assert reqs, "requirements.txt is missing or empty"
    for dist, version in reqs:
        assert version, f"not pinned: {dist}"


@pytest.mark.parametrize("dist", [dist for dist, _ in _requirements()])
def test_requirement_imports(dist):
    importlib.import_module(IMPORT_NAMES.get(dist, dist.replace("-", "_")))


def test_gitignore_protects_secrets_and_data():
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    for entry in (".env", ".venv/", "data/raw/"):
        assert entry in ignored, f".gitignore missing {entry}"


def test_env_example_lists_gemini_keys():
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "GEMINI_API_KEY=" in text
    assert "GEMINI_MODEL=" in text


@pytest.mark.parametrize(
    "name",
    ["src", "data", "knowledge", "experiments", "results", "app", "paper", "slides", "video", "tests"],
)
def test_skeleton_directory_exists(name):
    assert (ROOT / name).is_dir()
