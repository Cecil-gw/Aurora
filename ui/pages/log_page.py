from __future__ import annotations

import html
import re
from pathlib import Path

from utils.i18n import tr

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QFont, QTextCursor
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ui.icons import icon
from ui.theme import COLORS
from workers.adb_terminal_worker import AdbTerminalThread

_LINE_RE = re.compile(r"^(?P<date>\d{4}-\d{2}-\d{2} )?(?P<time>\d{2}:\d{2}:\d{2})\s+(?P<level>[A-Z]+)\s+(?P<message>.*)$")


class CmdTerminal(QTextEdit):
    """仿 VS Code 终端：分色渲染、提示符同行输入、↑↓ 历史、透明底。"""

    command_submitted = Signal(str)

    _THEMES = {
        "dark": {
            "default": "#D4D4D4", "time": "#858585", "message": "#D4D4D4",
            "ERROR": "#F14C4C", "WARNING": "#DCDCAA", "INFO": "#9CDCFE",
            "prompt": "#569CD6", "buffer": "#E8E8E8", "exit": "#6E7681",
            "error_tag": "#F14C4C", "ok_tag": "#4EC9B0",
        },
        "light": {
            "default": "#24292E", "time": "#6E7781", "message": "#24292E",
            "ERROR": "#CF222E", "WARNING": "#9A6700", "INFO": "#57606A",
            "prompt": "#0550AE", "buffer": "#1F2328", "exit": "#8C959F",
            "error_tag": "#CF222E", "ok_tag": "#1A7F37",
        },
    }

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("CmdTerminal")
        self.setReadOnly(False)
        self.setAcceptRichText(False)
        self.setFont(QFont("Consolas", 10))
        self._theme = "light"
        self._prompt = "adb> "
        self._buffer = ""
        self._history: list[str] = []
        self._hist_idx: int | None = None
        self._running = False
        self._transcript: list[str] = []   # HTML 行
        self.set_theme("light")

    # ---- 主题 ----
    def set_theme(self, theme: str) -> None:
        self._theme = theme if theme in self._THEMES else "light"
        c = self._THEMES[self._theme]
        border = "#2A2F3A" if theme == "dark" else "#D0D7E2"
        self.setStyleSheet(
            f"QTextEdit#CmdTerminal {{ background: transparent; color: {c['default']};"
            f" border: 1px solid {border}; }}"
        )
        self._rerender()

    # ---- 工具 ----
    @staticmethod
    def _esc(text: str) -> str:
        import html as _html
        return _html.escape(text)

    def _line_to_html(self, line: str) -> str:
        c = self._THEMES[self._theme]
        match = _LINE_RE.match(line)
        if match:
            time_text = self._esc(((match.group("date") or "") + match.group("time")).strip())
            level = match.group("level")
            level_color = c.get(level, c["INFO"])
            message = self._esc(match.group("message"))
            return (f'<span style="color:{c["time"]};">{time_text}</span> '
                    f'<span style="color:{level_color}; font-weight:700;">{self._esc(level)}</span> '
                    f'<span style="color:{c["message"]};">{message}</span>')
        if line.startswith("[error") or "错误" in line[:6] or line.startswith("获取应用列表失败"):
            return f'<span style="color:{c["error_tag"]};">{self._esc(line)}</span>'
        if line.startswith("[exit"):
            return f'<span style="color:{c["exit"]};">{self._esc(line)}</span>'
        if line.startswith("OK ") or line.startswith("✓"):
            return f'<span style="color:{c["ok_tag"]};">{self._esc(line)}</span>'
        return f'<span style="color:{c["default"]};">{self._esc(line)}</span>'

    # ---- 外部接口 ----
    def set_prompt(self, prompt: str) -> None:
        self._prompt = prompt
        self._rerender()

    def set_running(self, running: bool) -> None:
        self._running = running

    def is_busy(self) -> bool:
        return self._running

    def append_output(self, line: str) -> None:
        self._transcript.append(self._line_to_html(line))
        if len(self._transcript) > 800:
            self._transcript = self._transcript[-800:]
        self._rerender()

    def append_html(self, html_line: str) -> None:
        self._transcript.append(html_line)
        if len(self._transcript) > 800:
            self._transcript = self._transcript[-800:]
        self._rerender()

    def clear_screen(self) -> None:
        self._transcript = []
        self._rerender()

    def is_busy(self) -> bool:
        return self._running

    # ---- 渲染 ----
    def _prompt_html(self) -> str:
        c = self._THEMES[self._theme]
        return (f'<span style="color:{c["prompt"]}; font-weight:700;">{self._esc(self._prompt)}</span> '
                f'<span style="color:{c["buffer"]};">{self._esc(self._buffer)}</span>')

    def _rerender(self) -> None:
        body = "<br>".join(self._transcript)
        html_doc = body + ("<br>" + self._prompt_html() if self._transcript else self._prompt_html())
        self.setHtml(html_doc)
        self._move_end()

    def _move_end(self) -> None:
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.setTextCursor(cursor)
        self._scroll_bottom()

    def _scroll_bottom(self) -> None:
        bar = self.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _submit(self) -> None:
        command = self._buffer.strip()
        if self._running:
            self.append_output("… 命令执行中，请等待完成或点「停止」")
            self._buffer = ""
            self._rerender()
            return
        if command:
            self._history.append(self._buffer)
        self._hist_idx = None
        self._transcript.append(self._prompt_html() + self._esc(self._buffer))
        self._buffer = ""
        self.command_submitted.emit(command)
        self._rerender()

    def keyPressEvent(self, event) -> None:
        key = event.key()
        if key in (Qt.Key_Return, Qt.Key_Enter):
            self._submit()
            return
        if key == Qt.Key_Backspace:
            if self._buffer:
                self._buffer = self._buffer[:-1]
                self._rerender()
            return
        if key == Qt.Key_Up:
            if self._history:
                self._hist_idx = len(self._history) - 1 if self._hist_idx is None else max(0, self._hist_idx - 1)
                self._buffer = self._history[self._hist_idx]
                self._rerender()
            return
        if key == Qt.Key_Down:
            if self._hist_idx is not None:
                self._hist_idx += 1
                if self._hist_idx >= len(self._history):
                    self._hist_idx = None
                    self._buffer = ""
                else:
                    self._buffer = self._history[self._hist_idx]
                self._rerender()
            return
        text = event.text()
        if text and text.isprintable():
            self._buffer += text
            self._rerender()
            return
        super().keyPressEvent(event)

    def insertFromMimeData(self, source) -> None:
        text = source.text() if source.hasText() else ""
        if text:
            self._buffer += text.replace("\r\n", "\n").rstrip("\n")
            self._rerender()




class LogPage(QWidget):
    back_requested = Signal()
    open_logs_requested = Signal()
    clear_logs_requested = Signal()
    export_logs_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._lines: list[str] = []
        self._theme = "light"
        self._terminal_thread: AdbTerminalThread | None = None
        self._devices: list[str] = []
        self._adb_path = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, max(16, int(self.width() * 0.3)), 16)
        root.setSpacing(14)

        header_box = QVBoxLayout()
        header_box.setSpacing(8)
        header = QHBoxLayout()
        header.setSpacing(10)
        title_column = QVBoxLayout()
        title_column.setSpacing(3)
        title = QLabel(tr("运行日志"))
        title.setObjectName("PageTitle")
        subtitle = QLabel(tr("实时查看投屏、扫描和工具检测结果；完整日志保留在本地文件中"))
        subtitle.setObjectName("PageSubtitle")
        subtitle.setWordWrap(True)
        title_column.addWidget(title)
        title_column.addWidget(subtitle)
        header.addLayout(title_column, 1)
        header_box.addLayout(header)

        actions_row = QHBoxLayout()
        actions_row.setSpacing(8)
        self.open_button = QPushButton(tr("打开目录"))
        self.open_button.setIcon(icon("folder", COLORS["muted"], 15))
        self.open_button.setIconSize(QSize(15, 15))
        self.open_button.setCursor(Qt.PointingHandCursor)
        self.open_button.clicked.connect(self.open_logs_requested)
        self.open_button.setMinimumHeight(30)
        actions_row.addWidget(self.open_button)
        self.export_button = QPushButton(tr("导出"))
        self.export_button.setIcon(icon("export", COLORS["muted"], 15))
        self.export_button.setIconSize(QSize(15, 15))
        self.export_button.setCursor(Qt.PointingHandCursor)
        self.export_button.clicked.connect(self.export_logs_requested)
        self.export_button.setMinimumHeight(30)
        actions_row.addWidget(self.export_button)
        self.clear_button = QPushButton(tr("清空界面"))
        self.clear_button.setObjectName("GhostButton")
        self.clear_button.setIcon(icon("trash", COLORS["muted"], 15))
        self.clear_button.setIconSize(QSize(15, 15))
        self.clear_button.setCursor(Qt.PointingHandCursor)
        self.clear_button.clicked.connect(self.clear_logs_requested)
        self.clear_button.setMinimumHeight(30)
        actions_row.addWidget(self.clear_button)
        actions_row.addStretch(1)
        header_box.addLayout(actions_row)
        root.addLayout(header_box)

        # ---- ADB 调试终端（CMD 样式、透明底） ----
        term_card = QFrame()
        term_card.setObjectName("ConfigCard")
        term_layout = QVBoxLayout(term_card)
        term_layout.setContentsMargins(13, 11, 13, 11)
        term_layout.setSpacing(8)

        term_head = QHBoxLayout()
        term_head.setSpacing(10)
        term_title = QLabel(tr("ADB 调试终端"))
        term_title.setObjectName("InfoLabel")
        term_head.addWidget(term_title)
        self.terminal_device = QComboBox()
        self.terminal_device.setMinimumWidth(220)
        self.terminal_device.setFont(QFont("Consolas", 9))
        term_head.addWidget(self.terminal_device)
        self.terminal_stop = QPushButton(tr("停止"))
        self.terminal_stop.setObjectName("GhostButton")
        self.terminal_stop.setEnabled(False)
        self.terminal_stop.clicked.connect(self._stop_terminal)
        term_head.addWidget(self.terminal_stop)
        term_head.addStretch(1)
        term_layout.addLayout(term_head)

        self.terminal_view = CmdTerminal()
        self.terminal_view.setMinimumHeight(200)
        term_layout.addWidget(self.terminal_view)
        root.addWidget(term_card, 1)


        self.terminal_view.command_submitted.connect(self._submit_terminal_command)
        self.terminal_view.append_output(tr("ADB 调试终端就绪。选择设备后输入命令，回车执行；输入 help 查看用法。"))

    # ---- 日志流 ----
    def set_theme(self, theme: str) -> None:
        self.terminal_view.set_theme(theme)

    def append_log(self, line: str) -> None:
        line = line.rstrip()
        self._lines.append(line)
        if len(self._lines) > 500:
            self._lines = self._lines[-500:]
        if hasattr(self, "terminal_view"):
            self.terminal_view.append_output(line)

    def load_recent(self, path: Path, count: int = 200) -> None:
        try:
            if not path.exists():
                return
            with path.open("r", encoding="utf-8", errors="ignore") as handle:
                lines = handle.readlines()
            self._lines = [line.rstrip() for line in lines[-count:]]
            if hasattr(self, "terminal_view"):
                for line in self._lines[-80:]:
                    self.terminal_view.append_output(line)
        except OSError:
            return

    def clear_log(self) -> None:
        self._lines.clear()
        self.terminal_view.clear_screen()

    def to_plain_text(self) -> str:
        return "\n".join(self._lines[-500:])

    # ---- ADB 调试终端 ----
    def set_devices(self, serials: list[str]) -> None:
        self._devices = list(serials)
        current = self.terminal_device.currentData()
        self.terminal_device.blockSignals(True)
        self.terminal_device.clear()
        self.terminal_device.addItem(tr("未连接设备"), "")
        for serial in serials:
            self.terminal_device.addItem(serial, serial)
        idx = self.terminal_device.findData(current)
        if idx < 0:
            idx = 1 if self.terminal_device.count() > 1 else 0
        self.terminal_device.setCurrentIndex(idx)
        self.terminal_device.blockSignals(False)

    def set_adb_path(self, path: str) -> None:
        self._adb_path = path

    def _selected_serial(self) -> str:
        return self.terminal_device.currentData() or ""

    def _append_terminal(self, line: str) -> None:
        self.terminal_view.append_output(line)

    def _submit_terminal_command(self, command: str = "") -> None:
        if self._terminal_thread is not None and self._terminal_thread.isRunning():
            self.terminal_view.append_output("… 命令执行中，请等待完成或点「停止」")
            return
        serial = self._selected_serial()
        if not command:
            return
        if command == "help":
            for line in (
                tr("可用命令："),
                tr("  任意 shell 命令   在选中的设备上执行，如 logcat、ls /sdcard、dumpsys battery"),
                tr("  devices           显示 ADB 设备列表"),
                tr("  clear             清空终端输出"),
                tr("  help              显示本帮助"),
                tr("提示：shell 命令需要先连接设备；未连接时可先执行 devices / help。"),
            ):
                self.terminal_view.append_output(line)
            return
        if command in {"clear", "cls"}:
            self.terminal_view.clear_screen()
            return
        if not serial:
            self.terminal_view.append_output(tr("未连接设备，无法执行"))
            self.terminal_view.append_output(tr("连接设备后可执行 shell 命令调试；devices / help 随时可用"))
            return
        self.terminal_stop.setEnabled(True)
        self._terminal_thread = AdbTerminalThread(self._adb_path, serial, command, self)
        self._terminal_thread.line_ready.connect(self._on_terminal_line)
        self._terminal_thread.finished_ok.connect(self._on_terminal_finished)
        self._terminal_thread.failed.connect(self._on_terminal_failed)
        self._terminal_thread.start()

    def _stop_terminal(self) -> None:
        if self._terminal_thread is not None:
            self._terminal_thread.stop()
            self.terminal_view.append_output("… 已请求停止")

    def _on_terminal_line(self, line: str) -> None:
        if line == "__CLEAR__":
            self.terminal_view.clear_screen()
            return
        self.terminal_view.append_output(line)

    def _on_terminal_finished(self, code: int) -> None:
        self.terminal_stop.setEnabled(False)
        self._terminal_thread = None
        self.terminal_view.append_output(f"[exit {code}]")

    def _on_terminal_failed(self, message: str) -> None:
        self.terminal_stop.setEnabled(False)
        self._terminal_thread = None
        self.terminal_view.append_output(f"[error] {message}")
