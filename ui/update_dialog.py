import os
from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QTextDocument
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QTextBrowser, QVBoxLayout,
)

from core.update_manager import cache_installer
from core.version import APP_VERSION, UPDATE_RELEASE_URL
from ui.icons import icon
from ui.theme import COLORS
from utils.i18n import tr


class ReleaseNotes(QTextBrowser):
    def loadResource(self, resource_type, url):
        # Notes are text. Embedded images need no network or filesystem access.
        return None


class InstallerDownload(QThread):
    progress = Signal(int)

    def __init__(self, info, parent):
        super().__init__(parent)
        self.info = info
        self.path = ""
        self.error = ""

    def run(self):
        folder = QStandardPaths.writableLocation(QStandardPaths.DownloadLocation)
        try:
            self.path = cache_installer(self.info, folder, self.isInterruptionRequested, self.progress.emit)
            if not self.path:
                self.error = tr("安装包未通过校验，请重试。")
        except Exception as exc:
            self.error = tr("下载失败：{}").format(exc)


class UpdateDialog(QDialog):
    def __init__(self, info, parent=None):
        super().__init__(parent)
        self.info = info
        self.worker = None
        self.cancelled = False
        self.setWindowTitle(tr("软件更新"))
        self.resize(530, 410)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)
        header = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(icon("refresh", COLORS["accent"], 28).pixmap(28, 28))
        header.addWidget(logo)
        title = QLabel(f"Aurora {info.version}")
        title.setStyleSheet("font-size: 24px; font-weight: 700;")
        header.addWidget(title)
        header.addStretch()
        layout.addLayout(header)
        subtitle = QLabel(tr("当前版本 v{}").format(APP_VERSION))
        subtitle.setObjectName("Caption")
        layout.addWidget(subtitle)
        self.notes = ReleaseNotes()
        self.notes.setOpenLinks(False)
        self.notes.anchorClicked.connect(self.open_link)
        self.notes.setStyleSheet("QTextBrowser { background: #ffffff; border: 1px solid #dce5df; border-radius: 9px; padding: 8px; }")
        self.notes.document().setMarkdown(info.notes or tr("暂无详细更新说明。"),
            QTextDocument.MarkdownDialectGitHub | QTextDocument.MarkdownNoHTML)
        layout.addWidget(self.notes, 1)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.PlainText)
        self.status.hide()
        layout.addWidget(self.status)
        self.bar = QProgressBar()
        self.bar.hide()
        layout.addWidget(self.bar)
        actions = QHBoxLayout()
        actions.addStretch()
        self.dismiss = QPushButton(tr("稍后"))
        self.dismiss.clicked.connect(self.reject)
        actions.addWidget(self.dismiss)
        self.install = QPushButton(tr("安装更新") if info.local_file else tr("下载并安装"))
        self.install.setObjectName("PrimaryButton")
        self.install.setDefault(True)
        self.install.clicked.connect(self.start_install)
        actions.addWidget(self.install)
        layout.addLayout(actions)
        if not info.digest or not info.installer_url:
            self.status.setText(tr("此发布缺少安装包校验信息，可前往 GitHub 下载。"))
            self.status.show()
            self.install.setText(tr("打开发布页"))

    def open_link(self, url):
        if url.scheme() == "https":
            QDesktopServices.openUrl(url)

    def start_install(self):
        if not self.info.digest or not self.info.installer_url:
            self.open_link(QUrl(UPDATE_RELEASE_URL))
            return
        if self.worker:
            return
        self.install.setEnabled(False)
        self.dismiss.setText(tr("取消"))
        self.status.setText(tr("正在准备并校验安装包…"))
        self.status.show()
        self.bar.setRange(0, 0)
        self.bar.show()
        self.worker = InstallerDownload(self.info, self)
        self.worker.progress.connect(self.show_progress)
        self.worker.finished.connect(self.download_finished)
        self.worker.start()

    def show_progress(self, percent):
        self.bar.setRange(0, 100)
        self.bar.setValue(percent)

    def download_finished(self):
        worker = self.worker
        self.worker = None
        worker.deleteLater()
        if worker.isInterruptionRequested() or self.cancelled:
            super().reject()
            return
        if worker.path:
            try:
                os.startfile(str(Path(worker.path).resolve()))
                self.accept()
                return
            except OSError as exc:
                self.status.setText(tr("无法启动安装程序：{}").format(exc))
        else:
            self.status.setText(worker.error)
        self.bar.hide()
        self.install.setEnabled(True)
        self.dismiss.setText(tr("稍后"))

    def reject(self):
        if self.worker:
            self.cancelled = True
            self.worker.requestInterruption()
            self.status.setText(tr("正在取消下载…"))
            self.dismiss.setEnabled(False)
        else:
            super().reject()

