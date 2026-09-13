from pathlib import Path
import re
import unittest

import nav


HERE = Path(__file__).parent
BOARD = (HERE / "board.py").read_text()


class SharedNavigationTest(unittest.TestCase):
    @staticmethod
    def page_source(route, active):
        if active in {"qa", "tasks"}:
            return BOARD
        name = "home" if route == "/" else route.strip("/")
        return (HERE / (name + ".html")).read_text()

    def test_every_served_navigation_route_registers_the_shared_refresh_hook(self):
        routes = [(route, active) for route, _label, active in nav.ITEMS]
        self.assertEqual(len(routes), len(set(routes)))
        for route, active in routes:
            source = self.page_source(route, active)
            self.assertIn("ConsoleNav.registerRefresh(", source, route)
            if active not in {"qa", "tasks"}:
                self.assertEqual(1, source.count('<!--NAV-->'), route)
        self.assertEqual(1, nav.SCRIPT.count("'updated ' + new Date().toLocaleTimeString()"))

    def test_refresh_is_one_named_icon_control_beside_the_environment_switch(self):
        markup = nav.bar("home")
        refresh = re.search(r'<button class="refresh".*?</button>', markup, re.S)
        self.assertIsNotNone(refresh)
        self.assertIn('aria-label="Refresh this page"', refresh.group())
        self.assertIn('title="Refresh this page"', refresh.group())
        self.assertIn('<svg ', refresh.group())
        self.assertLess(markup.index('id="console-refresh"'), markup.index('id="envsw"'))

    def test_refresh_control_pins_its_minimum_box_against_page_button_rules(self):
        rule = re.search(r'\.cnav \.refresh\{([^}]+)\}', nav.CSS)
        self.assertIsNotNone(rule)
        declarations = dict(
            (name.strip(), value.strip())
            for name, value in (item.split(':', 1) for item in rule.group(1).split(';') if ':' in item)
        )
        self.assertEqual(declarations['width'], declarations['min-width'])
        self.assertEqual(declarations['height'], declarations['min-height'])

    def test_no_page_keeps_a_local_refresh_button(self):
        for route, _label, active in nav.ITEMS:
            source = self.page_source(route, active)
            self.assertNotRegex(source, r'<button[^>]+id=["\']refresh["\']')

    def test_no_console_source_contains_arabic_characters(self):
        for path in HERE.rglob('*'):
            if not path.is_file() or any(part in {'__pycache__', '.pytest_cache'} for part in path.parts):
                continue
            try:
                source = path.read_text()
            except (OSError, UnicodeError):
                continue
            self.assertIsNone(re.search(r'[\u0600-\u06ff]', source), str(path.relative_to(HERE)))


if __name__ == '__main__':
    unittest.main()
