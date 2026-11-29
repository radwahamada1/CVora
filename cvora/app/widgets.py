"""Small shared UI building blocks."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from .theme import C


def label(text: str = "", obj: str | None = None, wrap: bool = False, selectable: bool = False) -> QLabel:
    lab = QLabel(text)
    if obj:
        lab.setObjectName(obj)
    lab.setWordWrap(wrap)
    if selectable:
        lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return lab


def card(*children, spacing: int = 8, margins=(16, 14, 16, 14)) -> QFrame:
    f = QFrame()
    f.setObjectName("Card")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    for ch in children:
        if isinstance(ch, QWidget):
            lay.addWidget(ch)
        else:
            lay.addLayout(ch)
    return f


def hbox(*children, spacing: int = 8, stretch_end: bool = False) -> QHBoxLayout:
    lay = QHBoxLayout()
    lay.setSpacing(spacing)
    lay.setContentsMargins(0, 0, 0, 0)
    for ch in children:
        if ch is None:
            lay.addStretch(1)
        elif isinstance(ch, QLabel) and ch.objectName() in ("H1", "Secondary") and ch.wordWrap():
            lay.addWidget(ch, 3)      # titles take the free space instead of wrapping early
        elif isinstance(ch, QWidget):
            lay.addWidget(ch)
        else:
            lay.addLayout(ch)
    if stretch_end:
        lay.addStretch(1)
    return lay


BADGE = {
    "matched": ("Matched", "success"), "partial": ("Partial", "warning"), "missing": ("Missing", "danger"),
    "ready": ("Ready", "success"), "failed": ("Failed", "danger"), "working": ("Working", "accent"),
    "cancelled": ("Cancelled", "muted"), "accepted": ("Applied", "success"), "rejected": ("Rejected", "muted"),
    "blocked": ("Blocked", "danger"), "required": ("Required", "text-2"), "preferred": ("Preferred", "muted"),
}


def badge(kind: str, text: str | None = None) -> QLabel:
    t, color = BADGE.get(kind, (kind.title(), "muted"))
    lab = QLabel(text or t)
    lab.setObjectName("Badge")
    col = QColor(C[color])
    lab.setStyleSheet(f"color:{C[color]}; background: rgba({col.red()},{col.green()},{col.blue()},0.14);"
                      f"border-radius:9px; padding:2px 8px; font-size:11px; font-weight:600;")
    lab.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
    return lab


def score_color(score: int | None) -> str:
    if score is None:
        return C["muted"]
    return C["success"] if score >= 75 else C["warning"] if score >= 50 else C["danger"]


class ScoreRing(QWidget):
    def __init__(self, size: int = 92):
        super().__init__()
        self.setFixedSize(size, size)
        self.score: int | None = None

    def set_score(self, s: int | None):
        self.score = s
        self.setAccessibleName(f"Match score {s}" if s is not None else "No score")
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect().adjusted(6, 6, -6, -6)
        p.setPen(QPen(QColor(C["border"]), 6))
        p.drawEllipse(r)
        if self.score is not None:
            p.setPen(QPen(QColor(score_color(self.score)), 6, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(r, 90 * 16, int(-360 * 16 * self.score / 100))
        p.setPen(QColor(C["text"]))
        f = p.font()
        f.setPointSize(18)
        f.setWeight(f.Weight.DemiBold)
        p.setFont(f)
        p.drawText(self.rect(), Qt.AlignCenter, "—" if self.score is None else str(self.score))


class Bar(QWidget):
    """Thin horizontal progress bar for score components."""
    def __init__(self, frac: float, color: str):
        super().__init__()
        self.frac, self.color = max(0.0, min(1.0, frac)), color
        self.setFixedHeight(6)
        self.setMinimumWidth(80)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(C["border"]))
        p.drawRoundedRect(self.rect(), 3, 3)
        if self.frac > 0:
            r = self.rect()
            r.setWidth(int(r.width() * self.frac))
            p.setBrush(QColor(self.color))
            p.drawRoundedRect(r, 3, 3)


class _HeightForWidth(QObject):
    """Wrapped labels report a one-line minimum height, so a scroll area would
    squash cards instead of scrolling. Pin the page's minimum height to what the
    layout needs at the current width."""

    def eventFilter(self, obj, ev):
        if ev.type() in (QEvent.Resize, QEvent.LayoutRequest) and obj.layout() is not None:
            h = obj.layout().totalHeightForWidth(obj.width())
            if h > 0 and obj.minimumHeight() != h:
                obj.setMinimumHeight(h)
        return False


_HFW = None


def scroll_page(inner: QWidget) -> QScrollArea:
    global _HFW
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    inner.setObjectName("Page")
    if _HFW is None:
        _HFW = _HeightForWidth()
    inner.installEventFilter(_HFW)
    sa.setWidget(inner)
    return sa


def clear_layout(lay) -> None:
    while lay.count():
        it = lay.takeAt(0)
        w = it.widget()
        if w is not None:
            w.hide()            # remove from screen now; deleteLater runs on the next loop pass
            w.setParent(None)
            w.deleteLater()
        elif it.layout() is not None:
            clear_layout(it.layout())


class ManualJobDialog(QDialog):
    """Manual fallback: paste a job description from any site."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add a job")
        self.setMinimumWidth(620)
        lay = QVBoxLayout(self)
        lay.addWidget(label("Paste the job description. CVora will analyze it and tailor your resume.", "Secondary", wrap=True))
        form = QFormLayout()
        self.title = QLineEdit()
        self.title.setPlaceholderText("Senior Data Engineer")
        self.company = QLineEdit()
        self.company.setPlaceholderText("Fabrikam")
        self.location = QLineEdit()
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://")
        form.addRow("Job title", self.title)
        form.addRow("Company", self.company)
        form.addRow("Location", self.location)
        form.addRow("Link (optional)", self.url)
        lay.addLayout(form)
        self.desc = QPlainTextEdit()
        self.desc.setPlaceholderText("Paste the full job description here")
        self.desc.setMinimumHeight(260)
        lay.addWidget(self.desc)
        self.err = label("", wrap=True)
        self.err.setStyleSheet(f"color:{C['danger']}")
        self.err.hide()
        lay.addWidget(self.err)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Tailor my resume")
        bb.button(QDialogButtonBox.Ok).setObjectName("Primary")
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.desc.textChanged.connect(self.err.hide)

    def _ok(self):
        if len(self.desc.toPlainText().strip()) < 80:
            self.err.setText("Paste the full job description (at least a few sentences).")
            self.err.show()
            return
        self.accept()

    def values(self) -> dict:
        return {"title": self.title.text(), "company": self.company.text(), "location": self.location.text(),
                "url": self.url.text(), "description": self.desc.toPlainText()}
