# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
import gzip
import io
import json
import tempfile
import unittest
import urllib.error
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
        self.assertEqual(s["windchill"], -8)

    def test_windchill(self):
        # values of the tables of Environment Canada
        for temp, wind, felt in ((-10, 20, -18), (0, 40, -7), (-20, 60, -36), (5, 10, 3)):
            self.assertEqual(sources.windchill(temp, wind), felt, (temp, wind))
        self.assertEqual(sources.windchill(-5, 0), -5)
        self.assertAlmostEqual(sources.windchill(-10, 4.9), sources.windchill(-10, 5), delta=1)
        for temp, humidity, felt in ((32.2, 70, 41), (35, 40, 37), (40, 10, 38)):  # table of the NWS
            self.assertAlmostEqual(sources.felt(temp, 5, humidity), felt, delta=1)
        self.assertEqual((sources.felt(18.4, None, None), sources.felt(0, 40, 90)), (18, -7))
        self.assertEqual((sources.felt(5, None, 50), sources.felt(30, 5, None), sources.felt(None, 5, 5)),
                         (None, None, None))
        for temp, wind in ((10.1, 50), (None, 50), (-5, None)):
            self.assertIsNone(sources.windchill(temp, wind))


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


class Warnings(unittest.TestCase):
    def parse(self, warnings=(), everywhere=()):
        doc = {"properties": {"location": {"properties": {"gemeindenr": 31408, "name": "Mitterbach"}},
                              "warnings": [{"properties": w} for w in warnings]}}
        return sources.parse_warnings(
            {"de": doc, "en": doc}, {"features": [{"properties": p} for p in everywhere]})

    def test_texts_and_short_warnings_of_thunderstorms(self):
        raw = {"wtype": 1, "wlevel": 2, "start": "1798819200", "end": "1798862400"}
        storm = {"wtype": 5, "wlevel": 1, "start": 1798819200, "end": 1798822800}
        found = self.parse(
            [{"rawinfo": raw, "meteotext": "Sturm.", "auswirkungen": "*  A\r\n* B", "empfehlungen": None}],
            [{**raw, "gemeinden": ["31408"]}, {**storm, "gemeinden": ["1", "31408"]},
             {**storm, "wlevel": 3, "gemeinden": ["1"]}, {**storm, "wlevel": 0, "gemeinden": ["31408"]}])
        self.assertEqual(found["place"], "Mitterbach")
        self.assertEqual([(w["type"], w["level"], w["start"]) for w in found["list"]],
                         [(1, 2, "2027-01-01T16:00:00Z"), (5, 1, "2027-01-01T16:00:00Z")])
        self.assertEqual(found["list"][0]["de"], {"text": "Sturm.", "effects": ["A", "B"], "advice": []})
        self.assertEqual(self.parse()["list"], [])

    def test_warning_that_cannot_be_read_is_not_skipped(self):
        for bad in ({"wlevel": 4}, {"start": "soon"}, {"wtype": None}):
            raw = {"wtype": 1, "wlevel": 2, "start": "1798819200", "end": "1798862400", **bad}
            with self.assertRaises((TypeError, ValueError)):
                self.parse([{"rawinfo": raw}])
        with self.assertRaises(KeyError):
            sources.parse_warnings({"de": {"type": "error"}}, {"features": []})

    def test_no_bulletin_is_not_a_failure_of_the_server(self):
        def http(code):
            return urllib.error.HTTPError("url", code, "", {}, io.BytesIO())
        empty = json.dumps({"bulletins": []}).encode(), None
        for effect, error in (([http(404)], sources.NoBulletin), ([empty], sources.NoBulletin),
                              ([http(503)], urllib.error.HTTPError), ([OSError()], OSError)):
            with mock.patch.object(sources, "fetch", side_effect=effect), self.assertRaises(error):
                sources.get_bulletin(None, None)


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
            sources, WEBCAMS={"A": "url"}, find_webcams=mock.Mock(), fetch=mock.Mock(side_effect=answers),
        ):
            if old:
                sources.write(Path(tmp) / "webcams" / "A.jpg", b"old")
            return sources.get_webcams(old, Path(tmp))

    def test_second_request_when_the_time_is_missing(self):
        answers = [(b"\xff\xd8", None), (b"\xff\xd8", "T")]
        self.assertEqual(self.fetch(answers), ([{"id": "A", "time": "T"}], "T"))

    def test_second_try_while_the_camera_uploads(self):
        with mock.patch.object(sources, "UPLOAD_S", 0):
            cams, _ = self.fetch([(b"", "T1"), (b"\xff\xd8", "T2")])
        self.assertEqual(cams, [{"id": "A", "time": "T2"}])

    def test_all_cameras_down_is_a_failure(self):
        with self.assertRaises(ValueError):
            self.fetch([OSError("down")])

    def test_one_camera_down_keeps_its_time(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch("builtins.print"), mock.patch.multiple(
            sources, WEBCAMS={"A": "a", "B": "b"}, find_webcams=mock.Mock(),
            UPLOAD_S=0, fetch=lambda url: (b"\xff\xd8", "T2") if url == "a" else (b"<html>", "T2"),
        ):
            sources.write(Path(tmp) / "webcams" / "B.jpg", b"old")
            cams, time = sources.get_webcams([{"id": "B", "time": "T1"}], Path(tmp))
        self.assertEqual((cams, time), ([{"id": "A", "time": "T2"}, {"id": "B", "time": "T1"}], "T2"))


class WebcamPage(unittest.TestCase):
    """The list of cameras comes from the page of the operator (ADR 0018)."""

    IMG = '<a href="x"><img alt="{}" src="{}"></a>'
    HOST = "https://kamerastream.noevog.at/media/Kamerastream/bbm/"

    def setUp(self):
        for patch in (mock.patch.multiple(sources, WEBCAMS=sources.WEBCAMS, WEBCAM_LABELS={}),
                      mock.patch.object(sources, "log")):
            patch.start()
            self.addCleanup(patch.stop)

    def test_new_and_removed_cameras(self):
        page = "".join(self.IMG.format(*x) for x in (
            ("Neu &amp; gut", self.HOST + "Neue-Kamera.jpg"),
            ("Talstation", self.HOST + "Talstation01_VGA.jpg"),
            ("Logo", "/logo.jpg"), ("Fremd", "https://example.org/kamerastream/x.jpg"), ("", "")))
        with mock.patch.object(sources, "fetch", return_value=(page.encode(), None)):
            sources.find_webcams()
        self.assertEqual(list(sources.WEBCAMS), ["Talstation01_VGA", "Neue_Kamera", "Huettenkogel"])
        self.assertEqual(sources.WEBCAMS["Neue_Kamera"], self.HOST + "Neue-Kamera.jpg")
        self.assertEqual(sources.WEBCAM_LABELS, {"Neue_Kamera": {"name": "Neu & gut"}})

    def test_page_without_cameras_or_no_answer_keeps_the_last_list(self):
        before = sources.WEBCAMS
        for answer in ({"return_value": (b"<h1>Wartung</h1>", None)}, {"side_effect": OSError("down")}):
            with mock.patch.object(sources, "fetch", **answer):
                sources.find_webcams()
            self.assertEqual(sources.WEBCAMS, before)

    def test_own_cameras_are_added_and_images_of_removed_ones_deleted(self):
        label = {"name": "Haus", "source": "example.org"}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.multiple(
            sources, WEBCAMS={"A": "a"}, OWN_WEBCAMS={"own_1": "b"}, WEBCAM_LABELS={"own_1": label},
            find_webcams=mock.Mock(), fetch=lambda _: (b"\xff\xd8", "T"),
        ):
            sources.write(Path(tmp) / "webcams" / "gone.jpg", b"old")
            cams, _ = sources.get_webcams(None, Path(tmp))
            left = sorted(p.name for p in (Path(tmp) / "webcams").iterdir())
        self.assertEqual(cams, [{"id": "A", "time": "T"}, {"id": "own_1", "time": "T", **label}])
        self.assertEqual(left, ["A.jpg", "own_1.jpg"])


class OwnSources(unittest.TestCase):
    """data/sources.toml (ADR 0018)."""

    def configure(self, content):
        """The sources that are in use with this file, and the messages."""
        with tempfile.TemporaryDirectory() as tmp, mock.patch.multiple(
            sources, BULLETIN=sources.BULLETIN, STATIONS=sources.STATIONS, OWN_WEBCAMS={}, WEBCAM_LABELS={},
        ), mock.patch.object(sources, "log") as log:
            if content is not None:
                (Path(tmp) / "sources.toml").write_bytes(content.encode())
            sources.configure(Path(tmp))
            messages = "\n".join(c.args[0] for c in log.call_args_list)
            return (sources.BULLETIN, sources.STATIONS, sources.OWN_WEBCAMS, sources.WEBCAM_LABELS), messages

    def test_without_the_file_and_with_a_broken_file_the_built_in_sources_stay(self):
        built_in = (sources.BULLETIN, sources.STATIONS, {}, {})
        self.assertEqual(self.configure(None), (built_in, ""))
        for broken in ("[webcams", 'webcams = "https://example.org/a.jpg"', '[webcams]\nA = 5',
                       'stations = "https://example.org"', "stations = [5]", 'bulletin = "https://example.org/"'):
            found, messages = self.configure(broken)
            self.assertEqual(found, built_in, broken)
            self.assertIn("FAILED", messages, broken)

    def test_own_webcams_in_their_order(self):
        (_, _, cams, labels), messages = self.configure("""\ufeff[webcams]
            "Zum Öffnen" = "http://192.168.1.9/z.jpg"
            Falsch = "file:///etc/passwd"
            A = "https://example.org/a.jpg?key=secret"
        """)
        self.assertEqual(list(cams.values()), ["http://192.168.1.9/z.jpg", "https://example.org/a.jpg?key=secret"])
        self.assertEqual(list(labels.values()), [{"name": "Zum Öffnen", "source": "192.168.1.9"},
                                                 {"name": "A", "source": "example.org"}])
        for cam in cams:
            self.assertRegex(cam, r"^\w+$")  # docker/nginx.conf serves only these names
        self.assertIn("webcam Falsch", messages)
        self.assertNotIn("secret", messages)

    def test_number_of_webcams_is_limited(self):
        lines = [f'"{i}" = "https://example.org/{i}.jpg"' for i in range(30)]
        (_, _, cams, _), _ = self.configure("[webcams]\n" + "\n".join(lines))
        self.assertEqual(len(cams), sources.MAX_OWN)

    def test_example_changes_nothing_and_names_the_built_in_sources(self):
        example = sources.EXAMPLE.read_text()
        found, messages = self.configure(example)
        self.assertEqual(found, (sources.BULLETIN, sources.STATIONS, {}, {}))
        self.assertNotIn("FAILED", messages)
        for url in (sources.BULLETIN, *sources.STATIONS):
            self.assertIn(f'"{url}"', example)

    def test_example_is_renewed_and_the_own_file_stays(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "sources.toml").write_text("mine")
            (folder / "sources.example.toml").write_text("old")
            sources.write_example(folder)
            self.assertEqual((folder / "sources.example.toml").read_bytes(), sources.EXAMPLE.read_bytes())
            self.assertEqual((folder / "sources.toml").read_text(), "mine")


if __name__ == "__main__":
    unittest.main()
