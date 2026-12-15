import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

from utils.i18n import tr
from ui.theme import COLORS


class VideoLabel(QLabel):
    double_clicked = Signal()
    control = Signal(dict)
    press = None

    def normalized(self, point):
        picture = self.pixmap()
        if not picture or picture.isNull():
            return None
        logical = picture.deviceIndependentSize()
        w, h = logical.width(), logical.height()
        x = (point.x() - (self.width()-w)/2) / w
        y = (point.y() - (self.height()-h)/2) / h
        return (x,y) if 0 <= x < 1 and 0 <= y < 1 else None

    def mousePressEvent(self, event):
        point = self.normalized(event.position())
        self.press = None
        if not point:
            return
        if event.button() == Qt.LeftButton:
            self.press = point, time.monotonic()
        elif event.button() == Qt.RightButton:
            self.control.emit({"action":"back"})

    def mouseReleaseEvent(self, event):
        start, self.press = self.press, None
        end = self.normalized(event.position())
        if start and end and event.button() == Qt.LeftButton:
            (x,y), then = start
            self.control.emit(dict(action="gesture",x=x,y=y,endX=end[0],endY=end[1],
                                   ms=max(45,min(1500,int((time.monotonic()-then)*1000)))))

    def wheelEvent(self, event):
        point = self.normalized(event.position())
        delta = event.angleDelta().y()
        if point and delta:
            x,y = point
            y = max(.26,min(.74,y))
            self.control.emit(dict(action="gesture",x=x,y=y,endX=x,endY=y+(.24 if delta>0 else -.24),ms=180))
            event.accept()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.double_clicked.emit()
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)


class RemoteWindow(QWidget):
    closed = Signal()
    controls_changed = Signal(bool, bool)

    def __init__(self, receiver, open_apk):
        super().__init__(None, Qt.Window)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle(tr("远程控制 · Aurora"))
        self.setMinimumSize(360, 360)
        area = self.screen().availableGeometry()
        self.resize(min(520, area.width()), min(800, int(area.height() * .85)))
        share = getattr(receiver,"share",False) is True
        self.receiver = receiver
        self.last_frame = None
        self.was_maximized = False
        self.controls = (False, False)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)
        waiting = QWidget()
        column = QVBoxLayout(waiting)
        column.setContentsMargins(24, 20, 24, 20)
        column.setSpacing(14)
        column.addStretch()
        title = QLabel(tr("共享电脑屏幕 · 可切换显示器") if share else tr("电脑控制手机"), alignment=Qt.AlignCenter)
        title.setObjectName("PageTitle")
        column.addWidget(title)
        self.status = QLabel(alignment=Qt.AlignCenter)
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.status.setStyleSheet(f"color:{COLORS['accent_pressed']};font-size:17px")
        self.qr_label = QLabel()
        self.qr_value = None
        column.addWidget(self.qr_label,0,Qt.AlignCenter)
        column.addWidget(self.status)
        self.allow = QPushButton(tr("核对一致，允许手机查看并控制各显示器") if share else tr("核对一致，连接并控制"))
        self.previous_check = ""
        self.allow.setObjectName("PrimaryButton")
        self.allow.clicked.connect(self.approve)
        self.keep = QCheckBox("记住此设备，下次凭投屏码可查看并控制电脑")
        column.addWidget(self.keep, 0, Qt.AlignCenter)
        column.addWidget(self.allow, 0, Qt.AlignCenter)
        column.addStretch()
        apk = QPushButton(tr("打开 APK 所在文件夹"))
        apk.setObjectName("GhostButton")
        apk.clicked.connect(open_apk)
        column.addWidget(apk, 0, Qt.AlignCenter)
        self.stack.addWidget(waiting)
        self.video = VideoLabel(alignment=Qt.AlignCenter)
        self.video.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.video.setStyleSheet("background:#101514")
        self.video.control.connect(receiver.send_control)
        self.video.double_clicked.connect(self.toggle_fullscreen)
        self.video.setToolTip(tr("左键点击或拖动，滚轮滑动，右键返回，F11 全屏"))
        self.stack.addWidget(self.video)
        self.bar = QWidget()
        row = QHBoxLayout(self.bar)
        row.setContentsMargins(12, 8, 12, 8)
        self.info = QLabel(tr("电脑 → 手机") if share else tr("远程接收"))
        self.info.setObjectName("Muted")
        row.addWidget(self.info, 1)
        self.navigation = QWidget()
        nav = QHBoxLayout(self.navigation)
        nav.setContentsMargins(0,0,0,0)
        for label, action in ((tr("返回"),"back"),(tr("主页"),"home"),(tr("任务"),"recents")):
            button = QPushButton(label)
            button.setStyleSheet("padding:4px;min-width:32px")
            button.clicked.connect(lambda _, cmd=action: receiver.send_control({"action":cmd}))
            nav.addWidget(button)
        row.addWidget(self.navigation)
        self.fullscreen = QPushButton(tr("全屏"))
        self.fullscreen.setToolTip(tr("双击画面或按 F11 切换全屏，Esc 退出全屏"))
        self.fullscreen.clicked.connect(self.toggle_fullscreen)
        row.addWidget(self.fullscreen)
        self.switch = QPushButton("切换屏幕")
        self.switch.clicked.connect(lambda: receiver.switch_screen())
        self.switch.hide()
        row.addWidget(self.switch)
        stop = QPushButton(tr("断开连接"))
        stop.clicked.connect(self.close)
        row.addWidget(stop)
        layout.addWidget(self.bar)
        QShortcut(QKeySequence("F11"), self, activated=self.toggle_fullscreen)
        QShortcut(QKeySequence("Esc"), self, activated=self.leave_fullscreen)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.refresh()
        self.timer.start(12)

    def approve(self):
        if self.receiver.check:
            self.allow.setEnabled(False)
            self.receiver.keep_viewer = self.keep.isChecked()
            self.receiver.approve()

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.leave_fullscreen()
        elif self.receiver.frame is not None:
            self.was_maximized = self.isMaximized()
            self.bar.hide()
            self.showFullScreen()

    def leave_fullscreen(self):
        if self.isFullScreen():
            self.bar.show()
            if self.was_maximized:
                self.showMaximized()
            else:
                self.showNormal()

    def refresh(self):
        qr = getattr(self.receiver, "qr", "")
        if qr != self.qr_value:
            self.qr_value = qr
            show = isinstance(qr,str) and bool(qr)
            self.qr_label.setVisible(show)
            if show:
                import io, qrcode
                out = io.BytesIO()
                qrcode.make(qr, box_size=5).save(out,format="PNG")
                pix = QPixmap()
                pix.loadFromData(out.getvalue())
                self.qr_label.setPixmap(pix)
        desktop = getattr(self.receiver, "desktop", None)
        if getattr(self.receiver, "share", False) is True and desktop and hasattr(desktop, "screens"):
            self.info.setText(f"屏幕 {desktop.index+1} / {len(desktop.screens)} · {desktop.fps} FPS")
        self.switch.setVisible(bool(desktop and getattr(self.receiver,"share",False) is True and len(desktop.screens)>1))
        frame = self.receiver.frame
        controls = (frame is not None, frame is not None and self.receiver.volume_supported is True)
        if controls != self.controls:
            self.controls = controls
            self.controls_changed.emit(*controls)
        if frame is None:
            self.leave_fullscreen()
            self.stack.setCurrentIndex(0)
            self.navigation.hide()
            self.fullscreen.hide()
            self.keep.setVisible(bool(self.receiver.check and getattr(self.receiver,"viewer",None)) and self.receiver.share is True)
            if self.receiver.check != self.previous_check:
                self.previous_check = self.receiver.check
                self.allow.setEnabled(True)
                self.keep.setChecked(False)
            self.allow.setVisible(bool(self.receiver.check))
            self.status.setText(self.receiver.status)
            if self.last_frame is not None:
                self.last_frame = None
                self.video.clear()
                self.info.setText(tr("远程接收"))
            return
        if self.last_frame is None:
            self.stack.setCurrentWidget(self.video)
            self.navigation.show()
            self.fullscreen.show()
        ratio = self.video.devicePixelRatioF()
        size = self.video.size() * ratio
        if frame is self.last_frame and self.last_size == size:
            return
        self.last_frame, self.last_size = frame, size
        self.info.setText(f"{frame.width()} × {frame.height()}")
        image = frame.scaled(size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        image.setDevicePixelRatio(ratio)
        self.video.setPixmap(QPixmap.fromImage(image))

    def closeEvent(self, event):
        self.timer.stop()
        self.receiver.stop()
        self.closed.emit()
        super().closeEvent(event)
