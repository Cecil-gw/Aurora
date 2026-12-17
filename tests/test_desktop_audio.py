import asyncio
import sys
from types import SimpleNamespace
from unittest.mock import Mock
from core.desktop_audio import DesktopAudio


def test_audio_frames_and_shutdown(monkeypatch):
    backend = Mock()
    backend.get_default_wasapi_loopback.return_value = {
        "defaultSampleRate":48000,"maxInputChannels":2,"index":3}
    backend.open.side_effect = lambda **kw: (kw["stream_callback"](bytes(3840),960,{},0), Mock())[1]
    module = SimpleNamespace(PyAudio=lambda:backend,paInt16=8,paContinue=0)
    monkeypatch.setitem(sys.modules,"pyaudiowpatch",module)
    async def run():
        track=DesktopAudio()
        frame=await track.recv()
        assert frame.samples==960 and frame.sample_rate==48000
        assert frame.layout.name=="stereo"
        track.stop()
        track.stop()
        backend.terminate.assert_called_once()
    asyncio.run(run())
