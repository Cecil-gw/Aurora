"""Verify local coturn authentication and allocation without sending media."""
import hashlib
import hmac
import os
import socket
import struct
from pathlib import Path
from server import ice


def attr(tag, value):
    return struct.pack("!HH", tag, len(value)) + value + bytes(-len(value) % 4)


def exchange(sock, method, attrs, key=None):
    tx = os.urandom(12)
    header = struct.pack("!HHI", method, len(attrs) + (24 if key else 0), 0x2112A442) + tx
    payload = header + attrs
    if key:
        payload += attr(8, hmac.digest(key, payload, "sha1"))
    sock.send(payload)
    packet = sock.recv(4096)
    if packet[8:20] != tx:
        raise RuntimeError("TURN transaction mismatch")
    pos, fields = 20, {}
    while pos < len(packet):
        tag, size = struct.unpack_from("!HH", packet, pos)
        fields[tag] = packet[pos+4:pos+4+size]
        pos += 4 + size + (-size % 4)
    return int.from_bytes(packet[:2], "big"), fields


def verify(ip, secret):
    creds = ice(ip, secret)[1]
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(4)
        sock.connect((ip, 3478))
        udp = attr(25, bytes([17, 0, 0, 0]))
        status, response = exchange(sock, 3, udp)
        if status != 0x113 or response.get(9, b"")[2:4] != bytes([4, 1]):
            raise RuntimeError("Expected TURN 401 challenge")
        realm, nonce = response[20], response[21]
        username = creds["username"].encode()
        auth = attr(6, username) + attr(20, realm) + attr(21, nonce)
        key = hashlib.md5(b":".join([username, realm, creds["credential"].encode()])).digest()
        status, result = exchange(sock, 3, udp + attr(13, struct.pack("!I", 60)) + auth, key)
        if status != 0x103 or 22 not in result:
            raise RuntimeError("Authenticated TURN allocation failed")
        status, result = exchange(sock, 4, attr(13, bytes(4)) + auth, key)
        if status != 0x104 or result.get(13) != bytes(4):
            raise RuntimeError("TURN allocation release failed")
        print("TURN allocation and release OK")


if __name__ == "__main__":
    folder = Path("/opt/smartcast/private")
    def setting(filename, name):
        return next(line.split("=", 1)[1] for line in (folder / filename).read_text().splitlines()
                    if line.startswith(name + "="))
    verify(setting("turnserver.conf", "listening-ip"), setting("service.env", "TURN_SECRET"))
