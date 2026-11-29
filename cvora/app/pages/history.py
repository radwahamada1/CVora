from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QHeaderView, QLineEdit, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from ..widgets import hbox, label


class HistoryPage(QWidget):
    open_job = Signal(str)

    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(12)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Filter by company or title")
        self.filter.textChanged.connect(self._apply_filter)
        self.open_b = QPushButton("Open")
        self.open_b.clicked.connect(self._open)
        self.del_b = QPushButton("Delete")
        self.del_b.setObjectName("Danger")
        self.del_b.clicked.connect(self._delete)
        root.addLayout(hbox(label("Application history", "H1"), None, self.filter))
        root.addWidget(label("Every job CVora has worked on, with the latest resume version. CVora never submits "
                             "applications for you.", "Secondary", wrap=True))
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Company", "Job title", "Date", "Source", "Match", "Resume"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSortingEnabled(True)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        for i in (0, 2, 3, 4, 5):
            h.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        self.table.doubleClicked.connect(lambda *_: self._open())
        root.addWidget(self.table, 1)
        root.addLayout(hbox(None, self.del_b, self.open_b))
        ctl.jobs_changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        rows = self.ctl.store.history()
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            date = (r["created_at"] or r["captured_at"] or "")[:10]
            vals = [r["company"] or "", r["title"] or "Untitled", date, (r["source"] or "").title(),
                    "" if r["score"] is None else r["score"],
                    f"v{r['version']} · {r['status']}" if r["version"] else "not generated"]
            for c, v in enumerate(vals):
                it = QTableWidgetItem()
                it.setData(Qt.DisplayRole, v)
                if c == 0:
                    it.setData(Qt.UserRole, r["job_id"])
                self.table.setItem(i, c, it)
        self.table.setSortingEnabled(True)
        self._apply_filter(self.filter.text())

    def _apply_filter(self, text: str):
        t = text.lower().strip()
        for i in range(self.table.rowCount()):
            hay = " ".join((self.table.item(i, c).text() if self.table.item(i, c) else "") for c in (0, 1)).lower()
            self.table.setRowHidden(i, bool(t) and t not in hay)

    def _selected_job(self) -> str | None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        return self.table.item(rows[0].row(), 0).data(Qt.UserRole)

    def _open(self):
        j = self._selected_job()
        if j:
            self.open_job.emit(j)

    def _delete(self):
        j = self._selected_job()
        if not j:
            return
        if QMessageBox.question(self, "Delete job", "Delete this job and all its resume versions? "
                                "This can't be undone.") == QMessageBox.Yes:
            self.ctl.store.delete_job(j)
            self.ctl.jobs_changed.emit()
