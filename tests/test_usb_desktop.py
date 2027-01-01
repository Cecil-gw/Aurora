import asyncio
import json
from fractions import Fraction
from unittest.mock import AsyncMock, Mock, patch
import av
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from core.usb_desktop import UsbDesktop


def test_usb_codec_annex_b_decodes():
    from core.desktop_video import DesktopEncoder
    encoder=DesktopEncoder(12000000)
    decoder=av.CodecContext.create("h264","r")
    decoded=[]
    for i in range(5):
        frame=av.VideoFrame(320,240,"yuv420p")
        frame.pts=i*3000
        frame.time_base=Fraction(1,90000)
        data=b"".join(b"\x00\x00\x00\x01"+n for n in encoder._encode_frame(frame,i==0))
        for packet in decoder.parse(data):
            decoded.extend(decoder.decode(packet))
    assert decoded and decoded[0].width==320


def test_usb_handshake_control_and_cleanup():
    async def run():
        receiver=UsbDesktop("usb-test")
        app=web.Application()
        app.router.add_get("/usb",receiver.connect)
        desktop=Mock()
        desktop.release=__import__("unittest.mock",fromlist=["AsyncMock"]).AsyncMock()
        async def idle(ws):
            await asyncio.Future()
        receiver.video=receiver.sound=idle
        async with TestClient(TestServer(app)) as client:
            assert (await client.get("/usb?token=wrong")).status==403
            with patch("core.desktop_video.DesktopVideo",return_value=desktop):
                ws=await client.ws_connect("/usb?token="+receiver.token)
                await ws.send_str("accept")
                await ws.send_str("options:[30,1280,4]")
                await ws.send_str(json.dumps({"action":"click","x":.5,"y":.5}))
                await asyncio.sleep(.05)
                assert receiver.video_options==(30,1280,4)
                desktop.pointer.assert_called_once()
                assert (await client.get("/usb?token="+receiver.token)).status==403
                await ws.close()
                for _ in range(100):
                    if receiver.stopped.is_set():break
                    await asyncio.sleep(.02)
                desktop.release.assert_awaited_once()
                assert not receiver.stopped.is_set()
                assert receiver.ws is None
                ws2=await client.ws_connect("/usb?token="+receiver.token)
                await ws2.send_str("accept")
                await asyncio.sleep(.05)
                await ws2.close()
    asyncio.run(run())


def test_usb_cursor_outside_shared_screen_is_hidden():
    async def run():
        receiver = UsbDesktop("usb-test")
        desktop = Mock()
        desktop.recv = AsyncMock(return_value=av.VideoFrame(320, 240, "yuv420p"))
        desktop.encoder._encode_frame.return_value = [b"\x65"]
        desktop.screens = [(0, 0, 320, 240)]
        desktop.index = 0
        receiver.desktop = desktop

        def outside(point):
            point._obj.x = 400
            point._obj.y = 40
            return True

        desktop.user.GetCursorPos.side_effect = outside

        class Socket:
            closed = False
            messages = []

            async def send_json(self, message):
                self.messages.append(message)

            async def send_bytes(self, data):
                self.closed = True

        socket = Socket()
        await receiver.video(socket)
        assert socket.messages[-1] == {"type": "cursor", "x": -1, "y": -1}

    asyncio.run(run())
