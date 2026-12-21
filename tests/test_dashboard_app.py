"""Smoke test of the Streamlit dashboard: the demo script, page by page, without errors.

Runs app/main.py with Streamlit's AppTest. The live page streams a synthetic recording through a stand-in
model (no dataset or trained model needed); the caregiver pages use a fresh simulated log in a temporary
database, offline (no Gemini key).
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.daphnet import FS
from src.dashboard import bootstrap, live, paths
from src.features import FEATURE_COLUMNS
from tests.stream_helpers import FreezeIndexProbability, alternating_gait

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = {"model": FreezeIndexProbability(), "feature_columns": FEATURE_COLUMNS, "fs": FS,
          "window_s": 2.0, "step_s": 0.5, "threshold": 0.5, "smoothing_windows": 4}


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")  # offline even if the developer's .env has a key
    monkeypatch.setattr(paths, "DB_PATH", tmp_path / "events.db")
    monkeypatch.setattr(paths, "REPORTS_DIR", tmp_path / "reports")
    monkeypatch.setattr(live, "load_demo_inputs", lambda subject, minutes: (alternating_gait(20 * FS), BUNDLE))
    monkeypatch.setattr(bootstrap, "demo_inputs_ready", lambda: True)  # no dataset download in tests
    at = AppTest.from_file(str(ROOT / "app" / "main.py"), default_timeout=60)
    at.run()
    assert not at.exception
    return at


def _go(at: AppTest, page: str) -> AppTest:
    at.sidebar.radio(key="page").set_value(page).run()
    assert not at.exception, at.exception
    return at


def _text(at: AppTest) -> str:
    return "\n".join(e.value for kind in ("markdown", "caption", "info", "success", "warning")
                     for e in at.get(kind) if isinstance(e.value, str))


def test_live_page_streams_a_session_and_shows_its_cues(app):
    app.radio(key="transport").set_value("queue")
    app.button(key="start").click().run()
    assert not app.exception
    assert app.session_state["monitor"].wait(30)
    app.run()

    assert not app.exception
    assert "完成" in _text(app)
    assert "震動提示" in _text(app)  # the cue log
    assert app.session_state["monitor"].snapshot().summary["n_windows"] == 37

    _go(app, "事件歷史")
    sessions = app.dataframe[0].value
    assert len(sessions) == 1 and sessions["提示數"].iloc[0] >= 1


def test_caregiver_pages_answer_a_question_and_write_the_weekly_report(app, tmp_path):
    _go(app, "照護者對話")
    assert "離線" in _text(app)
    app.button(key="demo_q_0").click().run()
    assert not app.exception
    app.chat_input[0].set_value("凍結大多在什麼時段發生？").run()
    assert not app.exception
    answers = [m for m in app.chat_message if m.name == "assistant"]
    assert len(answers) == 2
    assert "共凍結" in answers[0].markdown[0].value

    _go(app, "事件歷史")
    _go(app, "週報")
    app.button(key="make_report").click().run()
    assert not app.exception
    assert list((tmp_path / "reports").glob("weekly_report_*.pdf"))
    assert "週報" in _text(app)

    _go(app, "實驗結果")
    baselines = app.dataframe[0].value  # results/baselines.csv is committed
    assert list(baselines.iloc[:, 0]) == ["FI threshold", "Logistic Regression", "Random Forest", "RF + smoothing"]
