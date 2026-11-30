from pathlib import Path
import unittest

from caddie.core import icons
from caddie.serving import nav
from caddie.serving import web_assets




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
        for path in web_assets.PAGES.values():
            self.assertNotIn("const ICONS", path.read_text(), path.name)

    def test_previously_iconless_pages_and_run_use_shared_icons(self):
        expected = {
            "home": 'data-console-icon="home"',
            "settings": "ConsoleIcons.icon(",
            "docs": 'data-console-icon="docs"',
            "logs": 'data-console-icon="search"',
            "scripts": "ConsoleIcons.icon(",
        }
        for name, marker in expected.items():
            self.assertIn(marker, web_assets.PAGES[name].read_text(), name)


if __name__ == "__main__":
    unittest.main()
