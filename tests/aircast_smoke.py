"""Run with python tests/aircast_smoke.py from the project root."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtWidgets import QApplication
from core import aircast
from ui.network_connect_dialog import NetworkConnectDialog
from ui.pages.device_page import DevicePage


def main():
    aircast.PORT = 0  # Let the OS allocate test sockets independently.
    app = QApplication([])
    page = DevicePage()
    dialog = NetworkConnectDialog()
    dialog.aircast_requested.connect(page.toggle_aircast)
    dialog.show()
    dialog.mode_buttons[1].click()
    dialog.receive_button.click()
    try:
        app.processEvents()
        assert not dialog.isVisible()
        assert page.receiver is not None
        page.set_devices([])
        assert page.stack.currentWidget() is page.empty_state
        assert page.aircast_window.isWindow() and page.aircast_window.isVisible()
        assert page.receiver.pin[:6] in page.aircast_window.waiting.text()
        page.aircast_window.close()
        assert page.receiver is None
        assert page.stack.currentWidget() is page.empty_state
        dialog.mode_buttons[0].click()
        dialog.address_edit.setText("192.168.1.23:5555")
        calls = []
        dialog.connect_requested.connect(lambda *args: calls.append(args))
        dialog.connect_button.click()
        assert calls == [("192.168.1.23", 5555)]
    finally:
        if page.receiver is not None:
            page.toggle_aircast()


if __name__ == "__main__":
    main()
