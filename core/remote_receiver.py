"""Native WebRTC receiver for Aurora Server 0.3.0."""
import asyncio
import json
import threading
import ctypes
import logging
from ipaddress import IPv4Address

import aiohttp
from PySide6.QtGui import QImage
from aiortc import RTCConfiguration, RTCIceServer, RTCPeerConnection, RTCSessionDescription
from aiortc.sdp import candidate_from_sdp
from utils.system_utils import resource_path


def route_name(sender):
    ice = getattr(sender.transport.transport, "_connection", None)
    pair = getattr(ice, "_nominated", {}).get(1)
    if not pair:
        return "路径待确认"
    kinds = {pair.local_candidate.type, pair.remote_candidate.type}
    if "relay" in kinds:
        return "TURN 中继"
    return "P2P 直连" if kinds <= {"host", "srflx"} else "路径待确认"


class RemoteReceiver:
    def __init__(self, token, endpoint=None, *, share=False, remember=False, viewer_pairing=False):
        self.standby = False
        self.viewer_pairing = share and viewer_pairing
        self.viewer = None
        self.keep_viewer = False
        self.remember = remember
        self.video_options = (0, 0, 0)
        self.share = share
        self.desktop = None
        self.audio = None
        from .remote_config import current
        config = endpoint or current()
        self.qr = ""
        self.host = config["host"]
        self.url = f"wss://{IPv4Address(config['host'])}:{config.get('port', 8443)}/v1/desktop"
        self.pin = aiohttp.Fingerprint(bytes.fromhex(config["sha256"]))
        self.token = token
        self.volume_supported = False
        self.channel = None
        self.frame = None
        self.status = "正在连接投屏服务器…"
        self.check = ""
        self.loop = self.task = None
        self.stopped = threading.Event()

    def start(self):
        threading.Thread(target=self._thread_main, daemon=True).start()

    def _thread_main(self):
        # Keep the Windows UDP selector local to this WebRTC worker.
        loop = asyncio.SelectorEventLoop()
        asyncio.set_event_loop(loop)
        keep_awake = False
        try:
            if self.viewer_pairing:
                keep_awake = bool(ctypes.windll.kernel32.SetThreadExecutionState(0x80000001))
            loop.run_until_complete(self.run())
        except asyncio.CancelledError:
            pass
        finally:
            pending = asyncio.all_tasks(loop)
            for task in pending:
                task.cancel()
            loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            loop.run_until_complete(loop.shutdown_asyncgens())
            loop.run_until_complete(loop.shutdown_default_executor())
            loop.close()
            if keep_awake:
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)

    def stop(self):
        self.stopped.set()
        if self.loop and not self.loop.is_closed():
            try:
                self.loop.call_soon_threadsafe(self.task.cancel)
            except RuntimeError:
                pass

    def switch_screen(self):
        if self.desktop and not self.stopped.is_set() and not self.loop.is_closed():
            self.loop.call_soon_threadsafe(self.desktop.switch)

    def approve(self):
        if self.check and self.loop and not self.loop.is_closed():
            self.loop.call_soon_threadsafe(self.confirm.set)

    def send_video_options(self):
        def apply():
            channel = self.channel
            if not self.share and channel and channel.readyState == "open":
                channel.send("phone-video:" + ":".join(map(str, self.video_options)))
        if self.loop and not self.loop.is_closed():
            self.loop.call_soon_threadsafe(apply)

    def send_control(self, payload):
        if self.stopped.is_set() or self.frame is None:
            return
        def send():
            ch = self.channel
            if not self.stopped.is_set() and ch and ch.readyState == "open" and ch.bufferedAmount < 2048:
                ch.send(json.dumps(payload))
        try:
            self.loop.call_soon_threadsafe(send)
        except RuntimeError:
            pass

    async def run(self):
        from .pairing_store import trusted
        delay = 2
        while not self.stopped.is_set():
            self.retry_after = None
            self.fatal = False
            self.resume_id = trusted(self.pin.fingerprint) if self.viewer_pairing else None
            self.standby = self.resuming = self.paired = False
            self.viewer = self.channel = self.desktop = None
            self.keep_viewer = False
            self.status = "正在连接投屏服务器…"
            await self.session()
            if self.stopped.is_set():
                break
            if self.retry_after is not None and self.resume_id:
                wait = max(delay, self.retry_after)
                delay = min(delay * 2, 30)
            elif self.standby or self.paired:
                delay = 2
                wait = 2
            else:
                break
            self.status = f"{wait} 秒后恢复等待，已配对设备无需重新取码。关闭窗口可停止。"
            try:
                await asyncio.sleep(wait)
            except asyncio.CancelledError:
                break
        self.token = ""

    async def session(self):
        self.task = asyncio.current_task()
        self.loop = asyncio.get_running_loop()
        self.confirm = asyncio.Event()
        self.network = ""
        self.stats_task = None
        self.pc = self.video_task = self.approval_task = None
        try:
            if self.stopped.is_set():
                return
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None, connect=10)) as client:
                async with client.ws_connect(self.url, ssl=self.pin, heartbeat=20, receive_timeout=65,
                                             headers={"Authorization": "Bearer " + self.token, **({"X-SmartCast-Viewer": self.resume_id.hex()} if self.resume_id else {})}) as ws:
                    if self.remember:
                        from .pairing_store import save
                        try:
                            save(self.pin.fingerprint, self.token)
                        except OSError:
                            self.remember = False
                    self.remember = False
                    if await self.signal(ws) is False:
                        self.fatal = True
                        return
                    if self.resume_id:
                        self.retry_after = 2
                    self.status = "连接已结束或投屏码已过期，请重新生成。"
        except asyncio.CancelledError:
            pass
        except aiohttp.ServerFingerprintMismatch:
            self.fatal = True
            self.status = "服务器证书指纹不匹配，连接已取消。"
        except aiohttp.WSServerHandshakeError as exc:
            self.fatal = exc.status not in (408,409,429) and not 500 <= exc.status < 600
            if exc.status in (408,409,429) or 500 <= exc.status < 600:
                self.retry_after = 60 if exc.status == 429 else 2
            self.status = {401: "桌面令牌无效，请在远程投屏中忘记令牌后重新输入", 409: "服务器已有会话", 429: "请求过多，请稍后重试"}.get(
                exc.status, "服务器拒绝连接")
        except (aiohttp.ClientError, OSError, asyncio.TimeoutError):
            self.retry_after = 2
            self.status = "无法连接，请检查网络及服务器 TCP 8443 端口。"
        except ValueError:
            self.status = "请确认使用Sìglow 0.6 和服务器 0.3.0。"
        except Exception as exc:
            logging.getLogger("smartcast").exception("Remote session failed")
            self.retry_after = 2
            self.status = f"协商失败（{type(exc).__name__}）"
        finally:
            self.qr = self.check = ""
            if self.approval_task:
                self.approval_task.cancel()
            if self.stats_task:
                self.stats_task.cancel()
                self.network = ""
            if self.video_task:
                self.video_task.cancel()
            if self.audio:
                self.audio.stop()
                self.audio = None
            if self.desktop:
                self.desktop.stop()
            try:
                if self.pc:
                    await asyncio.wait_for(self.pc.close(), 3)
            except asyncio.TimeoutError:
                self.status = "连接清理超时，请重新连接。"
                self.retry_after = 3
                self.standby = self.paired = False
            finally:
                if self.desktop:
                    await self.desktop.release()
            self.frame = None

    async def _confirm(self, ws):
        try:
            await asyncio.wait_for(self.confirm.wait(), 120)
            await ws.send_json({"type": "accept"})
        except (asyncio.TimeoutError, ConnectionError):
            await ws.close()
        finally:
            self.check = ""

    def clear_qr(self, value):
        if self.qr == value:
            self.qr = ""

    async def signal(self, ws):
        async for message in ws:
            if message.type != aiohttp.WSMsgType.TEXT:
                break
            data = message.json()
            kind = data["type"]
            if kind == "code":
                self.code = data["code"]
                self.qr = f"SC1|{self.host}|{self.pin.fingerprint.hex()}|{self.code}|{int(self.share)}"
                self.loop.call_later(120, self.clear_qr, self.qr)
                self.standby = bool(self.resume_id and data.get("standby"))
                if self.standby:
                    self.status = "已配对设备可点「连接我的电脑」免码重连。\n\n其他设备配对码（两分钟内有效）\n" + self.code
                    continue
                action = "接收电脑画面" if self.share else "共享本机画面给电脑"
                self.status = "请在手机Sìglow中输入投屏码\n\n" + data["code"] + "\n\n两分钟内有效 · 点「" + action + "」"
            elif kind == "request":
                self.qr = ""
                if self.viewer_pairing:
                    self.pending_check = data["check"]
                    self.resuming = "challenge" in data
                    if self.resuming:
                        self.code = data["challenge"]
                    await ws.send_json({"type":"accept"})
                    continue
                self.status = "请核对手机上显示的四位数字\n\n" + data["check"] + "\n\n不一致请断开连接"
                self.check = data["check"]
                self.approval_task = asyncio.create_task(self._confirm(ws))
            elif kind == "ready":
                self.status = "等待手机授权共享屏幕…" if not self.share else "正在等待手机接收…"
                video_limit = None if data.get("unlimitedDesktop") is True else max(1, int(data.get("maxVideoKbps", 5000))) * 1000
                servers = [RTCIceServer(**item) for item in data["iceServers"]]
                self.pc = RTCPeerConnection(RTCConfiguration(iceServers=servers))

                @self.pc.on("datachannel")
                def control(channel):
                    if channel.label != "smartcast-control" or self.channel is not None:
                        channel.close()
                        return
                    self.channel = channel

                    @channel.on("message")
                    def supported(message):
                        if self.desktop and not self.stopped.is_set() and not ws.closed:
                            if message == "pointer-v2":
                                self.desktop.separate_cursor = True
                                self.desktop.cursor_channel = channel
                                channel.send("pointer-v2")
                                channel.send("vk:ready")
                            elif isinstance(message,str) and message.startswith("mode:"):
                                if len(message)<=32:
                                    ack = self.desktop.policy.select(message)
                                    if ack:
                                        channel.send(ack)
                            elif isinstance(message, str) and message.startswith("vk:"):
                                from .remote_keyboard import send
                                if not (len(message)<=512 and self.desktop.start_time is not None and self.desktop.keyboard(message[3:])):
                                    channel.send("vk:error")
                            elif isinstance(message, str) and message.startswith("kbd:"):
                                from .remote_keyboard import send
                                ok = (len(message)<=2048 and self.desktop.start_time is not None
                                      and self.desktop.keyboard(message[4:]))
                                channel.send("kbd:ok" if ok else "kbd:error")
                            else:
                                self.desktop.pointer(message)
                        elif message == "media-volume-v1":
                            self.volume_supported = True
                            self.send_video_options()

                    @channel.on("close")
                    def disconnected():
                        if self.desktop and channel is self.channel:
                            self.desktop.release_button()
                        self.frame = None
                        if not ws.closed:
                            asyncio.create_task(ws.close())

                @self.pc.on("track")
                def receive(track):
                    if not self.share and track.kind == "video":
                        self.video_task = asyncio.create_task(self.video(track, ws))

                @self.pc.on("connectionstatechange")
                async def changed():
                    if self.share and self.pc.connectionState == "connected":
                        self.status = "手机正在查看并控制电脑，可切换显示器，关闭窗口即可断开。"
                        if self.viewer and self.keep_viewer:
                            from .pairing_store import trust
                            try:
                                trust(self.pin.fingerprint, self.viewer)
                                self.paired = True
                            except OSError:
                                self.status += "未能保存设备，下次需重新确认。"
                    if self.pc.connectionState == "failed":
                        await ws.close()
            elif kind == "offer":
                if "m=application " not in data["sdp"]:
                    self.status = "需要Sìglow 0.6 才能控制手机。"
                    raise ValueError("Missing control channel")
                if self.viewer_pairing:
                    from . import pairing_store as store
                    pin = self.pin.fingerprint
                    try:
                        data["sdp"], self.viewer = store.verify_viewer(
                            data["sdp"], self.code, self.pending_check, pin)
                    except ValueError:
                        self.status = "设备签名验证失败，请重新配对。"
                        return False
                    if not self.viewer or self.viewer != store.trusted(pin):
                        if self.resuming:
                            self.status = "设备未获授权"
                            return False
                        self.status = "请核对平板上的四位数字\n\n" + self.pending_check
                        self.check = self.pending_check
                        await asyncio.wait_for(self.confirm.wait(), 90)
                        self.check = ""
                self.status = "正在建立视频和控制连接…"
                if self.share:
                    from aiortc import RTCRtpSender
                    video = self.pc.addTransceiver("video", direction="sendonly")
                    codecs = RTCRtpSender.getCapabilities("video").codecs
                    video.setCodecPreferences(sorted(codecs, key=lambda c:c.mimeType!="video/H264"))
                await self.pc.setRemoteDescription(RTCSessionDescription(data["sdp"], "offer"))
                if self.share:
                    from .desktop_video import DesktopVideo
                    trans = self.pc.getTransceivers()
                    if (len([t for t in trans if t.kind=="video"])!=1 or any(t.kind not in ("video","audio") for t in trans) or
                            "a=recvonly" not in data["sdp"].splitlines()):
                        self.status = "请在Sìglow选择「接收电脑画面」后重新配对。"
                        return False
                    self.desktop = DesktopVideo()
                    self.desktop.video_limit = video_limit
                    self.desktop.policy.options = self.video_options
                    sender = self.pc.addTrack(self.desktop)
                    self.stats_task = asyncio.create_task(self.monitor(sender))
                    if any(t.kind=="audio" for t in trans):
                        try:
                            from .desktop_audio import DesktopAudio
                            self.audio = DesktopAudio()
                            self.pc.addTrack(self.audio)
                        except Exception:
                            self.status += "（电脑声音采集不可用）"

                elif "a=recvonly" in data["sdp"].splitlines():
                    self.status = "请关闭此窗口，电脑选择「电脑 → 手机」，平板点「接收电脑画面」。"
                    return False
                await self.pc.setLocalDescription(await self.pc.createAnswer())
                if self.share:
                    # aiortc 1.x creates its encoder lazily. Only replace the H264 path.
                    codecs = getattr(next(t for t in trans if t.kind=="video"), "_codecs", [])
                    if codecs and codecs[0].mimeType.lower()=="video/h264" and hasattr(sender, "_RTCRtpSender__encoder"):
                        from .desktop_video import DesktopEncoder
                        sender._RTCRtpSender__encoder = self.desktop.encoder = DesktopEncoder(video_limit)
                await ws.send_json({"type":"answer", "sdp":self.pc.localDescription.sdp})
            elif kind == "candidate":
                candidate = candidate_from_sdp(data["candidate"].removeprefix("candidate:"))
                candidate.sdpMid = data.get("sdpMid")
                candidate.sdpMLineIndex = data.get("sdpMLineIndex")
                await self.pc.addIceCandidate(candidate)

    async def monitor(self, sender):
        previous = None
        loop = asyncio.get_running_loop()
        while True:
            await asyncio.sleep(1)
            try:
                stats = (await sender.getStats()).values()
                now = loop.time()
                tx = next((s for s in stats if s.type == "outbound-rtp"), None)
                rx = next((s for s in stats if s.type == "remote-inbound-rtp"), None)
                if tx is None:
                    continue
                rate = "—"
                if previous and tx.bytesSent >= previous[1]:
                    rate = f"{(tx.bytesSent-previous[1])*8/(now-previous[0])/1e6:.2f} Mbps"
                previous = now, tx.bytesSent
                rtt = f"{rx.roundTripTime*1000:.0f} ms" if rx and rx.roundTripTime is not None else "—"
                loss = f"{rx.fractionLost*100:.1f}%" if rx else "—"
                self.network = (f"{route_name(sender)}   ·   视频发送 {rate}\n"
                                f"往返延迟 {rtt}   ·   丢包 {loss}")
            except (AttributeError, TypeError, ValueError, RuntimeError):
                self.network = "暂时无法读取网络统计"

    async def video(self, track, ws):
        try:
            while True:
                frame = await track.recv()
                # Avoid converting stale decoded frames after a CPU stall.
                queue = getattr(track, "_queue", None)
                while queue is not None and not queue.empty():
                    frame = await track.recv()
                im = frame.reformat(format="rgb24")
                if not self.channel or self.channel.readyState != "open":
                    continue
                plane = im.planes[0]
                self.frame = QImage(bytes(plane), im.width, im.height, plane.line_size, QImage.Format_RGB888)
        except Exception:
            await ws.close()
