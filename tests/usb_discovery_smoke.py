import sys
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import QApplication, QFont, stylesheet_for
from ui.pages.device_page import DevicePage
from ui.network_connect_dialog import NetworkConnectDialog
from workers.device_worker import DeviceWorker
from core.device_info import DeviceInfo
from core.usb_discovery import merge_usb, usb_phones

app = QApplication([])
app.setStyle("Fusion")
app.setFont(QFont("Microsoft YaHei UI", 10))
app.setStyleSheet(stylesheet_for("light"))
adb = Mock()
adb.devices.return_value = []
worker = DeviceWorker(adb)
page = DevicePage()
page.resize(900, 585)
worker.devices_changed.connect(lambda devices, _: page.set_devices(devices))
worker.scan()
adb.shell.assert_not_called()
phones = usb_phones()
print([(d.model, d.state) for d in phones])
assert set(page.cards) == {d.serial for d in phones}
assert NetworkConnectDialog().tabs.count() == 2
if phones:
    page.grab().save("build/usb-found.png")
phone = DeviceInfo("abc", "usb_detected", manufacturer="realme", model="RMX3611")
online = DeviceInfo("abc", "device", manufacturer="realme", model="RMX3611")
page.set_devices([phone])
card = page.cards["abc"]
assert card.start_button.isEnabled() and card.details_button.isHidden()
assert merge_usb([online], [phone]) == [online]
page.set_devices([online])
assert not card.details_button.isHidden()
page.set_devices([])
assert not page.cards
print("Windows-only discovery, merge and disconnect OK")
