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


# ---------- 1.4.0: EP-style study features ----------
from PySide6.QtCore import Qt  # noqa: E402
from app.ui.drill_page import DrillPage  # noqa: E402


def _type(quiz, text):
    quiz.answer_edit.setText(text)
    quiz._check()


def _start_items(page, items, retype=True):
    page.tabs.hide()
    page.quiz.start(items, sound=False, retype=retype)


def _item(vid="v1-001", ans="student"):
    return {"kind": "type", "prompt": "がくせい", "lang": "en", "answers": [ans],
            "explain": f"がくせい = {ans}", "vocabId": vid}


def test_wrong_answer_must_be_retyped(window, qapp):
    page = _open_lesson(window, qapp, 1)
    _start_items(page, [_item(), _item("v1-002", "teacher")])
    q = page.quiz
    _type(q, "dog")
    assert q.checked and q.retyping, "a miss should require retyping"
    assert "student" in q.feedback_lbl.text()
    _type(q, "")            # Enter on empty: stays
    _type(q, "cat")         # still wrong: stays
    assert q.i == 0 and q.retyping
    _type(q, "Student")     # correct retype unlocks Next
    assert not q.retyping and q.check_btn.text() == "Next"
    assert q.score == 0, "a retyped answer must not count as correct"
    _type(q, "")            # Enter now advances
    assert q.i == 1


def test_retype_can_be_turned_off(window, qapp):
    page = _open_lesson(window, qapp, 1)
    _start_items(page, [_item(), _item("v1-002", "teacher")], retype=False)
    _type(page.quiz, "dog")
    assert not page.quiz.retyping
    _type(page.quiz, "")
    assert page.quiz.i == 1


def test_dont_know_also_requires_retype(window, qapp):
    page = _open_lesson(window, qapp, 1)
    _start_items(page, [_item(), _item("v1-002", "teacher")])
    page.quiz._dont_know()
    assert page.quiz.retyping
    assert window.progress.word_card("v1-001")["wrong"] == 1


def test_hint_reveals_letters_and_withholds_star(window, qapp):
    page = _open_lesson(window, qapp, 1)
    _start_items(page, [_item(), _item("v1-002", "teacher")])
    q = page.quiz
    q._hint()
    assert q.answer_edit.text() == "s"
    q._hint()
    assert q.answer_edit.text() == "st"
    _type(q, "student")
    assert q.score == 1, "a hinted correct answer still scores"
    card = window.progress.word_card("v1-001")
    assert card["yellow"] == 0 and card["seen"] == 0, "hinted answers must not earn a star"


def test_ticked_words_only(window, qapp):
    page = _open_lesson(window, qapp, 1)
    page._show_table("vocab")
    t = page.table_page
    ticks = [t.table.item(i, 0) for i in range(2)]
    for it in ticks:
        it.setCheckState(Qt.Checked)
    chosen = {it.data(Qt.UserRole + 1) for it in ticks}
    assert t.start_btn.text() == "Start (2 ticked)"
    t.start_btn.click()
    qapp.processEvents()
    assert page.quiz.isVisible()
    assert {it["vocabId"] for it in page.quiz.items} == chosen


def test_ticked_words_include_resting_green_words(window, qapp):
    page = _open_lesson(window, qapp, 1)
    green = page.lesson["vocab"][0]["id"]
    for _ in range(3):
        window.progress.word_answer(green, True)
    page._show_table("vocab")
    t = page.table_page
    row = next(i for i in range(t.table.rowCount()) if t.table.item(i, 0).data(Qt.UserRole + 1) == green)
    t.table.item(row, 0).setCheckState(Qt.Checked)
    t.start_btn.click()
    assert {it["vocabId"] for it in page.quiz.items} == {green}


def test_session_length_and_direction_options(window, qapp):
    page = _open_lesson(window, qapp, 1)
    page._show_table("vocab")
    t = page.table_page
    assert not t.dir_combo.isHidden()
    t.len_combo.setCurrentIndex(t.len_combo.findData(10))
    t.dir_combo.setCurrentIndex(t.dir_combo.findData("en-jp"))
    assert window.progress.data["sessionSize"] == 10
    assert window.progress.data["vocabDirection"] == "en-jp"
    t.start_btn.click()
    assert len(page.quiz.items) == 10
    assert {it["lang"] for it in page.quiz.items} == {"ja"}
    page.on_quiz_quit()
    page._show_table("grammar")
    assert page.table_page.dir_combo.isHidden(), "direction applies to vocab only"


def test_redo_mistakes(window, qapp):
    page = _open_lesson(window, qapp, 1)
    items = [_item("v1-001", "student"), _item("v1-002", "teacher"), _item("v1-003", "friend")]
    _start_items(page, items, retype=False)
    q = page.quiz
    _type(q, "student"); _type(q, "")
    _type(q, "dog"); _type(q, "")
    _type(q, "cat"); _type(q, "")
    qapp.processEvents()
    assert page.result_frame.isVisible()
    assert page.redo_btn.isVisible() and page.redo_btn.text() == "Redo mistakes (2)"
    page.redo_btn.click()
    assert sorted(it["answers"][0] for it in page.quiz.items) == ["friend", "teacher"]


def test_weak_words_drill_from_dashboard(window, qapp):
    d = window.dashboard
    assert not d.weak_btn.isEnabled(), "nothing missed yet"
    allv = [v for l in DATA["lessons"] for v in l["vocab"]]
    missed = {allv[5]["id"], allv[300]["id"]}       # two different lessons
    for vid in missed:
        window.progress.word_answer(vid, False)
    window.refresh_all()
    assert d.weak_btn.isEnabled() and d.weak_lbl.text().startswith("2 word(s)")
    d.weak_btn.click()
    qapp.processEvents()
    page = window.stack.currentWidget()
    assert isinstance(page, DrillPage)
    assert {it["vocabId"] for it in page.quiz.items} == missed
    page.on_back()
    qapp.processEvents()
    assert window.stack.currentIndex() == 0 and not window._in_lesson


def test_retype_setting_checkbox(window):
    s = window.settings
    s.retype_check.setChecked(False)
    assert window.progress.data["retypeWrong"] is False
