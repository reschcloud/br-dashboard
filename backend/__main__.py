# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Fetch the public sources again and again and write data/ (ADR 0011).

    python3 -m backend          run until stopped (the container "fetcher")
    python3 -m backend --once   fetch every source once (development)
    python3 -m backend --test-telegram   send a test message (ADR 0019)
"""

import os
import shutil
import signal
import statistics
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

from backend import api, sources, telegram

DATA = Path(os.environ.get("BRD_DATA_DIR") or Path(__file__).resolve().parent.parent / "data")
ALIVE = Path("/tmp/alive")  # read by the healthcheck in compose.yaml
SOURCES = {"bulletin": sources.get_bulletin, "stations": sources.get_stations, "webcams": sources.get_webcams,
           "warnings": sources.get_warnings}
INTERVAL_S = {"bulletin": 3600, "stations": 600, "webcams": 600, "warnings": 300}
BULLETIN_DUE_H = 23  # a new bulletin comes every day; look for it often from here on
BULLETIN_DUE_S = 300  # also the longest pause after a failure
# Summer view (ADR 0024): only in these months, without a bulletin for two days and with little snow.
SUMMER_MONTHS = range(5, 11)
NO_BULLETIN_H = 48
LITTLE_SNOW_CM = 20  # the median of the stations: in summer some of them measure the grass
RETRY_S = 30  # after a failure; doubles up to the normal interval
STUCK_S = 900  # one fetch takes this long: end the process, Docker starts it again
MIN_FREE = 50 * 1024 * 1024
NGINX_UID = 101
LOGOS = ("logo.svg", "logo.png", "logo.webp", "logo.jpg")  # in data/, the first one counts
# Goes on while the computer is suspended; time.sleep() and time.monotonic() stand still.
CLOCK = getattr(time, "CLOCK_BOOTTIME", time.CLOCK_MONOTONIC)


def log(text):
    print(text, flush=True)


def enabled(name):
    value = os.environ.get(f"BRD_FETCH_{name.upper()}", "on")
    return value.strip().lower() not in ("off", "0", "false", "no")


def find_logo(folder):
    """The address of the operator's logo on the page, or None (ADR 0020); docker/nginx.conf serves it."""
    for name in LOGOS:
        try:
            # The time makes a new address after a change.
            return f"data/{name}?t={int((folder / name).stat().st_mtime)}"
        except OSError:
            continue
    return None


def season(snapshot, no_bulletin, before, now=None):
    """"winter" or "summer". A source that is down never changes it to "summer"."""
    now = now or datetime.now(UTC)

    def hours(moment):
        return (now - datetime.fromisoformat(moment)).total_seconds() / 3600

    if now.month not in SUMMER_MONTHS:
        return "winter"
    bulletin = snapshot["bulletin"]
    if not bulletin.get("off") and not no_bulletin:
        if not bulletin["time"]:
            return before  # not known yet
        if hours(bulletin["time"]) <= NO_BULLETIN_H:
            return "winter"
        if not bulletin["ok"]:
            return before  # old because the fetch fails, not because the season is over
    snow = [s["snow"] for s in snapshot["stations"]["data"] or []
            if s["snow"] is not None and s["time"] and 0 <= hours(s["time"]) + 0.25 <= 2.25]
    if not snow:
        return before
    return "summer" if statistics.median(snow) < LITTLE_SNOW_CM else "winter"


class Store:
    """The content of snapshot.json; written again after every fetch.

    It starts empty: after a power cut the clock may be behind, and stored data would look
    current (ADR 0010). Only data that this process has fetched is published.
    """

    def __init__(self, folder):
        self.folder = folder
        self.lock = threading.Lock()
        # The name of the installation; without one the page shows the name of the place.
        self.snapshot = {"generated": None, "name": os.environ.get("BRD_NAME", "").strip() or None}
        self.snapshot["season"] = "winter"  # the choice for "auto" in the settings
        self.no_bulletin = False  # the service publishes none at the moment
        for name in SOURCES:
            self.snapshot[name] = {"ok": False, "time": None, "data": None} if enabled(name) else {
                "ok": True, "off": True, "time": None, "data": None}

    def write(self):
        self.snapshot["logo"] = find_logo(self.folder)
        self.snapshot["season"] = season(self.snapshot, self.no_bulletin, self.snapshot["season"])
        sources.write(self.folder / "snapshot.json", self.snapshot)

    def succeeded(self, name, data, moment):
        with self.lock:
            if name == "bulletin":
                self.no_bulletin = False
            self.snapshot[name] = {"ok": True, "time": moment, "data": data}
            self.snapshot["generated"] = sources.iso(datetime.now(UTC))
            self.write()

    def failed(self, name, no_bulletin=False):
        """Keep the previous data: the page hides it when it is too old (ADR 0010)."""
        with self.lock:
            self.snapshot[name]["ok"] = False
            self.no_bulletin = self.no_bulletin or no_bulletin
            self.write()


def run(name, store):
    """Fetch one source; return whether it worked."""
    no_bulletin = False
    try:
        if shutil.disk_usage(store.folder).free < MIN_FREE:
            raise OSError("less than 50 MB free")
        data, moment = SOURCES[name](store.snapshot[name]["data"], store.folder)
        store.succeeded(name, data, moment)
        log(f"ok      {name} ({moment})")
        return True
    except Exception as e:  # whatever a source delivers, the loop must go on
        log(f"FAILED  {name}: {type(e).__name__}: {e}")
        no_bulletin = isinstance(e, sources.NoBulletin)
    try:
        store.failed(name, no_bulletin)
    except Exception as e:
        log(f"FAILED  writing snapshot.json: {e}")
    return False


def pause(name, failures, moment, now=None, summer=False):
    """Seconds until the next fetch."""
    if name == "bulletin" and summer:  # nothing is due
        return INTERVAL_S[name]
    if failures:
        longest = BULLETIN_DUE_S if name == "bulletin" else INTERVAL_S[name]
        return min(RETRY_S * 2 ** min(failures - 1, 10), longest)
    if name == "bulletin":
        age = (now or datetime.now(UTC)) - datetime.fromisoformat(moment)
        if age.total_seconds() > BULLETIN_DUE_H * 3600:
            return BULLETIN_DUE_S
    return INTERVAL_S[name]


def wait(seconds):
    """Sleep in short steps, so that a fetch that became due during a suspend starts soon after it."""
    end = time.clock_gettime(CLOCK) + seconds
    while (left := end - time.clock_gettime(CLOCK)) > 0:
        time.sleep(min(left, 15))


def clean_up(folder):
    """Delete what no fetch overwrites: images of cameras that are gone or off, interrupted writes."""
    keep = {f"{name}.jpg" for name in sources.WEBCAMS | sources.OWN_WEBCAMS} if enabled("webcams") else set()
    for path in (*folder.glob("*.tmp"), *(folder / "webcams").glob("*")):
        if path.name not in keep and path.is_file():
            path.unlink()


def drop_privileges(folder):
    """Started as root: continue as the owner of data/, so that backups need no root rights."""
    if os.getuid() != 0:
        return
    owner = folder.stat()
    uid, gid = owner.st_uid, owner.st_gid
    if uid == 0:  # installed with sudo, or created by Docker
        uid = gid = NGINX_UID
        for path in (folder, *folder.rglob("*")):
            os.chown(path, uid, gid, follow_symlinks=False)
    os.setgroups([])
    os.setgid(gid)
    os.setuid(uid)


def give_up(reason):
    """End at once, Docker starts the container again. A normal exit would wait for threads that hang."""
    log(f"FAILED  {reason}, restart")
    os._exit(1)


def watch(store):
    """Report problems by Telegram, if it is set up. Never disturbs the fetches."""
    try:
        settings = telegram.config()
    except ValueError as e:
        log(f"FAILED  Telegram: {e}")
        return
    if not settings:
        return
    log("on      Telegram")
    watcher = telegram.Watch(settings, store, log)
    while True:
        try:
            seconds = watcher.check()
        except Exception as e:
            log(f"FAILED  Telegram: {type(e).__name__}")  # the text could contain the token
            seconds = telegram.CHECK_S
        wait(seconds)


def serve(store):
    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    started = {}  # running fetches

    def loop(name):
        failures = 0
        while True:
            started[name] = time.monotonic()
            failures = 0 if run(name, store) else failures + 1
            del started[name]
            wait(pause(name, failures, store.snapshot[name]["time"],
                       summer=store.snapshot["season"] == "summer"))

    try:
        api.start(store.folder)
    except OSError as e:  # the data matters more than the switch in the settings
        log(f"FAILED  settings: {e}")
    threads = []
    for name in SOURCES:
        if enabled(name):
            threads.append(threading.Thread(target=loop, args=(name,), name=name, daemon=True))
            threads[-1].start()
        else:
            log(f"off     {name}")
    threading.Thread(target=watch, args=(store,), name="telegram", daemon=True).start()
    while not stop.is_set():
        for name, since in list(started.items()):
            if time.monotonic() - since > STUCK_S:
                give_up(f"{name}: no answer for {STUCK_S} s")
        for thread in threads:
            if not thread.is_alive():
                give_up(f"{thread.name}: ended")
        ALIVE.touch()
        stop.wait(15)
    return 0


def main(args):
    if args == ["--test-telegram"]:  # next to the running fetcher: do not touch data/
        return telegram.test()
    DATA.mkdir(parents=True, exist_ok=True)
    drop_privileges(DATA)
    os.umask(0o022)
    try:
        DATA.chmod(0o755)  # nginx reads the files as another user
    except PermissionError:
        log(f"cannot change the mode of {DATA}; the web server must be able to read it")
    sources.configure(DATA)  # before clean_up(), which keeps the images of these webcams
    try:
        clean_up(DATA)
        sources.write_example(DATA)
    except OSError as e:
        log(f"FAILED  cleaning up: {e}")
    store = Store(DATA)
    store.write()
    if args == ["--once"]:
        return 0 if all([run(name, store) for name in SOURCES if enabled(name)]) else 1
    if args:
        raise SystemExit(__doc__)
    return serve(store)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
