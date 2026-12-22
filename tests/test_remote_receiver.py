import asyncio
import datetime as dt
import hashlib
import ssl
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import aiohttp
from aiohttp.test_utils import TestServer
from aiortc import RTCConfiguration, RTCPeerConnection, RTCSessionDescription, VideoStreamTrack
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from core.remote_receiver import RemoteReceiver
from server.SmartCastServer.server import create_app


class RemoteTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "localhost")])
        now = dt.datetime.now(dt.timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                .public_key(key.public_key()).serial_number(1).not_valid_before(now)
                .not_valid_after(now + dt.timedelta(hours=1)).sign(key, hashes.SHA256()))
        self.pin = cert.fingerprint(hashes.SHA256())
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        with tempfile.TemporaryDirectory() as folder:
            pem = Path(folder)/"test.pem"
            pem.write_bytes(key.private_bytes(serialization.Encoding.PEM,
                            serialization.PrivateFormat.PKCS8,serialization.NoEncryption())
                            + cert.public_bytes(serialization.Encoding.PEM))
            ctx.load_cert_chain(pem)
        self.app = TestServer(create_app("127.0.0.1","test","demo"))
        await self.app.start_server(ssl=ctx)
        self.config = dict(host="127.0.0.1",port=self.app.port,sha256=self.pin.hex())

    async def asyncTearDown(self):
        await self.app.close()

    async def test_wrong_pin(self):
        receiver = RemoteReceiver("test", dict(self.config,sha256="00"*32))
        await receiver.run()
        self.assertIn("指纹",receiver.status)

    async def wait_for(self, fn):
        async with asyncio.timeout(12):
            while not fn():
                await asyncio.sleep(.03)

    async def test_video(self):
        desktop = RemoteReceiver("test", self.config)
        phone = RTCPeerConnection(RTCConfiguration(iceServers=[]))
        phone.addTrack(VideoStreamTrack())
        channel = phone.createDataChannel("smartcast-control",maxPacketLifeTime=500)
        inputs = []
        channel.on("message", inputs.append)
        try:
            with patch("server.SmartCastServer.server.ice",return_value=[]):
                desktop.start()
                await self.wait_for(lambda: "投屏码" in desktop.status)
                code = desktop.status.splitlines()[2]
                async with aiohttp.ClientSession() as client:
                    async with client.ws_connect(desktop.url.replace("desktop","phone"),
                         headers={"X-Pair-Code":code},ssl=aiohttp.Fingerprint(self.pin)) as ws:
                        pending = await ws.receive_json(timeout=3)
                        await self.wait_for(lambda:desktop.check)
                        self.assertEqual(pending["check"],desktop.check)
                        desktop.approve()
                        self.assertEqual((await ws.receive_json(timeout=3))["type"],"ready")
                        await phone.setLocalDescription(await phone.createOffer())
                        await ws.send_json(dict(type="offer",sdp=phone.localDescription.sdp))
                        await phone.setRemoteDescription(RTCSessionDescription(**await ws.receive_json(timeout=5)))
                        await self.wait_for(lambda:desktop.frame is not None)
                        self.assertEqual(desktop.frame.width(),640)
                        self.assertEqual(desktop.frame.height(),480)
                        import json
                        desktop.send_control({"action":"home"})
                        await self.wait_for(lambda:inputs)
                        self.assertEqual(json.loads(inputs[0]), {"action":"home"})
        finally:
            desktop.stop()
            await phone.close()
            await self.wait_for(lambda:desktop.loop.is_closed())

    async def test_desktop(self):
        desktop = RemoteReceiver("test", self.config, share=True)
        phone = RTCPeerConnection(RTCConfiguration(iceServers=[]))
        phone.addTransceiver("video",direction="recvonly")
        channel = phone.createDataChannel("smartcast-control",maxPacketLifeTime=500)
        inputs = []
        channel.on("message", inputs.append)
        try:
            with patch("server.SmartCastServer.server.ice",return_value=[]), patch("core.desktop_video.DesktopVideo") as video:
                video.return_value = VideoStreamTrack()
                from unittest.mock import Mock,AsyncMock
                video.return_value.policy=Mock()
                video.return_value.pointer=Mock()
                video.return_value.release_button=Mock()
                video.return_value.release=AsyncMock()
                desktop.start()
                await self.wait_for(lambda: "投屏码" in desktop.status)
                code = desktop.status.splitlines()[2]
                async with aiohttp.ClientSession() as client:
                    async with client.ws_connect(desktop.url.replace("desktop","phone"),
                         headers={"X-Pair-Code":code},ssl=aiohttp.Fingerprint(self.pin)) as ws:
                        pending = await ws.receive_json(timeout=3)
                        await self.wait_for(lambda:desktop.check)
                        self.assertEqual(pending["check"],desktop.check)
                        desktop.approve()
                        self.assertEqual((await ws.receive_json(timeout=3))["type"],"ready")
                        await phone.setLocalDescription(await phone.createOffer())
                        await ws.send_json(dict(type="offer",sdp=phone.localDescription.sdp))
                        await phone.setRemoteDescription(RTCSessionDescription(**await ws.receive_json(timeout=5)))
                        track = phone.getReceivers()[0].track
                        frame = await asyncio.wait_for(track.recv(),5)
                        self.assertEqual(frame.width,640)
                        await self.wait_for(lambda: channel.readyState=="open")
                        channel.send("pointer-test")
                        await self.wait_for(lambda: video.return_value.pointer.called)
                        self.assertIsNone(desktop.frame)
        finally:
            desktop.stop()
            await phone.close()
            await self.wait_for(lambda:desktop.loop.is_closed())

    async def test_desktop_audio(self):
        desktop = RemoteReceiver("test", self.config, share=True)
        phone = RTCPeerConnection(RTCConfiguration(iceServers=[]))
        phone.addTransceiver("audio",direction="recvonly")
        phone.addTransceiver("video",direction="recvonly")
        channel = phone.createDataChannel("smartcast-control",maxPacketLifeTime=500)
        inputs = []
        channel.on("message", inputs.append)
        try:
            with patch("server.SmartCastServer.server.ice",return_value=[]), patch("core.desktop_video.DesktopVideo") as video:
                video.return_value = VideoStreamTrack()
                from unittest.mock import Mock,AsyncMock
                video.return_value.policy=Mock()
                video.return_value.pointer=Mock()
                video.return_value.release_button=Mock()
                video.return_value.release=AsyncMock()
                desktop.start()
                await self.wait_for(lambda: "投屏码" in desktop.status)
                code = desktop.status.splitlines()[2]
                async with aiohttp.ClientSession() as client:
                    async with client.ws_connect(desktop.url.replace("desktop","phone"),
                         headers={"X-Pair-Code":code},ssl=aiohttp.Fingerprint(self.pin)) as ws:
                        pending = await ws.receive_json(timeout=3)
                        await self.wait_for(lambda:desktop.check)
                        self.assertEqual(pending["check"],desktop.check)
                        desktop.approve()
                        self.assertEqual((await ws.receive_json(timeout=3))["type"],"ready")
                        await phone.setLocalDescription(await phone.createOffer())
                        await ws.send_json(dict(type="offer",sdp=phone.localDescription.sdp))
                        await phone.setRemoteDescription(RTCSessionDescription(**await ws.receive_json(timeout=5)))
                        track = next(r.track for r in phone.getReceivers() if r.track.kind=="video")
                        frame = await asyncio.wait_for(track.recv(),5)
                        self.assertEqual(frame.width,640)
                        audio = next(r.track for r in phone.getReceivers() if r.track.kind=="audio")
                        sound = await asyncio.wait_for(audio.recv(),5)
                        self.assertEqual(sound.sample_rate,48000)
                        await self.wait_for(lambda: channel.readyState=="open")
                        channel.send("pointer-test")
                        await self.wait_for(lambda: video.return_value.pointer.called)
                        self.assertIsNone(desktop.frame)
        finally:
            desktop.stop()
            await phone.close()
            await self.wait_for(lambda:desktop.loop.is_closed())

    async def test_wrong_direction(self):
        desktop = RemoteReceiver("test", self.config, share=True)
        phone = RTCPeerConnection(RTCConfiguration(iceServers=[]))
        phone.addTrack(VideoStreamTrack())
        channel = phone.createDataChannel("smartcast-control",maxPacketLifeTime=500)
        inputs = []
        channel.on("message", inputs.append)
        try:
            with patch("server.SmartCastServer.server.ice",return_value=[]), patch("core.desktop_video.DesktopVideo") as video:
                video.return_value = VideoStreamTrack()
                from unittest.mock import Mock,AsyncMock
                video.return_value.policy=Mock()
                video.return_value.pointer=Mock()
                video.return_value.release_button=Mock()
                video.return_value.release=AsyncMock()
                desktop.start()
                await self.wait_for(lambda: "投屏码" in desktop.status)
                code = desktop.status.splitlines()[2]
                async with aiohttp.ClientSession() as client:
                    async with client.ws_connect(desktop.url.replace("desktop","phone"),
                         headers={"X-Pair-Code":code},ssl=aiohttp.Fingerprint(self.pin)) as ws:
                        pending = await ws.receive_json(timeout=3)
                        await self.wait_for(lambda:desktop.check)
                        self.assertEqual(pending["check"],desktop.check)
                        desktop.approve()
                        self.assertEqual((await ws.receive_json(timeout=3))["type"],"ready")
                        await phone.setLocalDescription(await phone.createOffer())
                        await ws.send_json(dict(type="offer",sdp=phone.localDescription.sdp))
                        await self.wait_for(lambda: "接收电脑画面" in desktop.status)
                        video.assert_not_called()
        finally:
            desktop.stop()
            await phone.close()
            await self.wait_for(lambda:desktop.loop.is_closed())

    async def test_pair_once(self):
        from core import pairing_store
        import os
        key = ec.generate_private_key(ec.SECP256R1())
        with tempfile.TemporaryDirectory() as path, patch.dict(os.environ, LOCALAPPDATA=path):
            await self.viewer_session(key, False)
            await self.viewer_session(key, True)
            pairing_store.viewer_path(self.pin).unlink()
            await self.viewer_session(key, False)

    async def viewer_session(self, key, remembered):
        import base64
        def encode(data):
            return base64.b64encode(data).decode()

        desktop = RemoteReceiver("test", self.config, share=True, viewer_pairing=True)
        phone = RTCPeerConnection(RTCConfiguration(iceServers=[]))
        phone.addTransceiver("video",direction="recvonly")
        channel = phone.createDataChannel("smartcast-control",maxPacketLifeTime=500)
        inputs = []
        channel.on("message", inputs.append)
        try:
            with patch("server.SmartCastServer.server.ice",return_value=[]), patch("core.desktop_video.DesktopVideo") as video:
                video.return_value = VideoStreamTrack()
                from unittest.mock import Mock,AsyncMock
                video.return_value.policy=Mock()
                video.return_value.pointer=Mock()
                video.return_value.release_button=Mock()
                video.return_value.release=AsyncMock()
                desktop.start()
                await self.wait_for(lambda: "投屏码" in desktop.status or desktop.standby)
                code = desktop.status.splitlines()[2]
                async with aiohttp.ClientSession() as client:
                    async with client.ws_connect(desktop.url.replace("desktop","phone"),
                         headers=({"X-SmartCast-Viewer":desktop.resume_id.hex()} if remembered else {"X-Pair-Code":code}),ssl=aiohttp.Fingerprint(self.pin)) as ws:
                        pending = await ws.receive_json(timeout=3)
                        self.assertEqual((await ws.receive_json(timeout=3))["type"],"ready")
                        await phone.setLocalDescription(await phone.createOffer())
                        body = phone.localDescription.sdp
                        if remembered:
                            code = pending["challenge"]
                        payload = f"SmartCast-view-v1|{code}|{pending['check']}|{body}".encode()
                        pub = key.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
                        sig = key.sign(payload,ec.ECDSA(hashes.SHA256()))
                        sdp = body + f"a=x-smartcast-view:{encode(pub)}.{encode(sig)}\r\n"
                        await ws.send_json(dict(type="offer",sdp=sdp))
                        if not remembered:
                            await self.wait_for(lambda:desktop.check)
                            video.assert_not_called()
                            desktop.keep_viewer = True
                            desktop.approve()
                        await phone.setRemoteDescription(RTCSessionDescription(**await ws.receive_json(timeout=5)))
                        track = phone.getReceivers()[0].track
                        frame = await asyncio.wait_for(track.recv(),5)
                        self.assertEqual(frame.width,640)
                        await self.wait_for(lambda: channel.readyState=="open")
                        channel.send("pointer-test")
                        await self.wait_for(lambda: video.return_value.pointer.called)
                        self.assertIsNone(desktop.frame)
        finally:
            desktop.stop()
            await phone.close()
            await self.wait_for(lambda:desktop.loop.is_closed())


    async def test_standby_retries_only_trusted(self):
        from unittest.mock import AsyncMock
        for trusted, expected in [(b"x"*32, 2), (None, 1)]:
            receiver = RemoteReceiver("test", self.config, share=True, viewer_pairing=True)
            attempts = []
            async def attempt():
                attempts.append(True)
                if len(attempts)==1:
                    receiver.retry_after = 2
            with patch("core.pairing_store.trusted",return_value=trusted), patch.object(receiver,"session",attempt), patch("asyncio.sleep",new_callable=AsyncMock):
                await receiver.run()
            self.assertEqual(len(attempts),expected)


def test_video_route():
    from core.remote_receiver import route_name
    from unittest.mock import Mock
    sender = Mock()
    pair = Mock()
    sender.transport.transport._connection._nominated = {1:pair}
    pair.local_candidate.type = "srflx"
    pair.remote_candidate.type = "host"
    assert route_name(sender) == "P2P 直连"
    pair.remote_candidate.type = "relay"
    assert route_name(sender) == "TURN 中继"
    sender.transport.transport._connection._nominated = {}
    assert route_name(sender) == "路径待确认"


def test_remembered_wait_recovers_after_cleanup_timeout():
    from unittest.mock import AsyncMock, patch
    async def run():
        receiver = RemoteReceiver("test", {"host":"127.0.0.1","sha256":"ab"*32}, share=True,viewer_pairing=True)
        calls = 0
        async def session():
            nonlocal calls
            calls += 1
            receiver.standby = receiver.paired = False
            if calls == 1:
                receiver.retry_after = 3
            else:
                receiver.stopped.set()
        receiver.session = session
        with patch("core.pairing_store.trusted", return_value=b"x"*32), patch("core.remote_receiver.asyncio.sleep", new_callable=AsyncMock) as sleep:
            await receiver.run()
            sleep.assert_awaited_once_with(3)
        assert calls == 2
    asyncio.run(run())
