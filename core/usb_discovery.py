"""Read present USB phone identities via Windows Configuration Manager."""
import ctypes as ct
import re
import sys
import uuid

from core.device_info import DeviceInfo

# Bus-reported product name supplied by the USB device.
_BUS_NAME = uuid.UUID("540b947e-8b40-45bc-a8a2-6a0b894cbda2").bytes_le + (4).to_bytes(4, "little")
_BRANDS = {
    "22D9": "OPPO", "18D1": "Google", "04E8": "Samsung", "2717": "Xiaomi",
    "12D1": "Huawei", "2A70": "OnePlus", "2D95": "vivo", "22B8": "Motorola",
    "2D99": "OPPO", "0BB4": "HTC", "0FCE": "Sony", "339B": "HONOR",
}


def _usb_ids(cm):
    size = ct.c_ulong()
    flags = 0x101  # CM_GETIDLIST_FILTER_ENUMERATOR | CM_GETIDLIST_FILTER_PRESENT
    for _ in range(2):
        if cm.CM_Get_Device_ID_List_SizeW(ct.byref(size), "USB", flags):
            return []
        buf = ct.create_unicode_buffer(size.value)
        if not cm.CM_Get_Device_ID_ListW("USB", buf, size, flags):
            return buf[:].split("\0")
    return []


def _product(cm, instance):
    node = ct.c_ulong()
    if cm.CM_Locate_DevNodeW(ct.byref(node), instance, 0):
        return ""
    buf = ct.create_unicode_buffer(512)
    length = ct.c_ulong(ct.sizeof(buf))
    kind = ct.c_ulong()
    if cm.CM_Get_DevNode_PropertyW(node, _BUS_NAME, ct.byref(kind), buf, ct.byref(length), 0):
        return ""
    return buf.value.strip()


def usb_phones():
    if sys.platform != "win32":
        return []
    cm = ct.WinDLL("cfgmgr32")
    phones = []
    for instance in _usb_ids(cm):
        # Parent only. MTP, RNDIS and ADB children have separate MI_xx IDs.
        match = re.fullmatch(r"USB\\VID_([0-9A-F]{4})&PID_[0-9A-F]{4}\\([^\\]+)", instance, re.I)
        if not match:
            continue
        vid, serial = match.groups()
        brand = _BRANDS.get(vid.upper())
        if not brand:
            continue
        model = _product(cm, instance)
        if not model or re.search(r"hub|printer|storage|camera|monitor|keyboard|mouse|headset|buds|watch|controller", model, re.I):
            continue
        if model.upper().startswith("RMX"):
            brand = "realme"
        if model.lower().startswith(brand.lower() + " "):
            model = model[len(brand):].strip()
        phones.append(DeviceInfo(serial, "usb_detected", manufacturer=brand, model=model))
    return phones


def merge_usb(devices, phones):
    result = {d.serial.casefold(): d for d in devices}
    for phone in phones:
        key = phone.serial.casefold()
        known = result.get(key)
        if known and known.state in ("unauthorized", "offline"):
            phone.state = known.state
            phone.serial = known.serial
        if known is None or known.state in ("unauthorized", "offline"):
            result[key] = phone
    return list(result.values())
