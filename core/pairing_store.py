"""Per-user Windows DPAPI storage for a pinned signaling endpoint."""
import ctypes as c
import os
from pathlib import Path
import re


class Blob(c.Structure):
    _fields_ = [("size", c.c_uint32), ("data", c.c_void_p)]


def crypt(data, protect):
    buf = c.create_string_buffer(data)
    src = Blob(len(data), c.addressof(buf))
    out = Blob()
    api = c.windll.crypt32
    fn = api.CryptProtectData if protect else api.CryptUnprotectData
    if not fn(c.byref(src), None, None, None, None, 1, c.byref(out)):
        raise c.WinError()
    try:
        return c.string_at(out.data, out.size)
    finally:
        c.windll.kernel32.LocalFree(c.c_void_p(out.data))


def location(pin):
    return Path(os.environ["LOCALAPPDATA"]) / "SmartCast" / (pin.hex()+".dpapi")


def save(pin, token):
    path = location(pin)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(crypt(pin + token.encode("ascii"), True))
    tmp.replace(path)


def read(pin):
    try:
        data = crypt(location(pin).read_bytes(), False)
        if data.startswith(pin) and re.fullmatch(rb"[a-fA-F0-9]{64}", data[len(pin):]):
            return data[len(pin):].decode("ascii")
    except (OSError, KeyError, AttributeError):
        pass
    return ""


def viewer_path(pin):
    return location(pin).with_suffix(".viewer")


def trusted(pin):
    try:
        return crypt(viewer_path(pin).read_bytes(), False)
    except (OSError, KeyError, AttributeError):
        return None


def trust(pin, identity):
    path = viewer_path(pin)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(crypt(identity, True))


def verify_viewer(sdp, code, check, pin):
    import base64
    import hashlib
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    body, marker, proof = sdp.rpartition("a=x-smartcast-view:")
    if not marker:
        return sdp, None
    try:
        pub, sig = [base64.b64decode(x, validate=True) for x in proof.strip().split(".")]
        key = serialization.load_der_public_key(pub)
        if not isinstance(key, ec.EllipticCurvePublicKey) or not isinstance(key.curve, ec.SECP256R1):
            raise ValueError()
        payload = f"SmartCast-view-v1|{code}|{check}|{body}".encode()
        key.verify(sig, payload, ec.ECDSA(hashes.SHA256()))
        return body, hashlib.sha256(pin + pub).digest()
    except (ValueError, InvalidSignature) as exc:
        raise ValueError("Invalid viewer signature") from exc
