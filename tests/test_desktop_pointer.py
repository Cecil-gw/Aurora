import json
from unittest.mock import Mock

from core.desktop_video import DesktopVideo


def desktop():
    video = DesktopVideo.__new__(DesktopVideo)
    video.user = Mock()
    video.screens = [(-1920, 0, 1920, 1080), (0, 0, 1920, 1080)]
    video.requested = video.index = 0
    video.last_input = video.last_move = video.start_time = 0
    video.held = False
    video.halt = Mock()
    video.halt.is_set.return_value = False
    return video


def send(video, action, x=0, y=0):
    video.pointer(json.dumps(dict(action=action, x=x, y=y)))


def flags(video):
    return [call.args[0] for call in video.user.mouse_event.call_args_list]


def test_hold_drag_release():
    video = desktop()
    send(video, "press")
    send(video, "move", .5, .5)
    assert flags(video) == [2]
    send(video, "lift", 1, 1)
    video.user.SetCursorPos.assert_called_with(-1, 1079)
    assert flags(video) == [2, 4]


def test_cancel_and_switch():
    for command in ("release", "next-display"):
        video = desktop()
        send(video, "press")
        video.pointer(command)
        video.pointer("release")
        assert flags(video) == [2, 4]


def test_release_even_when_cursor_move_fails():
    video = desktop()
    send(video, "press")
    video.user.SetCursorPos.return_value = False
    send(video, "lift")
    assert flags(video) == [2, 4]


def test_legacy_click_and_invalid_position():
    video = desktop()
    send(video, "press", -1)
    send(video, "right")
    assert flags(video) == [8, 16]


def test_cursor_updates_only_when_changed():
    video = desktop()
    channel = video.cursor_channel = Mock(readyState="open", bufferedAmount=0)
    video.last_cursor = None
    video.publish_cursor()
    channel.send.assert_called_once_with("cursor:off")
    def position(ref):
        ref._obj.x = -1
        return True
    video.user.GetCursorPos.side_effect = position
    video.publish_cursor()
    video.publish_cursor()
    channel.send.assert_called_with("cursor:1.000000:0.000000")
    assert channel.send.call_count == 2


def test_middle_button_press_and_release():
    video = desktop()
    send(video, "middle")
    assert flags(video) == [32, 64]


def test_relative_game_movement_never_warps_cursor():
    video=desktop()
    video.pointer(json.dumps({"action":"relative","dx":12,"dy":-7}))
    video.user.mouse_event.assert_called_once_with(1,12,-7,0,0)
    video.user.SetCursorPos.assert_not_called()
    for dx in (float("nan"),float("inf"),3000,"12",True):
        video.pointer(json.dumps({"action":"relative","dx":dx,"dy":0}))
    assert video.user.mouse_event.call_count==1
