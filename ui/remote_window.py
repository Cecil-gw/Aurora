import time

from PySide6.QtCore import QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QCheckBox, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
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
        win = self.window()
        if event.button() == Qt.LeftButton and not win.isFullScreen():
            if event.modifiers() & Qt.AltModifier:
                win.windowHandle().startSystemMove()
                return
            x, y = event.position().x(), event.position().y()
            edges = Qt.Edge(0)
            if x < 6:
                edges |= Qt.LeftEdge
            if x >= self.width()-6:
                edges |= Qt.RightEdge
            if y < 6:
                edges |= Qt.TopEdge
            if y >= self.height()-6:
                edges |= Qt.BottomEdge
            if edges and win.windowHandle().startSystemResize(edges):
                return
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
        self.share = share
        self.preferences = QSettings("Aurora", "RemoteVideo" if share else "PhoneVideo")
        self.fields = (
            ("fps", "目标帧率", (15, 24, 30, 45, 60), " FPS"),
            ("edge", "画面长边上限", (960, 1280, 1600, 1920, 2560, 3840), " px"),
            ("mbps", "码率上限", (1, 2, 4, 6, 8, 12, 16, 24, 32, 50), " Mbps"),
        )
        receiver.video_options = tuple(
            next((n for n in choices if str(n) == str(self.preferences.value(key, 0))), 0)
            for key, _, choices, _ in self.fields)
        if share and receiver.desktop:
            receiver.desktop.policy.options = receiver.video_options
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
        title = QLabel(tr("USB 桌面 · 电脑 → 手机") if hasattr(receiver,"serial") else tr("共享电脑屏幕 · 可切换显示器") if share else tr("电脑控制手机"), alignment=Qt.AlignCenter)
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
        if share:
            self.network = QLabel(alignment=Qt.AlignCenter)
            self.network.setStyleSheet("font-size:14px; padding:8px;")
            self.network.setWordWrap(True)
            column.addWidget(self.network)
        else:
            hint = QLabel(tr("投屏后按 Ctrl+P 调参数，F11 全屏，Alt+拖动移动窗口，Alt+F4 断开"))
            hint.setWordWrap(True)
            hint.setAlignment(Qt.AlignCenter)
            column.addWidget(hint)
        options = QPushButton(tr("投屏参数"))
        options.clicked.connect(self.edit_video)
        column.addWidget(options, 0, Qt.AlignCenter)
        QShortcut(QKeySequence("Ctrl+P"), self, activated=self.edit_video)
        column.addStretch()
        apk = QPushButton(tr("打开 APK 所在文件夹"))
        apk.setObjectName("GhostButton")
        apk.clicked.connect(open_apk)
        column.addWidget(apk, 0, Qt.AlignCenter)
        if hasattr(receiver, "serial"):
            tip = QLabel(tr("首次使用请安装本版 Sìglow，并在手机确认接收。USB 传输不使用云服务器，保持 USB 调试授权即可。"))
            tip.setWordWrap(True)
            column.addWidget(tip)
        self.stack.addWidget(waiting)
        self.video = VideoLabel(alignment=Qt.AlignCenter)
        self.video.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.video.setStyleSheet("background:#101514")
        self.video.control.connect(receiver.send_control)
        self.video.double_clicked.connect(self.toggle_fullscreen)
        waiting.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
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

    def edit_video(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("投屏参数"))
        form = QFormLayout(dialog)
        combos = []
        for (_, label, choices, unit), value in zip(self.fields, self.receiver.video_options):
            combo = QComboBox()
            combo.addItem(tr("自动"), 0)
            for n in choices:
                combo.addItem(str(n) + unit, n)
            combo.setCurrentIndex(combo.findData(value))
            combos.append(combo)
            form.addRow(tr(label), combo)
        note = QLabel(tr("自动项跟随手机画质模式。手动设置仍受网络、编码能力和服务器限速影响。画面保持原比例。"))
        if not self.share:
            note.setText(tr("需要 Sìglow 0.17 或更新版本。自动使用 30 FPS、长边最多 2400 px、码率最多 5 Mbps。实际值受设备和服务器限制。"))
        note.setWordWrap(True)
        note.setMinimumWidth(320)
        form.addRow(note)
        buttons = QDialogButtonBox()
        reset = buttons.addButton(tr("恢复自动"), QDialogButtonBox.ResetRole)
        reset.clicked.connect(lambda: [c.setCurrentIndex(0) for c in combos])
        buttons.addButton(tr("取消"), QDialogButtonBox.RejectRole)
        buttons.addButton(tr("应用"), QDialogButtonBox.AcceptRole)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec():
            values = tuple(c.currentData() for c in combos)
            for field, value in zip(self.fields, values):
                self.preferences.setValue(field[0], value)
            self.receiver.video_options = values
            if not self.share:
                self.receiver.send_video_options()
            elif self.receiver.desktop:
                self.receiver.desktop.policy.options = values
        dialog.deleteLater()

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
            self.bar.setVisible(self.share or self.receiver.frame is None)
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
            text = f"屏幕 {desktop.index+1} / {len(desktop.screens)} · {desktop.fps} FPS"
            encoder = getattr(desktop, "encoder", None)
            if encoder:
                text += f" · 目标 {encoder.target_bitrate/1e6:.1f} Mbps"
            network = getattr(self.receiver, "network", "")
            codec = getattr(encoder, "codec", None)
            if network and codec:
                network += f"\n{codec.name}   ·   {codec.width} × {codec.height}   ·   编码 {encoder.encode_ms:.1f} ms"
            self.network.setText(network if isinstance(network, str) else "")
            self.info.setText(text)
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
                self.set_picture_mode(False)
                self.last_frame = None
                self.video.clear()
                self.info.setText(tr("远程接收"))
            return
        if self.last_frame is None:
            self.stack.setCurrentWidget(self.video)
            if not self.share:
                self.set_picture_mode(True, frame)
        ratio = self.video.devicePixelRatioF()
        size = self.video.size() * ratio
        if frame is self.last_frame and self.last_size == size:
            return
        self.last_frame, self.last_size = frame, size
        self.info.setText(f"{frame.width()} × {frame.height()}")
        image = frame.scaled(size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        image.setDevicePixelRatio(ratio)
        self.video.setPixmap(QPixmap.fromImage(image))

    def set_picture_mode(self, enabled, frame=None):
        visible = self.isVisible()
        maximized = self.isMaximized()
        if enabled:
            self.wait_geometry = self.normalGeometry() if maximized else self.geometry()
        self.bar.setVisible(not enabled)
        self.setWindowFlag(Qt.FramelessWindowHint, False)
        if enabled and not maximized:
            area = self.screen().availableGeometry()
            size = frame.size().scaled(area.size() * .82, Qt.KeepAspectRatio)
            self.setMinimumSize(160, 120)
            self.resize(size)
            self.move(area.center() - self.rect().center())
        elif not enabled:
            self.setMinimumSize(360, 360)
            self.setGeometry(self.wait_geometry)
        if visible:
            if maximized:
                self.showMaximized()
            else:
                self.showNormal()

    def closeEvent(self, event):
        self.timer.stop()
        self.receiver.stop()
        self.closed.emit()
        super().closeEvent(event)
