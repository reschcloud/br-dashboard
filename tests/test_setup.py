# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
"""Automatic updates of setup.sh, with stand-ins for docker, curl, apt and id (no network, no root)."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Every service whose name is in $BROKEN is unhealthy while .env names version 9.9.9.
DOCKER = r"""#!/bin/sh
echo "docker $*" >>"$LOG"
broken() { grep -q '^BRD_VERSION=9.9.9$' .env && [ "$BROKEN" = "$1" ]; }
case "$*" in
  "pull "*) [ "$BROKEN" != download ] || exit 1
    echo "ghcr.io/reschcloud/br-dashboard ${3##*:} new" >>"$IMAGES" ;;
  "rmi "*) grep -v -e "${2##*:} " -e " $2$" "$IMAGES" >"$IMAGES.new"; mv "$IMAGES.new" "$IMAGES" ;;
  "compose pull "*) ! broken pull ;;
  "compose config --services") echo app; echo fetcher ;;
  "compose ps -q "*) echo "$4" ;;
  "images "*) cat "$IMAGES" ;;
  "info "*) echo / ;;
  "inspect "*) for id; do :; done
    if broken "$id"; then echo "exited 0"; else echo "running 0 healthy"; fi ;;
esac
"""
CURL = r"""#!/bin/sh
out=""; url=""; code=""
while [ $# -gt 0 ]; do
  case "$1" in -o) out="$2"; shift ;; -w) code=1; shift ;; -H) shift ;; -*) ;; *) url="$1" ;; esac
  shift
done
case "$url" in
  */releases/latest) [ "$BROKEN" != github ] || exit 22; echo '"tag_name": "v9.9.9"' ;;
  */releases?*) echo '"tag_name": "v9.9.9"' ;;
  */manifests/*) [ -z "$code" ] || printf 200 ;;
  */v9.9.9/docs/*) ;;
  */v9.9.9/*) cp "$SOURCE/${url##*/}" "$out" ;;
esac
"""
DF = '#!/bin/sh\necho header\necho "disk 99999999 0 $FREE_KB 0% /"\n'
# "cksum" shows the log: a line more is a change of the installed packages.
APT = '#!/bin/sh\n[ "$BROKEN" != apt ]\n'
UPGRADE = r"""#!/bin/sh
case "$BROKEN" in upgrade) exit 1 ;; packages) echo "new package" >>"$LOG" ;; esac
"""


class AutoUpdate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.bin, self.app = Path(tmp.name, "bin"), Path(tmp.name, "app")
        self.bin.mkdir()
        (self.app / "data").mkdir(parents=True)
        for name, text in {"docker": DOCKER, "curl": CURL, "id": "#!/bin/sh\necho 0\n",
                           "sleep": "#!/bin/sh\n", "chown": "#!/bin/sh\n", "systemctl": "#!/bin/sh\n",
                           "df": DF, "apt-get": APT, "unattended-upgrade": UPGRADE,
                           "cksum": '#!/bin/sh\ncat "$LOG"\n'}.items():
            (self.bin / name).write_text(text)
            (self.bin / name).chmod(0o755)
        for name in ("setup.sh", ".env.example"):
            shutil.copy(ROOT / name, self.app)
        self.images = Path(tmp.name, "images")
        self.images.write_text("ghcr.io/reschcloud/br-dashboard 0.1.0 installed\n"
                               "ghcr.io/reschcloud/other 1.0.0 other\n")
        (self.app / "compose.yaml").write_text("old\n")
        (self.app / ".env").write_text("BRD_VERSION=0.1.0\n")

    def switch(self, **switches):
        (self.app / "data/settings.json").write_text(json.dumps(switches))

    def os_result(self):
        return json.loads((self.app / "data/os-update.json").read_text())["result"]

    def run_timer(self, broken="", free_mb=5000, command=("autoupdate", "run")):
        log = self.app.parent / "log"
        log.write_text("")
        env = {**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}", "LOG": str(log),
               "SOURCE": str(ROOT), "BROKEN": broken, "FREE_KB": str(free_mb * 1024),
               "IMAGES": str(self.images)}
        done = subprocess.run(["sh", "./setup.sh", *command, "--yes"], cwd=self.app, env=env,
                              capture_output=True, text=True, timeout=60, start_new_session=True)
        self.output = done.stdout + done.stderr + log.read_text()
        self.log = log.read_text()
        if command[0] != "autoupdate":
            return done.returncode
        self.assertFalse((self.app / ".auto-update-running").exists(), self.output)
        self.assertFalse((self.app / ".env.before-update").exists(), self.output)
        return json.loads((self.app / "data/update.json").read_text())["result"]

    def version(self):
        return (self.app / ".env").read_text().splitlines()[0]

    def assert_previous_version_runs(self):
        self.assertEqual(self.version(), "BRD_VERSION=0.1.0", self.output)
        self.assertEqual((self.app / "compose.yaml").read_text(), "old\n")
        self.assertIn("compose up -d", self.log)

    def test_installs_a_new_release(self):
        self.assertEqual(self.run_timer(), "updated", self.output)
        self.assertEqual(self.version(), "BRD_VERSION=9.9.9")
        self.assertEqual(len(list((self.app / "backups").iterdir())), 1)
        self.assertEqual(self.run_timer(), "current", self.output)

    def test_does_nothing_when_switched_off(self):
        self.switch(auto_update=False, os_update=True)
        self.assertEqual((self.run_timer("packages"), self.os_result()), ("off", "updated"))
        self.assertEqual(self.version(), "BRD_VERSION=0.1.0")
        self.switch(auto_update=True, os_update=False)
        self.assertEqual((self.run_timer("packages"), self.os_result()), ("updated", "off"), self.output)

    def test_system_updates_never_stop_the_update_of_the_app(self):
        for broken, result in (("", "current"), ("apt", "unknown"), ("upgrade", "failed")):
            with self.subTest(result):
                self.setUp()
                self.assertEqual((self.run_timer(broken), self.os_result()), ("updated", result), self.output)

    def test_unhealthy_release_is_rolled_back_and_not_tried_again(self):
        for service in ("app", "fetcher", "pull"):
            with self.subTest(service):
                self.setUp()
                self.assertEqual(self.run_timer(service), "failed", self.output)
                self.assert_previous_version_runs()
                self.assertEqual(self.run_timer(), "failed", self.output)
                self.assertNotIn("compose", self.log.replace("compose version", ""))

    def test_failed_download_changes_nothing_and_is_tried_again(self):
        for part in ("download", "github"):
            self.assertEqual(self.run_timer(part), "unknown", self.output)
            self.assertEqual(self.version(), "BRD_VERSION=0.1.0")
            self.assertNotIn("compose stop", self.log)
        self.assertEqual(self.run_timer(), "updated", self.output)

    def test_interrupted_update_is_undone(self):
        (self.app / ".env").rename(self.app / ".env.before-update")
        (self.app / "compose.yaml").rename(self.app / "compose.yaml.before-update")
        (self.app / ".env").write_text("BRD_VERSION=9.9.9\n")
        (self.app / "compose.yaml").write_text("new\n")
        (self.app / ".auto-update-tried").write_text("9.9.9\n")
        (self.app / ".auto-update-running").touch()
        self.assertEqual(self.run_timer(), "failed", self.output)
        self.assert_previous_version_runs()

    def backups(self, *names):
        """Create archives, the oldest first."""
        folder = self.app / "backups"
        folder.mkdir(exist_ok=True)
        for age, name in enumerate(reversed(names), 1):
            (folder / name).write_text("no archive")
            os.utime(folder / name, (10**9 - age, 10**9 - age))
        return folder

    def test_cleans_up_first_even_when_nothing_is_installed(self):
        self.switch(auto_update=False, os_update=False)
        folder = self.backups("pre-update-v0.0.1-1.tar.gz", *(f"br-dashboard-{n}.tar.gz" for n in range(10)),
                              "br-dashboard-x.tar.gz.partial")
        with self.images.open("a") as f:
            f.write("ghcr.io/reschcloud/br-dashboard 0.0.9 failed\n"
                    "ghcr.io/reschcloud/br-dashboard <none> lost\n")
        self.run_timer()
        # the archive for a rollback stays although it is the oldest
        self.assertEqual(sorted(p.name for p in folder.iterdir()),
                         [*(f"br-dashboard-{n}.tar.gz" for n in range(4, 10)), "pre-update-v0.0.1-1.tar.gz"])
        self.assertEqual([line.split()[2] for line in self.images.read_text().splitlines()],
                         ["installed", "other"])

    def test_failed_release_leaves_no_image_and_not_more_backups(self):
        self.backups(*(f"br-dashboard-{n}.tar.gz" for n in range(7)))
        self.assertEqual(self.run_timer("app"), "failed", self.output)
        self.assertNotIn("9.9.9", self.images.read_text())
        self.assertLessEqual(len(list((self.app / "backups").iterdir())), 7)

    def test_full_disk_stops_the_update_and_the_next_night_tries_again(self):
        self.assertEqual((self.run_timer(free_mb=900), self.os_result()), ("no-space", "no-space"))
        self.assertNotIn("docker pull", self.log)
        self.assertEqual(self.version(), "BRD_VERSION=0.1.0")
        self.assertEqual((self.run_timer(), self.os_result()), ("updated", "current"), self.output)

    def test_backup_makes_room_before_it_checks_the_space(self):
        folder = self.backups(*(f"br-dashboard-{n}.tar.gz" for n in range(10)))
        self.assertEqual(self.run_timer(free_mb=100, command=("backup",)), 1)
        self.assertEqual(len(list(folder.iterdir())), 6)
        self.assertEqual(self.run_timer(command=("backup",)), 0, self.output)
        self.assertEqual(len(list(folder.iterdir())), 7)

    def test_broken_archive_does_not_cost_the_data(self):
        self.backups("pre-update-v0.0.1-1.tar.gz")
        (self.app / "data/value").touch()
        script = (self.app / "setup.sh").read_text()
        # --yes answers this question with no
        (self.app / "setup.sh").write_text(script.replace('confirm "Roll back now?" n', "true"))
        self.assertEqual(self.run_timer(command=("rollback",)), 1)
        self.assertIn("Could not restore", self.output)
        self.assertTrue((self.app / "data/value").exists())
        self.assertNotIn("compose down", self.log)


if __name__ == "__main__":
    unittest.main()
