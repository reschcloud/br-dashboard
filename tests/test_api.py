# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
import json
import socket
import tempfile
import unittest
from http.client import HTTPConnection
from pathlib import Path

from backend import api


class Connection(HTTPConnection):
    def __init__(self, path):
        super().__init__("localhost", timeout=5)
        self.path = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.connect(self.path)


class Settings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        server = api.start(self.folder)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def ask(self, method, body=None, content_type="application/json"):
        connection = Connection(str(self.folder / "api.sock"))
        self.addCleanup(connection.close)
        connection.request(method, api.PATH, body, {"Content-Type": content_type})
        answer = connection.getresponse()
        return answer.status, json.loads(answer.read())

    def switches(self):
        return [part["on"] for part in self.ask("GET")[1].values() if isinstance(part, dict)]

    def test_on_until_somebody_switches_it_off(self):
        on = {"on": True, "host": None}
        self.assertEqual(self.ask("GET"), (200, {
            "auto_update": on, "os_update": on, "stations": None, "season": "auto"}))
        self.assertEqual(self.ask("PUT", '{"os_update": false}')[0], 200)
        self.assertEqual(self.switches(), [True, False])
        self.ask("PUT", '{"auto_update": false}')
        # setup.sh looks for '"name": false'
        self.assertEqual((self.folder / "settings.json").read_text(),
                         '{"auto_update": false, "os_update": false}')
        self.ask("PUT", '{"os_update": true}')
        self.assertEqual(self.switches(), [False, True])

    def test_stations_are_the_same_for_all_screens(self):
        wanted = ["OTSC1", "MARI1", "MARI1"]
        self.assertEqual(self.ask("PUT", json.dumps({"stations": wanted}))[1]["stations"], wanted)
        self.ask("PUT", '{"auto_update": false}')  # one setting does not change the other
        answer = self.ask("GET")[1]
        self.assertEqual((answer["stations"], answer["auto_update"]["on"]), (wanted, False))
        for bad in (None, "OTSC1", [], ["A", "B"],
                    ["A", "B", 1], ["A", "B", ""], ["A", "B", "x" * 41], ["A", "B", "\n"]):
            self.assertEqual(self.ask("PUT", json.dumps({"stations": bad}))[0], 400, bad)
        self.assertEqual(self.ask("GET")[1]["stations"], wanted)
        (self.folder / "settings.json").write_text('{"stations": [1]}')
        self.assertIsNone(self.ask("GET")[1]["stations"])

    def test_season(self):
        snapshot = {"season": "summer"}
        self.assertTrue(api.summer(self.folder, snapshot))
        self.assertEqual(self.ask("PUT", '{"season": "winter"}')[1]["season"], "winter")
        self.ask("PUT", '{"os_update": true}')
        self.assertFalse(api.summer(self.folder, snapshot))
        for bad in ('"spring"', "true", "[]", "null"):
            self.assertEqual(self.ask("PUT", f'{{"season": {bad}}}')[0], 400, bad)
        self.ask("PUT", '{"season": "auto"}')
        self.assertTrue(api.summer(self.folder, snapshot))

    def test_other_content_is_refused(self):
        for body in ("", "no json", "[]", '{"auto_update": "yes"}', "{}", '{"other": true}', " " * 2000):
            self.assertEqual(self.ask("PUT", body)[0], 400, body[:30])
        # a form of another website
        self.assertEqual(self.ask("PUT", '{"auto_update": true}', "text/plain")[0], 415)
        self.assertFalse((self.folder / "settings.json").exists())

    def test_report_of_the_host(self):
        file = self.folder / "update.json"
        file.write_text('{"time": "2026-01-02T03:04:05Z", "result": "failed", "version": "1.2.3"}')
        self.assertEqual(self.ask("GET")[1]["auto_update"]["host"],
                         {"time": "2026-01-02T03:04:05Z", "result": "failed", "version": "1.2.3",
                          "reboot": False})
        for broken in ("", "[]", '{"time": 5, "result": "ready"}', '{"time": "x", "result": "ready"}'):
            file.write_text(broken)
            self.assertIsNone(self.ask("GET")[1]["auto_update"]["host"], broken)

    def test_restart_is_needed_until_the_device_restarts(self):
        for time, needed in (("2100-01-01T00:00:00Z", True), ("2001-01-01T00:00:00Z", False)):
            (self.folder / "os-update.json").write_text(
                json.dumps({"time": time, "result": "updated", "reboot": True}))
            self.assertEqual(self.ask("GET")[1]["os_update"]["host"]["reboot"], needed)


if __name__ == "__main__":
    unittest.main()
