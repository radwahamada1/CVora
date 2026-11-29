"""The Floating Orb: a frameless, translucent, always-on-top companion.

Animation runs on a timer only while a state needs motion; when the orb is
idle the timer is stopped, so it costs no CPU."""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QCursor, QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QLabel, QMenu, QVBoxLayout, QWidget

from .theme import C

STATE_TEXT = {
    "idle": "CVora is ready", "job_detected": "Job detected", "apply_detected": "Apply detected",
    "extracting": "Reading the job", "analyzing": "Analyzing requirements", "generating": "Tailoring your resume",
    "compiling": "Building the PDF", "ready": "Your resume is ready", "error": "Something went wrong",
    "paused": "Detection paused",
}
ANIMATED = {"extracting", "analyzing", "generating", "compiling"}
ONE_SHOT = {"job_detected": 0.9, "apply_detected": 0.45, "ready": 1.1, "error": 0.6}
SIZES = {"small": 56, "medium": 68, "large": 84}


def mark_path() -> tuple[QPainterPath, QPointF, QPointF]:
    """The approved Thread mark in 100-unit space (see brand/build_brand.py)."""
    c = QPainterPath()
    c.moveTo(55.36, 31.96)
    c.arcTo(QRectF(45.5 - 21, 50.5 - 21, 42, 42), 62, 230)
    return c, QPointF(53.37, 69.97), QPointF(75.17, 28.33)


class OrbBubble(QWidget):
    clicked = Signal()

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        self.title = QLabel()
        self.title.setStyleSheet(f"font-weight:600; color:{C['text']}; font-size:13px;")
        self.body = QLabel()
        self.body.setWordWrap(True)
        self.body.setStyleSheet(f"color:{C['text-2']}; font-size:12px;")
        lay.addWidget(self.title)
        lay.addWidget(self.body)
        self.setFixedWidth(260)
        self._hide = QTimer(self, singleShot=True, timeout=self.hide)

    def show_message(self, title: str, body: str, anchor: QRect, seconds: float = 7.0):
        self.title.setText(title)
        self.body.setText(body)
        self.body.setVisible(bool(body))
        self.adjustSize()
        scr = QGuiApplication.screenAt(anchor.center()) or QGuiApplication.primaryScreen()
        g = scr.availableGeometry()
        x = anchor.left() - self.width() - 8
        if x < g.left():
            x = anchor.right() + 8
        y = max(g.top(), min(anchor.center().y() - self.height() // 2, g.bottom() - self.height()))
        self.move(x, y)
        self.show()
        self.raise_()
        self._hide.start(int(seconds * 1000))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(C["border"]), 1))
        p.setBrush(QColor(C["surface"]))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 12, 12)

    def mouseReleaseEvent(self, e):
        self.hide()
        self.clicked.emit()


class Orb(QWidget):
    clicked = Signal()
    moved = Signal(QPoint)           # top-left after a drag
    menu_requested = Signal(QPoint)

    def __init__(self, size: str = "medium"):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.setAccessibleName("CVora orb")
        self.state = "idle"
        self.detail = ""
        self.progress: float | None = None
        self._t0 = time.monotonic()
        self._press: QPoint | None = None
        self._drag_off: QPoint | None = None
        self._dragging = False
        self._timer = QTimer(self, interval=33, timeout=self._tick)
        self.bubble = OrbBubble()
        self.set_size(size)
        self._path, self._tick_a, self._tick_b = mark_path()
        for sig in (QGuiApplication.instance().screenAdded, QGuiApplication.instance().screenRemoved):
            sig.connect(lambda *_: QTimer.singleShot(300, self.ensure_on_screen))

    # ------------------------------------------------------------- public API
    def set_size(self, size: str):
        self._px = SIZES.get(size, 68)
        self.setFixedSize(QSize(self._px + 8, self._px + 8))
        self.update()

    def set_state(self, state: str, detail: str = "", progress: float | None = None):
        changed = state != self.state
        self.state, self.detail, self.progress = state, detail, progress
        self.setToolTip(f"{STATE_TEXT.get(state, state)}" + (f"\n{detail}" if detail else ""))
        if changed:
            self._t0 = time.monotonic()
        if state in ANIMATED or state in ONE_SHOT:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def notify(self, title: str, body: str = "", seconds: float = 7.0):
        if self.isVisible():
            self.bubble.show_message(title, body, self.frameGeometry(), seconds)

    def restore_position(self, saved: dict | None):
        pos = None
        if saved and "x" in saved and "y" in saved:
            pos = QPoint(int(saved["x"]), int(saved["y"]))
        if pos is None or not self._fits(pos):
            g = QGuiApplication.primaryScreen().availableGeometry()
            pos = QPoint(g.right() - self.width() - 24, g.bottom() - self.height() - 96)
        self.move(pos)

    def ensure_on_screen(self):
        if not self._fits(self.pos()):
            self.move(clamp_to_screens(self.pos(), self.size()))
            self.moved.emit(self.pos())

    def _fits(self, pos: QPoint) -> bool:
        r = QRect(pos, self.size())
        return any(s.availableGeometry().contains(r) for s in QGuiApplication.screens())

    # ------------------------------------------------------------- animation
    def _tick(self):
        el = time.monotonic() - self._t0
        if self.state in ONE_SHOT and el > ONE_SHOT[self.state]:
            self._timer.stop()
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        el = time.monotonic() - self._t0
        w = self.width()
        cx = cy = w / 2
        dx = 0.0
        if self.state == "error" and el < ONE_SHOT["error"]:
            dx = math.sin(el * 40) * 3 * (1 - el / ONE_SHOT["error"])
        cx += dx
        r_body = self._px / 2 - 3
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(C["bg"]))
        p.drawEllipse(QPointF(cx, cy), r_body, r_body)

        ring_r = self._px / 2
        rect = QRectF(cx - ring_r, cy - ring_r, ring_r * 2, ring_r * 2)
        accent, mint, coral, faint = QColor(C["accent"]), QColor(C["success"]), QColor(C["danger"]), QColor(C["border"])

        def ring(color, width=2.0):
            p.setPen(QPen(color, width, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)

        def arc(start_deg, span_deg, color, width=2.0):
            ring(color, width)
            p.drawArc(rect, int(start_deg * 16), int(span_deg * 16))

        st = self.state
        tick_color = accent
        c_alpha = 255
        if st in ("idle", "paused"):
            ring(faint, 1.5)
            p.drawEllipse(rect)
        elif st == "job_detected":
            ring(faint, 1.5)
            p.drawEllipse(rect)
            pulse = max(0.0, 1 - el / ONE_SHOT[st])
            p.setPen(Qt.NoPen)
            p.setBrush(accent)
            p.drawEllipse(QPointF(cx, cy - ring_r), 2.6 + 2 * pulse, 2.6 + 2 * pulse)
        elif st == "apply_detected":
            frac = min(1.0, el / ONE_SHOT[st])
            arc(90, -360 * frac, accent)
        elif st == "extracting":
            arc(90 - (el * 240) % 360, -70, accent)
        elif st == "analyzing":
            a = 90 - (el * 200) % 360
            arc(a, -60, accent)
            arc(a + 180, -60, accent)
        elif st == "generating":
            ring(faint, 1.5)
            p.drawEllipse(rect)
            arc(90 - (el * 160) % 360, -90, accent)
        elif st == "compiling":
            ring(faint, 1.5)
            p.drawEllipse(rect)
            frac = self.progress if self.progress is not None else (0.15 + 0.8 * (1 - math.exp(-el / 3)))
            arc(90, -360 * frac, accent)
        elif st == "ready":
            pulse = max(0.0, 1 - el / ONE_SHOT[st])
            arc(90, -360, mint, 2.0 + 1.5 * pulse)
            tick_color = mint
        elif st == "error":
            arc(90, -360, coral)
            tick_color = coral
            c_alpha = 115

        # mark
        s = (self._px * 0.6) / 100
        p.save()
        p.translate(cx - 50 * s, cy - 50 * s)
        p.scale(s, s)
        pen = QPen(QColor(244, 243, 239, c_alpha), 8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(self._path)
        tp = QPen(tick_color, 8, Qt.SolidLine, Qt.RoundCap)
        if st == "generating":
            length = math.hypot(self._tick_b.x() - self._tick_a.x(), self._tick_b.y() - self._tick_a.y()) / 8
            frac = (el % 1.6) / 1.6
            tp.setDashPattern([max(0.01, length * frac), 1000])
        p.setPen(tp)
        p.drawLine(self._tick_a, self._tick_b)
        p.restore()

    # ------------------------------------------------------------- input
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._press = e.globalPosition().toPoint()
            self._drag_off = self._press - self.pos()
            self._dragging = False

    def mouseMoveEvent(self, e):
        if self._press is None:
            return
        gp = e.globalPosition().toPoint()
        if not self._dragging and (gp - self._press).manhattanLength() > 5:
            self._dragging = True
            self.bubble.hide()
        if self._dragging:
            self.move(gp - self._drag_off)

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or self._press is None:
            return
        if self._dragging:
            self.ensure_on_screen()
            self.moved.emit(self.pos())
        else:
            self.clicked.emit()
        self._press = None
        self._dragging = False

    def contextMenuEvent(self, e):
        self.menu_requested.emit(e.globalPos())

    def moveEvent(self, e):
        if self.bubble.isVisible() and not self._dragging:
            self.bubble.hide()


def clamp_rect(x: int, y: int, w: int, h: int, screens: list[tuple[int, int, int, int]]) -> tuple[int, int]:
    """Nearest top-left (x, y) that keeps a w*h window fully inside one of the
    screens, each given as (left, top, width, height) of its available area."""
    best, best_d = (x, y), None
    for sl, st, sw, sh in screens:
        nx = min(max(x, sl), sl + sw - w)
        ny = min(max(y, st), st + sh - h)
        d = (nx - x) ** 2 + (ny - y) ** 2
        if best_d is None or d < best_d:
            best, best_d = (nx, ny), d
    return best


def clamp_to_screens(pos: QPoint, size: QSize) -> QPoint:
    rects = [(g.left(), g.top(), g.width(), g.height())
             for g in (s.availableGeometry() for s in QGuiApplication.screens())]
    x, y = clamp_rect(pos.x(), pos.y(), size.width(), size.height(), rects)
    return QPoint(x, y)
