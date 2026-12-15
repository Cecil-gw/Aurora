"""Keyboard input for an approved desktop sharing session."""
import ctypes as c
import json

KEYS = {"enter":13, "back":8, "tab":9, "esc":27, "left":37, "up":38, "right":39, "down":40}


class Input(c.Structure):
    # INPUT union is sized by MOUSEINPUT on Windows.
    _fields_ = [("kind", c.c_uint32), ("events", c.c_size_t * (4 if c.sizeof(c.c_void_p)==8 else 6))]


class Keyboard(c.Structure):
    _fields_ = [("vk", c.c_uint16), ("scan", c.c_uint16), ("flags", c.c_uint32),
                ("time", c.c_uint32), ("extra", c.c_size_t)]


def send(message):
    try:
        event = json.loads(message)
        value = event["value"]
        if not isinstance(value, str) or not 1 <= len(value) <= 256:
            return False
        if event["action"] == "key":
            vk = KEYS[value]
            strokes = [(vk, 0, int(37 <= vk <= 40))]
        elif event["action"] == "text" and all(ord(ch)>=32 and ord(ch)!=127 for ch in value):
            data = value.encode("utf-16-le")
            strokes = [(0, unit, 4) for unit in memoryview(data).cast("H")]
        else:
            return False
    except (KeyError, ValueError, TypeError):
        return False
    batch = (Input * (2*len(strokes)))()
    for i,(vk,scan,flags) in enumerate(strokes):
        for j in range(2):
            item = batch[i*2+j]
            item.kind = 1
            Keyboard.from_buffer(item.events).__init__(vk,scan,flags | (2*j),0,0)
    return c.windll.user32.SendInput(len(batch), batch, c.sizeof(Input)) == len(batch)
