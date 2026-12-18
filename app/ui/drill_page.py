"""Standalone drill page (weak words across all lessons) reusing QuizWidget."""
import random

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
)

from app.ui.quiz_widget import QuizWidget


class DrillPage(QWidget):
    """make_items() builds a fresh session each time (Again re-reads the
    current weak words)."""

    def __init__(self, progress, make_items, title, on_back, on_change=None, parent=None):
        super().__init__(parent)
        self.progress = progress
        self.make_items = make_items
        self.title = title
        self.on_back = on_back
        self.on_change = on_change
        self.greens_gained = 0
        self.mistakes = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 20, 28, 20)
        outer.setSpacing(14)

        header = QHBoxLayout()
        back = QPushButton("‹ Dashboard")
        back.setProperty("class", "ghost")
        back.clicked.connect(self.on_back)
        header.addWidget(back)
        t = QLabel(title)
        t.setProperty("class", "h1")
        header.addWidget(t)
        header.addStretch(1)
        outer.addLayout(header)

        wrap = QHBoxLayout()
        wrap.addStretch(1)
        self.quiz = QuizWidget(self)
        self.quiz.setMaximumWidth(760)
        self.quiz.answer_given.connect(self._on_answer)
        self.quiz.finished.connect(self._on_finished)
        wrap.addWidget(self.quiz, 1)
        wrap.addStretch(1)
        outer.addLayout(wrap, 1)

        rwrap = QHBoxLayout()
        rwrap.addStretch(1)
        self.result_frame = QFrame()
        self.result_frame.setProperty("class", "card")
        self.result_frame.setMaximumWidth(640)
        res = QVBoxLayout(self.result_frame)
        res.setContentsMargins(32, 32, 32, 32)
        res.setSpacing(10)
        res.addStretch(1)
        self.res_score = QLabel("")
        self.res_score.setProperty("class", "scoreBig")
        self.res_score.setAlignment(Qt.AlignCenter)
        res.addWidget(self.res_score)
        self.res_note = QLabel("")
        self.res_note.setProperty("class", "muted")
        self.res_note.setAlignment(Qt.AlignCenter)
        self.res_note.setWordWrap(True)
        res.addWidget(self.res_note)
        row = QHBoxLayout()
        row.addStretch(1)
        self.redo_btn = QPushButton("Redo mistakes")
        self.redo_btn.setProperty("class", "primary")
        self.redo_btn.clicked.connect(self._redo)
        row.addWidget(self.redo_btn)
        self.again_btn = QPushButton("Again")
        self.again_btn.setProperty("class", "primary")
        self.again_btn.clicked.connect(self._restart)
        row.addWidget(self.again_btn)
        done = QPushButton("Back")
        done.setProperty("class", "ghost")
        done.clicked.connect(self.on_back)
        row.addWidget(done)
        row.addStretch(1)
        res.addLayout(row)
        res.addStretch(1)
        rwrap.addWidget(self.result_frame, 1)
        rwrap.addStretch(1)
        outer.addLayout(rwrap, 1)
        self.result_frame.hide()

        self._restart()

    def _run(self, items):
        self.result_frame.hide()
        self.greens_gained = 0
        if not items:
            self.res_score.setText("No weak words")
            self.res_note.setText("Nothing to drill: weak words are ones you've missed that "
                                  "don't have a green star yet. Practise some lessons first.")
            self.redo_btn.hide()
            self.again_btn.hide()
            self.result_frame.show()
            return
        self.quiz.start(items, sound=self.progress.data.get("soundOn", True),
                        retype=self.progress.data.get("retypeWrong", True))

    def _restart(self):
        self._run(self.make_items())

    def _redo(self):
        items = [dict(q) for q in self.mistakes]
        random.shuffle(items)
        self._run(items)

    def _on_answer(self, item, ok, hinted=False):
        if not item.get("vocabId") or (ok and hinted):
            self.quiz.show_word_status(None)
            return
        status = self.progress.word_answer(item["vocabId"], ok)
        self.quiz.show_word_status(status)
        if status.get("gained_green"):
            self.greens_gained += 1
        if self.on_change:
            self.on_change()

    def _on_finished(self, result):
        score, total = result["score"], result["total"]
        self.mistakes = result.get("mistakes", [])
        ratio = score / total if total else 0
        xp = round(ratio * 20) + (5 if ratio == 1 else 0)
        self.progress.add_xp(xp)
        self.res_score.setText(f"{score} / {total}")
        self.res_note.setText(f"+{xp} XP · {self.greens_gained} green star(s) earned")
        self.redo_btn.setText(f"Redo mistakes ({len(self.mistakes)})")
        self.redo_btn.setVisible(bool(self.mistakes))
        self.again_btn.show()
        self.result_frame.show()
        if self.on_change:
            self.on_change()

    def on_quiz_quit(self):
        self.on_back()
