#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Fetch the public sources once and write data/ in the format the web page reads.

Stand-in until the backend exists (ADR 0006). Standard library only.
A source that fails keeps its data from the previous run and is marked as failed.
"""

import gzip
import json
import math
import os
import shutil
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

LAT, LON = 47.8072, 15.2497  # Gemeindealpe summit
RADIUS_KM = 20
REGION = "AT-03-01-01"  # Ybbstaler Alpen
DATA = Path(__file__).resolve().parent.parent / "data"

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

LEVELS = {"low": 1, "moderate": 2, "considerable": 3, "high": 4, "very_high": 5}


def fetch(url):
    """Return (body, last_modified as ISO text or None)."""
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=20) as r:
        body, modified = r.read(), r.headers.get("Last-Modified")
    if body[:2] == b"\x1f\x8b":
        body = gzip.decompress(body)
    return body, iso(parsedate_to_datetime(modified)) if modified else None


def iso(moment):
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def number(value, factor=1.0, offset=0.0, digits=1):
    """Convert a raw value; missing values and the SMET nodata marker become None."""
    if value is None or float(value) == -999:
        return None
    return round(float(value) * factor + offset, digits)


def distance_km(lat, lon):
    return math.hypot((lat - LAT) * 111.2, (lon - LON) * 111.2 * math.cos(math.radians(LAT)))


def elevation(item):
    e = item.get("elevation") or {}
    return {"from": e.get("lowerBound"), "to": e.get("upperBound")}


def parse_bulletin(doc, region=REGION):
    for b in doc["bulletins"]:
        if region not in [r["regionID"] for r in b["regions"]]:
            continue
        tendency = (b.get("tendency") or [{}])[0]
        return {
            "region": next(r["name"] for r in b["regions"] if r["regionID"] == region),
            "published": b["publicationTime"],
            "valid_from": b["validTime"]["startTime"],
            "valid_to": b["validTime"]["endTime"],
            "ratings": [
                {"level": LEVELS.get(d["mainValue"]), "period": d.get("validTimePeriod", "all_day"),
                 **elevation(d)}
                for d in b.get("dangerRatings", [])
            ],
            "problems": [
                {"type": p["problemType"], "aspects": p.get("aspects", []), **elevation(p)}
                for p in b.get("avalancheProblems", [])
            ],
            "highlights": b.get("avalancheActivity", {}).get("highlights"),
            "activity": b.get("avalancheActivity", {}).get("comment"),
            "snowpack": b.get("snowpackStructure", {}).get("comment"),
            "weather": b.get("weatherForecast", {}).get("comment"),
            "tendency": {"type": tendency.get("tendencyType"), "text": tendency.get("highlights")},
        }
    raise ValueError(f"region {region} is not in the bulletin")


def parse_station(feature):
    lon, lat, altitude = (feature["geometry"]["coordinates"] + [None])[:3]
    p = feature["properties"]
    return {
        "id": p["shortName"],
        "name": p["name"],
        "altitude": altitude,
        "distance": round(distance_km(lat, lon), 1),
        "operator": p.get("operator"),
        "time": iso(datetime.fromisoformat(p["date"])) if p.get("date") else None,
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
                    json.dumps(content, ensure_ascii=False).encode())
    os.replace(tmp, path)


def get_bulletin():
    data = {lang: parse_bulletin(json.loads(fetch(BULLETIN.format(lang))[0])) for lang in ("de", "en")}
    return data, data["de"]["published"]


def get_stations():
    stations = []
    for url in STATIONS:
        for f in json.loads(fetch(url)[0])["features"]:
            lon, lat = f["geometry"]["coordinates"][:2]
            if distance_km(lat, lon) <= RADIUS_KM:
                stations.append(parse_station(f))
    if not stations:
        raise ValueError("no stations")
    stations.sort(key=lambda s: s["distance"])

    return stations, max(s["time"] for s in stations if s["time"])


def get_webcams():
    def one(name):
        try:
            body, modified = fetch(WEBCAMS[name])
            if not modified:  # wetter.com: a newly made image has its time at the next request
                body, modified = fetch(WEBCAMS[name])
            if body[:2] != b"\xff\xd8":
                raise ValueError("not a JPEG")
            write(DATA / "webcams" / f"{name}.jpg", body)
            return {"id": name, "time": modified}
        except Exception as e:
            print(f"  webcam {name}: {type(e).__name__}: {e}", file=sys.stderr)
            return {"id": name, "time": None}

    with ThreadPoolExecutor(6) as pool:
        cams = list(pool.map(one, WEBCAMS))
    times = [c["time"] for c in cams if c["time"]]
    if not times:
        raise ValueError("no webcam image")
    return cams, max(times)


def main():
    if shutil.disk_usage(DATA.parent).free < 50 * 1024 * 1024:
        raise SystemExit("less than 50 MB free")
    target = DATA / "snapshot.json"
    old = json.loads(target.read_text()) if target.exists() else {}
    now = iso(datetime.now(UTC))
    jobs = {"bulletin": get_bulletin, "stations": get_stations,
            "webcams": get_webcams}
    snapshot, failed = {"generated": now}, 0
    with ThreadPoolExecutor(len(jobs)) as pool:
        for name, future in {n: pool.submit(f) for n, f in jobs.items()}.items():
            try:
                data, time = future.result()
                snapshot[name] = {"ok": True, "time": time, "data": data}
                print(f"ok      {name} ({time})")
            except Exception as e:
                failed += 1
                snapshot[name] = {**old.get(name, {"time": None, "data": None}), "ok": False}
                print(f"FAILED  {name}: {type(e).__name__}: {e}", file=sys.stderr)
    if failed == len(jobs) and old:
        raise SystemExit("all sources failed, the previous snapshot stays")
    write(target, snapshot)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
