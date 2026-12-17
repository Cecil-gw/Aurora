"""SmartCast private WebRTC signaling. One process, no persistent session data."""
import asyncio
import base64
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import ssl
import sqlite3
import time

from aiohttp import web, WSMsgType


def ice(ip, secret):
    user = f"{int(time.time()) + 3600}:{secrets.token_hex(8)}"
    mac = hmac.new(secret.encode(), user.encode(), hashlib.sha1).digest()
    return [{"urls": [f"stun:{ip}:3478"]},
            {"urls": [f"turn:{ip}:3478?transport=udp", f"turn:{ip}:3478?transport=tcp"],
             "username": user, "credential": base64.b64encode(mac).decode()}]


VERSION = "0.5.0"


def valid_signal(role, data, phase):
    """One phone video offer and one desktop answer. Never forward arbitrary JSON."""
    kind = data.get("type")
    if kind == "candidate":
        candidate = data.get("candidate")
        index = data.get("sdpMLineIndex")
        mid = data.get("sdpMid")
        return (phase in ("answer", "stream") and (role == "phone" or phase == "stream")
                and set(data) <= {"type", "candidate", "sdpMid", "sdpMLineIndex"}
                and isinstance(candidate, str) and len(candidate) <= 2048
                and candidate.startswith("candidate:") and candidate.isprintable()
                and (mid is None or isinstance(mid, str) and len(mid) <= 32)
                and (index is None or type(index) is int and index in (0, 1, 2))
                and (mid is not None or index is not None))
    if kind != phase or (role, kind) not in (("phone", "offer"), ("desktop", "answer")):
        return False
    sdp = data.get("sdp")
    if set(data) != {"type", "sdp"} or not isinstance(sdp, str) or not sdp.startswith("v=0"):
        return False
    media = [line for line in sdp.splitlines() if line.startswith("m=")]
    video = [line for line in media if line.startswith("m=video ")]
    audio = [line for line in media if line.startswith("m=audio ")]
    control = [line for line in media if line.startswith("m=application ")
               and line.endswith(" UDP/DTLS/SCTP webrtc-datachannel")]
    return (len(video) == 1 and len(control) <= 1 and len(audio) <= 1 and all("UDP/TLS/RTP/SAVPF" in line for line in audio) and len(media) == 1 + len(control) + len(audio)
            and "UDP/TLS/RTP/SAVPF" in video[0] and "a=fingerprint:sha-256 " in sdp)


def create_app(ip, token, secret, ttl=120, duration=3300, database=":memory:"):
    if not token or not secret or not 0 < duration <= 3300:
        raise ValueError("Invalid SmartCast service settings")
    app = web.Application(client_max_size=65536)
    db = sqlite3.connect(database, isolation_level=None)
    db.execute("CREATE TABLE IF NOT EXISTS grants(id INTEGER PRIMARY KEY AUTOINCREMENT, digest TEXT UNIQUE, expires INTEGER, sessions INTEGER DEFAULT 0, bytes INTEGER DEFAULT 0)")
    rooms = {}

    def digest(value):
        return hashlib.sha256(value.encode()).hexdigest()

    def owner(request):
        return hmac.compare_digest(request.headers.get("Authorization","").encode(), ("Bearer "+token).encode())

    async def access(request):
        if request.headers.get("Origin"):
            raise web.HTTPForbidden()
        action = request.match_info["action"]
        if action == "redeem":
            invite = request.headers.get("X-Invite","")
            key = secrets.token_hex(32)
            changed = db.execute("UPDATE grants SET digest=?,expires=0 WHERE digest=? AND expires>?",
                                 (digest(key),digest(invite),int(time.time())))
            if changed.rowcount != 1:
                raise web.HTTPForbidden()
            return web.json_response({"key":key})
        if not owner(request):
            raise web.HTTPForbidden()
        if action == "invite":
            db.execute("DELETE FROM grants WHERE expires>0 AND expires<=?",(int(time.time()),))
            invite = secrets.token_hex(16)
            db.execute("INSERT INTO grants(digest,expires) VALUES(?,?)",(digest(invite),int(time.time())+900))
            return web.json_response({"invite":invite})
        if action == "revoke":
            item = request.query.get("id","")
            if not item.isdecimal() or len(item)>12:
                raise web.HTTPBadRequest()
            db.execute("DELETE FROM grants WHERE id=?",(int(item),))
            for room in list(rooms.values()):
                if room["grant"]==int(item):
                    await room["desktop"].close()
        online = {room["grant"] for room in rooms.values()}
        return web.json_response({"devices":[dict(id=i,pending=bool(e),online=i in online,sessions=n,bytes=b)
            for i,e,n,b in db.execute("SELECT id,expires,sessions,bytes FROM grants WHERE expires=0 OR expires>?",(int(time.time()),))]})

    attempts = {}

    async def health(request):
        return web.json_response({"service": "smartcast", "version": 1, "release": VERSION})

    async def signal(request):
        role = request.match_info["role"]
        if request.headers.get("Origin"):
            raise web.HTTPForbidden()
        now = time.monotonic()
        for addr, (_, until) in list(attempts.items()):
            if until <= now:
                attempts.pop(addr)
        addr = request.remote
        count, until = attempts.get(addr, (0, now + 60))
        if count >= 10 or len(attempts) >= 2048:
            raise web.HTTPTooManyRequests()
        attempts[addr] = count + 1, until
        viewer = request.headers.get("X-SmartCast-Viewer", "")
        if viewer and (len(viewer)!=64 or any(c not in "0123456789abcdef" for c in viewer)):
            raise web.HTTPBadRequest()
        resume = False
        if role == "desktop":
            grant = 0
            if not owner(request):
                auth = request.headers.get("Authorization","")
                row = db.execute("SELECT id FROM grants WHERE digest=? AND expires=0",
                                 (digest(auth.removeprefix("Bearer ")),)).fetchone()
                if not row or not auth.startswith("Bearer "):
                    raise web.HTTPUnauthorized()
                grant = row[0]
            if any(r["grant"]==grant or (viewer and r["viewer"]==viewer) for r in rooms.values()) or (grant and len(rooms)>=2):
                raise web.HTTPConflict()
            code = f"{secrets.randbelow(1000000):06d}"
            while code in rooms:
                code = f"{secrets.randbelow(1000000):06d}"
            room = {"grant":grant, "expires": now + (duration if viewer else ttl), "phase": "waiting",
                    "viewer": viewer, "code_until": now + ttl}
            rooms[code] = room
        else:
            code = request.headers.get("X-Pair-Code", "")
            if viewer:
                code = next((k for k,r in rooms.items() if hmac.compare_digest(r["viewer"], viewer)), "")
                resume = True
            room = rooms.get(code)
            if room and not resume and now >= room["code_until"]:
                raise web.HTTPNotFound()
            if len(code) != 6 or not code.isascii() or not code.isdecimal() or not room or now >= room["expires"] or "phone" in room or "desktop" not in room:
                raise web.HTTPNotFound()
        ws = web.WebSocketResponse(heartbeat=20, max_msg_size=65536, compress=False)
        if not ws.can_prepare(request).ok:
            if role == "desktop":
                rooms.pop(code, None)
            raise web.HTTPBadRequest()
        room[role] = ws
        peer_role = "phone" if role == "desktop" else "desktop"
        try:
            await ws.prepare(request)
            if role == "desktop":
                await ws.send_json({"type": "code", "code": code, "expiresIn": ttl, "standby": bool(viewer)})
            else:
                check = f"{secrets.randbelow(10000):04d}"
                extra = {"challenge": secrets.token_hex(32)} if resume else {}
                await ws.send_json({"type": "pending", "check": check, **extra})
                room["phase"] = "confirm"
                await room["desktop"].send_json({"type": "request", "check": check, **extra})
            budget, reset = 128, time.monotonic() + 1
            while True:
                left = room.get("end", room["expires"]) - time.monotonic()
                if left <= 0:
                    break
                try:
                    msg = await ws.receive(timeout=left)
                except asyncio.TimeoutError:
                    continue
                if msg.type != WSMsgType.TEXT:
                    break
                if time.monotonic() >= reset:
                    budget, reset = 128, time.monotonic() + 1
                budget -= 1
                if budget < 0:
                    break
                if room["grant"]:
                    db.execute("UPDATE grants SET bytes=bytes+? WHERE id=?",(len(msg.data.encode()),room["grant"]))
                data = msg.json()
                if not isinstance(data, dict):
                    break
                peer = room.get(peer_role)
                kind = data.get("type")
                if time.monotonic() >= room.get("end", room["expires"]):
                    break
                # aiohttp 3.11 treats an empty response mapping as false even when connected.
                if peer is None or peer.closed:
                    break
                if kind == "accept" and role == "desktop" and room["phase"] == "confirm":
                    room["end"] = time.monotonic() + duration
                    room["phase"] = "offer"
                    db.execute("UPDATE grants SET sessions=sessions+1 WHERE id=?",(room["grant"],))
                    for client in (ws, peer):
                        await client.send_json({"type": "ready", "iceServers": ice(ip, secret),
                                                "unlimitedDesktop": not room["grant"] and os.getenv("UNLIMITED_DESKTOP") == "1",
                                                "maxVideoKbps": 2000 if room["grant"] else 7500, "maxSeconds": duration})
                elif valid_signal(role, data, room["phase"]):
                    if kind == "offer":
                        room["phase"] = "answer"
                    elif kind == "answer":
                        room["phase"] = "stream"
                    await asyncio.wait_for(peer.send_str(msg.data), timeout=5)
                else:
                    break
        except (asyncio.TimeoutError, ValueError, ConnectionError, RuntimeError, RecursionError):
            pass
        finally:
            if rooms.get(code) is room:
                rooms.pop(code)
            peer = room.get(peer_role)
            if peer is not None and not peer.closed:
                await peer.close()
            await ws.close()
        return ws

    async def shutdown(_):
        clients = [room[k] for room in list(rooms.values())
                   for k in ("desktop", "phone") if k in room]
        await asyncio.gather(*(ws.close(code=1001) for ws in clients), return_exceptions=True)

    async def cleanup(_):
        db.close()

    app.on_cleanup.append(cleanup)
    app.on_shutdown.append(shutdown)
    app.router.add_post("/v1/access/{action:invite|redeem|list|revoke}",access)
    app.router.add_get("/health", health)
    app.router.add_get("/v1/{role:desktop|phone}", signal)
    return app


if __name__ == "__main__":
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version = ssl.TLSVersion.TLSv1_2
    keys = Path(os.environ.get("CREDENTIALS_DIRECTORY", "/run/keys"))
    tls.load_cert_chain(keys / "server.crt", keys / "server.key")
    web.run_app(create_app(os.environ["PUBLIC_IP"], os.environ["DESKTOP_TOKEN"],
                           os.environ["TURN_SECRET"], database=os.path.join(os.environ["STATE_DIRECTORY"],"access.sqlite")), host="0.0.0.0", port=8443,
                ssl_context=tls, access_log=None)
