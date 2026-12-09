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
def top_at(x, y):
    g = w.mapToGlobal(QPoint(x, y))
    top = QApplication.widgetAt(g)
    chain = []
    cur = top
    while cur is not None and cur is not w:
        chain.append(cur.__class__.__name__)
        cur = cur.parentWidget()
    return ' > '.join(chain) or 'main-window'
print('R-mid before page switch:', top_at(w.width()-3, w.height()//2))
# 切换页面（触发背景/页面置顶）
w._apply_page_background(1, animate=False)
app.processEvents()
w.refresh_devices([], '')
app.processEvents()
print('R-mid after:', top_at(w.width()-3, w.height()//2))
print('B-mid after:', top_at(w.width()-3, w.height()-3))
print('L-mid after:', top_at(3, w.height()//2))
r_ok = 'EdgeGrip' in top_at(w.width()-3, w.height()//2)
b_ok = 'EdgeGrip' in top_at(w.width()-3, w.height()-3)
print('PASS' if (r_ok and b_ok) else 'CHECK')
app.quit()
