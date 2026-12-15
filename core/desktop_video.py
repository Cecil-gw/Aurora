"""Windows multi-monitor sharing. Capture only on demand."""
import asyncio
import ctypes
import json
import time
import threading
from fractions import Fraction
from ctypes import wintypes

import av
from aiortc import VideoStreamTrack
from aiortc.codecs.h264 import H264Encoder


class VideoPolicy:
    """Select a stable size and cadence using endpoint and sender feedback."""
    def __init__(self):
        self.preference = ("auto", 1920)
        self.last = None
        self.cap = 1920
        self.pending = None
        self.since = 0

    def select(self, message):
        fields = message.split(":")
        if len(fields)!=3 or fields[0]!="mode" or fields[1] not in ("auto","quality","smooth"):
            return None
        if not (fields[2].isascii() and fields[2].isdigit() and 1<=len(fields[2])<=5):
            return None
        self.preference = (fields[1], max(640,min(8192,int(fields[2]))))
        return "mode:"+fields[1]

    def choose(self, rate, encode_ms, now):
        pref = self.preference
        mode, screen = pref
        if mode == "quality":
            cap = 2560 if rate >= 6500000 else 1920
            fps = 30 if rate >= 4500000 else 20 if rate >= 2000000 else 15
        elif mode == "smooth":
            cap = 1280 if rate >= 2000000 else 960
            fps = 60 if rate >= 4000000 else 45 if rate >= 2000000 else 30
        else:
            cap = 1920 if rate >= 1800000 else 1600 if rate >= 1000000 else 1280
            fps = 45 if rate >= 6500000 else 30 if rate >= 4000000 else 24 if rate >= 2000000 else 18
            cap = min(cap, max(1600,screen))
            if encode_ms > 32:
                cap = min(cap, 1280)
        if mode == "smooth":
            cap = min(screen,cap)
        if pref != self.last:
            self.last, self.cap, self.pending = pref,cap,None
        elif cap != self.pending:
            self.pending,self.since = cap,now
        elif now-self.since >= (3 if cap < self.cap else 8):
            self.cap = cap
        if encode_ms > 0:
            fps = min(fps,max(12,int(850/encode_ms)))
        return self.cap, fps


class DesktopEncoder(H264Encoder):
    """Per-session bitrate bounds with NVIDIA low-latency and CPU fallback."""
    def __init__(self, limit):
        super().__init__()
        self.limit = max(1, min(limit, 24000000))
        self.encode_ms = 0
        self.fps = 30
        self.rate = min(self.limit, 4500000)
        self.updated = time.monotonic()
        self.hardware = True
        self.last_config = 0

    @property
    def target_bitrate(self):
        return self.rate

    @target_bitrate.setter
    def target_bitrate(self, rate):
        now = time.monotonic()
        # Reduce quickly on congestion, recover gradually to avoid bursts.
        ceiling = min(self.limit, max(500000, rate))
        self.rate = min(ceiling, self.rate + int(450000*(now-self.updated)))
        self.updated = now

    def _encode_frame(self, frame, force_keyframe):
        if self.codec and (self.codec.width != frame.width or self.codec.height != frame.height
                           or (time.monotonic()-self.last_config > 2 and
                               (abs(self.rate-self.codec.bit_rate) > self.rate * .3 or abs(self.fps-float(self.codec.framerate)) > self.fps*.35))):
            self.reset()
        try:
            if not self.codec:
                codec = av.CodecContext.create("h264_nvenc" if self.hardware else "libx264", "w")
                codec.width, codec.height = frame.width, frame.height
                codec.pix_fmt = "yuv420p"
                codec.bit_rate = self.rate
                codec.time_base = Fraction(1, 90000)
                codec.framerate = Fraction(self.fps, 1)
                codec.gop_size = self.fps*2
                codec.max_b_frames = 0
                codec.options = ({"preset":"p5", "tune":"ull", "zerolatency":"1",
                                  "profile":"baseline", "forced-idr":"1"} if self.hardware else
                                 {"preset":"veryfast", "tune":"zerolatency", "profile":"baseline"})
                codec.options = {**codec.options, "maxrate":str(self.rate),
                                 "bufsize":str(self.rate//3)}
                codec.open()
                self.codec = codec
                self.last_config = time.monotonic()
                force_keyframe = True
            frame.pict_type = av.video.frame.PictureType.I if force_keyframe else av.video.frame.PictureType.NONE
            before = time.monotonic()
            packets = self.codec.encode(frame)
            self.encode_ms = .9*self.encode_ms + .1*min(100,(time.monotonic()-before)*1000)
        except (av.FFmpegError, ValueError):
            if not self.hardware:
                raise
            self.hardware = False
            self.reset()
            yield from self._encode_frame(frame, True)
            return
        for packet in packets:
            yield from self._split_bitstream(bytes(packet))



class DesktopVideo(VideoStreamTrack):
    def __init__(self):
        super().__init__()
        self.user = ctypes.windll.user32
        self.screens = []
        callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HANDLE, wintypes.HDC,
                                     ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

        @callback
        def collect(monitor, dc, rect, data):
            r = rect.contents
            self.screens.append((r.left, r.top, r.right-r.left, r.bottom-r.top))
            return True

        self.user.EnumDisplayMonitors(None, None, collect, 0)
        self.screens.sort(key=lambda r: (r[:2] != (0, 0), r))
        self.index = self.requested = 0
        self.previous = None
        self.worker = None
        self.halt = threading.Event()
        self.latest = None
        self.error = None
        self.start_time = None
        self.fps = self.count = 0
        self.since = time.monotonic()
        self.last_input = 0
        self.source = self.camera = None
        self.deadline = 0
        self.encoder = None
        self.policy = VideoPolicy()
        self.video_limit = 4500000
        self.cameras = {}
        self.use_dx = True


    def open_screen(self, index):
        left, top, width, height = self.screens[index]
        if self.use_dx:
            try:
                import dxcam
                for adapter, outputs in enumerate(getattr(dxcam, "__factory").outputs):
                    for slot, output in enumerate(outputs):
                        r = output.desc.DesktopCoordinates
                        if (r.left,r.top,r.right-r.left,r.bottom-r.top) == self.screens[index]:
                            if index not in self.cameras:
                                self.cameras[index] = dxcam.create(device_idx=adapter,output_idx=slot,output_color="BGRA")
                            self.camera = self.cameras[index]
                            self.index = index
                            self.last_input = time.monotonic()+.35
                            return
            except Exception:
                pass
            self.use_dx = False
        if self.camera:
            self.camera = None
        source = av.open("desktop", format="gdigrab", options={
            "framerate": "60", "video_size": f"{width}x{height}",
            "offset_x": str(left), "offset_y": str(top), "draw_mouse": "1"})
        if self.source:
            self.source.close()
        self.source = source
        self.frames = source.decode(video=0)
        self.index = index
        self.last_input = time.monotonic() + .35

    def switch(self):
        if self.index == self.requested:
            self.requested = (self.index + 1) % len(self.screens)

    def capture(self):
        if self.requested != self.index:
            try:
                self.open_screen(self.requested)
            except av.FFmpegError:
                self.requested = self.index
        rate = self.encoder.target_bitrate if self.encoder else self.video_limit
        cap, fps = self.policy.choose(rate, self.encoder.encode_ms if self.encoder else 0, time.monotonic())
        if self.encoder:
            self.encoder.fps = fps
        self.halt.wait(max(0, self.deadline-time.monotonic()))
        self.deadline = max(self.deadline+1/fps, time.monotonic()+.012)
        if self.camera:
            try:
                pixels = self.camera.grab(copy=False, new_frame_only=False)
                if max(pixels.shape[:2]) <= cap and not any(n%2 for n in pixels.shape[:2]):
                    import cv2
                    yuv = cv2.cvtColor(pixels, cv2.COLOR_BGRA2YUV_I420)
                    return av.VideoFrame.from_ndarray(yuv, format="yuv420p")
                frame = av.VideoFrame.from_ndarray(pixels, format="bgra")
            except Exception:
                self.use_dx = False
                self.open_screen(self.index)
                frame = next(self.frames)
        else:
            frame = next(self.frames)
        scale = min(1, cap / max(frame.width, frame.height))
        return frame.reformat(int(frame.width*scale)//2*2, int(frame.height*scale)//2*2,
                              format="yuv420p", interpolation="BICUBIC")

    def _produce(self, loop):
        try:
            try:
                import cv2
                cv2.setNumThreads(2)
            except ImportError:
                pass
            self.open_screen(0)
            while not self.halt.is_set():
                frame = self.capture()
                self.latest = (frame, time.monotonic(), self.index)
                loop.call_soon_threadsafe(self.ready.set)
        except Exception as error:
            self.error = error
            loop.call_soon_threadsafe(self.ready.set)

    async def recv(self):
        if self.worker is None:
            self.ready = asyncio.Event()
            self.worker = threading.Thread(target=self._produce, args=(asyncio.get_running_loop(),), daemon=True)
            self.worker.start()
        while True:
            await self.ready.wait()
            self.ready.clear()
            if self.halt.is_set():
                from aiortc.mediastreams import MediaStreamError
                raise MediaStreamError
            if self.error:
                raise self.error
            frame, now, index = self.latest
            if index == self.requested and now != self.previous:
                self.previous = now
                break
        self.count += 1
        if now-self.since >= 1:
            self.fps = round(self.count/(now-self.since))
            self.count, self.since = 0, now
        if self.start_time is None:
            self.start_time = now
        frame.pts = int((now-self.start_time)*90000)
        frame.time_base = Fraction(1, 90000)
        return frame

    def stop(self):
        self.halt.set()
        if self.worker:
            self.ready.set()
        super().stop()

    async def release(self):
        self.stop()
        try:
            if self.worker:
                await asyncio.to_thread(self.worker.join)
        finally:
            if self.source:
                self.source.close()
            for camera in self.cameras.values():
                camera.release()
            self.cameras.clear()

    def pointer(self, message):
        if not isinstance(message, str) or len(message)>256 or self.start_time is None:
            return
        if message == "next-display":
            self.switch()
            return
        if self.requested != self.index:
            return
        try:
            event = json.loads(message)
            x, y, action = event["x"], event["y"], event["action"]
            if not all(type(v) in (int, float) and 0 <= v <= 1 for v in (x,y)):
                return
            if action not in ("click","right","up","down"):
                return
        except (ValueError, TypeError, KeyError):
            return
        now = time.monotonic()
        if now-self.last_input < .06:
            return
        self.last_input = now
        left, top, width, height = self.screens[self.index]
        if not self.user.SetCursorPos(left+round(x*(width-1)),top+round(y*(height-1))):
            return
        if action in ("up","down"):
            self.user.mouse_event(2048,0,0,120 if action=="up" else -120,0)
        else:
            for flag in ((2,4) if action=="click" else (8,16)):
                self.user.mouse_event(flag,0,0,0,0)
