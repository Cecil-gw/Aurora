import os
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from ui.main_window import MainWindow
from ui.pages.device_page import DevicePage
from ui.network_connect_dialog import NetworkConnectDialog


def test_independent_remote_window():
    app = QApplication.instance() or QApplication([])
    parent = Mock()
    parent.remote_window = None
    parent.device_page = DevicePage()
    parent._network_dialog = dialog = NetworkConnectDialog()
    parent._remote_closed = lambda: MainWindow._remote_closed(parent)
    page = parent.device_page.stack.currentWidget()
    receiver = Mock(frame=None, status="等待连接", check="1234")
    with patch("core.remote_receiver.RemoteReceiver", return_value=receiver) as factory:
        dialog.remote_requested.connect(lambda token: MainWindow.start_remote(parent, token))
        dialog.tabs.setCurrentIndex(2)
        dialog.token.setText("a"*64)
        dialog.remote_button.click()
        app.processEvents()
        window = parent.remote_window
        assert window.isWindow() and window.isVisible()
        assert parent.device_page.stack.currentWidget() is page
        assert parent.device_page.receiver is None
        window.allow.click()
        receiver.approve.assert_called_once()
        receiver.frame = QImage(720,1600,QImage.Format_RGB32)
        receiver.frame.fill(Qt.darkGreen)
        window.refresh()
        app.processEvents()
        window.refresh()
        assert window.video.isVisible() and not window.video.pixmap().isNull()
        from PySide6.QtCore import QPoint
        center = window.video.rect().center()
        QTest.mouseClick(window.video, Qt.LeftButton, pos=center)
        action = receiver.send_control.call_args.args[0]
        assert action["action"] == "gesture"
        assert abs(action["x"] - .5) < .01 and abs(action["y"] - .5) < .01
        assert not window.windowFlags() & Qt.FramelessWindowHint
        assert window.video.size() == window.size()
        assert not window.bar.isVisible()
        # Introduce letterboxing before testing clicks outside the picture.
        window.resize(window.width()+180,window.height())
        app.processEvents()
        window.refresh()
        assert window.video.normalized(QPoint(2, 2)) is None
        QTest.mouseClick(window.video, Qt.LeftButton, pos=QPoint(2, 2))
        assert receiver.send_control.call_count == 1
        QTest.mouseClick(window.video, Qt.RightButton, pos=center)
        receiver.send_control.assert_called_with({"action":"back"})
        QTest.mouseDClick(window.video, Qt.LeftButton)
        app.processEvents()
        assert window.isFullScreen()
        QTest.keyClick(window, Qt.Key_Escape)
        app.processEvents()
        assert not window.isFullScreen()
        window.showMinimized()
        MainWindow.start_remote(parent, "")
        assert not window.isMinimized()
        factory.assert_called_once()
        window.close()
        receiver.stop.assert_called_once()
        assert parent.remote_window is None
        assert not window.timer.isActive()
def test_home_controls_and_screenshot(tmp_path):
    from ui.pages.overview_page import OverviewPage
    from core.device_info import DeviceInfo
    from core.media_manager import MediaManager
    from ui.components.control_panel import REMOTE_SERIAL
    app = QApplication.instance() or QApplication([])
    page = OverviewPage()
    device = DeviceInfo("local", "device")
    page.set_primary_device(device, [])
    page.set_remote_active(True, False)
    assert not page.control_panel.buttons[3].isEnabled()
    page.set_remote_active(True, True)
    page.set_primary_device(device, [])
    assert page.control_panel.serial == REMOTE_SERIAL
    assert page.screen_card.serial == REMOTE_SERIAL
    assert not page.screen_card.slider.isEnabled()
    owner = Mock()
    receiver = owner.remote_window.receiver
    receiver.volume_supported = True
    receiver.frame = QImage(720,1600,QImage.Format_RGB32)
    receiver.frame.fill(Qt.darkGreen)
    owner.media = MediaManager("", str(tmp_path))
    page.control_requested.connect(lambda serial, action: MainWindow._run_device_control(owner, serial, action))
    for button, action in zip(page.control_panel.buttons, ["back","home","recents","volume_up","volume_down","mute"]):
        QTest.mouseClick(button, Qt.LeftButton)
        receiver.send_control.assert_called_with({"action":action})
    MainWindow._take_screenshot(owner, REMOTE_SERIAL)
    record = owner.media.load_history()[0]
    assert QImage(record.path).size() == receiver.frame.size()
    page.set_remote_active(False)
    assert page.control_panel.serial == "local"
    assert page.screen_card.serial == "local"

