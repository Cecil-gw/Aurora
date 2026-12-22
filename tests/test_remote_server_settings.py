import os
import time
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from ui.remote_server_settings import RemoteServerSettings
from ui.network_connect_dialog import NetworkConnectDialog
from ui.pages.settings_page import SettingsPage


def drain(app, widget):
    deadline = time.monotonic() + 3
    while widget._credential_worker is not None and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.005)
    assert widget._credential_worker is None


def test_settings_location_and_nonblocking_load():
    app = QApplication.instance() or QApplication([])
    page = SettingsPage()
    assert page.content.layout().itemAt(1).widget() is page.remote_server
    remote = page.remote_server
    assert remote.guide.isHidden()
    assert not remote.join_button.isHidden()
    assert not remote.custom_button.isHidden()
    assert not remote.more.isHidden()
    ticks = []
    def slow():
        time.sleep(.3)
        raise OSError("no configuration")
    with patch("core.remote_config.current", side_effect=slow):
        start = time.monotonic()
        remote.set_remote_active(False)
        assert time.monotonic() - start < .2
        QTimer.singleShot(10, lambda: ticks.append(True))
        drain(app, remote)
    assert ticks and "尚未" in remote.status.text()
    remote.toggle.setChecked(True)
    assert not remote.guide.isHidden()
    remote.toggle.setChecked(False)
    assert remote.guide.isHidden()
    assert not remote.join_button.isHidden()
    remote.active = True
    remote._credentials_ready(None, False, False)
    assert not remote.more.isEnabled()
    page.close()


def test_network_uses_saved_configuration_and_links_settings():
    app = QApplication.instance() or QApplication([])
    with patch("core.remote_config.current", side_effect=OSError):
        dialog = NetworkConnectDialog()
        drain(app, dialog)
    hits = []
    dialog.settings_requested.connect(lambda: hits.append(True))
    dialog.more.click()
    assert hits == [True]
    assert dialog.token.isHidden() and dialog.remember.isHidden()
    assert dialog.direction.isHidden()
    dialog._credentials_ready(bytes.fromhex("ab" * 32), True, True)
    assert dialog.remote_button.isEnabled()
    assert "已配对" in dialog.remote_button.text()
    assert dialog.token.isHidden() and not dialog.direction.isHidden()
    dialog.close()


def test_configuration_buttons_open_input_dialogs():
    app = QApplication.instance() or QApplication([])
    remote = RemoteServerSettings()
    from PySide6.QtWidgets import QInputDialog, QLineEdit
    # Exercise the actual input dialog and cancel it without any server request.
    for button, title in ((remote.join_button, "使用邀请码"),
                          (remote.custom_button, "自建服务器")):
        opened = []
        def cancel_input():
            dialog = app.activeModalWidget()
            assert isinstance(dialog, QInputDialog)
            opened.append(dialog.windowTitle())
            assert dialog.textEchoMode() == QLineEdit.Password
            dialog.reject()
        QTimer.singleShot(0, cancel_input)
        button.click()
        assert opened == [title]
    remote.close()
