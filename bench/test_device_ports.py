"""Exercise portable port selection and diagnostics without device access."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from . import flipper, panel, rig


def usb(port, vid, pid):
    return SimpleNamespace(device=port, vid=vid, pid=pid)


class DevicePorts(unittest.TestCase):
    def test_flipper_port_ambiguity_requires_selection(self):
        ports = [usb("COM12", 0x0483, 0x5740), usb("COM28", 0x0483, 0x5740),
                 usb("COM40", 0x2341, 0x0042)]
        with patch.object(flipper, "comports", return_value=ports), patch.dict(flipper.os.environ, {}, clear=True):
            with self.assertRaisesRegex(OSError, "Select a Flipper port: COM12, COM28"):
                flipper.discover()
            self.assertEqual(flipper.discover("COM28"), {"port": "COM28"})
            with self.assertRaisesRegex(OSError, "COM40 is unavailable"):
                flipper.discover("COM40")
            with patch.dict(flipper.os.environ, {flipper.PORT_ENV: "COM12"}):
                self.assertEqual(flipper.discover(), {"port": "COM12"})

    def test_mega_port_auto_selects_only_a_unique_board_and_accepts_explicit_clone(self):
        official = usb("COM18", 0x2341, 0x0042)
        clone = usb("COM23", 0x1A86, 0x7523)
        with patch.dict(rig.os.environ, {}, clear=True):
            with patch.object(rig.list_ports, "comports", return_value=[official, clone]):
                self.assertEqual(rig.find_port(), "COM18")
                self.assertEqual(rig.find_port("COM23"), "COM23")
            with patch.object(rig.list_ports, "comports",
                              return_value=[official, usb("COM28", 0x2A03, 0x0042)]):
                with self.assertRaisesRegex(RuntimeError, "COM18, COM28"):
                    rig.find_port()

    def test_doctor_accepts_generic_model_and_does_not_store_private_fields(self):
        radio = flipper.Flipper()
        radio.identity = {"port": "COM18"}
        replies = {
            "device_info": b"hardware_model:Flipper Zero\r\nfirmware_version: 1.3.4\r\nhardware_name: Private Label\r\n",
            "subghz": b"tx_from_file\r\n",
            "storage info /ext": b"Private volume label\r\n free: 1 GiB\r\n",
        }

        def command(text):
            radio._record("tx", text.encode())
            radio._record("rx", replies[text])
            return replies[text]

        with patch.object(radio, "_command", side_effect=command):
            result = radio.doctor()
        self.assertEqual(result["device"], "Flipper Zero")
        self.assertEqual(result["firmware_version"], "1.3.4")
        self.assertNotIn("Private", str(result))
        self.assertNotIn("Private", str(radio.transcript))
        self.assertEqual([event["data"] for event in radio.transcript], list(replies))

    def test_disconnected_panel_requests_explicit_choice(self):
        desk = SimpleNamespace(connected=False, closing=False, root=None, port=None,
                               controller=Mock(), status=Mock())
        with (patch.object(panel, "available_ports", return_value=["COM12", "COM28"]),
              patch.object(panel.simpledialog, "askstring", side_effect=[None, "COM28"])):
            panel.Panel.reconnect(desk)
            desk.controller.connect.assert_not_called()
            panel.Panel.reconnect(desk)
            desk.controller.connect.assert_called_once_with("COM28")


if __name__ == "__main__":
    unittest.main()
