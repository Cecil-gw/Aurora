import asyncio
import unittest
from unittest.mock import patch
import tempfile
from pathlib import Path
from aiohttp import WSServerHandshakeError
from aiohttp.test_utils import TestClient, TestServer
if __package__:
    from .server import create_app
else:
    from server import create_app


class Tests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = TestClient(TestServer(create_app("127.0.0.1", "test", "secret", ttl=2)))
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()

    async def desktop(self):
        ws = await self.client.ws_connect("/v1/desktop", headers={"Authorization": "Bearer test"})
        code = (await ws.receive_json())["code"]
        self.assertEqual(len(code), 6)
        return ws, code

    async def phone(self, code):
        return await self.client.ws_connect("/v1/phone", headers={"X-Pair-Code": code})

    async def test_reconnect(self):
        headers = {"X-SmartCast-Viewer":"d"*64}
        desktop = await self.client.ws_connect("/v1/desktop",headers={**headers,"Authorization":"Bearer test"})
        info = await desktop.receive_json()
        self.assertTrue(info["standby"])
        with self.assertRaises(WSServerHandshakeError):
            await self.client.ws_connect("/v1/phone",headers={"X-SmartCast-Viewer":"a"*64})
        await asyncio.sleep(2.1)
        with self.assertRaises(WSServerHandshakeError):
            await self.phone(info["code"])
        phone = await self.client.ws_connect("/v1/phone",headers=headers)
        pending = await phone.receive_json()
        self.assertEqual(len(pending["challenge"]),64)
        self.assertEqual((await desktop.receive_json())["challenge"],pending["challenge"])
        await phone.close()
        await desktop.close()

    async def test_grant_survives_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            def client():
                return TestClient(TestServer(create_app(
                    "127.0.0.1", "test", "secret", database=str(Path(tmp) / "access.sqlite"))))

            async with client() as first:
                invite = await (await first.post("/v1/access/invite", headers={
                    "Authorization": "Bearer test"})).json()
                grant = await (await first.post("/v1/access/redeem", headers={
                    "X-Invite": invite["invite"]})).json()
            async with client() as second:
                async with second.ws_connect("/v1/desktop", headers={
                        "Authorization": "Bearer " + grant["key"]}) as ws:
                    self.assertIn("code", await ws.receive_json())

    async def test_invite(self):
        owner = {"Authorization":"Bearer test"}
        url = "/v1/access/"
        self.assertEqual((await self.client.post(url+"invite")).status,403)
        issue = await (await self.client.post(url+"invite",headers=owner)).json()
        h = {"X-Invite":issue["invite"]}
        grant = await (await self.client.post(url+"redeem",headers=h)).json()
        self.assertEqual((await self.client.post(url+"redeem",headers=h)).status,403)
        guest = {"Authorization":"Bearer "+grant["key"]}
        self.assertEqual((await self.client.post(url+"list",headers=guest)).status,403)
        desk = await self.client.ws_connect("/v1/desktop",headers=guest)
        await desk.receive_json()
        devices = await (await self.client.post(url+"list",headers=owner)).json()
        self.assertTrue(devices["devices"][0]["online"])
        await self.client.post(url+"revoke?id=1",headers=owner)
        await desk.receive(timeout=3)
        with self.assertRaises(WSServerHandshakeError):
            await self.client.ws_connect("/v1/desktop",headers=guest)

    @patch.dict("os.environ", UNLIMITED_DESKTOP="1")
    async def test_session(self):
        desktop, code = await self.desktop()
        phone = await self.phone(code)
        pending = await phone.receive_json()
        request = await desktop.receive_json()
        self.assertEqual(request["type"], "request")
        self.assertEqual(pending, {"type":"pending", "check":request["check"]})
        with self.assertRaises(WSServerHandshakeError):
            await self.phone(code)
        await desktop.send_json({"type":"accept"})
        for ws in (desktop, phone):
            ready = await ws.receive_json()
            self.assertTrue(ready["unlimitedDesktop"])
            self.assertTrue(ready["iceServers"][1]["credential"])
        await asyncio.sleep(2.1)
        for src, dst, kind in [(phone,desktop,"offer"),(desktop,phone,"answer"),(phone,desktop,"candidate")]:
            data = {"type":kind, "sdp":"v=0\r\nm=video 9 UDP/TLS/RTP/SAVPF 96\r\na=fingerprint:sha-256 AB:CD\r\n"}
            if kind == "candidate":
                data = {"type":kind,"candidate":"candidate:1 1 udp 1 127.0.0.1 5000 typ host","sdpMLineIndex":0}
            await src.send_json(data)
            self.assertEqual((await dst.receive_json(timeout=2))["type"],kind)
        await phone.close()
        await desktop.receive(timeout=2)
        self.assertTrue(desktop.closed)

    async def test_early_offer_closes_both(self):
        desk, code = await self.desktop()
        phone = await self.phone(code)
        await desk.receive_json()
        await phone.receive_json()
        await phone.send_json({"type":"offer"})
        await desk.receive(timeout=2)
        self.assertTrue(desk.closed)
        await phone.receive(timeout=2)
        self.assertTrue(phone.closed)

    async def test_invalid_answer(self):
        desk, code = await self.desktop()
        phone = await self.phone(code)
        await desk.receive_json()
        await phone.receive_json()
        await desk.send_json({"type":"accept"})
        await desk.receive_json()
        await phone.receive_json()
        await desk.send_json({"type":"answer","sdp":"bad"})
        await phone.receive(timeout=2)
        self.assertTrue(phone.closed)

    async def test_rate_limit(self):
        for i in range(11):
            with self.assertRaises(WSServerHandshakeError) as err:
                await self.phone("000000")
            self.assertEqual(err.exception.status, 429 if i == 10 else 404)

    async def test_expiry(self):
        desktop, code = await self.desktop()
        await desktop.receive(timeout=4)
        self.assertTrue(desktop.closed)
        with self.assertRaises(WSServerHandshakeError):
            await self.phone(code)

    async def test_auth(self):
        with self.assertRaises(WSServerHandshakeError):
            await self.client.ws_connect("/v1/desktop")
        with self.assertRaises(WSServerHandshakeError):
            await self.phone("invalid")
        self.assertEqual((await self.client.get("/health")).status,200)

    async def test_reject(self):
        desktop, code = await self.desktop()
        phone = await self.phone(code)
        await desktop.receive_json()
        await phone.receive_json()
        await desktop.send_json({"type":"reject"})
        await phone.receive(timeout=3)
        self.assertTrue(phone.closed)


if __name__ == "__main__":
    unittest.main()
