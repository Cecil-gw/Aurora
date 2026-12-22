import os
import time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from unittest.mock import patch
from ui.network_connect_dialog import NetworkConnectDialog


def test_slow_credentials_do_not_block_dialog():
    app = QApplication.instance() or QApplication([])
    ticks = []
    def slow():
        time.sleep(.35)
        raise OSError("offline")
    with patch("core.remote_config.current", side_effect=slow):
        start = time.monotonic()
        dialog = NetworkConnectDialog()
        assert time.monotonic()-start < .2
        QTimer.singleShot(20, lambda: ticks.append(True))
        deadline = time.monotonic()+2
        while dialog._credential_worker is not None and time.monotonic()<deadline:
            app.processEvents()
            time.sleep(.005)
        assert ticks and dialog._credential_worker is None
        dialog.close()
