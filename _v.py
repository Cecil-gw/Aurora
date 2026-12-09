import sys
sys.path.insert(0, '.')
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPoint, QTimer
app = QApplication([])
from utils.config_manager import ConfigManager
from ui.main_window import MainWindow
w = MainWindow(ConfigManager())
w.show()
def check():
    print('window:', w.width(), w.height(), flush=True)
    for e in ('L', 'R', 'T', 'B', 'TL', 'TR', 'BL', 'BR'):
        g = [x for x in w._edge_grips if x._edge == e][0]
        c = g.geometry().center()
        child = w.childAt(c)
        print(e, 'childAt:', child.__class__.__name__ if child else 'None', flush=True)
    app.quit()
QTimer.singleShot(1000, check)
app.exec()
