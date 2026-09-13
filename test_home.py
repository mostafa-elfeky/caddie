from pathlib import Path
import re
import unittest


HOME = Path(__file__).with_name('home.html').read_text()


class HomePageContractTest(unittest.TestCase):
    def test_runs_consume_shared_presentation_without_classifying_exit_codes(self):
        start = HOME.index('function renderRuns')
        end = HOME.index('async function refreshBoard', start)
        renderer = HOME[start:end]
        self.assertIn('r.presentation', renderer)
        self.assertIn('r.status', renderer)
        self.assertNotIn('exit_code === 0', renderer)

    def test_service_dots_and_strip_summary_share_the_resolved_presentation(self):
        start = HOME.index('function renderServices')
        end = HOME.index('function problemsFor', start)
        renderer = HOME[start:end]
        self.assertIn('state = t.presentation', renderer)
        self.assertIn('state.indicator', renderer)
        self.assertIn('t.presentation?.is_problem', renderer)
        self.assertNotIn('port_open', renderer)

    def test_home_never_recomputes_a_service_verdict_from_port_open(self):
        self.assertNotIn('port_open', HOME)

    def test_status_strip_is_visible_and_sticky(self):
        self.assertIn('<section class="status-strip"', HOME)
        self.assertIn('position: sticky', HOME)
        self.assertNotIn('operator-detail', HOME)

    def test_production_summary_has_no_builder_voice_actions(self):
        start = HOME.index('function renderProductionOverview')
        end = HOME.index('function refreshOverview', start)
        production = HOME[start:end]
        for phrase in ('Open my app', 'Check my changes', 'Help me fix a problem'):
            self.assertNotIn(phrase, production)
        self.assertIn('no release action is available here', production)

    def test_local_page_keeps_runtime_verification_hedge_beside_the_way_in(self):
        """A port answering is not a working feature.

        The hedge used to sit on the "Open my app" card. The service chips are
        the way into a running service now, so it sits with them — but it has
        to sit somewhere, and it has to be this sentence.
        """
        start = HOME.index("$('status-note').innerHTML")
        end = HOME.index('refreshState();', start)
        self.assertIn('Port responds; feature behavior is unverified', HOME[start:end])

    def test_a_chip_is_a_link_only_when_its_port_answers(self):
        start = HOME.index('function renderServices')
        end = HOME.index('function problemsFor', start)
        renderer = HOME[start:end]
        self.assertIn("state.state === 'port_answering' && t.port", renderer)
        self.assertIn('rel="noopener"', renderer)

    def test_a_portless_running_service_can_reveal_itself(self):
        """A simulator has no port to link to, but it has a window.

        It names a script that brings that window forward; the console already
        knows how to run a script, so this adds no second way to do it.
        """
        start = HOME.index('function renderServices')
        end = HOME.index('function problemsFor', start)
        renderer = HOME[start:end]
        self.assertIn("state.state === 'running_unchecked' && t.reveal", renderer)
        self.assertIn('data-reveal=', renderer)
        # a service that was never started has nothing to bring forward
        self.assertNotIn("state.state === 'not_started' && t.reveal", renderer)

    def test_reveal_posts_to_the_existing_run_endpoint(self):
        self.assertIn("button.service-chip[data-reveal]", HOME)
        self.assertIn("'/api/scripts/run'", HOME)

    def test_qa_is_reported_once(self):
        """Two places holding one number is how this page got its worst bugs."""
        self.assertEqual(HOME.count('<h2>What has been proved</h2>'), 1)
        self.assertNotIn('<h2>QA and tasks</h2>', HOME)
        self.assertNotIn('renderBoard', HOME)

    def test_the_project_root_is_written_in_exactly_one_place(self):
        """It used to be a disclosure in the git column as well as a card."""
        self.assertEqual(HOME.count('<h2>Where this project lives</h2>'), 1)
        self.assertNotIn('project-location', HOME)
        self.assertNotIn("id=\"project-root\"", HOME)

    def test_the_working_copy_card_shows_commits_and_areas(self):
        """The card was a single sentence; git already knew more than that."""
        self.assertIn('git?.recent', HOME)
        self.assertIn('git?.areas', HOME)
        self.assertIn('class="commits"', HOME)

    def test_a_failed_run_is_still_reported_after_its_card_was_removed(self):
        """The count moved to the runs it counts; it did not go away."""
        self.assertNotIn("<h2>What's wrong right now</h2>", HOME)
        self.assertIn("runs have", HOME)
        self.assertIn("$('runs-note')", HOME)

    def test_every_page_title_is_renamed_for_the_project_it_serves(self):
        """serve.py renames pages by rewriting one prefix. A page that does not
        carry it keeps whatever name it was authored with — which is how the
        Workspace tab spent a while advertising a different tool."""
        for page in sorted(Path(__file__).parent.glob('*.html')):
            found = re.search(r'<title>([^<]*)</title>', page.read_text()[:4000])
            self.assertIsNotNone(found, '%s has no title' % page.name)
            self.assertTrue(
                found.group(1).startswith('Rafeeqy console \u2014'),
                '%s title is %r, which serve.py will not rename'
                % (page.name, found.group(1)))

    def test_no_page_ships_another_tool_s_name(self):
        """A provisional working name from another project was rendering in the
        Workspace footer, in both languages."""
        for page in sorted(Path(__file__).parent.glob('*.html')):
            self.assertNotIn('BuildCompass is a provisional', page.read_text(),
                             '%s still names another tool' % page.name)

    def test_workspace_uses_shared_page_width_and_gutter(self):
        studio = Path(__file__).with_name('studio.html').read_text()
        self.assertIn('max-width:var(--console-page);padding-inline:30px', studio)


if __name__ == '__main__':
    unittest.main()
