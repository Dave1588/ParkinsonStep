"""Knowledge cards and their TF-IDF retrieval: what the caregiver agent cites when it explains."""

import pytest

from src.knowledge import KNOWLEDGE_DIR, KnowledgeBase, load_cards


def test_the_shipped_knowledge_base_has_10_to_15_cards_each_with_a_linked_source():
    cards = load_cards(KNOWLEDGE_DIR)
    assert 10 <= len(cards) <= 15
    assert len({c.id for c in cards}) == len(cards)
    for card in cards:
        assert card.title and card.body, card.id
        assert card.sources, f"{card.id} has no sources"
        assert any("https://" in s for s in card.sources), f"{card.id} has no linked source"


def test_a_card_is_read_from_its_front_matter_body_and_source_list(tmp_path):
    (tmp_path / "a.md").write_text(
        "---\n"
        "id: cue\n"
        "title: 聽覺提示\n"
        "tags: 節拍器, metronome\n"
        "medical: yes\n"
        "---\n"
        "節拍器可以幫助步伐。\n"
        "\n"
        "## 出處\n"
        "- Lim (2005). https://doi.org/10.1191/0269215505cr906oa\n"
        "- 本專案結果\n",
        encoding="utf-8")
    [card] = load_cards(tmp_path)
    assert card.id == "cue"
    assert card.title == "聽覺提示"
    assert card.tags == ("節拍器", "metronome")
    assert card.medical is True
    assert card.body == "節拍器可以幫助步伐。"
    assert card.sources == ("Lim (2005). https://doi.org/10.1191/0269215505cr906oa", "本專案結果")


# Caregiver questions → (card that must be in the top 3, cards that are acceptable anywhere in the top 3).
CAREGIVER_QUESTIONS = [
    ("凍結是什麼？為什麼他的腳會突然黏在地上走不動？",
     "fog-definition", {"fog-definition", "fog-triggers", "freeze-index-detection", "fog-medication", "fog-questionnaire"}),
    ("他常在轉身或經過門口的時候卡住，為什麼？",
     "fog-triggers", {"fog-triggers", "home-safety", "fog-definition", "cueing-visual"}),
    ("鞋墊的震動提示真的有用嗎？",
     "cueing-tactile", {"cueing-tactile", "on-demand-cueing", "cueing-auditory", "cueing-visual"}),
    ("家裡要怎麼布置才能防止跌倒？",
     "home-safety", {"home-safety", "falls-risk", "exercise-physiotherapy"}),
    ("什麼時候應該帶他回診看醫生？",
     "when-to-see-doctor", {"when-to-see-doctor", "fog-medication", "falls-risk", "exercise-physiotherapy"}),
    ("節拍器的聲音可以幫助他走路嗎？",
     "cueing-auditory", {"cueing-auditory", "on-demand-cueing", "cueing-tactile", "cueing-visual"}),
    ("這個系統準不準？會不會誤報？",
     "system-limitations", {"system-limitations", "freeze-index-detection", "on-demand-cueing"}),
]


@pytest.fixture(scope="module")
def kb():
    return KnowledgeBase.from_directory(KNOWLEDGE_DIR)


@pytest.mark.parametrize("question, expected, relevant", CAREGIVER_QUESTIONS, ids=[q[1] for q in CAREGIVER_QUESTIONS])
def test_caregiver_questions_retrieve_relevant_cards_in_the_top_3(kb, question, expected, relevant):
    top3 = [hit.card.id for hit in kb.search(question, k=3)]
    assert expected in top3, top3
    assert set(top3) <= relevant, top3


def card_file(directory, name, title, body):
    (directory / f"{name}.md").write_text(
        f"---\nid: {name}\ntitle: {title}\ntags:\nmedical: no\n---\n{body}\n\n## 出處\n- https://example.org/{name}\n",
        encoding="utf-8")


@pytest.fixture
def small_kb(tmp_path):
    card_file(tmp_path, "metronome", "節拍器提示", "節拍器的規律聲音幫助步伐，聲音提示的證據最多。")
    card_file(tmp_path, "vibration", "震動提示", "鞋墊震動提醒跨步；提示安靜。")
    card_file(tmp_path, "doorway", "門口與轉身", "穿越門口與轉身容易凍結。")
    return KnowledgeBase.from_directory(tmp_path)


def test_a_card_sharing_only_an_incidental_word_with_the_question_is_not_returned(small_kb):
    hits = small_kb.search("節拍器的聲音提示有幫助嗎", k=3)
    assert [h.card.id for h in hits] == ["metronome"]      # "vibration" shares only 提示; "doorway" shares nothing
    assert 0 < hits[0].score <= 1


def test_a_question_with_no_known_terms_returns_nothing(small_kb):
    assert small_kb.search("天氣如何", k=3) == []


def test_english_terms_match_regardless_of_case(tmp_path):
    card_file(tmp_path, "fi", "Freeze Index", "Freeze Index = 3–8 Hz power / 0.5–3 Hz power.")
    card_file(tmp_path, "rf", "Random Forest", "A Random Forest classifier.")
    hits = KnowledgeBase.from_directory(tmp_path).search("what is the FREEZE index?", k=3)
    assert [h.card.id for h in hits] == ["fi"]


# Written after the tuning above (stop list, cutoff, home-safety tags) and run once, unchanged, to check
# that retrieval was not fitted to CAREGIVER_QUESTIONS only. Only the expected card must reach the top 3.
HELD_OUT_QUESTIONS = [
    ("門口地上貼線條有幫助嗎？", "cueing-visual"),
    ("他跌倒過兩次了，以後還會再跌嗎？", "falls-risk"),
    ("藥效退的時候比較容易卡住嗎？", "fog-medication"),
    ("鞋墊怎麼知道他凍結了？", "freeze-index-detection"),
    ("有什麼運動可以減少跌倒？", "exercise-physiotherapy"),
    ("為什麼不讓提示一直開著就好？", "on-demand-cueing"),
    ("有沒有問卷可以評估凍結？", "fog-questionnaire"),
]


@pytest.mark.parametrize("question, expected", HELD_OUT_QUESTIONS, ids=[q[1] for q in HELD_OUT_QUESTIONS])
def test_held_out_questions_find_their_card_in_the_top_3(kb, question, expected):
    assert expected in [hit.card.id for hit in kb.search(question, k=3)]


def test_only_the_exact_sources_heading_starts_the_source_list(tmp_path):
    (tmp_path / "a.md").write_text(
        "---\nid: a\ntitle: A\n---\n內文\n## 出處說明\n- 這是內文的條列\n\n## 出處\n- https://example.org/a\n",
        encoding="utf-8")
    [card] = load_cards(tmp_path)
    assert card.body == "內文\n## 出處說明\n- 這是內文的條列"
    assert card.sources == ("https://example.org/a",)


def test_a_malformed_card_is_reported_with_its_file_name(tmp_path):
    (tmp_path / "broken.md").write_text("沒有 front matter\n", encoding="utf-8")
    with pytest.raises(ValueError, match="broken.md"):
        load_cards(tmp_path)
