"""Check a staged public build without printing local credentials."""
import io
import json
import os
import types
import zipfile
from pathlib import Path
from PyInstaller.archive.readers import CArchiveReader


def audit(payload, apk):
    payload, apk = Path(payload), Path(apk)
    private = []
    candidates = [
        Path(os.environ.get("LOCALAPPDATA", ".")) / "SmartCast" / "endpoint.json",
        Path("AirCast/assets/remote.json"),
    ]
    for path in candidates:
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        for field in ("host", "sha256", "token", "key", "desktop_token"):
            value = data.get(field)
            if isinstance(value, str) and len(value) >= 7:
                private.append(value.encode())
    def check(data, label):
        if any(value in data for value in private):
            raise AssertionError("Local endpoint data found in " + label)
    forbidden = {"endpoint.json", "remote.json", "settings.json", "devices.json", "adbkey",
                 "adbkey.pub", "server.key", "service.env", "access.sqlite", "password.xml"}
    for root in ("config", "logs", "cache", "private"):
        assert not (payload / root).exists(), root
    total = 0
    for file in payload.rglob("*"):
        if not file.is_file():
            continue
        assert file.name.lower() not in forbidden, file.relative_to(payload)
        assert file.suffix.lower() not in (".jks", ".p12", ".dpapi", ".log"), file.relative_to(payload)
        check(file.read_bytes(), str(file.relative_to(payload)))
        total += 1
    with zipfile.ZipFile(apk) as z:
        assert z.testzip() is None
        assert [n for n in z.namelist() if n.startswith("assets/")] == ["assets/home.webp"]
        for name in z.namelist():
            assert Path(name).name.lower() not in forbidden
            check(z.read(name), "APK/" + name)
    assert (payload / "_internal/AirCast/Sìglow.apk").read_bytes() == apk.read_bytes()
    archive = CArchiveReader(str(payload / "Aurora.exe"))
    def constants(code, name):
        if isinstance(code, types.CodeType):
            for value in code.co_consts:
                constants(value, name)
        elif isinstance(code, str):
            check(code.encode("utf8", errors="ignore"), name)
        elif isinstance(code, bytes):
            check(code, name)
    count = 0
    for name in archive.toc:
        if name.endswith(".pyz"):
            pyz = archive.open_embedded_archive(name)
            for module in pyz.toc:
                constants(pyz.extract(module), module)
                count += 1
        else:
            data = archive.extract(name)
            if data:
                check(data, name)
    print(json.dumps({"files_checked": total, "python_modules_checked": count,
                      "local_endpoint_fields_found": 0, "private_runtime_files_found": 0}))
