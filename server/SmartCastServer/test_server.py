import asyncio
import unittest
from aiohttp import WSServerHandshakeError
from aiohttp.test_utils import TestClient, TestServer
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

    async def test_session(self):
        desktop, code = await self.desktop()
        phone = await self.phone(code)
        self.assertEqual((await desktop.receive_json())["type"], "request")
        with self.assertRaises(WSServerHandshakeError):
            await self.phone(code)
        await desktop.send_json({"type":"accept"})
        for ws in (desktop, phone):
            self.assertTrue((await ws.receive_json())["iceServers"][1]["credential"])
        await asyncio.sleep(2.1)
        for src, dst, kind in [(phone,desktop,"offer"),(desktop,phone,"answer"),(phone,desktop,"candidate")]:
            await src.send_json({"type":kind})
            self.assertEqual((await dst.receive_json(timeout=2))["type"],kind)
        await phone.close()
        await desktop.receive(timeout=2)
        self.assertTrue(desktop.closed)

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
        await desktop.send_json({"type":"reject"})
        await phone.receive(timeout=3)
        self.assertTrue(phone.closed)


if __name__ == "__main__":
    unittest.main()
