# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Telegram messages about problems (ADR 0019); format of the project standard, section 12.

Token and chat IDs come from .env. The token is part of the address: never log an address or the
text of an exception, only its type.
"""

import html
import json
import os
import re
import shutil
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime

from backend import api, sources

APP_NAME = "BR Dashboard"
EMOJI = {"error": "❌", "warn": "⚠️", "ok": "✅", "info": "ℹ️"}
STATE = "notified.json"  # in data/: what was reported, so that a restart repeats nothing
CHECK_S = 60
LONGEST_PAUSE_S = 3600  # after messages that did not arrive
GRACE_S = 1800  # a problem must last this long; also the time for the first fetch after a start
LOW_SPACE = 500 * 1024 * 1024
MAX_TEXT = 3000  # Telegram accepts 4096 characters
# The page does not show older data: the same limits as in web/app.js (hours old, hours ahead).
LIMITS_H = {"bulletin": (24, 3), "stations": (2, 0.25), "webcams": (2, 0.25),
            "warnings": (1, 0.25)}
NAMES = {"bulletin": "Avalanche bulletin", "stations": "Station values", "webcams": "Webcam images",
         "warnings": "Weather warnings"}
CLOCK = getattr(time, "CLOCK_BOOTTIME", time.CLOCK_MONOTONIC)


def config():
    """(token, chat IDs), or None when notifications are off; ValueError for a wrong setting."""
    token = os.environ.get("BRD_TELEGRAM_TOKEN", "").strip()
    chats = [c for c in re.split(r"[\s,;]+", os.environ.get("BRD_TELEGRAM_CHAT_IDS", "")) if c]
    if os.environ.get("BRD_TELEGRAM", "on").strip().lower() in ("off", "0", "false", "no"):
        return None
    if not token and not chats:
        return None
    if not re.fullmatch(r"\d+:[\w-]+", token, re.ASCII):
        raise ValueError("BRD_TELEGRAM_TOKEN is missing or is not a bot token")
    if not chats or not all(re.fullmatch(r"-?\d+|@\w+", c, re.ASCII) for c in chats):
        raise ValueError("BRD_TELEGRAM_CHAT_IDS is missing or is not a list of chat IDs")
    return token, chats


def format_message(status, text):
    name = os.environ.get("BRD_NAME", "").strip() or socket.gethostname()
    if len(text) > MAX_TEXT:
        text = text[:MAX_TEXT] + " …"
    return (f"<b>{html.escape(APP_NAME)}</b> · {html.escape(name, quote=False)}\n"
            f"{EMOJI[status]} {html.escape(text, quote=False)}")


def send(settings, status, text):
    """Send to every chat; return the errors by chat ID."""
    token, chats = settings
    errors = {}
    for chat in chats:
        body = urllib.parse.urlencode(
            {"chat_id": chat, "text": format_message(status, text), "parse_mode": "HTML"}).encode()
        try:
            with urllib.request.urlopen(
                    f"https://api.telegram.org/bot{token}/sendMessage", body, timeout=20):
                pass
        except urllib.error.HTTPError as e:
            errors[chat] = f"HTTP {e.code}"
            e.close()  # otherwise Python may print a warning with the address
        except Exception as e:
            errors[chat] = type(e).__name__
    return errors


def age(moment, now):
    return (now - datetime.fromisoformat(moment)).total_seconds() / 3600


def too_old(name, moment, now):
    limit, ahead = LIMITS_H[name]
    return not moment or not -ahead <= age(moment, now) <= limit


def conditions(snapshot, folder, now):
    """What can be judged now: {key: (status, text)}; "ok" is also the text of the recovery."""
    found = {}
    # The page shows the bulletin in winter and the weather warnings in summer (ADR 0024).
    hidden = "bulletin" if api.summer(folder, snapshot) else "warnings"
    for name, label in NAMES.items():
        if name == hidden:
            continue
        part = snapshot[name]
        if part.get("off"):
            continue
        if not part["data"] or not part["time"]:
            found[name] = "error", f"{label}: no data"
        elif too_old(name, part["time"], now):
            hours = age(part["time"], now)
            detail = f"{hours:.0f} h old" if hours >= 0 else "time in the future, check the clock"
            found[name] = "error", f"{label}: out of date ({detail})"
        else:
            found[name] = "ok", f"{label}: current again"
    if found.get("webcams", ("",))[0] == "ok":  # otherwise one message for all of them
        for cam in snapshot["webcams"]["data"]:
            name = cam.get("name") or cam["id"].removesuffix("_VGA")
            found[f"cam:{cam['id']}"] = (
                ("warn", f"Webcam '{name}': no current image") if too_old("webcams", cam["time"], now)
                else ("ok", f"Webcam '{name}': current again"))

    free = shutil.disk_usage(folder).free
    found["disk"] = (("warn", f"Disk almost full: {free // 1024 ** 2} MB free") if free < LOW_SPACE
                     else ("ok", "Disk: enough space again"))

    for key, label in (("auto_update", "Update of the app"), ("os_update", "Security updates of the system")):
        host = api.settings(folder)[key]["host"]
        if not host:
            continue
        if host["result"] == "failed":
            version = f" to {host['version']}" if host["version"] else ""
            found[key] = "error", f"{label}{version}: failed"
        elif host["result"] == "no-space":
            found[key] = "warn", f"{label}: less than 1 GB of disk space is free"
        elif host["result"] in ("current", "updated"):
            found[key] = "ok", f"{label}: works again"
        if key == "os_update":
            found["reboot"] = (
                ("warn", "Restart the device to complete the security updates") if host["reboot"]
                else ("ok", "Security updates: the restart is done"))
    return found


class Watch:
    """Reports every problem once, and once when it is over."""

    def __init__(self, settings, store, log):
        self.settings, self.store, self.log = settings, store, log
        self.file = store.folder / STATE
        self.since = {}  # problems that are not reported yet: when they were seen first
        self.failures = 0
        try:
            self.reported = {str(key) for key in json.loads(self.file.read_text())}
        except (OSError, TypeError, ValueError):
            self.reported = set()

    def check(self):
        """One round; return the seconds until the next one."""
        found = conditions(self.store.snapshot, self.store.folder, datetime.now(UTC))
        now = time.clock_gettime(CLOCK)
        bad = {key for key, (status, _) in found.items() if status != "ok"}
        self.since = {key: self.since.get(key, now) for key in bad - self.reported}
        due = {key for key, since in self.since.items() if now - since >= GRACE_S}
        over = {key for key in self.reported if key in found and key not in bad}
        # Cameras that are gone, sources and switches that are off: nothing to report any more.
        # While all webcams are down, nothing is known about a single one.
        cams_known = found.get("webcams", ("ok",))[0] == "ok"
        gone = {key for key in self.reported - found.keys() if cams_known or not key.startswith("cam:")}
        if gone:
            self.save(self.reported - gone)

        delivered = True
        for status in ("error", "warn", "ok"):
            keys = [key for key in found if key in due | over and found[key][0] == status]
            if keys and self.deliver(status, "; ".join(found[key][1] for key in keys)):
                self.save(self.reported - set(keys) if status == "ok" else self.reported | set(keys))
            elif keys:
                delivered = False
        self.failures = 0 if delivered else self.failures + 1
        return min(CHECK_S * 2 ** min(self.failures, 10), LONGEST_PAUSE_S)

    def deliver(self, status, text):
        """Arrived in one chat is enough: a second try would repeat the message there."""
        errors = send(self.settings, status, text)
        for chat, error in errors.items():
            self.log(f"FAILED  Telegram, chat {chat}: {error}")
        return len(errors) < len(self.settings[1])

    def save(self, reported):
        self.reported = reported
        try:
            sources.write(self.file, sorted(reported))
        except OSError as e:  # full disk: the list in memory is enough until the next start
            self.log(f"FAILED  writing {STATE}: {e}")


def test():
    """Send a test message; the exit status for the command line."""
    try:
        settings = config()
    except ValueError as e:
        print(e)
        return 1
    if not settings:
        print("Telegram is off. Set BRD_TELEGRAM_TOKEN and BRD_TELEGRAM_CHAT_IDS in .env, "
              "then: docker compose up -d")
        return 1
    errors = send(settings, "info", "Test message: notifications work")
    for chat in settings[1]:
        print(f"chat {chat}: {errors.get(chat, 'sent')}")
    return 1 if errors else 0
