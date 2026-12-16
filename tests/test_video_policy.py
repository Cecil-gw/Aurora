from core.desktop_video import VideoPolicy,DesktopEncoder


def test_profile():
    p = VideoPolicy()
    assert p.select("mode:quality:2560")=="mode:quality"
    assert p.choose(7500000,5,1)==(2560,30)
    assert p.select("mode:smooth:2560")=="mode:smooth"
    assert p.choose(7500000,5,2)==(1280,60)
    assert p.select("mode:bad:100") is None
    assert p.select("mode:auto:abc") is None


def test_adapt():
    p = VideoPolicy()
    assert p.choose(7500000,5,1)==(1920,45)
    assert p.choose(1500000,5,2)==(1920,18)
    assert p.choose(1500000,5,6)==(1600,18)
    assert p.choose(7500000,5,7)[0]==1600
    assert p.choose(7500000,5,16)[0]==1920
    assert p.choose(7500000,40,17)[1]<30
    p.select("mode:auto:1440")
    assert p.choose(7500000,10,18)[0]==1600
    enc = DesktopEncoder(2000000)
    enc.target_bitrate=20000000
    assert enc.target_bitrate==2000000

def test_text_priority():
    policy = VideoPolicy()
    assert policy.choose(2000000, 8, 0) == (1920,24)
    policy.select("mode:quality:1280")
    assert policy.choose(1200000, 8, 1) == (1920,15)


def test_unlimited_desktop_responds_to_feedback():
    enc = DesktopEncoder(None)
    for _ in range(4):
        enc.updated -= 1
        enc.target_bitrate = 50000000
    assert enc.target_bitrate == 50000000
    enc.target_bitrate = 900000
    assert enc.target_bitrate == 900000
    p = VideoPolicy()
    assert p.choose(12000000, 5, 1) == (1920, 60)


def test_resize_even_and_portrait():
    import numpy as np
    from core.desktop_video import convert
    for shape, expected in [((1440, 2560), (1920, 1080)),
                            ((2560, 1440), (1080, 1920)),
                            ((801, 1001), (1000, 800))]:
        frame = convert(np.zeros((*shape, 4), dtype=np.uint8), 1920)
        assert (frame.width, frame.height) == expected
        assert frame.format.name == "yuv420p"


def test_encoder_reacts_faster_to_congestion_than_recovery():
    import av
    import time
    enc = DesktopEncoder(None)
    enc.hardware = False
    frame = av.VideoFrame(320, 240, "yuv420p")
    frame.pts = 0
    list(enc._encode_frame(frame, True))
    original = enc.codec
    enc.last_config = time.monotonic() - 3
    enc.rate = 24000000
    frame.pts = 3000
    list(enc._encode_frame(frame, False))
    assert enc.codec is original
    enc.rate = 3000000
    frame.pts = 6000
    list(enc._encode_frame(frame, False))
    assert enc.codec is not original


def test_manual_options_and_server_ceiling():
    policy = VideoPolicy()
    policy.options = (30, 1280, 4)
    assert policy.choose(4000000, 5, 0) == (1280, 30)
    policy.options = (0, 0, 0)
    assert policy.choose(12000000, 5, 1) == (1920, 60)
    enc = DesktopEncoder(7500000)
    enc.set_ceiling(4)
    assert enc.target_bitrate == 4000000
    enc.set_ceiling(50)
    assert enc.limit == 7500000
    enc.set_ceiling(0)
    assert enc.limit == 7500000
