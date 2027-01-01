# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""The settings on the server: automatic updates (ADR 0014, 0015), stations (ADR 0022), season (ADR 0024).

nginx passes /api/settings to a socket in data/. The update itself runs on the host
(setup.sh autoupdate): it reads settings.json and reports in one file per switch.
"""

import json
import re
import socketserver
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler

from backend import sources

PATH = "/api/settings"
MAX_BODY = 1000
RESULTS = {"ready", "off", "current", "updated", "failed", "unknown", "unsupported", "no-space"}
REPORTS = {"auto_update": "update.json", "os_update": "os-update.json"}  # switch: report of the host
TILES, MAX_ID = 3, 40  # stations on the page; characters of a station ID
SEASONS = ("auto", "winter", "summer")
LOCK = threading.Lock()


def load(path):
    try:
        found = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def restarted_since(moment):
    booted = time.time() - time.clock_gettime(getattr(time, "CLOCK_BOOTTIME", time.CLOCK_MONOTONIC))
    return booted > datetime.fromisoformat(moment).timestamp()


def report(path):
    """What the host wrote after its last run; None: the timer is not installed."""
    found = load(path)
    try:
        version, moment = found.get("version"), sources.moment(found["time"])
        return {
            "time": moment,
            "result": found["result"] if found["result"] in RESULTS else "unknown",
            "version": version if re.fullmatch(r"\d+\.\d+\.\d+", version or "") else None,
            "reboot": found.get("reboot") is True and not restarted_since(moment),
        }
    except (KeyError, TypeError, ValueError):
        return None


def settings(folder):
    """Both switches are on until somebody switches them off; setup.sh has the same rule."""
    saved = load(folder / "settings.json")
    return {name: {"on": saved.get(name) is not False, "host": report(folder / file)}
            for name, file in REPORTS.items()}


def valid_stations(ids):
    return isinstance(ids, list) and len(ids) == TILES and all(
        isinstance(i, str) and 0 < len(i) <= MAX_ID and i.isprintable() for i in ids)


def stations(folder):
    """One station ID per tile; None until somebody selects: the page has the default."""
    ids = load(folder / "settings.json").get("stations")
    return ids if valid_stations(ids) else None


def season(folder):
    found = load(folder / "settings.json").get("season")
    return found if found in SEASONS else "auto"


def summer(folder, snapshot):
    """Whether the page shows the summer view; web/app.js has the same rule."""
    chosen = season(folder)
    return (snapshot.get("season") if chosen == "auto" else chosen) == "summer"


def answer(folder):
    return settings(folder) | {"stations": stations(folder), "season": season(folder)}


def valid(wanted):
    def fits(key, value):
        if key == "stations":
            return valid_stations(value)
        return value in SEASONS if key == "season" else key in REPORTS and isinstance(value, bool)
    return isinstance(wanted, dict) and bool(wanted) and all(fits(*item) for item in wanted.items())


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def answer(self, status, content):
        body = json.dumps(content).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != PATH:
            return self.answer(404, {})
        return self.answer(200, answer(self.server.folder))

    def do_PUT(self):
        if self.path != PATH:
            return self.answer(404, {})
        # Another website cannot send this type without a CORS permission, which nobody gives.
        if self.headers.get_content_type() != "application/json":
            return self.answer(415, {})
        try:
            size = int(self.headers.get("Content-Length", ""))
            wanted = json.loads(self.rfile.read(size)) if 0 < size <= MAX_BODY else None
        except ValueError:
            wanted = None
        if not valid(wanted):
            return self.answer(400, {})
        with LOCK:
            now = {name: part["on"] for name, part in settings(self.server.folder).items()}
            if shown := stations(self.server.folder):
                now["stations"] = shown
            if (chosen := season(self.server.folder)) != "auto":
                now["season"] = chosen
            # setup.sh looks for '"name": false': change both together.
            sources.write(self.server.folder / "settings.json", now | wanted)
        return self.answer(200, answer(self.server.folder))

    def log_message(self, *_):
        pass


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True


def start(folder):
    """Serve in the background; the fetcher does not depend on it."""
    path = folder / "api.sock"
    path.unlink(missing_ok=True)
    server = Server(str(path), Handler)
    server.folder = folder
    path.chmod(0o666)  # nginx runs as another user
    threading.Thread(target=server.serve_forever, name="api", daemon=True).start()
    return server
