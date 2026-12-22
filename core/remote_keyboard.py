"""Keyboard input for an approved desktop sharing session."""
import ctypes as c
import json

KEYS = {"enter":13, "back":8, "tab":9, "esc":27, "left":37, "up":38, "right":39, "down":40}


KEYS.update({c:ord(c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"})
KEYS.update({f"F{i}":111+i for i in range(1,13)})
KEYS.update({"Space":32, "Del":46, "Ins":45, "Home":36, "End":35, "PgUp":33, "PgDn":34,
             "Caps":20, "Minus":189, "Equal":187, "Comma":188, "Dot":190, "Slash":191,
             "Quote":222, "Semi":186, "Open":219, "Close":221, "Pipe":220, "Tick":192})
MODS = {"Ctrl":17, "Shift":16, "Alt":18, "Win":91}
KEYS.update(MODS)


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
        mods = event.get("mods", [])
        if (not isinstance(mods, list) or len(mods)>4 or len(set(mods))!=len(mods)
                or any(m not in MODS for m in mods)):
            return False
        if event["action"] == "key":
            vk = KEYS[value]
            strokes = [(vk, 0, int(33 <= vk <= 40 or vk in (45,46,91)))]
        elif event["action"] == "text" and not mods and all(ord(ch)>=32 and ord(ch)!=127 for ch in value):
            data = value.encode("utf-16-le")
            strokes = [(0, unit, 4) for unit in memoryview(data).cast("H")]
        else:
            return False
    except (KeyError, ValueError, TypeError):
        return False
    prefix = [(MODS[m], 0, int(m=="Win")) for m in mods]
    events = prefix + [(vk, scan, flags | up) for vk,scan,flags in strokes for up in (0,2)]
    events.extend((vk, scan, flags | 2) for vk,scan,flags in reversed(prefix))
    batch = (Input * len(events))()
    for item, (vk,scan,flags) in zip(batch, events):
        item.kind = 1
        Keyboard.from_buffer(item.events).__init__(vk,scan,flags,0,0)
    return c.windll.user32.SendInput(len(batch), batch, c.sizeof(Input)) == len(batch)
