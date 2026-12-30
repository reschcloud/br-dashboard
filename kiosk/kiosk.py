#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Show the dashboard on every connected screen and keep it running (ADR 0012).

Starts the compositor sway and one browser per screen. The page changes its title every minute.
A title that stays the same means that the page, the browser or the graphics hang. The answer
gets stronger with every failure in a row: new browser, new browser profile, new compositor
(this program ends, systemd starts all again), restart of the device (kiosk.sh recover).

This program is the main process of the unit: systemd accepts the watchdog signal only from it.
"""

import http.client
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlencode, urlsplit

URL = os.environ.get("BRD_KIOSK_URL", "http://127.0.0.1:8020").rstrip("/")
MODE = os.environ.get("BRD_KIOSK_MODE", "1920x1080")
HOME = Path(os.environ.get("HOME", "/var/lib/br-dashboard-kiosk"))
CACHE = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp"))  # memory, not the SD card
TITLE = "BR Dashboard ·"  # set by web/app.js in kiosk mode
TICK_S = 5
SILENT_S = 210  # the page renews its title every 60 s
NEW_PROFILE_AFTER = 3  # failures in a row
GIVE_UP_AFTER = 6
ADDRESS_ROUNDS = 6  # rounds with a new address in a row before a new browser shows it
BAD_ROUNDS = 3  # rounds in a row in which sway does not answer
NIGHT_HOUR = 4  # a fresh browser every night, against memory leaks
NIGHT_MIN_AGE_S = 12 * 3600
FLAGS = [
    "--kiosk", "--ozone-platform=wayland", "--no-first-run", "--noerrdialogs", "--disable-infobars",
    "--hide-crash-restore-bubble", "--disable-session-crashed-bubble", "--password-store=basic",
    "--disable-features=Translate,MediaRouter,OptimizationHints", "--disable-pinch",
    "--overscroll-history-navigation=0",
    # Nothing leaves the device: no updates, reports or sign-in by the browser.
    "--disable-background-networking", "--disable-component-update", "--disable-sync",
    "--disable-breakpad", "--disable-domain-reliability", "--no-pings", "--disk-cache-size=52428800",
    # Chromium asks for updates in spite of the flags above: it can only find the app.
    f"--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE {urlsplit(URL).hostname}",
]


def log(text):
    print(text, flush=True)


def swaymsg(*args):
    done = subprocess.run(["swaymsg", "-r", *args], capture_output=True, text=True, timeout=10)
    return json.loads(done.stdout or "null")


def command(text):
    for answer in swaymsg(text) or []:
        if not answer.get("success"):
            log(f"sway: {text}: {answer.get('error')}")


def notify(text):
    """Tell the systemd watchdog that this program and sway still answer."""
    address = os.environ.get("NOTIFY_SOCKET")
    if address:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as s:
            s.connect("\0" + address[1:] if address[0] == "@" else address)
            s.send(text.encode())


def server_up(url=URL):
    try:
        with urllib.request.urlopen(f"{url}/healthz", timeout=5) as r:
            return r.status == 200
    except (OSError, http.client.HTTPException):
        return False


def lan_address():
    """The address for other devices, or None if they cannot open the dashboard (ADR 0017)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            # Sends nothing: it only asks the system which of its addresses it would use.
            s.connect(("192.0.2.1", 9))
            ip = s.getsockname()[0]
    except OSError:  # no network
        return None
    url = f"http://{ip}:{urlsplit(URL).port or 80}"
    # With BRD_BIND=127.0.0.1 nothing answers here.
    return url if not ip.startswith("127.") and server_up(url) else None


def setting(name, output):
    """BRD_KIOSK_ROTATE_HDMI_A_1 for one screen, otherwise BRD_KIOSK_ROTATE."""
    key = re.sub(r"\W", "_", output).upper()
    return os.environ.get(f"BRD_KIOSK_{name}_{key}") or os.environ.get(f"BRD_KIOSK_{name}") or ""


def page_url(output, address=None):
    values = {k.lower(): setting(k, output) for k in ("LANG", "THEME", "STATIONS", "INTERVAL")}
    values["address"] = address
    return f"{URL}/?" + urlencode({"kiosk": 1, **{k: v for k, v in values.items() if v}})


def output_command(output):
    """The sway command for rotation and resolution, or None if both are right."""
    parts = []
    rotate = setting("ROTATE", output["name"]) or "0"
    wanted = {"0": "normal"}.get(rotate, rotate)
    if wanted in ("normal", "90", "180", "270") and output.get("transform", "normal") != wanted:
        parts.append(f"transform {wanted}")
    # The page is made for 1920 × 1080: a 4K picture only costs power.
    size = re.fullmatch(r"(\d+)x(\d+)", MODE)
    now = output.get("current_mode") or {}
    if size and now:
        w, h = int(size[1]), int(size[2])
        rates = [m["refresh"] for m in output.get("modes", []) if (m["width"], m["height"]) == (w, h)]
        if rates and now["width"] * now["height"] > w * h:
            rate = max([r for r in rates if r <= 60_500] or [min(rates)])
            parts.append(f"mode {w}x{h}@{rate / 1000:.3f}Hz")
    return f'output "{output["name"]}" ' + " ".join(parts) if parts else None


def windows(node, workspace=None):
    """All windows below a node of the sway tree, with the name of their workspace."""
    if node.get("type") == "workspace":
        workspace = node["name"]
    if node.get("pid") and node.get("type") in ("con", "floating_con"):
        yield {**node, "workspace": workspace}
    for child in node.get("nodes", []) + node.get("floating_nodes", []):
        yield from windows(child, workspace)


class Screen:
    """One output with its browser."""

    def __init__(self, name):
        self.name = name
        self.workspace = f"kiosk-{name}"
        self.profile = HOME / "profiles" / name
        self.process = None
        self.failures = 0
        self.title = None
        self.started = self.beat = 0.0
        self.adjusted = 0
        self.address = None  # shown on the page
        self.new_address = 0  # rounds in a row with another one

    def start(self):
        if self.failures == NEW_PROFILE_AFTER:
            log(f"{self.name}: new browser profile")
            shutil.rmtree(self.profile, ignore_errors=True)
        self.profile.mkdir(parents=True, exist_ok=True)
        for lock in self.profile.glob("Singleton*"):  # left over after a power cut
            lock.unlink(missing_ok=True)
        browser = shutil.which("chromium") or shutil.which("chromium-browser") or "chromium"
        self.show()
        self.process = subprocess.Popen(
            [browser, *FLAGS, f"--user-data-dir={self.profile}",
             f"--disk-cache-dir={CACHE / f'browser-{self.name}'}", page_url(self.name, self.address)],
            start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.started = self.beat = time.monotonic()
        self.title = None
        log(f"{self.name}: browser started")

    def stop(self):
        if not self.process:
            return
        for sig, wait in ((signal.SIGTERM, 10), (signal.SIGKILL, 5)):
            try:
                os.killpg(self.process.pid, sig)
                self.process.wait(wait)
            except ProcessLookupError:
                pass
            except subprocess.TimeoutExpired:
                continue
            if sig == signal.SIGTERM:  # helpers of the browser that did not end with it
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            break
        self.process = None

    def show(self):
        command(f'workspace "{self.workspace}" output "{self.name}"')
        command(f'focus output "{self.name}"')
        command(f'workspace "{self.workspace}"')

    def place(self, window, visible):
        if window["workspace"] != self.workspace:
            command(f'[con_id={window["id"]}] move container to workspace "{self.workspace}"')
        if visible != self.workspace:
            self.show()
        if not window.get("fullscreen_mode"):
            command(f'[con_id={window["id"]}] fullscreen enable')

    def problem(self, now):
        if self.process.poll() is not None:
            return f"browser ended ({self.process.returncode})"
        if now - self.beat > SILENT_S:
            return f"no sign of life for {SILENT_S} s"
        return None

    def check(self, tree, visible, now):
        """Look for the sign of life; return what is wrong, or None."""
        for window in tree:
            try:
                if os.getpgid(window["pid"]) != self.process.pid:
                    continue
            except ProcessLookupError:
                continue
            self.place(window, visible)
            title = window.get("name") or ""
            if title.startswith(TITLE) and title != self.title:
                if self.title:  # it changed: the page works
                    self.failures = 0
                self.title, self.beat = title, now
        return self.problem(now)


def is_night(started, now):
    return time.localtime().tm_hour == NIGHT_HOUR and now - started > NIGHT_MIN_AGE_S


def tick(screens):
    now = time.monotonic()
    connected = {o["name"]: o for o in swaymsg("-t", "get_outputs") if o.get("active")}
    for name in list(screens):
        if name not in connected:
            log(f"{name}: screen disconnected")
            screens.pop(name).stop()
    up = None
    address = lan_address()
    for name, output in connected.items():
        if name not in screens:
            log(f"{name}: screen connected")
            screens[name] = Screen(name)
        screen = screens[name]
        change = output_command(output)
        if change and screen.adjusted < 3:  # a screen may refuse it: do not try for ever
            screen.adjusted += 1
            command(change)
            continue
        if screen.process:
            tree = list(windows(swaymsg("-t", "get_tree")))
            wrong = screen.check(tree, output.get("current_workspace"), now)
            if wrong:
                log(f"{name}: {wrong}")
                screen.stop()
                # Without the server, the browser is not to blame.
                screen.failures += 1 if server_up() else 0
            elif is_night(screen.started, now) and server_up():
                log(f"{name}: fresh browser for the new day")
                screen.stop()
            else:
                # Without a network the old address stays: a short failure must not disturb the picture.
                screen.new_address = screen.new_address + 1 if address not in (None, screen.address) else 0
                if screen.new_address >= ADDRESS_ROUNDS:
                    log(f"{name}: new address {address}")
                    screen.stop()
        if screen.failures >= GIVE_UP_AFTER:
            raise SystemExit(f"{name}: {screen.failures} failures in a row, new start of the display")
        if not screen.process:
            up = server_up() if up is None else up
            if up:
                screen.address, screen.new_address = address or screen.address, 0
                try:
                    screen.start()
                except OSError as e:  # no browser, full disk
                    log(f"{name}: {e}")
                    screen.failures += 1


def start_sway():
    """Start the compositor and wait until programs can connect to it."""
    ready = CACHE / "br-kiosk-ready"  # written by sway.conf: the name of the Wayland display
    address = CACHE / "br-kiosk-sway.sock"
    for old in (ready, address):
        old.unlink(missing_ok=True)
    os.environ.update(BRD_KIOSK_READY=str(ready), SWAYSOCK=str(address))
    sway = subprocess.Popen(["sway", "--config", str(Path(__file__).with_name("sway.conf"))])
    for _ in range(60):
        if sway.poll() is not None:
            break
        if ready.exists() and (display := ready.read_text().strip()):
            os.environ["WAYLAND_DISPLAY"] = display
            return sway
        time.sleep(0.5)
    sway.kill()
    raise SystemExit("sway did not start")


def main():
    log(f"showing {URL}")
    sway = start_sway()
    screens = {}
    bad = 0
    try:
        while sway.poll() is None:
            try:
                tick(screens)
                bad = 0
                notify("WATCHDOG=1")
            except Exception as e:  # sway too slow or an odd answer: one bad round is no reason to restart
                bad += 1
                log(f"round failed: {type(e).__name__}: {e}")
                if bad >= BAD_ROUNDS:
                    raise SystemExit("sway does not answer") from e
            time.sleep(TICK_S)
        raise SystemExit("sway ended")
    finally:
        for screen in screens.values():
            screen.stop()
        sway.terminate()


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    main()
