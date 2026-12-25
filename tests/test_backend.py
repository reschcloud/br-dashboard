# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
import json
import os
import tempfile
import time
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

from backend import __main__ as backend


class Fetches(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        patch = mock.patch("builtins.print")
        patch.start()
        self.addCleanup(patch.stop)

    def read(self):
        return json.loads((self.folder / "snapshot.json").read_text())

    def test_failed_source_keeps_previous_data(self):
        store = backend.Store(self.folder)
        with mock.patch.dict(backend.SOURCES, stations=lambda *_: ([1], "T")):
            self.assertTrue(backend.run("stations", store))
        generated = self.read()["generated"]
        self.assertIsNotNone(generated)
        with mock.patch.dict(backend.SOURCES, stations=mock.Mock(side_effect=OSError("down"))):
            self.assertFalse(backend.run("stations", store))
        self.assertEqual(self.read()["stations"], {"ok": False, "time": "T", "data": [1]})
        self.assertEqual(self.read()["generated"], generated)

    def test_stored_data_is_not_published_after_a_start(self):
        (self.folder / "snapshot.json").write_text('{"stations": {"ok": true, "time": "T", "data": [1]}}')
        backend.Store(self.folder).write()
        self.assertEqual(self.read()["stations"], {"ok": False, "time": None, "data": None})

    def test_value_that_is_not_json_does_not_end_the_loop(self):
        store = backend.Store(self.folder)
        with mock.patch.dict(backend.SOURCES, stations=lambda *_: ([float("nan")], "T")):
            self.assertFalse(backend.run("stations", store))

    def test_source_that_is_off_has_no_data(self):
        with mock.patch.dict(os.environ, BRD_FETCH_WEBCAMS="off"):
            backend.Store(self.folder).write()
        self.assertEqual(self.read()["webcams"], {"ok": True, "off": True, "time": None, "data": None})

    def test_fetch_that_hangs_ends_the_process(self):
        hang = {name: lambda *_: time.sleep(5) for name in backend.SOURCES}
        with mock.patch.dict(backend.SOURCES, hang), mock.patch.object(backend, "STUCK_S", -1), \
                mock.patch.object(backend, "give_up", side_effect=SystemExit) as give_up:
            with self.assertRaises(SystemExit):
                backend.serve(backend.Store(self.folder))
        self.assertIn("no answer", give_up.call_args[0][0])


class Pause(unittest.TestCase):
    def test_retries_get_slower_up_to_the_interval(self):
        pauses = [backend.pause("stations", n, None) for n in (1, 2, 5, 6, 5000)]
        self.assertEqual(pauses, [30, 60, 480, 600, 600])
        self.assertEqual(backend.pause("bulletin", 9, None), 300)

    def test_bulletin_is_fetched_often_when_the_next_one_is_due(self):
        now = datetime(2026, 1, 2, 16, tzinfo=UTC)
        for hours, seconds in ((1, 3600), (22.9, 3600), (23.5, 300), (30, 300)):
            published = (now - timedelta(hours=hours)).isoformat()
            self.assertEqual(backend.pause("bulletin", 0, published, now), seconds)


if __name__ == "__main__":
    unittest.main()
