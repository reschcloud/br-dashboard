# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
import os
import unittest
from unittest import mock

from kiosk import kiosk

MODES = [{"width": w, "height": h, "refresh": rate} for w, h, rate in (
    (3840, 2160, 30000), (1920, 1080, 120000), (1920, 1080, 60000), (1920, 1080, 50000))]


class Outputs(unittest.TestCase):
    def test_4k_uses_full_hd_at_60_hz(self):
        output = {"name": "HDMI-A-1", "transform": "normal", "modes": MODES, "current_mode": MODES[0]}
        self.assertEqual(kiosk.output_command(output), 'output "HDMI-A-1" mode 1920x1080@60.000Hz')
        self.assertIsNone(kiosk.output_command({**output, "current_mode": MODES[2]}))

    def test_rotation_of_one_screen(self):
        output = {"name": "HDMI-A-2", "transform": "normal"}
        with mock.patch.dict(os.environ, BRD_KIOSK_ROTATE="0", BRD_KIOSK_ROTATE_HDMI_A_2="90"):
            self.assertEqual(kiosk.output_command(output), 'output "HDMI-A-2" transform 90')
            self.assertIsNone(kiosk.output_command({"name": "HDMI-A-1", "transform": "normal"}))

    def test_settings_go_into_the_address(self):
        with mock.patch.dict(os.environ, BRD_KIOSK_LANG="de", BRD_KIOSK_INTERVAL=""):
            self.assertEqual(kiosk.page_url("HDMI-A-1"), "http://127.0.0.1:8020/?kiosk=1&lang=de")
            self.assertEqual(kiosk.page_url("HDMI-A-1", "http://192.0.2.7:8020"),
                             "http://127.0.0.1:8020/?kiosk=1&lang=de&address=http%3A%2F%2F192.0.2.7%3A8020")


class SignOfLife(unittest.TestCase):
    def setUp(self):
        self.screen = kiosk.Screen("X")
        self.screen.process = mock.Mock(pid=os.getpgid(0), returncode=None)
        self.screen.process.poll.return_value = None
        self.screen.failures = 2

    def check(self, title, now):
        window = {"pid": os.getpid(), "id": 1, "name": title, "workspace": "kiosk-X", "fullscreen_mode": 1}
        return self.screen.check([window], "kiosk-X", now)

    def test_changing_title_is_healthy(self):
        self.assertIsNone(self.check("BR Dashboard · 10:00", 10))
        self.assertEqual(self.screen.failures, 2)
        self.assertIsNone(self.check("BR Dashboard · 10:01", 70))
        self.assertEqual(self.screen.failures, 0)

    def test_same_title_or_error_page_is_not(self):
        self.check("BR Dashboard · 10:00", 10)
        self.assertIn("no sign of life", self.check("BR Dashboard · 10:00", 10 + kiosk.SILENT_S + 1))
        self.assertIn("no sign of life", self.check("127.0.0.1", 10 + kiosk.SILENT_S + 1))


class Rounds(unittest.TestCase):
    def setUp(self):
        self.screen = kiosk.Screen("X")
        self.screen.process = mock.Mock()
        self.screen.stop = lambda: setattr(self.screen, "process", None)
        self.screen.start = mock.Mock()

    def tick(self, wrong=None, server=True, night=False, address=None):
        output = {"name": "X", "active": True}
        with mock.patch.multiple(kiosk, swaymsg=lambda *a: [output] if "get_outputs" in a else {},
                                 server_up=lambda: server, is_night=lambda *_: night,
                                 lan_address=lambda: address, log=mock.Mock()), \
                mock.patch.object(self.screen, "check", return_value=wrong):
            kiosk.tick({"X": self.screen})

    def test_failure_without_the_server_does_not_count(self):
        self.tick("no sign of life", server=False)
        self.assertEqual(self.screen.failures, 0)
        self.screen.start.assert_not_called()

    def test_gives_up_after_failures_in_a_row(self):
        self.screen.failures = kiosk.GIVE_UP_AFTER - 1
        with self.assertRaises(SystemExit):
            self.tick("browser ended")

    def test_browser_that_cannot_start_counts_as_failure(self):
        self.screen.start.side_effect = FileNotFoundError("chromium")
        self.tick("browser ended")
        self.assertEqual(self.screen.failures, 2)

    def test_no_fresh_browser_at_night_without_the_server(self):
        self.tick(night=True, server=False)
        self.assertIsNotNone(self.screen.process)
        self.tick(night=True)
        self.screen.start.assert_called_once()

    def test_new_address_needs_a_new_browser_when_it_stays(self):
        self.tick("browser ended", address="http://192.0.2.7:8020")
        self.assertEqual(self.screen.address, "http://192.0.2.7:8020")
        self.screen.start.reset_mock()
        self.screen.process = mock.Mock()
        for address in [None] * 10 + ["http://192.0.2.8:8020"] * (kiosk.ADDRESS_ROUNDS - 1):
            self.tick(address=address)
        self.screen.start.assert_not_called()
        self.tick(address="http://192.0.2.8:8020")
        self.screen.start.assert_called_once()
        self.assertEqual(self.screen.address, "http://192.0.2.8:8020")


class Address(unittest.TestCase):
    def ask(self, ip, reachable):
        with mock.patch.object(kiosk.socket, "socket") as sock, \
                mock.patch.object(kiosk, "server_up", return_value=reachable):
            sock.return_value.__enter__.return_value.getsockname.return_value = (ip, 5)
            return kiosk.lan_address()

    def test_only_an_address_that_other_devices_can_open(self):
        self.assertEqual(self.ask("192.0.2.7", True), "http://192.0.2.7:8020")
        self.assertIsNone(self.ask("192.0.2.7", False))
        self.assertIsNone(self.ask("127.0.0.1", True))

    def test_no_network(self):
        with mock.patch.object(kiosk.socket, "socket", side_effect=OSError("unreachable")):
            self.assertIsNone(kiosk.lan_address())


if __name__ == "__main__":
    unittest.main()
