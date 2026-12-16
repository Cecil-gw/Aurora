"""Offline checks for the frozen public distribution."""
import json
import sys


def self_test():
    try:
        from PySide6.QtWidgets import QApplication
        from PySide6.QtCore import QTimer
        from PySide6.QtNetwork import QNetworkInterface
        from PySide6.QtSvg import QSvgRenderer
        from PySide6.QtGui import QImage, QPixmap
        import av
        import cv2
        import numpy as np
        import dxcam
        import aiortc
        import aiohttp
        from core.desktop_video import convert
        from ui.local_cast_window import LocalCastWindow
        from utils.system_utils import resource_path
        app = QApplication.instance() or QApplication([])
        window = LocalCastWindow(lambda: None)
        window.show_waiting("Sìglow")
        app.processEvents()
        assert window.pages.currentIndex() == 0
        frame = convert(np.zeros((240, 320, 4), dtype=np.uint8), 1920)
        assert (frame.width, frame.height) == (320, 240)
        window.show_frame(QPixmap.fromImage(QImage(320, 240, QImage.Format_RGB32)))
        assert window.pages.currentIndex() == 1
        window.show_waiting("Reconnect")
        assert window.pages.currentIndex() == 0
        window.close()
        QNetworkInterface.allInterfaces()
        assert QSvgRenderer(b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>').isValid()
        assert av.CodecContext.create("h264", "r")
        assert av.CodecContext.create("libx264", "w")
        for path in ("resources/adb/adb.exe", "resources/scrcpy/scrcpy.exe",
                     "resources/scrcpy/scrcpy-server", "AirCast/Sìglow.apk"):
            if path == "AirCast/Sìglow.apk" and not getattr(sys, "frozen", False):
                path = "AirCast/Public.apk"
            assert resource_path(path).is_file(), path
        print(json.dumps({"ok": True, "version": __import__("core.version", fromlist=["APP_VERSION"]).APP_VERSION}), flush=True)
        return 0
    except Exception as error:
        print(json.dumps({"ok": False, "error": type(error).__name__, "detail": str(error)}), flush=True)
        return 1
