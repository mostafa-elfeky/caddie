from pathlib import Path
import re
import unittest

from caddie.serving import nav, web_assets
from caddie import CHECKOUT, PACKAGE_DIR


BOARD = (PACKAGE_DIR / "work" / "board.py").read_text()


class SharedNavigationTest(unittest.TestCase):
    def test_shared_styles_always_honor_the_hidden_attribute(self):
        self.assertIn("[hidden]{display:none!important}", nav.CSS)

    @staticmethod
    def page_source(route, active):
        if active in {"qa", "tasks"}:
            return BOARD
        name = "home" if route == "/" else route.strip("/")
        return web_assets.PAGES[name].read_text()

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

    def test_run_is_second_and_settings_is_a_trailing_active_gear(self):
        self.assertEqual(
            ["Home", "Run", "Skills", "QA cases", "Tasks", "Notes", "Docs", "Logs"],
            [label for _route, label, _active in nav.ITEMS],
        )
        self.assertEqual(("/scripts", "Run", "scripts"), nav.ITEMS[1])
        self.assertNotIn("settings", [active for _route, _label, active in nav.ITEMS])
        markup = nav.bar("settings", env="Production")
        self.assertIn('class="settings on"', markup)
        self.assertIn('href="/settings?env=production"', markup)
        self.assertIn('aria-label="Settings" title="Settings"', markup)
        self.assertGreater(markup.index('class="settings on"'), markup.index('id="envsw"'))
        self.assertIn("@media (max-width:620px)", nav.CSS)
        self.assertIn(".cnav .cnav-in{gap:6px}", nav.CSS)

    def test_the_clock_takes_only_leftover_space_and_never_overlaps_a_tab(self):
        # Eight tabs left the "updated" clock printing over Logs between 1341 and
        # ~1455px. It now grows only into space the tabs do not use, and text
        # that does not fit wraps onto a clipped second line instead of overlapping.
        rule = re.search(r'\.cnav \.tick\{([^}]+)\}', nav.CSS).group(1)
        for part in ('flex:1 1 0', 'min-width:0', 'overflow:hidden', 'flex-wrap:wrap', 'height:100%'):
            self.assertIn(part, rule)
        self.assertNotIn('margin-inline-start:auto', rule)
        self.assertIn('.cnav .tick::before{content:"";width:0;height:100%}', nav.CSS)

    def test_refresh_control_pins_its_minimum_box_against_page_button_rules(self):
        rule = re.search(r'\.cnav \.refresh\{([^}]+)\}', nav.CSS)
        self.assertIsNotNone(rule)
        declarations = dict(
            (name.strip(), value.strip())
            for name, value in (item.split(':', 1) for item in rule.group(1).split(';') if ':' in item)
        )
        self.assertEqual(declarations['width'], declarations['min-width'])
        self.assertEqual(declarations['height'], declarations['min-height'])

    def test_project_picker_shares_saved_projects_and_links_to_add_page(self):
        markup = nav.bar("home")
        self.assertIn('id="project-picker"', markup)
        self.assertLess(markup.index('class="brand"'), markup.index('id="project-picker"'))
        self.assertIn('/api/v1/supervised/project.preview', markup)
        self.assertIn('/api/v1/supervised/project.open', markup)
        self.assertNotIn('id="project-picker-form"', markup)
        self.assertIn('/api/v1/supervised/projects', markup)
        self.assertIn('/projects">Add project</a>', markup)
        self.assertNotIn('Add and open', markup)

    def test_no_page_keeps_a_local_refresh_button(self):
        for route, _label, active in nav.ITEMS:
            source = self.page_source(route, active)
            self.assertNotRegex(source, r'<button[^>]+id=["\']refresh["\']')

    def test_no_console_source_contains_arabic_characters(self):
        for path in CHECKOUT.rglob('*'):
            if not path.is_file() or any(part in {'__pycache__', '.pytest_cache'} for part in path.parts):
                continue
            try:
                source = path.read_text()
            except (OSError, UnicodeError):
                continue
            self.assertIsNone(re.search(r'[\u0600-\u06ff]', source), str(path.relative_to(CHECKOUT)))


if __name__ == '__main__':
    unittest.main()
