# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
import json
import os
import tempfile
import threading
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

    def test_name_of_the_installation(self):
        for value, name in (("", None), (" Hütte ", "Hütte")):
            with mock.patch.dict(os.environ, BRD_NAME=value):
                backend.Store(self.folder).write()
            self.assertEqual(self.read()["name"], name)

    def test_logo_of_the_operator(self):
        backend.Store(self.folder).write()
        self.assertIsNone(self.read()["logo"])
        for name in ("logo.jpg", "logo.svg"):  # the first one of the list counts
            (self.folder / name).touch()
            os.utime(self.folder / name, (5, 5))
            backend.clean_up(self.folder)
            backend.Store(self.folder).write()
            self.assertEqual(self.read()["logo"], f"data/{name}?t=5")

    def test_value_that_is_not_json_does_not_end_the_loop(self):
        store = backend.Store(self.folder)
        with mock.patch.dict(backend.SOURCES, stations=lambda *_: ([float("nan")], "T")):
            self.assertFalse(backend.run("stations", store))

    def test_source_that_is_off_has_no_data(self):
        with mock.patch.dict(os.environ, BRD_FETCH_WEBCAMS="off"):
            backend.Store(self.folder).write()
        self.assertEqual(self.read()["webcams"], {"ok": True, "off": True, "time": None, "data": None})

    def test_fetch_that_hangs_ends_the_process(self):
        running = threading.Barrier(len(backend.SOURCES) + 1, timeout=10)

        def hangs(*_):
            running.wait()
            time.sleep(60)
        hang = dict.fromkeys(backend.SOURCES, hangs)
        with mock.patch.dict(backend.SOURCES, hang), mock.patch.object(backend, "STUCK_S", -1), \
                mock.patch.object(backend, "give_up", side_effect=SystemExit) as give_up:
            with self.assertRaises(SystemExit):
                backend.serve(backend.Store(self.folder))
            running.wait()  # a thread that starts later would find the real sources
        self.assertIn("no answer", give_up.call_args[0][0])

    def test_start_deletes_what_nothing_overwrites(self):
        cam = next(iter(backend.sources.WEBCAMS))
        (self.folder / "webcams").mkdir()
        for name in (f"webcams/{cam}.jpg", "webcams/gone.jpg", "webcams/x.jpg.tmp", "snapshot.json.tmp",
                     "settings.json"):
            (self.folder / name).touch()
        backend.clean_up(self.folder)
        left = {str(p.relative_to(self.folder)) for p in self.folder.rglob("*") if p.is_file()}
        self.assertEqual(left, {f"webcams/{cam}.jpg", "settings.json"})
        with mock.patch.dict(os.environ, BRD_FETCH_WEBCAMS="off"):
            backend.clean_up(self.folder)
        self.assertEqual(list((self.folder / "webcams").iterdir()), [])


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

    def test_suspend_counts_as_waiting(self):
        clock = mock.Mock(side_effect=[0, 0, 80_000])  # a day of suspend during the first short sleep
        with mock.patch.object(backend.time, "clock_gettime", clock), \
                mock.patch.object(backend.time, "sleep") as sleep:
            backend.wait(3600)
        sleep.assert_called_once_with(15)


if __name__ == "__main__":
    unittest.main()
