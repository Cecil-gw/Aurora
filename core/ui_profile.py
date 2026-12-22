"""Deterministic offline UI benchmark for comparing source and frozen builds."""
import json
import tempfile
import time
from pathlib import Path


def run(report):
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QTimer
    from utils.config_manager import ConfigManager
    from ui.main_window import MainWindow
    from ui.theme import stylesheet_for
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    from PySide6.QtGui import QFont
    app.setFont(QFont("Microsoft YaHei UI", 10))
    with tempfile.TemporaryDirectory() as temp:
        config=ConfigManager(Path(temp))
        import os
        scan = os.environ.get("AURORA_PROFILE_SCAN") == "1"
        config.settings.update(auto_scan=scan, scan_interval=5, auto_update_check=False,close_to_tray=False)
        app.setStyleSheet(stylesheet_for("light"))
        import os
        if os.environ.get("AURORA_PROFILE_LOW_MOTION")=="1":
            config.settings["animations_enabled"]=False
        result={}
        start=time.perf_counter()
        window=MainWindow(config)
        window.show()
        app.processEvents()
        result["create_ms"]=round((time.perf_counter()-start)*1000,2)
        stages=[("settings",window.open_settings),("devices",window.show_device_page),
                ("home",window.show_home_page),("network",window.open_network_dialog)]
        rounds = min(200, max(1, int(os.environ.get("AURORA_PROFILE_ROUNDS", "1"))))
        actions = list(stages)
        stages = actions * rounds
        samples = {}
        heartbeats = []
        last_tick = [time.perf_counter()]
        timer = QTimer()
        def heartbeat():
            now = time.perf_counter()
            heartbeats.append((now-last_tick[0])*1000)
            last_tick[0] = now
        timer.timeout.connect(heartbeat)
        timer.start(50)
        result["rounds"] = rounds
        result["device_scan_enabled"] = scan
        def checkpoint():
            from PySide6.QtCore import QAbstractAnimation
            import ctypes
            class Memory(ctypes.Structure):
                _fields_ = [("cb",ctypes.c_ulong),("faults",ctypes.c_ulong),
                            ("peak",ctypes.c_size_t),("rss",ctypes.c_size_t),
                            ("poolpeak",ctypes.c_size_t),("pool",ctypes.c_size_t),
                            ("nonpeak",ctypes.c_size_t),("non",ctypes.c_size_t),
                            ("page",ctypes.c_size_t),("pagepeak",ctypes.c_size_t)]
            mem = Memory()
            mem.cb = ctypes.sizeof(mem)
            ctypes.windll.kernel32.GetCurrentProcess.restype = ctypes.c_void_p
            query = ctypes.windll.psapi.GetProcessMemoryInfo
            query.argtypes = [ctypes.c_void_p,ctypes.c_void_p,ctypes.c_ulong]
            process = ctypes.windll.kernel32.GetCurrentProcess()
            if not query(process,ctypes.byref(mem),mem.cb):
                raise ctypes.WinError()
            return {"rss_mib":round(mem.rss/1048576,1),
                    "animation_objects":len(window.findChildren(QAbstractAnimation))}
        result["resources_start"] = checkpoint()
        def step():
            if not stages:
                from ui.network_connect_dialog import _credential_workers
                if any(w.isRunning() for w in _credential_workers) or any(w.isRunning() for w in window.tool_threads.values()):
                    QTimer.singleShot(100,step)
                    return
                if window._network_dialog:
                    window._network_dialog.close()
                window._really_quit=True
                window.close()
                timer.stop()
                result["resources_end"] = checkpoint()
                result["device_count"] = len(window.current_devices)
                for name, values in samples.items():
                    values = sorted(values)
                    result[name] = {"median_ms":round(values[len(values)//2],2),
                                    "max_ms":round(max(values),2)}
                if heartbeats:
                    values=sorted(heartbeats)
                    result["heartbeat"]={"p95_ms":round(values[int((len(values)-1)*.95)],2),
                                         "max_ms":round(max(values),2)}
                Path(report).write_text(json.dumps(result,indent=2))
                app.quit()
                return
            if window._network_dialog and window._network_dialog.isVisible():
                window._network_dialog.hide()
            name,action=stages.pop(0)
            start=time.perf_counter()
            action()
            app.processEvents()
            elapsed=(time.perf_counter()-start)*1000
            result[name+"_ms"]=round(elapsed,2)
            samples.setdefault(name,[]).append(elapsed)
            QTimer.singleShot(500,step)
        QTimer.singleShot(1000,step)
        app.exec()
    return 0

