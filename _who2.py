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
    gpos = w.mapToGlobal(QPoint(x, y))
    top = QApplication.widgetAt(gpos)
    chain = []
    cur = top
    while cur is not None and cur is not w:
        chain.append(cur.__class__.__name__ + ('/' + cur.objectName() if cur.objectName() else ''))
        cur = cur.parentWidget()
    return ' > '.join(chain) or '(main window)'
for name, (x, y) in {'R-mid': (w.width()-3, w.height()//2), 'B-mid': (w.width()//2, w.height()-3),
                     'L-mid': (3, w.height()//2), 'TL': (6, 6)}.items():
    print(name, '->', chain_at(x, y))
app.quit()
