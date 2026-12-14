"""SmartCast private WebRTC signaling. One process, no persistent session data."""
import asyncio
import base64
import hashlib
import hmac
import os
import secrets
import ssl
import time

from aiohttp import web, WSMsgType


def ice(ip, secret):
    user = f"{int(time.time()) + 3600}:{secrets.token_hex(8)}"
    mac = hmac.new(secret.encode(), user.encode(), hashlib.sha1).digest()
    return [{"urls": [f"stun:{ip}:3478"]},
            {"urls": [f"turn:{ip}:3478?transport=udp", f"turn:{ip}:3478?transport=tcp"],
             "username": user, "credential": base64.b64encode(mac).decode()}]


def create_app(ip, token, secret, ttl=120):
    app = web.Application(client_max_size=65536)
    rooms = {}
    attempts = {}

    async def health(request):
        return web.json_response({"service": "smartcast", "version": 1})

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
        if role == "desktop":
            if not hmac.compare_digest(request.headers.get("Authorization", "").encode(),
                                       ("Bearer " + token).encode()):
                raise web.HTTPUnauthorized()
            if rooms:
                raise web.HTTPConflict()
            code = f"{secrets.randbelow(1000000):06d}"
            room = {"expires": now + ttl, "ready": False}
            rooms[code] = room
        else:
            code = request.headers.get("X-Pair-Code", "")
            room = rooms.get(code)
            if not room or now >= room["expires"] or "phone" in room or "desktop" not in room:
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
                await ws.send_json({"type": "code", "code": code, "expiresIn": ttl})
            else:
                await room["desktop"].send_json({"type": "request"})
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
                data = msg.json()
                if not isinstance(data, dict):
                    break
                peer = room.get(peer_role)
                kind = data.get("type")
                if kind == "accept" and role == "desktop" and peer and not room["ready"]:
                    room["end"] = time.monotonic() + 3300
                    room["ready"] = True
                    for client in (ws, peer):
                        await client.send_json({"type": "ready", "iceServers": ice(ip, secret),
                                                "maxVideoKbps": 5000, "maxSeconds": 3300})
                elif room["ready"] and kind in ("offer", "answer", "candidate"):
                    if kind == "offer" and role != "phone" or kind == "answer" and role != "desktop":
                        break
                    await peer.send_str(msg.data)
                else:
                    break
        except (asyncio.TimeoutError, ValueError, ConnectionError, RuntimeError, RecursionError):
            pass
        finally:
            if rooms.get(code) is room:
                rooms.pop(code)
            peer = room.get(peer_role)
            if peer:
                await peer.close()
            await ws.close()
        return ws

    app.router.add_get("/health", health)
    app.router.add_get("/v1/{role:desktop|phone}", signal)
    return app


if __name__ == "__main__":
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version = ssl.TLSVersion.TLSv1_2
    tls.load_cert_chain("/run/keys/server.crt", "/run/keys/server.key")
    web.run_app(create_app(os.environ["PUBLIC_IP"], os.environ["DESKTOP_TOKEN"],
                           os.environ["TURN_SECRET"]), host="0.0.0.0", port=8443,
                ssl_context=tls, access_log=None)
