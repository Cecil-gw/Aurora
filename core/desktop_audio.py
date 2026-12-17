"""Windows playback loopback with a bounded callback queue."""
import asyncio
import queue
from fractions import Fraction
import av
from aiortc import MediaStreamTrack
from aiortc.mediastreams import MediaStreamError


class DesktopAudio(MediaStreamTrack):
    kind = "audio"

    def __init__(self):
        super().__init__()
        import pyaudiowpatch as pa
        self.queue = queue.Queue(maxsize=5)
        self.position = 0
        self.deadline = None
        self.pa = pa.PyAudio()
        self.stream = None
        try:
            device = self.pa.get_default_wasapi_loopback()
            self.rate = int(device["defaultSampleRate"])
            self.channels = min(2, int(device["maxInputChannels"]))
            if self.channels < 1:
                raise RuntimeError("No loopback input channels")
            def callback(data, count, info, flags):
                if self.queue.full():
                    try:
                        self.queue.get_nowait()
                    except queue.Empty:
                        pass
                self.queue.put_nowait(data)
                return None, pa.paContinue
            self.stream = self.pa.open(format=pa.paInt16, channels=self.channels,
                rate=self.rate, input=True, input_device_index=int(device["index"]),
                frames_per_buffer=self.rate//50, stream_callback=callback)
        except Exception:
            self.pa.terminate()
            raise

    async def recv(self):
        loop = asyncio.get_running_loop()
        if self.deadline is None:
            self.deadline = loop.time()
        while self.readyState == "live":
            await asyncio.sleep(max(0, self.deadline-loop.time()))
            try:
                data = self.queue.get_nowait()
            except queue.Empty:
                # WASAPI stops callbacks when nothing is playing.
                data = bytes(self.rate//50*2*self.channels)
            self.deadline = max(self.deadline + .02, loop.time())
            samples = len(data)//(2*self.channels)
            frame = av.AudioFrame(format="s16", layout="stereo" if self.channels==2 else "mono", samples=samples)
            frame.planes[0].update(data)
            frame.sample_rate = self.rate
            frame.pts = self.position
            frame.time_base = Fraction(1, self.rate)
            self.position += samples
            return frame
        raise MediaStreamError

    def stop(self):
        if self.readyState == "live":
            super().stop()
            if self.stream:
                self.stream.close()
            self.pa.terminate()
