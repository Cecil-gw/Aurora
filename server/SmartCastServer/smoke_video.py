"""Run two native WebRTC peers against an isolated signaling service."""
import asyncio
from aiohttp.test_utils import TestClient, TestServer
from aiortc import RTCConfiguration, RTCPeerConnection, RTCSessionDescription, VideoStreamTrack
from server import create_app


async def run():
    config = RTCConfiguration(iceServers=[])
    tx, rx = RTCPeerConnection(config), RTCPeerConnection(config)
    tx.addTrack(VideoStreamTrack())
    track = asyncio.get_running_loop().create_future()
    rx.on("track", lambda t: track.set_result(t))
    try:
        async with TestClient(TestServer(create_app("127.0.0.1", "demo", "test"))) as api:
            desktop = await api.ws_connect("/v1/desktop", headers={"Authorization": "Bearer demo"})
            code = (await desktop.receive_json())["code"]
            phone = await api.ws_connect("/v1/phone", headers={"X-Pair-Code": code})
            assert (await phone.receive_json())["check"] == (await desktop.receive_json())["check"]
            await desktop.send_json({"type": "accept"})
            for client in (desktop, phone):
                assert (await client.receive_json())["type"] == "ready"
            for src, dst, sender, receiver in [(tx, rx, phone, desktop), (rx, tx, desktop, phone)]:
                await src.setLocalDescription(await (src.createOffer() if src is tx else src.createAnswer()))
                await sender.send_json({"type": src.localDescription.type, "sdp": src.localDescription.sdp})
                await dst.setRemoteDescription(RTCSessionDescription(**await receiver.receive_json()))
            video = await track
            for _ in range(10):
                frame = await video.recv()
                assert (frame.width, frame.height) == (640, 480)
            print("Received 10 decoded WebRTC frames, 640x480:", tx.connectionState, rx.connectionState)
            await phone.close()
            await desktop.receive()
    finally:
        await asyncio.gather(tx.close(), rx.close())


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(run(), 25))
