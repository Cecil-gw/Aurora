import sys
sys.path.insert(0, '.')
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPoint
app = QApplication([])
from utils.config_manager import ConfigManager
from ui.main_window import MainWindow
w = MainWindow(ConfigManager())
w.show()
app.processEvents()
print('window:', w.width(), w.height(), 'visible:', w.isVisible(), flush=True)
for g in w._edge_grips:
    geo = g.geometry()
    print(g._edge, 'geo:', geo.x(), geo.y(), geo.width(), geo.height(), '| visible:', g.isVisible(), '| enabled:', g.isEnabled(), '| parent is window:', g.parentWidget() is w, flush=True)
print('childAt R:', w.childAt(QPoint(w.width()-3, w.height()//2)), flush=True)
print('childAt B:', w.childAt(QPoint(w.width()//2, w.height()-3)), flush=True)
app.quit()
