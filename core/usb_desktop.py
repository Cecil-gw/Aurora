"""USB desktop transport over an authenticated loopback WebSocket and adb reverse."""
import asyncio
import json
import secrets
import threading
import time
from fractions import Fraction

from aiohttp import web, WSMsgType
from utils.system_utils import resource_path, run_command


class UsbDesktop:
    share = True
    frame = None
    check = ""
    qr = ""
    viewer = None
    network = ""
    volume_supported = False

    def __init__(self, serial):
        self.serial = serial
        self.desktop = None
        self.video_options = (0, 0, 0)
        self.status = "正在准备 USB 桌面连接…"
        self.stopped = threading.Event()
        self.loop = None
        self.task = None
        self.port = None
        self.audio = None
        self.token = secrets.token_hex(32)
        self.ws = None
        self.keyframe = False
        self.adb = str(resource_path("resources/adb/adb.exe"))

    def start(self):
        threading.Thread(target=self.worker, daemon=True).start()

    def command(self, *args):
        code, output, error = run_command([self.adb, "-s", self.serial, *args], 30)
        if code:
            raise RuntimeError(error.strip() or output.strip() or "ADB 命令失败")
        return output

    def worker(self):
        import ctypes
        awake = ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
        try:
            asyncio.run(self.run())
        except asyncio.CancelledError:
            pass
        except Exception as error:
            self.status = "USB 连接失败：" + str(error)[:180]
        finally:
            if self.port:
                self.command_quiet("reverse", "--remove", "tcp:"+str(self.port))
            if awake:
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)

    def command_quiet(self, *args):
        try:
            self.command(*args)
        except Exception:
            pass

    def stop(self):
        self.stopped.set()
        if self.loop and not self.loop.is_closed() and self.task:
            self.loop.call_soon_threadsafe(self.task.cancel)

    def switch_screen(self):
        if self.desktop:
            self.loop.call_soon_threadsafe(self.desktop.switch)

    def approve(self):
        pass

    def send_control(self, payload):
        pass

    async def run(self):
        self.loop = asyncio.get_running_loop()
        self.task = asyncio.current_task()
        app = web.Application(client_max_size=4096)
        app.router.add_get("/usb", self.connect)
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]
        try:
            installed = await asyncio.to_thread(self.command, "shell", "pm", "path", "local.aircast.duplex")
            if not installed.startswith("package:"):
                raise RuntimeError("请先在手机安装新版 Sìglow")
            await asyncio.to_thread(self.command, "reverse", "tcp:"+str(self.port), "tcp:"+str(self.port))
            output = await asyncio.to_thread(self.command, "shell", "am", "start", "-W", "-n",
                "local.aircast.duplex/local.aircast.UsbDesktop",
                "--ei", "port", str(self.port), "--es", "token", self.token)
            if "Error" in output:
                raise RuntimeError("请更新手机 Sìglow 后重试")
            self.status = "请在手机 Sìglow 确认接收并控制这台电脑"
            while not self.stopped.is_set():
                await asyncio.sleep(.5)
        finally:
            if self.ws is not None and self.ws.prepared:
                await self.ws.close(code=1001, message=b"desktop stopped")
            await runner.cleanup()

    async def connect(self, request):
        if not secrets.compare_digest(request.query.get("token", ""), self.token) or self.ws is not None or self.stopped.is_set():
            raise web.HTTPForbidden()
        ws = web.WebSocketResponse(heartbeat=10, max_msg_size=4096)
        self.ws = ws
        try:
            await ws.prepare(request)
        except BaseException:
            self.ws = None
            raise
        self.status = "手机已通过 USB 连接，等待确认"
        tasks = []
        try:
            msg = await ws.receive(timeout=60)
            if msg.type != WSMsgType.TEXT or msg.data != "accept":
                return ws
            from core.desktop_video import DesktopVideo, DesktopEncoder
            self.desktop = DesktopVideo(separate_cursor=True)
            self.desktop.video_limit = 16000000
            self.desktop.policy.options = self.video_options
            self.desktop.encoder = DesktopEncoder(50000000)
            self.desktop.encoder.rate = 12000000
            self.status = "USB 桌面共享中 · 拔线或关闭窗口即可停止"
            tasks = [asyncio.create_task(self.video(ws)), asyncio.create_task(self.sound(ws))]
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    break
                if msg.data.startswith("kbd:"):
                    from core.remote_keyboard import send
                    self.desktop.keyboard(msg.data[4:])
                elif msg.data == "keyframe":
                    self.keyframe = True
                elif msg.data == "next-display":
                    self.desktop.switch()
                elif msg.data.startswith("options:"):
                    values = json.loads(msg.data[8:])
                    if (isinstance(values, list) and len(values)==3
                            and all(type(n) is int for n in values)
                            and values[0] in (0,15,24,30,45,60)
                            and values[1] in (0,960,1280,1600,1920,2560,3840)
                            and values[2] in (0,1,2,4,6,8,12,16,24,32,50)):
                        self.video_options = tuple(values)
                        self.desktop.policy.options = self.video_options
                else:
                    self.desktop.pointer(msg.data)
        except asyncio.TimeoutError:
            self.status = "手机确认超时，请重新连接"
        finally:
            self.status = "正在清理 USB 连接"
            for task in tasks:
                task.cancel()
            try:
                await asyncio.gather(*tasks, return_exceptions=True)
            except asyncio.CancelledError:
                pass
            if self.audio:
                self.audio.stop()
                self.audio = None
            if self.desktop:
                await self.desktop.release()
            self.ws = None
            self.desktop = None
            self.status = "USB 已断开，等待手机重新连接。关闭窗口停止等待。"
        return ws

    async def video(self, ws):
        config = None
        last = time.monotonic()
        sent = 0
        cursor = None
        try:
            while not ws.closed:
                frame = await self.desktop.recv()
                key = (frame.width, frame.height, self.desktop.index)
                if config != key:
                    await ws.send_json({"type":"video", "width":frame.width,"height":frame.height})
                encoder = self.desktop.encoder
                # Keep Annex-B NAL units intact for MediaCodec.
                force = self.keyframe or config != key
                self.keyframe = False
                def encode():
                    nal = list(encoder._encode_frame(frame, force))
                    return b"".join(b"\x00\x00\x00\x01"+n for n in nal)
                data = await asyncio.to_thread(encode)
                config = key
                if data:
                    await asyncio.wait_for(ws.send_bytes(b"V"+data), 3)
                    sent += len(data)
                import ctypes
                from ctypes import wintypes
                point = wintypes.POINT()
                if self.desktop.user.GetCursorPos(ctypes.byref(point)):
                    left, top, width, height = self.desktop.screens[self.desktop.index]
                    x, y = point.x-left, point.y-top
                    if not (0 <= x < width and 0 <= y < height):
                        if cursor != "off":
                            await ws.send_json({"type":"cursor","x":-1,"y":-1})
                            cursor = "off"
                    else:
                        pos = (x/max(1,width-1), y/max(1,height-1))
                        if pos != cursor:
                            await ws.send_json({"type":"cursor","x":pos[0],"y":pos[1]})
                            cursor = pos
                now = time.monotonic()
                if now-last >= 1:
                    self.network = f"USB 数据线 · 视频发送 {sent*8/(now-last)/1e6:.2f} Mbps"
                    sent, last = 0, now
        except (Exception, asyncio.CancelledError):
            await ws.close()

    async def sound(self, ws):
        try:
            from core.desktop_audio import DesktopAudio
            self.audio = DesktopAudio()
            await ws.send_json({"type":"audio","rate":self.audio.rate,"channels":self.audio.channels})
            while not ws.closed:
                frame = await self.audio.recv()
                await asyncio.wait_for(ws.send_bytes(b"A"+bytes(frame.planes[0])), 2)
        except asyncio.CancelledError:
            raise
        except Exception:
            self.status += "（电脑声音暂不可用）"
