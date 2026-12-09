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
def chain_at(x, y):
    g = w.mapToGlobal(QPoint(x, y))
    top = QApplication.widgetAt(g)
    chain = []
    cur = top
    while cur is not None and cur is not w:
        chain.append(cur.__class__.__name__)
        cur = cur.parentWidget()
    return ' > '.join(chain) or 'main-window'
print('R before manual raise:', chain_at(w.width()-3, w.height()//2))
w._raise_edge_grips()
app.processEvents()
print('R after manual raise:', chain_at(w.width()-3, w.height()//2))
print('B after manual raise:', chain_at(w.width()//2, w.height()-3))
app.quit()
