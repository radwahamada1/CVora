import sys, os
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QLabel
app = QApplication(sys.argv)
w = QLabel("CVora shell"); w.show()
def done():
    open(os.path.join(os.environ.get("TEMP", "."), "cvora_shell_ok.txt"), "w").write("ok")
    app.quit()
QTimer.singleShot(1500, done)
app.exec()
