import sys
import pytest
from core import pairing_store as store


@pytest.mark.skipif(sys.platform != "win32", reason="Windows DPAPI")
def test_remember_and_forget(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    pin = bytes(range(32))
    token = "b"*64
    assert not store.read(pin)
    store.save(pin, token)
    assert token.encode() not in store.location(pin).read_bytes()
    assert store.read(pin) == token
    assert not store.read(pin[::-1])
    store.location(pin).write_bytes(b"corrupt")
    assert not store.read(pin)
    store.location(pin).unlink()
    assert not store.read(pin)
