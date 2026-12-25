# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend import sources


class Station(unittest.TestCase):
    def test_units_and_missing_values(self):
        s = sources.parse_station({
            "geometry": {"coordinates": [15.18, 47.85, 1520]},
            "properties": {"shortName": "T", "name": "Test", "date": "2026-01-01 10:00:00+00:00",
                           "TA": 272.15, "RH": 0.9, "VW": 10, "VW_MAX": -999, "HS": 0.71},
        })
        self.assertEqual((s["temp"], s["humidity"], s["wind"], s["snow"]), (-1.0, 90, 36, 71))
        self.assertEqual((s["gust"], s["new24"]), (None, None))
        self.assertEqual(s["time"], "2026-01-01T10:00:00Z")


    def test_bad_station_is_skipped_and_far_station_dropped(self):
        def feature(name, lat=47.8, **values):
            return {"geometry": {"coordinates": [15.2, lat, 1000]},
                    "properties": {"shortName": name, "name": name, "date": "2026-01-01T10:00:00Z", **values}}

        features = [feature("near", TA=float("nan")), feature("far", lat=49), feature("bad", TA="warm"),
                    feature("naive", date="2026-01-01T10:00:00"), {"geometry": None, "properties": {}}]
        answer = json.dumps({"features": features}).encode()
        with mock.patch.object(sources, "STATIONS", ["url"]), mock.patch("builtins.print"), \
                mock.patch.object(sources, "fetch", return_value=(answer, None)):
            stations, _ = sources.get_stations(None, None)
        self.assertEqual([(s["id"], s["temp"]) for s in stations], [("near", None)])


class Answers(unittest.TestCase):
    def test_small_answer_that_unpacks_to_a_large_one(self):
        self.assertEqual(sources.unpack(gzip.compress(b"x")), b"x")
        with mock.patch.object(sources, "MAX_BYTES", 1000), self.assertRaises(ValueError):
            sources.unpack(gzip.compress(bytes(100_000)))

    def test_redirect_into_the_home_network(self):
        for url in ("https://127.0.0.1/", "https://192.168.1.1/", "http://example.org/", "file:///etc/passwd"):
            with self.assertRaises(ValueError):
                sources.Redirects().redirect_request(None, None, 302, "", {}, url)


class Bulletin(unittest.TestCase):
    DOC = {"bulletins": [{
        "regions": [{"regionID": "AT-03-01-01", "name": "Ybbstaler Alpen"}],
        "publicationTime": "2026-01-01T16:00:00Z",
        "validTime": {"startTime": "2026-01-01T16:00:00Z", "endTime": "2026-01-02T16:00:00Z"},
        "dangerRatings": [{"mainValue": "considerable", "elevation": {"lowerBound": "1400"}}],
    }]}

    def test_minimal_bulletin(self):
        b = sources.parse_bulletin(self.DOC)
        self.assertEqual(b["ratings"], [{"level": 3, "period": "all_day", "from": "1400", "to": None}])
        self.assertEqual((b["problems"], b["weather"]), ([], None))

    def test_empty_fields_and_bad_time(self):
        b = {**self.DOC["bulletins"][0], "avalancheActivity": None,
             "avalancheProblems": [{"problemType": "wind_slab", "aspects": None}]}
        self.assertEqual(sources.parse_bulletin({"bulletins": [b]})["problems"][0]["aspects"], [])
        for bad in (None, "today", "2026-01-01T16:00:00"):
            with self.assertRaises((TypeError, ValueError)):
                sources.parse_bulletin({"bulletins": [{**b, "publicationTime": bad}]})

    def test_unknown_region(self):
        with self.assertRaises(ValueError):
            sources.parse_bulletin(self.DOC, "AT-99")


class Webcams(unittest.TestCase):
    def fetch(self, answers, old=None):
        with tempfile.TemporaryDirectory() as tmp, mock.patch("builtins.print"), mock.patch.multiple(
            sources, WEBCAMS={"A": "url"}, fetch=mock.Mock(side_effect=answers),
        ):
            if old:
                sources.write(Path(tmp) / "webcams" / "A.jpg", b"old")
            return sources.get_webcams(old, Path(tmp))

    def test_second_request_when_the_time_is_missing(self):
        answers = [(b"\xff\xd8", None), (b"\xff\xd8", "T")]
        self.assertEqual(self.fetch(answers), ([{"id": "A", "time": "T"}], "T"))

    def test_all_cameras_down_is_a_failure(self):
        with self.assertRaises(ValueError):
            self.fetch([OSError("down")])

    def test_one_camera_down_keeps_its_time(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch("builtins.print"), mock.patch.multiple(
            sources, WEBCAMS={"A": "a", "B": "b"},
            fetch=lambda url: (b"\xff\xd8", "T2") if url == "a" else (b"<html>", "T2"),
        ):
            sources.write(Path(tmp) / "webcams" / "B.jpg", b"old")
            cams, time = sources.get_webcams([{"id": "B", "time": "T1"}], Path(tmp))
        self.assertEqual((cams, time), ([{"id": "A", "time": "T2"}, {"id": "B", "time": "T1"}], "T2"))


if __name__ == "__main__":
    unittest.main()
