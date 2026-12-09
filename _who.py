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
# 右缘中点 / 底缘中点 / 左缘中点 / TL角
pts = {
    'R-mid': (w.width()-3, w.height()//2),
    'B-mid': (w.width()//2, w.height()-3),
    'L-mid': (3, w.height()//2),
    'TL': (6, 6),
}
for name, (x, y) in pts.items():
    gpos = w.mapToGlobal(QPoint(x, y))
    top = QApplication.widgetAt(gpos)
    chain = []
    cur = top
    while cur is not None:
        chain.append(f'{cur.__class__.__name__}({cur.objectName()})')
        cur = cur.parentWidget()
    print(name, '->', ' > '.join(chain))
app.quit()
