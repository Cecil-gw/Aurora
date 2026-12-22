from __future__ import annotations

from utils.i18n import tr

from PySide6.QtCore import QSize, QTimer, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QMessageBox,
    QSizePolicy,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFrame,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.device_info import DeviceInfo
from ui.components.card_grid import CardGrid
from ui.components.common import StatusPill
from ui.components.device_card import DeviceCard
from ui.components.empty_state import EmptyState
from ui.components.toggle import ToggleSwitch
from ui.icons import icon
from ui.theme import COLORS


class DevicePage(QWidget):
    usb_desktop_requested = Signal(str)
    start_requested = Signal(str)
    stop_requested = Signal(str)
    details_requested = Signal(str)
    settings_requested = Signal(str)
    copy_requested = Signal(str)
    refresh_requested = Signal()
    help_requested = Signal()
    auto_scan_changed = Signal(bool)
    network_connect_requested = Signal()
    disconnect_requested = Signal(str)
    transfer_requested = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.cards: dict[str, DeviceCard] = {}
        self._devices: list[DeviceInfo] = []
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(10)
        title_column = QVBoxLayout()
        title_column.setSpacing(4)
        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        title = QLabel(tr("设备管理"))
        title.setObjectName("PageTitle")
        self.count_pill = StatusPill(tr("0 台在线"), "idle")
        self.count_pill.hide()
        title_row.addWidget(title)
        title_row.addWidget(self.count_pill, 0, Qt.AlignVCenter)
        title_row.addStretch()
        title_column.addLayout(title_row)
        self.page_subtitle = QLabel(tr("连接手机后自动识别设备信息与可用编码器"))
        self.page_subtitle.setObjectName("PageSubtitle")
        title_column.addWidget(self.page_subtitle)
        header.addLayout(title_column, 1)

        refresh_button = QPushButton(tr("刷新"))
        refresh_button.setIcon(icon("refresh", COLORS["muted"], 15))
        refresh_button.setIconSize(QSize(15, 15))
        refresh_button.setCursor(Qt.PointingHandCursor)
        refresh_button.clicked.connect(self.refresh_requested)
        header.addWidget(refresh_button)

        self.network_button = QPushButton(tr("网络连接设备"))
        self.network_button.setObjectName("GhostButton")
        self.network_button.setIcon(icon("wifi", COLORS["muted"], 15))
        self.network_button.setIconSize(QSize(15, 15))
        self.network_button.setToolTip(tr("ADB 网络连接或无线投屏"))
        self.network_button.setCursor(Qt.PointingHandCursor)
        self.network_button.clicked.connect(self.network_connect_requested)
        header.addWidget(self.network_button)

        self.scan_chip = QLabel(tr("自动扫描"))
        self.scan_chip.setObjectName("Muted")
        header.addWidget(self.scan_chip)
        self.auto_scan = ToggleSwitch(True)
        self.auto_scan.setToolTip(tr("自动扫描设备"))
        self.auto_scan.toggled.connect(self.auto_scan_changed)
        header.addWidget(self.auto_scan, 0, Qt.AlignVCenter)
        root.addLayout(header)

        self.stack = QStackedWidget()
        self.empty_state = EmptyState()
        self.empty_state.scan_requested.connect(self.refresh_requested)
        self.empty_state.help_requested.connect(self.help_requested)
        self.stack.addWidget(self.empty_state)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.grid_host = QWidget()
        host_layout = QVBoxLayout(self.grid_host)
        host_layout.setContentsMargins(0, 1, 4, 1)
        host_layout.setSpacing(0)
        self.card_grid = CardGrid(min_card_width=430, gap=14)
        host_layout.addWidget(self.card_grid)
        host_layout.addStretch(1)
        self.scroll.setWidget(self.grid_host)
        self.stack.addWidget(self.scroll)
        self.receiver = None
        self.screen = QLabel(alignment=Qt.AlignCenter)
        self.screen.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.screen.setStyleSheet(f"background:{COLORS['card_alt']};border:1px solid {COLORS['border']};border-radius:12px")
        self.screen.setWordWrap(True)
        self.screen.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.screen.setTextFormat(Qt.RichText)
        self.stack.addWidget(self.screen)
        self.address_timer = QTimer(self)
        self.address_timer.timeout.connect(self._refresh_addresses)
        self.video_timer = QTimer(self)
        self.video_timer.timeout.connect(self.draw_aircast)
        root.addWidget(self.stack, 1)
        self.stop_receiver = QPushButton(tr("停止接收"))
        self.stop_receiver.clicked.connect(self.toggle_aircast)
        self.stop_receiver.hide()
        self.apk_folder = QPushButton(tr("打开 APK 所在文件夹"))
        self.apk_folder.clicked.connect(self.open_apk_folder)
        self.apk_folder.hide()
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(self.apk_folder)
        actions.addWidget(self.stop_receiver)
        actions.addStretch()
        root.addLayout(actions)
        self._last_width = 0

    def open_apk_folder(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        from utils.system_utils import resource_path
        apk = resource_path("AirCast/Sìglow.apk")
        if not apk.is_file() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(apk.parent))):
            QMessageBox.warning(self, tr("Sìglow"), tr("无法打开安装包目录") + f"\n{apk}")

    def toggle_aircast(self, *, reason=""):
        if self.receiver is not None:
            self.video_timer.stop()
            self.address_timer.stop()
            self.receiver.stop()
            self.receiver = self.last_frame = None
            window = getattr(self, "aircast_window", None)
            self.aircast_window = None
            if window:
                window.allow_close = True
                window.close()
            self.stack.setCurrentWidget(self.scroll if self._devices else self.empty_state)
            self.stop_receiver.hide()
            self.apk_folder.hide()
            return
        try:
            from core.aircast import Receiver
            receiver = Receiver()
            receiver.start()
        except (ImportError, OSError) as exc:
            QMessageBox.warning(self, tr("无法启动Sìglow"), str(exc))
            return
        self.receiver = receiver
        self.stop_receiver.show()
        self.apk_folder.show()
        from ui.local_cast_window import LocalCastWindow
        self.aircast_window = LocalCastWindow(lambda: self.toggle_aircast())
        self.screen = self.aircast_window.picture
        self.aircast_window.show()
        self.stack.setCurrentWidget(self.scroll if self._devices else self.empty_state)
        self.last_frame = None
        self._reason = reason + " · " if reason else ""
        self.wait_text = ""
        self._refresh_addresses()
        self.address_timer.start(2500)
        self.video_timer.start(16)

    def _refresh_addresses(self):
        if self.receiver is None or self.receiver.frame is not None:
            return
        from PySide6.QtNetwork import QNetworkInterface
        from html import escape
        physical, virtual = [], []
        for nic in QNetworkInterface.allInterfaces():
            if not nic.flags() & QNetworkInterface.IsUp:
                continue
            name = nic.humanReadableName()
            other = any(word in name.lower() for word in
                        ("vethernet", "wsl", "hyper-v", "virtualbox", "vmware", "loopback", "vpn"))
            for entry in nic.addressEntries():
                ip = entry.ip()
                if ip.toIPv4Address() and not ip.isLoopback() and not ip.isLinkLocal():
                    line = f"{escape(name)} &nbsp; <b>{escape(ip.toString())}</b>"
                    (virtual if other else physical).append(line)
        addresses = "<br>".join(physical) or tr("未找到可用地址，请检查 Wi-Fi 或 USB 网络共享")
        text = (
            "<div style='color:#263d33;font-size:15px'>"
            f"<p style='font-size:22px'><b>{tr('等待手机投屏')}</b></p>"
            f"<p>{tr('电脑已经开始接收。现在请在手机上操作：')}</p>"
            f"<p><b>1.</b> {tr('打开 Sìglow → 本地投屏到电脑 → 展开连接步骤。')}</p>"
            f"<p><b>2.</b> {tr('连接同一可互访的 Wi-Fi，或插线后手动开启 USB 网络共享。')}</p>"
            f"<p><b>3.</b> {tr('点「查找电脑」，在搜索结果里点下面这个编号，然后允许共享屏幕。')}</p>"
            "<div style='background:#deede3;color:#245c46'>"
            f"<p style='font-size:27px'><b>{self.receiver.pin[:6]} &nbsp; {self.receiver.pin[6:12]}</b></p></div>"
            f"<p><b>{tr('编号只用来核对，不需要手动填写，也不是远程投屏的六位码。')}</b></p>"
            f"<p style='font-size:18px'><b>{tr('查找不到电脑？')}</b></p>"
            f"<p>{tr('手机点「找不到电脑？手动填地址」，填写下方对应网卡的 IPv4 地址，再点「查找这个地址」。')}</p>"
            f"<p style='color:#245c46'>{addresses}</p>"
            + (f"<p style='color:#53675d'>{tr('虚拟网卡地址，通常不需要填写：')}<br>{'<br>'.join(virtual)}</p>" if virtual else "")
            + f"<p style='color:#53675d'>{tr('本地模式仅传画面，不含声音和反向控制。USB 网络共享可能消耗移动流量。')}</p></div>"
        )
        if text != self.wait_text:
            self.wait_text = text
            self.aircast_window.show_waiting(text)

    def draw_aircast(self):
        if self.receiver is None:
            return
        frame = self.receiver.frame
        ratio = self.screen.devicePixelRatioF()
        size = self.screen.size() * ratio
        if frame is None:
            self._refresh_addresses()
            self.aircast_window.show_waiting(self.wait_text)
            self.last_frame = None
            return
        if frame is self.last_frame and size == self.last_size:
            return
        self.last_frame, self.last_size = frame, size
        if frame is None:
            self.aircast_window.show_waiting(self.wait_text)
        else:
            image = frame.scaled(size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            image.setDevicePixelRatio(ratio)
            self.aircast_window.show_frame(QPixmap.fromImage(image))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "scroll"):
            self.scroll.setMaximumWidth(max(360, int(self.width() * 0.7)))
            QTimer.singleShot(0, self._update_grid_width)

    def _update_grid_width(self) -> None:
        # 窗口切换语言时旧页面的延迟回调可能在销毁后触发，跳过已失效对象
        import shiboken6
        if not shiboken6.isValid(self) or not shiboken6.isValid(self.scroll):
            return
        width = self.scroll.viewport().width() or self.width() - 48
        self.card_grid.set_available_width(max(120, width - 8))

    def set_devices(self, devices: list[DeviceInfo]) -> list[str]:
        previous = set(self.cards)
        current = {device.serial for device in devices}
        for serial in previous - current:
            card = self.cards.pop(serial)
            self.card_grid.set_cards(list(self.cards.values()))
            card.deleteLater()
        for device in devices:
            card = self.cards.get(device.serial)
            if card is None:
                card = DeviceCard(device)
                card.usb_desktop_requested.connect(self.usb_desktop_requested)
                card.start_requested.connect(self.start_requested)
                card.stop_requested.connect(self.stop_requested)
                card.details_requested.connect(self.details_requested)
                card.settings_requested.connect(self.settings_requested)
                card.serial_copied.connect(self.copy_requested)
                card.disconnect_requested.connect(self.disconnect_requested)
                card.transfer_requested.connect(self.transfer_requested)
                self.cards[device.serial] = card
            else:
                card.update_device(device)
        self._devices = list(devices)
        ordered = [self.cards[device.serial] for device in devices]
        self.card_grid.set_cards(ordered)
        online = sum(1 for device in devices if device.state in ("device", "usb_detected"))
        self.count_pill.setText(tr("{} 台在线").format(online) if devices else tr("暂无设备"))
        self.count_pill.set_tone("success" if online else "idle")
        if devices:
            self.page_subtitle.setText(tr("已连接 {} 台设备").format(online) if online == len(devices)
                                       else tr("已连接 {} 台设备 · 发现 {} 台设备").format(online, len(devices)))
        else:
            self.page_subtitle.setText(tr("连接手机后自动识别设备信息与可用编码器"))
        if self.receiver is None:
            self.stack.setCurrentWidget(self.scroll if devices else self.empty_state)
        QTimer.singleShot(0, self._update_grid_width)
        return sorted(previous - current)

    def set_card_casting(self, serial: str, state: str) -> None:
        card = self.cards.get(serial)
        if card:
            card.set_casting_state(state)

    def set_card_codecs(self, serial: str, codecs) -> None:
        card = self.cards.get(serial)
        if card:
            card.set_codecs(codecs)

    def set_adb_status(self, ok: bool, text: str) -> None:
        self.empty_state.set_adb_status(ok, text)

    def set_auto_scan(self, enabled: bool, interval: int) -> None:
        self.auto_scan.blockSignals(True)
        self.auto_scan.setChecked(enabled)
        self.auto_scan.blockSignals(False)
        self.scan_chip.setText(tr("自动扫描 · {}s").format(interval) if enabled else tr("自动扫描已暂停"))


