"""Exercise the update dialog without launching a real installer."""
import hashlib
import io
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QDialog

from core.update_manager import UpdateInfo
from ui.update_dialog import UpdateDialog


def test_verified_installer_from_release_notes(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    content = b"installer fixture"
    info = UpdateInfo(
        "2.0", "v2.0", "Aurora", "## Changes\n\n- **Update** with `code`", "",
        "https://github.com/Cecil-gw/Aurora/releases/download/v2.0/AuroraSetup.exe",
        "", "sha256:" + hashlib.sha256(content).hexdigest(),
    )
    launched = []
    monkeypatch.setattr("ui.update_dialog.QStandardPaths.writableLocation", lambda _: str(tmp_path))
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **kw: io.BytesIO(content))
    monkeypatch.setattr(os, "startfile", launched.append, raising=False)

    dialog = UpdateDialog(info)
    assert "Changes" in dialog.notes.toPlainText()
    assert "##" not in dialog.notes.toPlainText()
    assert "**" not in dialog.notes.toPlainText()
    timer = QTimer(dialog)
    timer.setSingleShot(True)
    timer.timeout.connect(dialog.reject)
    timer.start(5000)
    QTimer.singleShot(0, dialog.install.click)
    assert dialog.exec() == QDialog.Accepted
    assert launched == [str(tmp_path / "AuroraSetup-v2.0.exe")]
    assert (tmp_path / "AuroraSetup-v2.0.exe").read_bytes() == content
