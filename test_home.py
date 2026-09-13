from pathlib import Path
import unittest


HOME = Path(__file__).with_name('home.html').read_text()


class HomePageContractTest(unittest.TestCase):
    def test_runs_consume_shared_presentation_without_classifying_exit_codes(self):
        start = HOME.index('function renderRuns')
        end = HOME.index('// The board half', start)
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

    def test_local_summary_keeps_runtime_verification_hedge(self):
        start = HOME.index('function renderBuilderOverview')
        end = HOME.index('function renderProductionOverview', start)
        self.assertIn('Port responds; feature behavior is unverified', HOME[start:end])

    def test_workspace_uses_shared_page_width_and_gutter(self):
        studio = Path(__file__).with_name('studio.html').read_text()
        self.assertIn('max-width:var(--console-page);padding-inline:30px', studio)


if __name__ == '__main__':
    unittest.main()
