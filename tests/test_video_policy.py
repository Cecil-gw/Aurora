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
