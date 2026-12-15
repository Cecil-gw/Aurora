from __future__ import annotations

from utils.i18n import tr

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QDialog, QComboBox, QCheckBox, QMessageBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QFrame,
    QStackedWidget,
    QWidget,
    QVBoxLayout,
)

from core.adb_network_manager import parse_address, validate_port
from core.device_info import CONNECTION_WIFI, DeviceInfo
from ui.icons import icon
from ui.theme import COLORS


class NetworkConnectDialog(QDialog):
    aircast_requested = Signal()
    remote_requested = Signal(str)
    connect_requested = Signal(str, int)
    disconnect_requested = Signal(str, int)
    scan_requested = Signal()
    restart_server_requested = Signal()

    def __init__(self, parent=None, devices: list[DeviceInfo] | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("连接网络设备"))
        self.setModal(True)
        self.setMinimumWidth(420)
        self._busy = False
        devices = devices or []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)

        title = QLabel(tr("连接网络设备"))
        title.setObjectName("PageTitle")
        layout.addWidget(title)
        modes = QFrame()
        modes.setObjectName("ConfigTabs")
        row = QHBoxLayout(modes)
        row.setContentsMargins(4, 4, 4, 4)
        row.setSpacing(4)
        layout.addWidget(modes)
        self.tabs = QStackedWidget()
        layout.addWidget(self.tabs)
        adb, wireless = QWidget(), QWidget()
        remote = QWidget()
        self.mode_buttons = []
        for index, (page, name) in enumerate(((adb, tr("ADB 网络连接")), (wireless, tr("Sìglow APK")), (remote, tr("远程投屏")))):
            self.tabs.addWidget(page)
            button = QPushButton(name)
            button.setObjectName("PanelTab")
            button.setAutoDefault(False)
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda _, i=index: self.tabs.setCurrentIndex(i))
            self.mode_buttons.append(button)
            row.addWidget(button, 1)
        self.tabs.currentChanged.connect(self._update_mode)
        self._update_mode(0)

        remote_layout = QVBoxLayout(remote)
        remote_layout.setSpacing(14)
        for title, style in (
            (tr("双向远程投屏"), "CardTitle"),
            (tr("首次连接请用Sìglow扫码。仅使用本地投屏时无需配置。"), "PageSubtitle"),
        ):
            line = QLabel(title)
            line.setObjectName(style)
            line.setWordWrap(True)
            remote_layout.addWidget(line)
        self.token = QLineEdit()
        self.token.setPlaceholderText(tr("首次设置 · 64 位桌面令牌"))
        self.token.setEchoMode(QLineEdit.Password)
        self.token.setMaxLength(64)
        self.direction = QComboBox()
        self.direction.addItems(["手机 → 电脑 · 电脑控制手机", "电脑 → 手机 · 可控制电脑各显示器"])
        self.direction.setCurrentIndex(1)
        remote_layout.addWidget(self.direction)
        remote_layout.addWidget(self.token)
        self.remember = QCheckBox("在当前 Windows 账户加密保存令牌")
        self.remember.setChecked(True)
        self.forget = QPushButton("已记住此电脑 · 忘记令牌")
        self.forget.clicked.connect(self._forget)
        remote_layout.addWidget(self.remember)
        self.more = QPushButton("服务设置")
        self.more.clicked.connect(self._services)
        remote_layout.addWidget(self.more)
        remote_layout.addWidget(self.forget)
        self.revoke = QPushButton("取消已配对设备的免确认权限")
        self.revoke.clicked.connect(self._revoke)
        remote_layout.addWidget(self.revoke)
        remote_layout.addStretch()
        self.remote_button = QPushButton(tr("生成投屏码"))
        self.remote_button.setEnabled(False)
        self.remote_button.setObjectName("PrimaryButton")
        self.token.textChanged.connect(lambda text: self.remote_button.setEnabled(
            len(text) == 64 and all(c in "0123456789abcdefABCDEF" for c in text)))
        self.remote_button.clicked.connect(self._remote)
        self.finished.connect(lambda _: self.token.clear())
        remote_layout.addWidget(self.remote_button)
        self.direction.currentIndexChanged.connect(self._label_direction)
        self.set_remote_active(False)
        cast = QVBoxLayout(wireless)
        cast.setContentsMargins(0, 0, 0, 0)
        cast.setSpacing(12)
        card = QFrame()
        card.setObjectName("Card")
        steps = QVBoxLayout(card)
        steps.setContentsMargins(16, 16, 16, 16)
        steps.setSpacing(12)
        heading = QLabel(tr("免调试共享屏幕"))
        heading.setObjectName("CardTitle")
        steps.addWidget(heading)
        note = QLabel(tr("Android 8.0 及以上 · 仅画面，无声音和反向控制"))
        note.setObjectName("PageSubtitle")
        steps.addWidget(note)
        for n, text in enumerate((tr("开启 USB 网络共享，或连接可互访的 Wi-Fi。"),
                                  tr("点击「开始接收」，查看电脑编号。"),
                                  tr("手机打开Sìglow，选择相同编号并允许共享。")), 1):
            step = QHBoxLayout()
            step.setSpacing(10)
            number = QLabel(str(n), alignment=Qt.AlignCenter)
            number.setFixedSize(26, 26)
            number.setStyleSheet(f"background:{COLORS['accent_soft']};color:{COLORS['accent_pressed']};border-radius:13px;font-weight:600")
            step.addWidget(number)
            line = QLabel(text)
            line.setWordWrap(True)
            step.addWidget(line, 1)
            steps.addLayout(step)
        cast.addWidget(card)
        hint = QLabel(tr("USB 网络共享可能消耗手机流量。校园网隔离可能导致连接失败。安装与使用限制见「使用指南」。"))
        hint.setObjectName("SectionDescription")
        hint.setWordWrap(True)
        cast.addWidget(hint)
        cast.addStretch()
        self.receive_button = QPushButton(tr("开始接收"))
        self.receive_button.setObjectName("PrimaryButton")
        self.receive_button.setCursor(Qt.PointingHandCursor)
        self.receive_button.clicked.connect(self._aircast)
        cast.addWidget(self.receive_button)
        layout = QVBoxLayout(adb)
        layout.setSpacing(12)
        subtitle = QLabel(tr("通过 ADB TCP/IP 连接同一局域网内的 Android 手机"))
        subtitle.setObjectName("PageSubtitle")
        layout.addWidget(subtitle)

        layout.addWidget(self._field_label(tr("连接地址（支持 192.168.1.23 或 192.168.1.23:5555）")))
        self.address_edit = QLineEdit()
        self.address_edit.setPlaceholderText("10.23.224.216:39401")
        known = [d.serial for d in devices if d.connection_type == CONNECTION_WIFI]
        if known:
            self.address_edit.setText(known[0])
        layout.addWidget(self.address_edit)

        layout.addWidget(self._field_label(tr("端口（地址未含端口时生效）")))
        self.port_edit = QLineEdit("5555")
        layout.addWidget(self.port_edit)

        mode_row = QHBoxLayout()
        mode_label = QLabel(tr("连接方式：ADB TCP/IP"))
        mode_label.setObjectName("Muted")
        mode_row.addWidget(mode_label)
        mode_row.addStretch()
        self.scan_button = QPushButton(tr("扫描局域网"))
        self.scan_button.setObjectName("GhostButton")
        self.scan_button.setIcon(icon("wifi", COLORS["muted"], 14))
        self.scan_button.setIconSize(QSize(14, 14))
        self.scan_button.setToolTip(tr("探测局域网常用 ADB 端口，并优先直连最近连接过的设备地址"))
        self.scan_button.setCursor(Qt.PointingHandCursor)
        self.scan_button.clicked.connect(self._scan)
        mode_row.addWidget(self.scan_button)
        layout.addLayout(mode_row)

        self.status_label = QLabel("")
        self.status_label.setObjectName("Muted")
        self.status_label.setWordWrap(True)
        self.status_label.hide()
        layout.addWidget(self.status_label)

        self.retry_button = QPushButton(tr("重启 ADB Server"))
        self.retry_button.setObjectName("GhostButton")
        self.retry_button.setIcon(icon("refresh", COLORS["muted"], 14))
        self.retry_button.setIconSize(QSize(14, 14))
        self.retry_button.setToolTip(tr("仅在 ADB Server 异常时使用；会短暂断开所有 ADB 连接"))
        self.retry_button.setCursor(Qt.PointingHandCursor)
        self.retry_button.clicked.connect(self._restart_server)
        self.retry_button.hide()
        layout.addWidget(self.retry_button)

        actions = QHBoxLayout()
        actions.addStretch()
        self.cancel_button = QPushButton(tr("取消"))
        self.cancel_button.clicked.connect(self.reject)
        self.disconnect_button = QPushButton(tr("断开连接"))
        self.disconnect_button.setObjectName("GhostButton")
        self.disconnect_button.setIcon(icon("close", COLORS["muted"], 13))
        self.disconnect_button.setIconSize(QSize(13, 13))
        self.disconnect_button.setToolTip(tr("断开上述地址的 ADB 网络连接"))
        self.disconnect_button.setCursor(Qt.PointingHandCursor)
        self.disconnect_button.clicked.connect(self._disconnect)
        self.connect_button = QPushButton(tr("连接设备"))
        self.connect_button.setObjectName("PrimaryButton")
        self.connect_button.setIcon(icon("link", "#FFFFFF", 14))
        self.connect_button.setIconSize(QSize(14, 14))
        self.connect_button.setCursor(Qt.PointingHandCursor)
        self.connect_button.clicked.connect(self._submit)
        actions.addWidget(self.cancel_button)
        actions.addWidget(self.disconnect_button)
        actions.addWidget(self.connect_button)
        layout.addLayout(actions)

        hint = QLabel(tr("提示：请确保手机已开启 ADB 网络调试并与电脑处于同一局域网。\n（Android 11+ 无线调试配对暂不支持）"))
        hint.setObjectName("Caption")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.address_edit.returnPressed.connect(self._submit)
        self.port_edit.returnPressed.connect(self._submit)

    def _update_mode(self, index):
        for i, button in enumerate(self.mode_buttons):
            button.setProperty("active", i == index)
            button.style().unpolish(button)
            button.style().polish(button)

    def _services(self):
        from PySide6.QtWidgets import QInputDialog, QMenu
        from core import remote_config as service, pairing_store
        from PySide6.QtCore import QTimer, QEventLoop
        from concurrent.futures import ThreadPoolExecutor
        import asyncio
        import aiohttp

        def call(coro):
            with ThreadPoolExecutor(1) as pool:
                future = pool.submit(asyncio.run,coro)
                self.setEnabled(False)
                loop = QEventLoop()
                timer = QTimer()
                timer.timeout.connect(lambda: loop.quit() if future.done() else None)
                timer.start(50)
                loop.exec()
                timer.stop()
                self.setEnabled(True)
                return future.result()

        menu = QMenu(self)
        join = menu.addAction("使用邀请码")
        custom = menu.addAction("自建服务器")
        key = pairing_store.read(self.pin) if self.pin else ""
        cfg = service.current() if self.pin else {}
        invite = devices = None
        if key and not cfg.get("guest"):
            try:
                release = call(service.version(cfg))
                if release >= (0,5,0):
                    invite = menu.addAction("生成一次性邀请码")
                    devices = menu.addAction("查看与撤销授权")
                else:
                    menu.addAction("当前服务支持扫码投屏 · 邀请管理未启用").setEnabled(False)
            except aiohttp.ServerFingerprintMismatch:
                menu.addAction("证书指纹不匹配").setEnabled(False)
            except Exception:
                menu.addAction("暂时无法连接服务器").setEnabled(False)
        forget = menu.addAction("忘记本机授权") if key else None
        revoke = menu.addAction("取消设备免确认") if self.has_viewer else None
        choice = menu.exec(self.more.mapToGlobal(self.more.rect().bottomLeft()))
        if not choice:
            return
        try:
            if choice == forget:
                if QMessageBox.question(self,"忘记本机授权","受邀设备下次需新邀请码，确定忘记？")==QMessageBox.Yes:
                    self._forget()
                return
            if choice == revoke:
                self._revoke()
                return
            if choice in (join,custom):
                value, ok = QInputDialog.getText(self,choice.text(),
                    "粘贴完整邀请码" if choice==join else "IPv4 地址|证书 SHA256 指纹|桌面令牌",QLineEdit.Password)
                if not ok:
                    return
                call(service.activate(value))
                self.set_remote_active(False)
            elif choice == invite:
                result = call(service.request(cfg,"invite",key))
                code = "|".join([cfg["host"],cfg["sha256"],result["invite"]])
                QInputDialog.getText(self,"一次性邀请码","15 分钟有效，请仅分享给信任的人",text=code)
            elif choice == devices:
                rows = call(service.request(cfg,"list",key))["devices"]
                if not rows:
                    QMessageBox.information(self,"设备授权","暂无受邀设备")
                    return
                items = [f'#{r["id"]}  '+("待使用" if r["pending"] else "在线" if r["online"] else "离线")+
                         f'  {r["sessions"]} 次 · 信令 {r["bytes"]} B' for r in rows]
                item, ok = QInputDialog.getItem(self,"设备授权","选择要撤销的授权",items,0,False)
                if ok and QMessageBox.question(self,"撤销授权","确认撤销并断开该设备？")==QMessageBox.Yes:
                    call(service.request(cfg,"revoke?id="+str(rows[items.index(item)]["id"]),key))
        except aiohttp.ServerFingerprintMismatch:
            QMessageBox.warning(self,"服务设置","服务器证书指纹不匹配，请核对配置")
        except aiohttp.WSServerHandshakeError as exc:
            QMessageBox.warning(self,"服务设置",{401:"桌面令牌无效",409:"已有投屏连接，请先断开"}.get(exc.status,"服务器拒绝连接"))
        except ValueError as exc:
            QMessageBox.warning(self,"服务设置",str(exc))
        except (OSError,aiohttp.ClientError,asyncio.TimeoutError):
            QMessageBox.warning(self,"服务设置","无法连接服务或保存配置，请检查网络及本机权限")

    def _label_direction(self):
        if not self.direction.isHidden():
            ready = self.direction.currentIndex()==1 and self.has_viewer
            self.remote_button.setText("等待已配对设备连接" if ready else "生成投屏码")

    def set_remote_active(self, active):
        self.direction.setVisible(not active)
        from core import pairing_store
        import json
        from utils.system_utils import resource_path
        try:
            from core.remote_config import current
            self.pin = bytes.fromhex(current()["sha256"])
        except (OSError, ValueError, KeyError):
            self.pin = None
        saved = bool(self.pin and pairing_store.read(self.pin))
        self.token.setVisible(bool(self.pin and not active and not saved))
        self.remember.setVisible(bool(self.pin and not active and not saved))
        self.more.setVisible(not active)
        self.more.setText("服务设置" if self.pin else "使用邀请码或自建服务")
        self.has_viewer = bool(self.pin and pairing_store.trusted(self.pin))
        self.revoke.hide()
        self.forget.hide()
        self.remote_button.setText(tr("返回远程投屏窗口") if active else tr("生成投屏码"))
        self.remote_button.setVisible(bool(active or self.pin))
        self.direction.setVisible(bool(not active and self.pin))
        self._label_direction()
        self.remote_button.setEnabled(active or saved or len(self.token.text()) == 64)

    def _revoke(self):
        from core.pairing_store import viewer_path
        try:
            viewer_path(self.pin).unlink(missing_ok=True)
            self.has_viewer = False
            self.revoke.hide()
            self._label_direction()
        except OSError:
            QMessageBox.warning(self, "远程投屏", "撤销失败，请检查本机文件权限")

    def _forget(self):
        from core.pairing_store import location
        try:
            location(self.pin).unlink(missing_ok=True)
            from core import remote_config, pairing_store
            pairing_store.viewer_path(self.pin).unlink(missing_ok=True)
            remote_config.location().unlink(missing_ok=True)
        except OSError:
            QMessageBox.warning(self, "远程投屏", "无法删除已保存的令牌")
        self.set_remote_active(False)

    def _remote(self):
        from core.pairing_store import read
        token = self.token.text()
        self.save_token = bool(token and self.remember.isChecked())
        if not token and self.pin and not self.direction.isHidden():
            token = read(self.pin)
            if not token:
                self.set_remote_active(False)
                return
        self.accept()
        self.remote_requested.emit(token)

    def _aircast(self):
        if not self._busy:
            self.accept()
            self.aircast_requested.emit()

    @staticmethod
    def _field_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("InfoLabel")
        return label

    # ------------------------------------------------------------------
    def _parsed(self) -> tuple[str | None, int | None]:
        ip, port, error = parse_address(self.address_edit.text())
        if error:
            self._show_error(error)
            return None, None
        if port is None:
            port, port_error = validate_port(self.port_edit.text())
            if port_error:
                self._show_error(port_error)
                return None, None
        return ip, port

    def _submit(self) -> None:
        if self._busy:
            return
        ip, port = self._parsed()
        if ip is None or port is None:
            return
        self.set_busy(True)
        self.retry_button.hide()
        self.connect_requested.emit(ip, port)

    def _disconnect(self) -> None:
        if self._busy:
            return
        ip, port = self._parsed()
        if ip is None or port is None:
            return
        self.disconnect_requested.emit(ip, port)

    def _scan(self) -> None:
        if self._busy:
            return
        self._busy = True
        self.scan_button.setEnabled(False)
        self.scan_button.setText(tr("扫描中…"))
        self.connect_button.setEnabled(False)
        self.disconnect_button.setEnabled(False)
        self.address_edit.setEnabled(False)
        self.port_edit.setEnabled(False)
        self.status_label.setText(tr("正在扫描局域网常用端口（5555～5560）并尝试记忆的设备地址…"))
        self.status_label.setStyleSheet("")
        self.status_label.show()
        self.scan_requested.emit()

    def _restart_server(self) -> None:
        if self._busy:
            return
        self._busy = True
        self.retry_button.setEnabled(False)
        self.retry_button.setText(tr("正在重启…"))
        self.restart_server_requested.emit()

    # ------------------------------------------------------------------
    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.connect_button.setEnabled(not busy)
        self.connect_button.setText(tr("连接中…") if busy else tr("连接设备"))
        self.disconnect_button.setEnabled(not busy)
        self.address_edit.setEnabled(not busy)
        self.port_edit.setEnabled(not busy)

    def set_scanning(self, scanning: bool) -> None:
        self._busy = scanning
        self.scan_button.setEnabled(not scanning)
        self.scan_button.setText(tr("扫描中…") if scanning else tr("扫描局域网"))
        self.connect_button.setEnabled(not scanning)
        self.disconnect_button.setEnabled(not scanning)
        self.address_edit.setEnabled(not scanning)
        self.port_edit.setEnabled(not scanning)
        if not scanning:
            self.status_label.hide()

    def set_restarting(self, restarting: bool) -> None:
        self._busy = restarting
        self.retry_button.setEnabled(not restarting)
        self.retry_button.setText(tr("正在重启…") if restarting else tr("重启 ADB Server"))
        self.connect_button.setEnabled(not restarting)
        self.address_edit.setEnabled(not restarting)
        self.port_edit.setEnabled(not restarting)
        if not restarting:
            self.retry_button.hide()

    def _show_error(self, message: str) -> None:
        self.status_label.setText(f"⚠ {message}")
        self.status_label.setStyleSheet(f"color: {COLORS['error']};")
        self.status_label.show()

    def show_result(self, success: bool, message: str, server_error: bool = False) -> None:
        self.set_busy(False)
        if success:
            self.retry_button.hide()
            self.status_label.setText(tr("✓ {}").format(message or tr('连接成功')))
            self.status_label.setStyleSheet(f"color: {COLORS['success']};")
            self.status_label.show()
            self.accept()
            return
        self.retry_button.setVisible(bool(server_error))
        self.retry_button.setEnabled(True)
        self.retry_button.setText(tr("重启 ADB Server"))
        self._show_error(message or tr("连接失败"))

    def show_scan_result(self, found: int, connected: int) -> None:
        self.set_scanning(False)
        if connected:
            self.status_label.setText(tr("✓ 发现 {} 台设备，成功连接 {} 台").format(found, connected))
            self.status_label.setStyleSheet(f"color: {COLORS['success']};")
            self.status_label.show()
            self.accept()
        elif found:
            self._show_error(tr("发现 {} 台设备开放端口，但 ADB 连接失败").format(len(open_devices)))
        else:
            self._show_error(tr("未发现可连接的设备；请确认手机已开启 ADB 网络调试（adb tcpip 5555）"))

    def show_restart_result(self, success: bool, message: str) -> None:
        self.set_restarting(False)
        if success:
            self.status_label.setText(tr("✓ ADB Server 已重启，请重新点击「连接设备」"))
            self.status_label.setStyleSheet(f"color: {COLORS['success']};")
            self.status_label.show()
        else:
            self.retry_button.show()
            self._show_error(message or tr("ADB Server 重启失败"))
