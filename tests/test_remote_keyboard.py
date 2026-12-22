import json
from unittest.mock import Mock
from core import remote_keyboard as kb


def test_unicode_and_arrows(monkeypatch):
    result = []
    def capture(n, items, size):
        assert size == (40 if kb.c.sizeof(kb.c.c_void_p)==8 else 28)
        for item in items:
            event = kb.Keyboard.from_buffer(item.events)
            result.append((event.vk,event.scan,event.flags))
        return n
    api = Mock()
    api.user32.SendInput = capture
    monkeypatch.setattr(kb.c, "windll", api, raising=False)
    assert kb.send(json.dumps(dict(action="text",value="中A😀")))
    assert len(result)==8 and result[:2]==[(0,20013,4),(0,20013,6)]
    assert kb.send(json.dumps(dict(action="key",value="left")))
    assert result[-2:]==[(37,0,1),(37,0,3)]
    for value in ["", "a"*257, "a\nb", chr(0xd800)]:
        assert not kb.send(json.dumps(dict(action="text",value=value)))
    assert not kb.send(json.dumps(dict(action="key",value="unknown")))
    assert len(result)==10


def test_shortcut_order(monkeypatch):
    api = Mock()
    keys = []
    def capture(n, items, size):
        for item in items:
            k = kb.Keyboard.from_buffer(item.events)
            keys.append((k.vk,k.flags))
        return n
    api.user32.SendInput = capture
    monkeypatch.setattr(kb.c, "windll", api, raising=False)
    assert kb.send(json.dumps(dict(action="key",value="S",mods=["Ctrl","Shift"])))
    assert keys == [(17,0),(16,0),(83,0),(83,2),(16,2),(17,2)]
    for mods in [["Ctrl","Ctrl"],["unknown"],[[]],"Win"]:
        assert not kb.send(json.dumps(dict(action="key",value="F12",mods=mods)))


def test_win_is_standalone_key(monkeypatch):
    api=Mock()
    strokes=[]
    def capture(n,items,size):
        for item in items:
            e=kb.Keyboard.from_buffer(item.events)
            strokes.append((e.vk,e.flags))
        return n
    api.user32.SendInput=capture
    monkeypatch.setattr(kb.c,"windll",api,raising=False)
    assert kb.send(json.dumps({"action":"key","value":"Win","mods":[]}))
    assert strokes==[(91,1),(91,3)]
