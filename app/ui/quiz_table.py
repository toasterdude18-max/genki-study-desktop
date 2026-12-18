"""Education-Perfect-style preview table: every word/point in a drill with its
answer and per-word progress, shown before the quiz starts.

Tick words to study only those; choose the vocab direction and the session
length (both remembered in progress)."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView, QComboBox,
)

from app import models as M

VID_ROLE = Qt.UserRole + 1


class QuizTable(QWidget):
    def __init__(self, progress, on_start, on_back, parent=None):
        super().__init__(parent)
        self.progress = progress
        self.on_start = on_start
        self.on_back = on_back

        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 12, 4, 4)
        lay.setSpacing(10)

        header = QHBoxLayout()
        back = QPushButton("‹ Back")
        back.setProperty("class", "ghost")
        back.clicked.connect(self.on_back)
        header.addWidget(back)
        self.title_lbl = QLabel("")
        self.title_lbl.setProperty("class", "modeTitle")
        header.addWidget(self.title_lbl)
        header.addStretch(1)
        self.count_lbl = QLabel("")
        self.count_lbl.setProperty("class", "muted")
        header.addWidget(self.count_lbl)
        lay.addLayout(header)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Study", "Word", "Answer", "Progress"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setFocusPolicy(Qt.NoFocus)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.Stretch)
        hh.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.itemChanged.connect(lambda _item: self._update_start_label())
        lay.addWidget(self.table, 1)

        opts = QHBoxLayout()
        self.select_btn = QPushButton("Tick all")
        self.select_btn.setProperty("class", "ghost")
        self.select_btn.clicked.connect(self._toggle_all)
        opts.addWidget(self.select_btn)
        opts.addStretch(1)
        self.dir_lbl = QLabel("Direction")
        self.dir_lbl.setProperty("class", "muted")
        opts.addWidget(self.dir_lbl)
        self.dir_combo = QComboBox()
        for key, label in M.VOCAB_DIRECTIONS:
            self.dir_combo.addItem(label, key)
        self._select_data(self.dir_combo, self.progress.data.get("vocabDirection", "both"))
        self.dir_combo.currentIndexChanged.connect(
            lambda _i: self.progress.set(vocabDirection=self.dir_combo.currentData()))
        opts.addWidget(self.dir_combo)
        len_lbl = QLabel("Questions")
        len_lbl.setProperty("class", "muted")
        opts.addWidget(len_lbl)
        self.len_combo = QComboBox()
        for n in M.SESSION_SIZES:
            self.len_combo.addItem(str(n), n)
        self._select_data(self.len_combo, self.progress.data.get("sessionSize", 50))
        self.len_combo.currentIndexChanged.connect(
            lambda _i: self.progress.set(sessionSize=self.len_combo.currentData()))
        opts.addWidget(self.len_combo)
        lay.addLayout(opts)

        foot = QHBoxLayout()
        self.notice_lbl = QLabel("")
        self.notice_lbl.setProperty("class", "muted")
        self.notice_lbl.setWordWrap(True)
        foot.addWidget(self.notice_lbl, 1)
        self.start_btn = QPushButton("Start")
        self.start_btn.setProperty("class", "primary")
        self.start_btn.clicked.connect(self.on_start)
        foot.addWidget(self.start_btn)
        lay.addLayout(foot)

    @staticmethod
    def _select_data(combo, value):
        i = combo.findData(value)
        combo.setCurrentIndex(i if i >= 0 else combo.count() - 1)

    def show_notice(self, text):
        self.notice_lbl.setText(text)

    def set_rows(self, title, rows, show_direction=False):
        self.notice_lbl.setText("")
        self.title_lbl.setText(title)
        self.count_lbl.setText(f"{len(rows)} item(s)")
        self.dir_lbl.setVisible(show_direction)
        self.dir_combo.setVisible(show_direction)
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        any_vid = False
        for r in rows:
            i = self.table.rowCount()
            self.table.insertRow(i)
            tick = QTableWidgetItem("")
            if r.get("vid"):
                any_vid = True
                tick.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
                tick.setCheckState(Qt.Unchecked)
                tick.setData(VID_ROLE, r["vid"])
            else:
                tick.setFlags(Qt.ItemIsEnabled)
            self.table.setItem(i, 0, tick)
            self.table.setItem(i, 1, QTableWidgetItem(r["stim"]))
            self.table.setItem(i, 2, QTableWidgetItem(r["ans"]))
            self.table.setItem(i, 3, QTableWidgetItem(self._progress(r.get("vid"))))
        self.table.setColumnHidden(0, not any_vid)
        self.select_btn.setVisible(any_vid)
        self.table.blockSignals(False)
        self._update_start_label()

    def _tick_items(self):
        out = []
        for i in range(self.table.rowCount()):
            it = self.table.item(i, 0)
            if it is not None and it.flags() & Qt.ItemIsUserCheckable:
                out.append(it)
        return out

    def selected_vids(self):
        """Vocab ids of ticked rows (empty set = study everything)."""
        return {it.data(VID_ROLE) for it in self._tick_items() if it.checkState() == Qt.Checked}

    def _toggle_all(self):
        items = self._tick_items()
        tick = not all(it.checkState() == Qt.Checked for it in items)
        self.table.blockSignals(True)
        for it in items:
            it.setCheckState(Qt.Checked if tick else Qt.Unchecked)
        self.table.blockSignals(False)
        self._update_start_label()

    def _update_start_label(self):
        n = len(self.selected_vids())
        self.start_btn.setText(f"Start ({n} ticked)" if n else "Start")
        items = self._tick_items()
        self.select_btn.setText("Untick all" if items and n == len(items) else "Tick all")

    def session_size(self):
        return self.len_combo.currentData()

    def direction(self):
        return self.dir_combo.currentData()

    def _progress(self, vocab_id):
        if not vocab_id:
            return "—"
        c = self.progress.word_card(vocab_id)
        g, y = c["green"], c["yellow"]
        s = ("★" * min(g, 3) + (f"×{g}" if g > 3 else "")) if g else ""
        return s + "●" * y + "○" * (M.YELLOW_MAX - y)
