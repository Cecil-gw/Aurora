import hashlib
import io
from pathlib import Path
from unittest.mock import patch

from core.update_manager import UpdateInfo, cache_installer

URL = "https://github.com/Cecil-gw/Aurora/releases/download/v2.0/AuroraSetup.exe"
INFO = UpdateInfo("2.0", "v2.0", "", "", "", URL, "", "sha256:" + hashlib.sha256(b"ok").hexdigest())


def test_verified_download_and_reuse(tmp_path):
    with patch("urllib.request.urlopen", return_value=io.BytesIO(b"ok")) as request:
        dest = cache_installer(INFO, tmp_path, lambda: False)
        assert Path(dest).read_bytes() == b"ok"
        assert cache_installer(INFO, tmp_path, lambda: False) == dest
        request.assert_called_once()


def test_invalid_and_cancelled_download(tmp_path):
    for data, cancelled in [(b"broken", False), (b"ok", True)]:
        with patch("urllib.request.urlopen", return_value=io.BytesIO(data)):
            assert not cache_installer(INFO, tmp_path, lambda: cancelled)
            assert not list(tmp_path.iterdir())
