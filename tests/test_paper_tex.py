"""The paper's numbers come from results/ through generated LaTeX macros.

Expected values below are copied from results/summary.md (the human-readable
report of the same run), not recomputed from the CSVs.
"""

import re
from pathlib import Path

from experiments.paper_tex import RESULT_FIGURES, macros, render, unmatched_decimals

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def test_macros_format_headline_results_as_in_summary():
    m = macros(RESULTS)
    assert m["rfs/f1"] == "0.476"
    assert m["rfs/spec"] == "0.961"
    assert m["rfs/evsens"] == "0.764"
    assert m["rfs/latmed"] == "1.312"
    assert m["rfs/fah"] == "30.1"
    assert m["rf/fah"] == "88.5"
    assert m["fi/sens"] == "0.539"
    assert m["thr0.35/f1"] == "0.547"
    assert m["sm12/fah"] == "6.9"
    assert m["win4/latmed"] == "2.594"
    assert m["S03/sens"] == "0.769"
    assert m["data/windows"] == "35{,}545"
    assert m["data/fogwindows"] == "3{,}451"
    assert m["data/events"] == "208"


def test_best_threshold_is_derived_from_the_sweep_not_hard_coded():
    m = macros(RESULTS)
    assert m["thrbest/value"] == "0.35"  # highest F1 in summary.md's threshold table
    assert m["thrbest/f1"] == "0.547"
    assert m["thrbest/fah"] == "58.4"


def test_committed_results_tex_is_up_to_date_with_results():
    committed = (ROOT / "paper" / "generated" / "results.tex").read_text(encoding="utf-8")
    assert committed == render(RESULTS), "rerun: python -m experiments.paper_tex"


def test_unmatched_decimals_flags_hand_typed_numbers_not_in_results():
    text = r"F1 為 0.476、門檻 0.35、誤報 30.09 次，但抄錯成 0.478 與 12.34；2.0 秒不檢查。"
    assert unmatched_decimals(text, RESULTS) == ["0.478", "12.34"]


def test_numbers_quoted_from_literature_are_marked_and_not_checked():
    text = r"文獻的實驗室 F1 為 \lit{0.9999}、ICC \lit{0.886}，但本文抄錯成 0.478。"
    assert unmatched_decimals(text, RESULTS) == ["0.478"]


def test_result_keys_are_not_mistaken_for_hand_typed_numbers():
    assert unmatched_decimals(r"\res{thr0.478/f1} 與 \res{win12.34/fah}", RESULTS) == []


def _paper_text() -> str:
    sources = [p for p in sorted((ROOT / "paper").rglob("*.tex")) if "generated" not in p.parts]
    assert sources, "paper/*.tex not found"
    text = "\n".join(p.read_text(encoding="utf-8") for p in sources)
    return re.sub(r"(?<!\\)%.*", "", text)  # comments are not printed


def test_every_result_key_used_in_the_paper_is_defined():
    used = set(re.findall(r"\\res\{([^}]*)\}", _paper_text()))
    assert used, "the paper should print its numbers through \\res{key}"
    assert used - macros(RESULTS).keys() == set()


def test_paper_has_no_hand_typed_decimal_missing_from_results():
    assert unmatched_decimals(_paper_text(), RESULTS) == []


def test_paper_figures_are_copies_of_current_result_figures():
    for name in RESULT_FIGURES:
        copy = ROOT / "paper" / "figures" / name
        assert copy.read_bytes() == (RESULTS / name).read_bytes(), f"rerun: python -m experiments.paper_tex ({name})"
