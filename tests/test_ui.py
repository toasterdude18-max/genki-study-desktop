"""Offscreen Qt tests for the 1.3.1 UI fixes (dialogs are monkeypatched)."""
import json
import os
import sys

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtGui import QPalette  # noqa: E402
from PySide6.QtWidgets import QApplication, QCheckBox, QMessageBox, QFileDialog  # noqa: E402

from app.data_store import DataStore  # noqa: E402
from app.engine import Progress  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.lesson_page import LessonPage  # noqa: E402
from app.ui.theme import QSS, LIGHT  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = json.load(open(os.path.join(ROOT, "data", "genki-data.json"), encoding="utf-8"))


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(QSS)
    return app


@pytest.fixture
def window(qapp, tmp_path, monkeypatch):
    for name in ("information", "warning"):
        monkeypatch.setattr(QMessageBox, name, staticmethod(lambda *a, **k: None))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
    p = Progress(DataStore(str(tmp_path / "progress.json")))
    p.set(soundOn=False)
    w = MainWindow(DATA, p)
    w.show()
    qapp.processEvents()
    yield w
    w.close()


def test_free_practice_checkbox_removed(window):
    texts = [c.text() for c in window.settings.findChildren(QCheckBox)]
    assert not [t for t in texts if "Free practice" in t]


def test_reset_clears_and_refreshes_dashboard(window, qapp):
    p = window.progress
    for _ in range(3):
        p.word_answer(DATA["lessons"][0]["vocab"][0]["id"], True)
    p.add_xp(40)
    window.refresh_all()
    assert window.xp_pill.text() == "40 XP"
    window.settings._reset()
    qapp.processEvents()
    assert p.data["words"] == {} and p.data["xp"] == 0
    assert window.xp_pill.text() == "0 XP", "top bar not refreshed after reset"
    assert window.dashboard.xp_card.findChild(type(window.xp_pill)).text() == "0"


def test_import_merges_and_refreshes(window, qapp, tmp_path, monkeypatch):
    src = tmp_path / "backup.json"
    src.write_text(json.dumps({"xp": 77, "dailyGoal": 120, "words": {}}), encoding="utf-8")
    monkeypatch.setattr(QFileDialog, "getOpenFileName",
                        staticmethod(lambda *a, **k: (str(src), "")))
    window.settings._import()
    qapp.processEvents()
    assert window.progress.data["xp"] == 77
    assert "dailyXp" in window.progress.data
    assert window.settings.goal_spin.value() == 120
    assert window.xp_pill.text() == "77 XP"


def test_import_rejects_bad_file_without_changing_progress(window, tmp_path, monkeypatch):
    window.progress.add_xp(5)
    src = tmp_path / "bad.json"
    src.write_text("[1,2,3]", encoding="utf-8")
    monkeypatch.setattr(QFileDialog, "getOpenFileName",
                        staticmethod(lambda *a, **k: (str(src), "")))
    window.settings._import()
    assert window.progress.data["xp"] == 5


def _open_lesson(window, qapp, lid):
    window.open_lesson(lid)
    qapp.processEvents()
    page = window.stack.currentWidget()
    assert isinstance(page, LessonPage)
    return page


def test_close_answer_feedback_and_colour(window, qapp):
    page = _open_lesson(window, qapp, 1)
    item = {"kind": "type", "prompt": "わたしはがくせいじゃないです。", "lang": "en",
            "answers": ["I am not a student."], "fuzzy": True, "explain": "x"}
    page.tabs.hide()
    page.quiz.start([item, dict(item)], sound=False)
    page.quiz.answer_edit.setText("Im not a studnet")
    page.quiz._check()
    qapp.processEvents()
    assert page.quiz.score == 1
    assert "close enough" in page.quiz.feedback_lbl.text()
    assert "I am not a student." in page.quiz.feedback_lbl.text()
    colour = page.quiz.feedback_lbl.palette().color(QPalette.WindowText).name()
    assert colour == LIGHT["ok_text"], "feedback colour not re-polished"
    page.quiz._next()
    page.quiz.answer_edit.setText("I am a student")
    page.quiz._check()
    qapp.processEvents()
    colour = page.quiz.feedback_lbl.palette().color(QPalette.WindowText).name()
    assert colour == LIGHT["bad_text"], "feedback colour stuck after a wrong answer"


def test_empty_drill_shows_notice_instead_of_zero_result(window, qapp, monkeypatch):
    page = _open_lesson(window, qapp, 3)
    page._show_table("vocab")
    monkeypatch.setattr(page, "_quiz_pool", lambda key: [])
    page._start_quiz("vocab")
    qapp.processEvents()
    assert not page.quiz.isVisible()
    assert not page.result_frame.isVisible()
    assert "Nothing to practise" in page.table_page.notice_lbl.text()
