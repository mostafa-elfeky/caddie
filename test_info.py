from pathlib import Path
import unittest


HERE = Path(__file__).parent
INFO = (HERE / 'info.html').read_text()
HOME = (HERE / 'home.html').read_text()
NAV = (HERE / 'nav.py').read_text()
SERVE = (HERE / 'serve.py').read_text()


class InfoPageTest(unittest.TestCase):
    def test_the_project_notes_are_injected_into_exactly_one_page(self):
        """They were on Home. A marker left in two pages is two copies of the
        same file rendering in two places, which is how they drift."""
        pages = [p for p in sorted(HERE.glob('*.html'))
                 if '<!--PROJECT-NOTES-->' in p.read_text()]
        self.assertEqual([p.name for p in pages], ['info.html'])
        self.assertNotIn('<!--PROJECT-NOTES-->', HOME)

    def test_the_tab_is_in_the_shared_bar(self):
        """The bar is the only place a page is reachable from every other."""
        self.assertIn('("/info", "Info", "info")', NAV)

    def test_the_route_serves_the_page_through_the_shared_shell(self):
        """_page is what injects the nav, the project's name and the notes."""
        self.assertIn('INFO_FILE = os.path.join(HERE, "info.html")', SERVE)
        self.assertIn('self._page(INFO_FILE, "info", env)', SERVE)

    def test_a_project_with_no_notes_is_told_where_to_put_them(self):
        """Absent notes are normal. An empty page that says nothing is not."""
        self.assertIn('id="empty"', INFO)
        self.assertIn('.console/home.html', INFO)

    def test_the_notes_open_on_their_own_page(self):
        """Folded made sense at the foot of Home; here they are the page."""
        self.assertIn('panel.open = true', INFO)

    def test_the_page_reads_the_root_rather_than_naming_it(self):
        """The console is pointed at a project, not installed in one."""
        self.assertIn("'/api/state'", INFO)
        self.assertNotIn('/Users/', INFO)


if __name__ == '__main__':
    unittest.main()
