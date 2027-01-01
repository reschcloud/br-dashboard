# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""The public sources: fetch, convert the units, return (data, time of the data)."""

import hashlib
import ipaddress
import json
import math
import os
import re
import socket
import time
import tomllib
import urllib.error
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

LAT, LON = 47.8072, 15.2497  # Gemeindealpe summit
RADIUS_KM = 20
REGION = "AT-03-01-01"  # Ybbstaler Alpen

BULLETIN = "https://static.at-03.lawinen-warnung.eu/bulletins/latest/AT-03_{lang}_CAAMLv6.json"
STATIONS = [
    "https://lawinen.at/smet/noe/stations_noe.geojson",
    "https://lawinen.at/smet/stm/stations_stm.geojson",
]
# Official weather warnings of GeoSphere Austria (ADR 0024): with texts for one municipality, and the
# list for all of Austria, which also has the automatic warnings of thunderstorms.
WARNINGS = f"https://warnungen.zamg.at/wsapp/api/getWarningsForCoords?lon={LON}&lat={LAT}&lang={{lang}}"
WARNINGS_ALL = "https://warnungen.zamg.at/wsapp/api/getWarnstatus"
# The cameras of the Gemeindealpe come from this page, so that a change there needs no release.
WEBCAM_PAGE = "https://www.gemeindealpe.at/webcams"
GEMEINDEALPE = "https://kamerastream.noevog.at/media/Kamerastream/bbm/{}.jpg"
# In use until the page has answered; web/i18n has names for them.
KNOWN = {name: GEMEINDEALPE.format(name) for name in (
    "GipfelblickMittelstation_VGA", "PanoramaGipfelbahn_VGA", "PanoramaMittelstationVGA",
    "Terzerhaus_Panorama_VGA", "Terzerhaus_Terrasse_VGA", "Terzerhaus_Spielplatz_VGA",
    "Snowpark01_VGA", "Birkihang_VGA", "Talstation01_VGA",
)}
# Feratel camera 5008. Feratel itself does not serve its images to other sites.
HUETTENKOGEL = {"Huettenkogel": (
    "https://cs3.wettercomassets.com/thumbnails/variants/5785fdbd76f98/1200_675.jpg")}
WEBCAMS = KNOWN | HUETTENKOGEL
WEBCAM_LABELS = {}  # {id: {"name": …}} for new cameras, for own ones also "source": host
OWN_WEBCAMS = {}  # from OWN_SOURCES
OWN_SOURCES = "sources.toml"  # in data/, written by the operator (ADR 0018)
EXAMPLE = Path(__file__).with_name("sources.example.toml")
# All webcams must fit into STUCK_S of backend/__main__.py: up to three requests each.
MAX_FOUND, MAX_OWN, PARALLEL = 15, 15, 6
UPLOAD_S = 10
# The webcam server answers script user agents with 403.
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0"}

MAX_BYTES = 20 * 1024 * 1024  # no source is near this size
DEADLINE_S = 60  # for a whole answer; the time limit of urllib is per read
ASPECTS = {"N", "NE", "E", "SE", "S", "SW", "W", "NW"}

LEVELS = {"low": 1, "moderate": 2, "considerable": 3, "high": 4, "very_high": 5}


class NoBulletin(ValueError):
    """The server works, but the avalanche service publishes no bulletin: the season is over."""


class Redirects(urllib.request.HTTPRedirectHandler):
    """A source may redirect only to https and to the internet, never into the home network."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        found = socket.getaddrinfo(target.hostname, 443) if target.scheme == "https" else []
        if not found or not all(ipaddress.ip_address(a[4][0]).is_global for a in found):
            raise ValueError(f"redirect to {target.scheme}://{target.hostname} refused")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


OPENER = urllib.request.build_opener(Redirects)


def log(text):
    print(text, flush=True)


def host(url):
    """The host of a web address; ValueError for everything else."""
    parts = urlsplit(url) if isinstance(url, str) else None
    if not parts or parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("not a web address (https://…)")
    return parts.hostname


def configure(folder):
    """Read data/sources.toml: more webcams, other bulletin or stations (ADR 0018).

    An error in the file never stops the app: what cannot be used keeps the built-in source.
    """
    global BULLETIN, STATIONS
    try:
        # utf-8-sig: some editors put a mark at the start of the file
        own = tomllib.loads((folder / OWN_SOURCES).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return
    except (OSError, ValueError) as e:
        log(f"FAILED  {OWN_SOURCES}: {e}; the built-in sources stay")
        return
    for key in own.keys() - {"bulletin", "stations", "webcams"}:
        log(f"FAILED  {OWN_SOURCES}: unknown entry {key}")

    if "bulletin" in own:
        try:
            host(own["bulletin"])
            if "{lang}" not in own["bulletin"]:
                raise ValueError("{lang} is missing")
            BULLETIN = own["bulletin"]
        except ValueError as e:
            log(f"FAILED  {OWN_SOURCES}: bulletin: {e}; the built-in source stays")

    if "stations" in own:
        try:
            if not isinstance(own["stations"], list) or not own["stations"]:
                raise ValueError("not a list of web addresses")
            for url in own["stations"]:
                host(url)
            STATIONS = own["stations"]
        except ValueError as e:
            log(f"FAILED  {OWN_SOURCES}: stations: {e}; the built-in sources stay")

    webcams = own.get("webcams", {})
    if not isinstance(webcams, dict):
        log(f"FAILED  {OWN_SOURCES}: webcams: not a section [webcams]")
        webcams = {}
    for name, url in webcams.items():
        try:
            label = {"name": name, "source": host(url)}
        except ValueError as e:
            log(f"FAILED  {OWN_SOURCES}: webcam {name}: {e}")
            continue
        # The ID is a file name, and a new address must not inherit the image of the old one.
        cam = "own_" + hashlib.sha256(url.encode()).hexdigest()[:16]
        if len(OWN_WEBCAMS) == MAX_OWN and cam not in OWN_WEBCAMS:
            log(f"FAILED  {OWN_SOURCES}: only the first {MAX_OWN} webcams are used")
            break
        OWN_WEBCAMS[cam], WEBCAM_LABELS[cam] = url, label
    log(f"own     {OWN_SOURCES} is in use")


def write_example(folder):
    """Put the current template next to the file of the operator; write only after a change."""
    path, content = folder / EXAMPLE.name, EXAMPLE.read_bytes()
    if not path.exists() or path.read_bytes() != content:
        write(path, content)


def fetch(url):
    """Return (body, last_modified as ISO text or None)."""
    end = time.monotonic() + DEADLINE_S
    body = bytearray()
    with OPENER.open(urllib.request.Request(url, headers=HEADERS), timeout=20) as r:
        while chunk := r.read1(65536):
            body += chunk
            if len(body) > MAX_BYTES:
                raise ValueError("answer too large")
            if time.monotonic() > end:
                raise TimeoutError(f"answer not complete after {DEADLINE_S} s")
        modified = r.headers.get("Last-Modified")
    return unpack(bytes(body)), iso(parsedate_to_datetime(modified)) if modified else None


def unpack(body):
    if body[:2] != b"\x1f\x8b":
        return body
    body = zlib.decompressobj(31).decompress(body, MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("unpacked answer too large")
    return body


def iso(moment):
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def moment(text):
    """Check a time from a source; the page and the intervals rely on it."""
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        raise ValueError(f"time without time zone: {text}")
    return iso(parsed)


def number(value, factor=1.0, offset=0.0, digits=1):
    """Convert a raw value; missing values, the SMET nodata marker and NaN become None."""
    if value is None or float(value) == -999 or not math.isfinite(float(value)):
        return None
    return round(float(value) * factor + offset, digits)


def windchill(temp, wind):
    """Felt temperature in whole °C from °C and km/h: the index of the weather services of Canada and the USA.

    It is defined up to 10 °C; None above that or without wind values. Below 5 km/h the Canadian
    formula for light wind applies.
    """
    if temp is None or wind is None or temp > 10:
        return None
    if wind < 5:
        return round(temp + (0.1345 * temp - 1.59) / 5 * wind, 0)
    return round(13.12 + 0.6215 * temp + (0.3965 * temp - 11.37) * wind ** 0.16, 0)


def heat_index(temp, humidity):
    """Felt temperature in whole °C from 27 °C, by the formulas of the US weather service; otherwise None."""
    if temp is None or humidity is None or temp < 27:
        return None
    f, rh = temp * 1.8 + 32, humidity
    index = (f + 0.5 * (f + 61 + (f - 68) * 1.2 + rh * 0.094)) / 2
    if index >= 80:
        index = (-42.379 + 2.04901523 * f + 10.14333127 * rh - 0.22475541 * f * rh - 6.83783e-3 * f * f
                 - 5.481717e-2 * rh * rh + 1.22874e-3 * f * f * rh + 8.5282e-4 * f * rh * rh
                 - 1.99e-6 * f * f * rh * rh)
        if rh < 13 and f <= 112:
            index -= (13 - rh) / 4 * math.sqrt((17 - abs(f - 95)) / 17)
        elif rh > 85 and f <= 87:
            index += (rh - 85) / 10 * (87 - f) / 5
    return round((index - 32) / 1.8, 0)


def felt(temp, wind, humidity):
    """Wind chill when it is cold, heat index when it is hot, the temperature itself between them."""
    if temp is None:
        return None
    if temp <= 10:
        return windchill(temp, wind)
    return heat_index(temp, humidity) if temp >= 27 else round(temp, 0)


def distance_km(lat, lon):
    return math.hypot((lat - LAT) * 111.2, (lon - LON) * 111.2 * math.cos(math.radians(LAT)))


def elevation(item):
    e = item.get("elevation") or {}
    low, high = e.get("lowerBound"), e.get("upperBound")
    return {"from": str(low) if low else None, "to": str(high) if high else None}


def text(item, key, part):
    found = (item.get(key) or {}).get(part)
    return found if isinstance(found, str) else None


def parse_bulletin(doc, region=REGION):
    """NoBulletin if the service publishes nothing for the region."""
    for b in doc["bulletins"]:
        if region not in [r["regionID"] for r in b["regions"]]:
            continue
        tendency = (b.get("tendency") or [{}])[0]
        return {
            "region": next(r["name"] for r in b["regions"] if r["regionID"] == region),
            "published": moment(b["publicationTime"]),
            "valid_to": moment(b["validTime"]["endTime"]),
            "ratings": [
                {"level": LEVELS.get(d["mainValue"]), "period": d.get("validTimePeriod", "all_day"),
                 **elevation(d)}
                for d in b.get("dangerRatings") or []
            ],
            "problems": [
                {"type": str(p["problemType"]), **elevation(p),
                 "aspects": [a for a in p.get("aspects") or [] if a in ASPECTS]}
                for p in b.get("avalancheProblems") or []
            ],
            "highlights": text(b, "avalancheActivity", "highlights"),
            "activity": text(b, "avalancheActivity", "comment"),
            "snowpack": text(b, "snowpackStructure", "comment"),
            "weather": text(b, "weatherForecast", "comment"),
            "tendency": {"type": tendency.get("tendencyType"), "text": tendency.get("highlights")},
        }
    raise NoBulletin(f"region {region} is not in the bulletin")


def parse_station(feature):
    lon, lat, altitude = (feature["geometry"]["coordinates"] + [None])[:3]
    p = feature["properties"]
    temp, wind = number(p.get("TA"), offset=-273.15), number(p.get("VW"), 3.6)
    humidity = number(p.get("RH"), 100, digits=0)
    return {
        "id": str(p["shortName"]),
        "name": str(p["name"]).replace("Schneemessstation", "Schnee").replace("Windmessstation", "Wind"),
        "altitude": number(altitude, digits=0),
        "distance": round(distance_km(lat, lon), 1),
        "time": moment(p["date"]) if p.get("date") else None,
        "temp": temp,
        "windchill": windchill(temp, wind),
        "felt": felt(temp, wind, humidity),
        "humidity": humidity,
        "wind": number(p.get("VW"), 3.6, digits=0),
        "gust": number(p.get("VW_MAX"), 3.6, digits=0),
        "direction": number(p.get("DW"), digits=0),
        "snow": number(p.get("HS"), 100, digits=0),
        "new24": number(p.get("HSD_24"), 100, digits=0),
        "new72": number(p.get("HSD_72"), 100, digits=0),
        "precip24": number(p.get("PSUM_24")),
    }


def write(path, content):
    """Write atomically: the page may read at any moment."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(content if isinstance(content, bytes) else
                    json.dumps(content, ensure_ascii=False, allow_nan=False).encode())
    os.replace(tmp, path)


def get_bulletin(_old, _folder):
    try:
        data = {lang: parse_bulletin(json.loads(fetch(BULLETIN.replace("{lang}", lang))[0]))
                for lang in ("de", "en")}
    except urllib.error.HTTPError as e:
        if e.code in (404, 410):
            raise NoBulletin(f"HTTP {e.code}") from e
        raise
    return data, data["de"]["published"]


def bullets(text):
    """A text of the warnings as a list: every line starts with "*"."""
    return [line for raw in (text or "").splitlines() if (line := raw.strip().lstrip("*").strip())]


def parse_warnings(docs, everywhere):
    """The warnings for the municipality: docs by language, everywhere: all of Austria.

    Unlike other sources, a warning that cannot be read fails the whole fetch: nobody may
    read "no warning" because one was skipped (ADR 0024).
    """
    def basics(raw):
        kind, level = int(raw["wtype"]), int(raw["wlevel"])
        if level not in range(4):
            raise ValueError(f"unknown warning level {level}")
        start, end = (iso(datetime.fromtimestamp(int(raw[k]), UTC)) for k in ("start", "end"))
        return {"type": kind, "level": level, "start": start, "end": end}

    found = {}
    for lang, doc in docs.items():
        for item in doc["properties"]["warnings"]:
            p = item["properties"]
            base = basics(p["rawinfo"])
            found.setdefault(tuple(base.values()), base)[lang] = {
                "text": p.get("meteotext") or None,
                "effects": bullets(p.get("auswirkungen")), "advice": bullets(p.get("empfehlungen"))}
    place = docs["de"]["properties"]["location"]["properties"]
    for feature in everywhere["features"]:
        p = feature["properties"]
        if str(place["gemeindenr"]) in map(str, p["gemeinden"]):
            base = basics(p)
            found.setdefault(tuple(base.values()), base)
    # level 0: no warning
    return {"place": str(place["name"]), "list": [w for w in found.values() if w["level"]]}


def get_warnings(_old, _folder):
    docs = {lang: json.loads(fetch(WARNINGS.replace("{lang}", lang))[0]) for lang in ("de", "en")}
    data = parse_warnings(docs, json.loads(fetch(WARNINGS_ALL)[0]))
    return data, iso(datetime.now(UTC))  # the source has no time of its own: the time of this look


def get_stations(_old, _folder):
    stations = []
    for url in STATIONS:
        for f in json.loads(fetch(url)[0])["features"]:
            try:
                station = parse_station(f)
            except (AttributeError, KeyError, TypeError, ValueError) as e:  # one bad station, not all
                print(f"  station skipped: {type(e).__name__}: {e}", flush=True)
                continue
            if station["distance"] <= RADIUS_KM:
                stations.append(station)
    if not stations:
        raise ValueError("no stations")
    stations.sort(key=lambda s: s["distance"])
    return stations, max(s["time"] for s in stations if s["time"])


class Images(HTMLParser):
    """The images of a web page as (address, text)."""

    def __init__(self, html):
        super().__init__()
        self.found = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "img" and a.get("src"):
            self.found.append((a["src"], (a.get("alt") or "").strip()))


def parse_webcams(html):
    """The cameras of the Gemeindealpe: ({id: address}, {id: name})."""
    cams, names = {}, {}
    for src, name in Images(html).found:
        url = urlsplit(urljoin(WEBCAM_PAGE, src))
        file = re.search(r"/kamerastream/(?:.*/)?([^/]+)\.jpe?g$", url.path, re.I)
        # Only the server of the operator: the page also has logos and players of others.
        if not file or url.scheme != "https" or not (url.hostname or "").endswith(".noevog.at"):
            continue
        cam = re.sub(r"\W", "_", file[1], flags=re.ASCII)  # a file name
        cams[cam], names[cam] = url.geturl(), name or file[1]
    if not cams:
        raise ValueError("no webcam on the page")
    # The known order first, new cameras after it.
    order = sorted(cams, key=lambda c: list(KNOWN).index(c) if c in KNOWN else len(KNOWN))[:MAX_FOUND]
    return {c: cams[c] for c in order}, {c: names[c] for c in order}


def find_webcams():
    """Renew WEBCAMS from the page of the operator; if that fails, the last list stays."""
    global WEBCAMS
    try:
        cams, names = parse_webcams(fetch(WEBCAM_PAGE)[0].decode("utf-8", "replace"))
    except Exception as e:
        log(f"  list of webcams: {type(e).__name__}: {e}; the last list stays")
        return
    for cam in cams.keys() - WEBCAMS.keys():
        log(f"  new webcam: {names[cam]}")
    for cam in WEBCAMS.keys() - cams.keys() - HUETTENKOGEL.keys():
        log(f"  webcam is gone: {cam}")
    WEBCAM_LABELS.update({c: {"name": n} for c, n in names.items() if c not in KNOWN})
    WEBCAMS = cams | HUETTENKOGEL


def get_webcams(old, folder):
    """Write the images; a camera that fails keeps its previous image and time."""
    find_webcams()
    webcams = WEBCAMS | OWN_WEBCAMS
    before = {c["id"]: c["time"] for c in old or []}

    def one(name):
        path = folder / "webcams" / f"{name}.jpg"
        label = WEBCAM_LABELS.get(name, {})
        try:
            body, modified = fetch(webcams[name])
            if not modified:  # wetter.com: a newly made image has its time at the next request
                body, modified = fetch(webcams[name])
            if body[:2] != b"\xff\xd8":  # the camera is just uploading a new image
                time.sleep(UPLOAD_S)
                body, modified = fetch(webcams[name])
            if body[:2] != b"\xff\xd8":
                raise ValueError("not a JPEG image")
            if not modified:  # the age is not known (ADR 0010)
                raise ValueError("the server does not send the time of the image (Last-Modified)")
            if modified != before.get(name) or not path.exists():  # spare the SD card
                write(path, body)
            return True, {"id": name, "time": modified, **label}
        except Exception as e:
            print(f"  webcam {label.get('name', name)}: {type(e).__name__}: {e}", flush=True)
            return False, {"id": name, "time": before.get(name) if path.exists() else None, **label}

    with ThreadPoolExecutor(PARALLEL) as pool:
        results = list(pool.map(one, webcams))
    for path in (folder / "webcams").glob("*.jpg"):  # cameras that are gone
        if path.stem not in webcams:
            path.unlink()
    if not any(ok for ok, _ in results):
        raise ValueError("no webcam image")
    cams = [cam for _, cam in results]
    return cams, max(c["time"] for c in cams if c["time"])
