from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from core.update_manager import UpdateManager


class UpdateCheckThread(QThread):
    finished_with_result = Signal(object, str)

    def __init__(self, manager: UpdateManager, parent=None) -> None:
        super().__init__(parent)
        self.manager = manager
        self.download_folder = None

    def run(self) -> None:
        try:
            info = self.manager.check()
        except Exception as error:
            self.finished_with_result.emit(None, str(error))
            return
        if info and self.download_folder and not self.isInterruptionRequested():
            from dataclasses import replace
            from core.update_manager import cache_installer
            try:
                path = cache_installer(info, self.download_folder, self.isInterruptionRequested)
                info = replace(info, local_file=path)
            except (OSError, ValueError, EOFError):
                pass
        self.finished_with_result.emit(info, "")

