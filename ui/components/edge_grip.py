"""无边框窗口的边缘/角落缩放控件：纯 Qt 实现，不依赖原生消息。"""
from __future__ import annotations

from PySide6.QtCore import QRect
from PySide6.QtGui import QCursor
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

_CURSORS = {
    "L": Qt.SizeHorCursor, "R": Qt.SizeHorCursor,
    "T": Qt.SizeVerCursor, "B": Qt.SizeVerCursor,
    "TL": Qt.SizeFDiagCursor, "BR": Qt.SizeFDiagCursor,
    "TR": Qt.SizeBDiagCursor, "BL": Qt.SizeBDiagCursor,
}


class EdgeGrip(QWidget):
    """贴在父窗口边缘/角落的透明缩放热区。

    edge 取值：L / R / T / B / TL / TR / BL / BR
    """

    def __init__(self, window: QWidget, edge: str, thickness: int = 6, corner: int = 12) -> None:
        super().__init__(window)
        self._window = window
        self._edge = edge
        self._thickness = thickness
        self._corner = corner
        self.setCursor(_CURSORS[edge])
        self.setMouseTracking(False)
        self._press_pos = None
        self._press_geom = None

    # ---- 几何 ----
    def update_geometry(self) -> None:
        w, h = self.parentWidget().width(), self.parentWidget().height()
        t, c = self._thickness, self._corner
        edge = self._edge
        if edge == "L":
            self.setGeometry(0, c, t, h - 2 * c)
        elif edge == "R":
            self.setGeometry(w - t, c, t, h - 2 * c)
        elif edge == "T":
            self.setGeometry(c, 0, w - 2 * c, t)
        elif edge == "B":
            self.setGeometry(c, h - t, w - 2 * c, t)
        elif edge == "TL":
            self.setGeometry(0, 0, c, c)
        elif edge == "TR":
            self.setGeometry(w - c, 0, c, c)
        elif edge == "BL":
            self.setGeometry(0, h - c, c, c)
        elif edge == "BR":
            self.setGeometry(w - c, h - c, c, c)

    # ---- 交互 ----
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._press_pos = event.globalPosition().toPoint()
            self._press_geom = self._window.geometry()

    def mouseMoveEvent(self, event) -> None:
        if not self._press_pos:
            return
        pos = event.globalPosition().toPoint()
        dx = pos.x() - self._press_pos.x()
        dy = pos.y() - self._press_pos.y()
        geom = QRect(self._press_geom)
        min_w = max(self._window.minimumWidth(), 420)
        min_h = max(self._window.minimumHeight(), 320)
        edge = self._edge
        if "L" in edge:
            new_w = geom.width() - dx
            if new_w >= min_w:
                geom.setLeft(geom.left() + dx)
                geom.setWidth(new_w)
            else:
                geom.setLeft(geom.right() - min_w + 1)
                geom.setWidth(min_w)
        if "R" in edge:
            geom.setWidth(max(min_w, geom.width() + dx))
        if "T" in edge:
            new_h = geom.height() - dy
            if new_h >= min_h:
                geom.setTop(geom.top() + dy)
                geom.setHeight(new_h)
            else:
                geom.setTop(geom.bottom() - min_h + 1)
                geom.setHeight(min_h)
        if "B" in edge:
            geom.setHeight(max(min_h, geom.height() + dy))
        self._window.setGeometry(geom)

    def mouseReleaseEvent(self, event) -> None:
        self._press_pos = None
        self._press_geom = None
