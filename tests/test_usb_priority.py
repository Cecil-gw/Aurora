"""Test USB priority without starting any real projection or network service."""
from unittest.mock import Mock, patch

from core.device_info import DeviceInfo
from core.usb_discovery import merge_usb
from ui.main_window import MainWindow


def window_for(device):
    w = Mock()
    w.current_devices = {device.serial: device}
    w.cast_states = {}
    w.pending_starts = set()
    w._usb_starting = {}
    w._fallback_notices = {}
    w._offer_apk = lambda serial: MainWindow._offer_apk(w, serial)
    w._set_cast_state = lambda serial, state: MainWindow._set_cast_state(w, serial, state)
    w.config.device_config.return_value = {"parameters": {}}
    w.codecs = {device.serial: [Mock()]}
    w.detail_serial = None
    return w


def test_authorized_even_if_usb_detected():
    adb = DeviceInfo("abc", "device")
    phone = DeviceInfo("abc", "usb_detected")
    assert merge_usb([adb], [phone]) == [adb]
    w = window_for(adb)
    with patch("ui.main_window.effective_cast_parameters"):
        MainWindow.start_cast(w, "abc")
    w.scrcpy.start.assert_called_once()
    w._show_apk_receiver.assert_not_called()
    MainWindow._scrcpy_failed(w, "abc", "failed")
    w._show_apk_receiver.assert_called_once()
    MainWindow._casting_stopped(w, "abc", 1)
    w._show_apk_receiver.assert_called_once()


def test_unauthorized_and_offline():
    for state in ("unauthorized", "offline", "usb_detected"):
        w = window_for(DeviceInfo("abc", state))
        MainWindow.start_cast(w, "abc")
        w.scrcpy.start.assert_not_called()
        w._show_apk_receiver.assert_called_once()


def test_normal_stop_no_apk():
    w = window_for(DeviceInfo("abc", "device"))
    w._usb_starting["abc"] = object()
    MainWindow._casting_stopped(w, "abc", 0)
    w._show_apk_receiver.assert_not_called()


def test_missing_encoder():
    w = window_for(DeviceInfo("abc", "device"))
    w.detector.optimize.return_value = None
    MainWindow.start_cast(w, "abc")
    w.scrcpy.start.assert_not_called()
    w._show_apk_receiver.assert_called_once()
