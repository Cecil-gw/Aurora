"""ADB 调试终端：流式执行命令，支持 logcat 等长输出命令。"""
from __future__ import annotations

import subprocess

from PySide6.QtCore import QThread, Signal


class AdbTerminalThread(QThread):
    """在独立进程里执行一条命令，逐行回传输出；可随时终止。"""

    line_ready = Signal(str)
    finished_ok = Signal(int)          # exit code
    failed = Signal(str)

    def __init__(self, adb_path: str, serial: str, command: str, parent=None) -> None:
        super().__init__(parent)
        self.adb_path = adb_path
        self.serial = serial
        self.command = command
        self._proc: subprocess.Popen | None = None

    def stop(self) -> None:
        proc = self._proc
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass

    def run(self) -> None:
        if not self.command.strip():
            self.failed.emit("命令为空")
            return
        if self.command.strip() in {"clear", "cls"}:
            self.line_ready.emit("__CLEAR__")
            self.finished_ok.emit(0)
            return
        if self.command.strip() == "help":
            for line in (
                "可用命令：",
                "  任意 shell 命令        在设备上执行，如 logcat、ls /sdcard、dumpsys battery",
                "  devices                显示 ADB 设备列表",
                "  logcat                 实时查看设备日志（点「停止」结束）",
                "  clear                  清空终端输出",
            ):
                self.line_ready.emit(line)
            self.finished_ok.emit(0)
            return
        if self.command.strip() == "devices":
            argv = [self.adb_path, "devices", "-l"]
        else:
            argv = [self.adb_path, "-s", self.serial, "shell", self.command]
        try:
            self._proc = subprocess.Popen(
                argv,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except Exception as exc:
            self.failed.emit(repr(exc))
            return
        assert self._proc.stdout is not None
        for raw in self._proc.stdout:
            line = raw.rstrip("\r\n")
            if line:
                self.line_ready.emit(line)
        code = self._proc.wait()
        self.finished_ok.emit(code)
