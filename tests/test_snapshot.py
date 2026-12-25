# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import snapshot


class Station(unittest.TestCase):
    def test_units_and_missing_values(self):
        s = snapshot.parse_station({
            "geometry": {"coordinates": [15.18, 47.85, 1520]},
            "properties": {"shortName": "T", "name": "Test", "date": "2026-01-01 10:00:00+00:00",
                           "TA": 272.15, "RH": 0.9, "VW": 10, "VW_MAX": -999, "HS": 0.71},
        })
        self.assertEqual((s["temp"], s["humidity"], s["wind"], s["snow"]), (-1.0, 90, 36, 71))
        self.assertEqual((s["gust"], s["new24"]), (None, None))
        self.assertEqual(s["time"], "2026-01-01T10:00:00Z")


class Bulletin(unittest.TestCase):
    DOC = {"bulletins": [{
        "regions": [{"regionID": "AT-03-01-01", "name": "Ybbstaler Alpen"}],
        "publicationTime": "2026-01-01T16:00:00Z",
        "validTime": {"startTime": "2026-01-01T16:00:00Z", "endTime": "2026-01-02T16:00:00Z"},
        "dangerRatings": [{"mainValue": "considerable", "elevation": {"lowerBound": "1400"}}],
    }]}

    def test_minimal_bulletin(self):
        b = snapshot.parse_bulletin(self.DOC)
        self.assertEqual(b["ratings"], [{"level": 3, "period": "all_day", "from": "1400", "to": None}])
        self.assertEqual((b["problems"], b["weather"]), ([], None))

    def test_unknown_region(self):
        with self.assertRaises(ValueError):
            snapshot.parse_bulletin(self.DOC, "AT-99")


class Webcams(unittest.TestCase):
    def test_second_request_when_the_time_is_missing(self):
        answers = [(b"\xff\xd8", None), (b"\xff\xd8", "T")]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.multiple(
            snapshot, DATA=Path(tmp), WEBCAMS={"Cam": "url"}, fetch=mock.Mock(side_effect=answers),
        ):
            self.assertEqual(snapshot.get_webcams(), ([{"id": "Cam", "time": "T"}], "T"))


class Failures(unittest.TestCase):
    def test_failed_source_keeps_previous_data(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(snapshot, "DATA", Path(tmp)):
            old = {"webcams": {"ok": True, "time": "T", "data": {"x": 1}}}
            (Path(tmp) / "snapshot.json").write_text(json.dumps(old))
            with mock.patch.multiple(
                snapshot,
                get_bulletin=lambda: ({}, "now"), get_stations=lambda: ([], "now"),
                get_webcams=mock.Mock(side_effect=OSError("down")),
            ), mock.patch("builtins.print"):
                self.assertEqual(snapshot.main(), 1)
            new = json.loads((Path(tmp) / "snapshot.json").read_text())
            self.assertEqual(new["webcams"], {"ok": False, "time": "T", "data": {"x": 1}})
            self.assertTrue(new["stations"]["ok"])


if __name__ == "__main__":
    unittest.main()
