from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QSizePolicy, QStackedWidget, QScrollArea
from PySide6.QtGui import QShortcut, QKeySequence


class LocalCastWindow(QWidget):
    def __init__(self, stop):
        super().__init__(None, Qt.Window)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle("Sìglow · 本地投屏")
        self.setMinimumSize(240, 180)
        self.resize(640, 720)
        self.stop = stop
        self.allow_close = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.picture = QLabel(alignment=Qt.AlignCenter)
        self.picture.setWordWrap(True)
        self.picture.setTextFormat(Qt.RichText)
        self.picture.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.picture.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.picture.setStyleSheet("background:#101514;color:#eef4f0;padding:0")
        self.pages = QStackedWidget()
        layout.addWidget(self.pages)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setStyleSheet("QScrollArea{background:#f5f7f4;border:0}")
        self.waiting = QLabel()
        self.waiting.setWordWrap(True)
        self.waiting.setTextFormat(Qt.RichText)
        self.waiting.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.waiting.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.waiting.setMargin(28)
        self.waiting.setStyleSheet("background:#f5f7f4;color:#263d33;font-size:15px")
        self.waiting.setMinimumWidth(200)
        scroll.setWidget(self.waiting)
        self.pages.addWidget(scroll)
        self.pages.addWidget(self.picture)
        QShortcut(QKeySequence("F11"), self, activated=self.toggle_fullscreen)
        QShortcut(QKeySequence("Esc"), self, activated=self.showNormal)

    def show_waiting(self, text):
        if self.waiting.text() != text:
            self.waiting.setText(text)
        self.pages.setCurrentIndex(0)

    def show_frame(self, pixmap):
        self.picture.setPixmap(pixmap)
        self.pages.setCurrentIndex(1)

    def toggle_fullscreen(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def closeEvent(self, event):
        if not self.allow_close:
            self.allow_close = True
            self.stop()
        super().closeEvent(event)
