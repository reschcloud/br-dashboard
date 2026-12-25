# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
import json
import re
import unittest
from pathlib import Path

from scripts import snapshot

WEB = Path(__file__).resolve().parent.parent / "web"
DE, EN = (json.loads((WEB / "i18n" / f"{lang}.json").read_text()) for lang in ("de", "en"))


class Dictionaries(unittest.TestCase):
    def test_same_keys_and_placeholders(self):
        self.assertEqual(DE.keys(), EN.keys())
        for key in DE:
            self.assertEqual(sorted(re.findall(r"\{\w+\}", DE[key])),
                             sorted(re.findall(r"\{\w+\}", EN[key])), key)

    def test_used_keys_exist(self):
        used = set(re.findall(r'\bt\("([\w.]+)"', (WEB / "app.js").read_text()))
        used |= set(re.findall(r'data-(?:t|label)="([\w.]+)"', (WEB / "index.html").read_text()))
        self.assertGreater(len(used), 30)
        self.assertEqual(used - DE.keys(), set())

    def test_every_webcam_and_level_has_a_name(self):
        for name in snapshot.WEBCAMS:
            self.assertIn(f"cam.{name}", DE)
        for level in snapshot.LEVELS.values():
            self.assertIn(f"level.{level}", DE)

    def test_icons_exist(self):
        used = set(re.findall(r'icon\("([\w-]+)"', (WEB / "app.js").read_text()))
        used |= set(re.findall(r'data-icon="([\w-]+)"', (WEB / "index.html").read_text()))
        shipped = set(re.findall(r'^  "([\w-]+)":', (WEB / "icons.js").read_text(), re.M))
        self.assertEqual(used - shipped, set())


if __name__ == "__main__":
    unittest.main()
