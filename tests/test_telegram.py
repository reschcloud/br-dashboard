# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
import io
import json
import os
import tempfile
import unittest
import urllib.error
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

from backend import telegram

TOKEN = "123:secret-token"
SETTINGS = (TOKEN, ["1", "2"])


def ago(hours):
    return (datetime.now(UTC) - timedelta(hours=hours)).isoformat()


class Config(unittest.TestCase):
    def config(self, **values):
        with mock.patch.dict(os.environ, {f"BRD_TELEGRAM{k}": v for k, v in values.items()}, clear=True):
            return telegram.config()

    def test_nothing_is_sent_until_both_are_set(self):
        self.assertIsNone(self.config())
        self.assertIsNone(self.config(_TOKEN="", _CHAT_IDS=""))
        self.assertIsNone(self.config(**{"": "off"}, _TOKEN=TOKEN, _CHAT_IDS="1"))
        self.assertEqual(self.config(_TOKEN=TOKEN, _CHAT_IDS="1, -100"), (TOKEN, ["1", "-100"]))

    def test_wrong_setting_does_not_show_the_token(self):
        for values in ({"_TOKEN": TOKEN}, {"_CHAT_IDS": "1"}, {"_TOKEN": TOKEN + " x", "_CHAT_IDS": "1"},
                       {"_TOKEN": TOKEN, "_CHAT_IDS": "me"}):
            with self.assertRaises(ValueError) as e:
                self.config(**values)
            self.assertNotIn("secret", str(e.exception))


class Messages(unittest.TestCase):
    def test_format(self):
        with mock.patch.dict(os.environ, BRD_NAME="hut <1>"):
            self.assertEqual(telegram.format_message("error", "a & b"),
                             "<b>BR Dashboard</b> · hut &lt;1&gt;\n❌ a &amp; b")

    def test_errors_do_not_show_the_token(self):
        url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        errors = [urllib.error.HTTPError(url, 401, url, {}, io.BytesIO()), OSError(url)]
        with mock.patch.object(telegram.urllib.request, "urlopen", side_effect=errors):
            self.assertEqual(telegram.send(SETTINGS, "info", "x"), {"1": "HTTP 401", "2": "OSError"})


class Watch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.now = 0
        self.sent = []
        self.errors = {}
        self.free = 10 ** 12
        self.store = mock.Mock(folder=Path(tmp.name), snapshot={
            "bulletin": {"time": ago(1), "data": {"de": {}}}, "stations": {"time": ago(1), "data": [1]},
            "webcams": {"time": ago(1), "data": [{"id": "A_VGA", "time": ago(1)},
                                                 {"id": "own_1", "name": "Haus", "time": ago(1)}]}})
        for patch in (
            mock.patch.object(telegram, "send", side_effect=self.send),
            mock.patch.object(telegram.time, "clock_gettime", side_effect=lambda _: self.now),
            mock.patch.object(telegram.shutil, "disk_usage", side_effect=lambda _: mock.Mock(free=self.free)),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        self.start()

    def start(self):
        self.watch = telegram.Watch(SETTINGS, self.store, mock.Mock())

    def send(self, _, status, text):
        if len(self.errors) < 2:
            self.sent.append((status, text))
        return self.errors

    def later(self, seconds=telegram.GRACE_S):
        """What is sent in the next round and in the one after the grace time."""
        self.sent.clear()
        self.watch.check()
        self.now += seconds
        self.pause = self.watch.check()
        return list(self.sent)

    def test_no_message_without_a_problem_or_for_a_short_one(self):
        self.assertEqual(self.later(), [])
        self.store.snapshot["stations"]["time"] = ago(3)
        self.assertEqual(self.later(telegram.GRACE_S - 1), [])
        self.store.snapshot["stations"]["time"] = ago(0)
        self.assertEqual(self.later(), [])

    def test_problem_and_recovery_are_reported_once_also_across_a_restart(self):
        self.store.snapshot["stations"]["time"] = ago(3)
        self.assertEqual(self.later(), [("error", "Station values: out of date (3 h old)")])
        self.assertEqual(self.later(), [])
        self.start()
        self.assertEqual(self.later(), [])
        self.store.snapshot["stations"]["time"] = ago(0)
        self.assertEqual(self.later(), [("ok", "Station values: current again")])
        self.start()
        self.assertEqual(self.later(), [])

    def test_single_webcam_then_all_then_none(self):
        cams = self.store.snapshot["webcams"]
        cams["data"][1]["time"] = ago(5)
        self.assertEqual(self.later(), [("warn", "Webcam 'Haus': no current image")])
        full = dict(cams)
        cams.update(data=None, time=None)  # after a start
        self.assertEqual(self.later(), [("error", "Webcam images: no data")])
        cams.update(full)
        self.assertEqual(self.later(), [("ok", "Webcam images: current again")])
        cams["data"].pop()  # removed from the list: no recovery
        self.assertEqual(self.later(), [])
        self.assertEqual(self.watch.reported, set())

    def test_source_that_is_off(self):
        self.store.snapshot["bulletin"] = {"off": True, "time": None, "data": None}
        self.assertEqual(self.later(), [])

    def test_only_the_sources_of_the_season(self):
        self.store.snapshot |= {"season": "winter", "warnings": {"time": None, "data": None}}
        self.assertEqual(self.later(), [])
        self.store.snapshot |= {"season": "summer", "bulletin": {"time": ago(90), "data": {"de": {}}}}
        self.assertEqual(self.later(), [("error", "Weather warnings: no data")])
        self.store.snapshot["warnings"] = {"time": ago(0), "data": {"list": []}}  # no warning is data
        self.assertEqual(self.later(), [("ok", "Weather warnings: current again")])

    def test_disk_and_updates(self):
        self.free = 100 * 1024 ** 2
        report = {"time": "2100-01-01T00:00:00Z", "result": "failed", "version": "1.2.3"}
        (self.store.folder / "update.json").write_text(json.dumps(report))
        (self.store.folder / "os-update.json").write_text(
            json.dumps({**report, "result": "updated", "reboot": True}))
        self.assertEqual(self.later(), [
            ("error", "Update of the app to 1.2.3: failed"),
            ("warn", "Disk almost full: 100 MB free; Restart the device to complete the security updates")])
        self.free = 10 ** 12
        (self.store.folder / "update.json").write_text(json.dumps({**report, "result": "current"}))
        self.assertEqual(self.later(), [("ok", "Disk: enough space again; Update of the app: works again")])

    def test_message_that_does_not_arrive_is_sent_later(self):
        self.store.snapshot["stations"]["time"] = ago(3)
        self.errors = {"1": "OSError", "2": "OSError"}
        self.assertEqual(self.later(), [])
        self.assertGreater(self.pause, telegram.CHECK_S)
        self.errors = {"2": "HTTP 403"}  # one wrong chat must not repeat the message in the other
        self.assertEqual(len(self.later()), 1)
        self.assertEqual(self.later(), [])


if __name__ == "__main__":
    unittest.main()
