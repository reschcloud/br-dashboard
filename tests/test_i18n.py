# SPDX-FileCopyrightText: 2026 Michael Resch
# SPDX-License-Identifier: EUPL-1.2
import json
import re
import unittest
from pathlib import Path

from backend import sources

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
        for name in sources.WEBCAMS:
            self.assertIn(f"cam.{name}", DE)
        for level in sources.LEVELS.values():
            self.assertIn(f"level.{level}", DE)

    def test_every_warning_has_a_name_and_an_icon(self):
        for kind in range(1, 8):
            self.assertIn(f"warning.{kind}", DE)
        icons = re.search(r"WARNING_ICONS = \{.*?\n(.*?)\};", (WEB / "app.js").read_text(), re.S)[1]
        found = re.findall(r'(\d): "([\w-]+)"', icons)
        self.assertEqual([int(kind) for kind, _ in found], list(range(1, 8)))
        for _, name in found:
            self.assertIn(f'"{name}":', (WEB / "icons.js").read_text())

    def test_icons_exist(self):
        used = set(re.findall(r'icon\("([\w-]+)"', (WEB / "app.js").read_text()))
        used |= set(re.findall(r'data-icon="([\w-]+)"', (WEB / "index.html").read_text()))
        shipped = set(re.findall(r'^  "([\w-]+)":', (WEB / "icons.js").read_text(), re.M))
        self.assertEqual(used - shipped, set())


if __name__ == "__main__":
    unittest.main()
