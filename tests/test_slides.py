"""The class deck is generated from results/ through the same numbers as the paper."""

from pathlib import Path

import pytest
from pptx import Presentation

from experiments.paper_tex import macros
from slides.build_deck import THEMES, build

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module", params=sorted(THEMES))
def deck(request, tmp_path_factory):
    """Every visual style (A, B, C) carries the same content, numbers and figures."""
    out = tmp_path_factory.mktemp("deck") / f"deck-{request.param}.pptx"
    build(request.param, out)
    return Presentation(out)


def test_each_style_has_its_own_output_file():
    from slides.build_deck import output_path
    paths = {output_path(name) for name in THEMES}
    assert len(paths) == len(THEMES) == 3
    assert output_path("a").name == "ParkinsonStep.pptx"


def _texts(slide) -> list[str]:
    out = []
    for shape in slide.shapes:
        if shape.has_text_frame:
            out.append(shape.text_frame.text)
        if shape.has_table:
            out.extend(cell.text for row in shape.table.rows for cell in row.cells)
    return out


def _deck_text(deck) -> str:
    return "\n".join(t for s in deck.slides for t in _texts(s))


def test_deck_has_more_than_twenty_slides(deck):
    assert len(deck.slides) > 20


def test_every_slide_after_the_cover_shows_its_page_number(deck):
    for number, slide in enumerate(deck.slides, start=1):
        if number == 1:
            continue
        assert str(number) in [t.strip() for t in _texts(slide)], f"slide {number} has no page number"


def test_headline_numbers_match_the_paper(deck):
    text = _deck_text(deck)
    m = {k: v.replace("{,}", ",") for k, v in macros().items()}
    for key in ["rfs/f1", "rfs/spec", "rfs/sens", "rfs/evsens", "rfs/fah", "rf/fah", "fi/fah", "lr/fah",
                "rfs/latmed", "data/windows", "data/fogwindows", "data/events", "thrbest/f1", "thr0.6/fah"]:
        assert m[key] in text, f"{key} = {m[key]} is not on any slide"


def test_slides_use_the_figures_produced_by_the_experiments(deck):
    pictures = [shape for s in deck.slides for shape in s.shapes if shape.shape_type == 13]
    blobs = {p.image.sha1 for p in pictures}
    from hashlib import sha1
    for name in ["baselines.png", "confusion_matrices.png", "feature_importance.png", "sweep_threshold.png"]:
        assert sha1((ROOT / "results" / name).read_bytes()).hexdigest() in blobs, name


def test_latency_figures_are_the_papers_measured_run():
    """The live-stream latency is one measured run, not in results/: it must match the paper's figures."""
    from slides.build_deck import LATENCY_MS
    paper = (ROOT / "paper" / "sections" / "05-experiments.tex").read_text(encoding="utf-8")
    run = f"p50 為 \\lit{{{LATENCY_MS['p50']}}}~ms、p95 為 \\lit{{{LATENCY_MS['p95']}}}~ms、最大 \\lit{{{LATENCY_MS['max']}}}~ms"
    assert run in paper
