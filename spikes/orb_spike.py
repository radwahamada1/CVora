import sys, time, os
from PySide6.QtCore import Qt, QTimer, QPoint, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QGuiApplication, QPainterPath
from PySide6.QtWidgets import QApplication, QWidget

class Orb(QWidget):
    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.resize(72, 72); self._drag = None
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen); p.setBrush(QColor("#18181D")); p.drawEllipse(QRectF(6, 6, 60, 60))
        p.setPen(QPen(QColor("#8B7CF7"), 2)); p.setBrush(Qt.NoBrush); p.drawEllipse(QRectF(3, 3, 66, 66))
        p.translate(14, 14); p.scale(0.44, 0.44)
        pen = QPen(QColor("#F4F3EF")); pen.setWidthF(8); pen.setCapStyle(Qt.RoundCap); p.setPen(pen)
        path = QPainterPath(); path.moveTo(55.36, 31.96); path.arcTo(QRectF(24.5, 29.5, 42, 42), 62, 230); p.drawPath(path)
        pen.setColor(QColor("#8B7CF7")); p.setPen(pen); p.drawLine(53.37*1, 69.97, 75.17, 28.33)
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton: self._drag = e.globalPosition().toPoint() - self.pos()
    def mouseMoveEvent(self, e):
        if self._drag is not None: self.move(e.globalPosition().toPoint() - self._drag)
    def mouseReleaseEvent(self, e): self._drag = None

app = QApplication(sys.argv)
scr = QGuiApplication.primaryScreen()
print("screen", scr.geometry(), "dpr", scr.devicePixelRatio(), "logical dpi", scr.logicalDotsPerInch())
o = Orb(); g = scr.availableGeometry(); o.move(g.right() - 120, g.bottom() - 160); o.show()
print("flags topmost", bool(o.windowFlags() & Qt.WindowStaysOnTopHint), "pos", o.pos())
def grab():
    shot = scr.grabWindow(0)
    out = sys.argv[1]; shot.save(out); print("saved", shot.size())
    # crop around orb at device pixels
    r = o.frameGeometry(); d = scr.devicePixelRatio()
    shot.copy(int((r.x()-40)*d), int((r.y()-40)*d), int((r.width()+80)*d), int((r.height()+80)*d)).scaled(304, 304).save(out.replace(".png","_crop.png"))
    t0 = time.process_time(); QTimer.singleShot(3000, lambda: (print("cpu sec over 3s idle", round(time.process_time()-t0, 3)), app.quit()))
QTimer.singleShot(1500, grab)
app.exec()
