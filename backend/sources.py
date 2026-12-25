# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""The public sources: fetch, convert the units, return (data, time of the data)."""

import ipaddress
import json
import math
import os
import socket
import time
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

LAT, LON = 47.8072, 15.2497  # Gemeindealpe summit
RADIUS_KM = 20
REGION = "AT-03-01-01"  # Ybbstaler Alpen

BULLETIN = "https://static.at-03.lawinen-warnung.eu/bulletins/latest/AT-03_{}_CAAMLv6.json"
STATIONS = [
    "https://lawinen.at/smet/noe/stations_noe.geojson",
    "https://lawinen.at/smet/stm/stations_stm.geojson",
]
GEMEINDEALPE = "https://kamerastream.noevog.at/media/Kamerastream/bbm/{}.jpg"
WEBCAMS = {name: GEMEINDEALPE.format(name) for name in (
    "GipfelblickMittelstation_VGA", "PanoramaGipfelbahn_VGA", "PanoramaMittelstationVGA",
    "Terzerhaus_Panorama_VGA", "Terzerhaus_Terrasse_VGA", "Terzerhaus_Spielplatz_VGA",
    "Snowpark01_VGA", "Birkihang_VGA", "Talstation01_VGA",
)}
# Feratel camera 5008. Feratel itself does not serve its images to other sites.
WEBCAMS["Huettenkogel"] = (
    "https://cs3.wettercomassets.com/thumbnails/variants/5785fdbd76f98/1200_675.jpg")
# The webcam server answers script user agents with 403.
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0"}

MAX_BYTES = 20 * 1024 * 1024  # no source is near this size
DEADLINE_S = 60  # for a whole answer; the time limit of urllib is per read
ASPECTS = {"N", "NE", "E", "SE", "S", "SW", "W", "NW"}

LEVELS = {"low": 1, "moderate": 2, "considerable": 3, "high": 4, "very_high": 5}


class Redirects(urllib.request.HTTPRedirectHandler):
    """A source may redirect only to https and to the internet, never into the home network."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        found = socket.getaddrinfo(target.hostname, 443) if target.scheme == "https" else []
        if not found or not all(ipaddress.ip_address(a[4][0]).is_global for a in found):
            raise ValueError(f"redirect to {target.scheme}://{target.hostname} refused")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


OPENER = urllib.request.build_opener(Redirects)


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
    raise ValueError(f"region {region} is not in the bulletin")


def parse_station(feature):
    lon, lat, altitude = (feature["geometry"]["coordinates"] + [None])[:3]
    p = feature["properties"]
    return {
        "id": str(p["shortName"]),
        "name": str(p["name"]).replace("Schneemessstation", "Schnee").replace("Windmessstation", "Wind"),
        "altitude": number(altitude, digits=0),
        "distance": round(distance_km(lat, lon), 1),
        "time": moment(p["date"]) if p.get("date") else None,
        "temp": number(p.get("TA"), offset=-273.15),
        "humidity": number(p.get("RH"), 100, digits=0),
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
    data = {lang: parse_bulletin(json.loads(fetch(BULLETIN.format(lang))[0])) for lang in ("de", "en")}
    return data, data["de"]["published"]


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


def get_webcams(old, folder):
    """Write the images; a camera that fails keeps its previous image and time."""
    before = {c["id"]: c["time"] for c in old or []}

    def one(name):
        path = folder / "webcams" / f"{name}.jpg"
        try:
            body, modified = fetch(WEBCAMS[name])
            if not modified:  # wetter.com: a newly made image has its time at the next request
                body, modified = fetch(WEBCAMS[name])
            if body[:2] != b"\xff\xd8" or not modified:
                raise ValueError("not a JPEG with a time")
            if modified != before.get(name) or not path.exists():  # spare the SD card
                write(path, body)
            return True, {"id": name, "time": modified}
        except Exception as e:
            print(f"  webcam {name}: {type(e).__name__}: {e}", flush=True)
            return False, {"id": name, "time": before.get(name) if path.exists() else None}

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(one, WEBCAMS))
    if not any(ok for ok, _ in results):
        raise ValueError("no webcam image")
    cams = [cam for _, cam in results]
    return cams, max(c["time"] for c in cams if c["time"])
