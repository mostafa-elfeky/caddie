from pathlib import Path
import unittest

from caddie import icons
from caddie import nav
from caddie import WEB_DIR


HERE = WEB_DIR


class SharedIconsTest(unittest.TestCase):
    def test_one_shared_vocabulary_is_injected_with_navigation(self):
        self.assertIn("window.ConsoleIcons", icons.SCRIPT)
        self.assertIn("window.ICONS=glyphs", icons.SCRIPT)
        for glyph in (
            "overview", "architecture", "work", "skills", "connect", "recovery",
            "publish", "more", "play", "check", "search", "copy", "stop", "plus",
            "external", "folder", "alert", "code", "bell", "trash", "pause",
        ):
            self.assertIn(glyph, icons.GLYPHS)
        self.assertIn(icons.SCRIPT, nav.bar("home"))

    def test_pages_do_not_define_local_icon_dictionaries(self):
        for path in HERE.glob("*.html"):
            self.assertNotIn("const ICONS", path.read_text(), path.name)

    def test_previously_iconless_pages_and_run_use_shared_icons(self):
        expected = {
            "home.html": 'data-console-icon="home"',
            "settings.html": "ConsoleIcons.icon(",
            "docs.html": 'data-console-icon="docs"',
            "logs.html": 'data-console-icon="search"',
            "scripts.html": "ConsoleIcons.icon(",
        }
        for name, marker in expected.items():
            self.assertIn(marker, (HERE / name).read_text(), name)


if __name__ == "__main__":
    unittest.main()
