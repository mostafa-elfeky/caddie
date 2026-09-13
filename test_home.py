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

    def test_running_service_is_presented_as_running(self):
        start = HOME.index('function renderServices')
        end = HOME.index('function problemsFor', start)
        self.assertIn("t.port_open ? 'running' : 'not running'", HOME[start:end])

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


if __name__ == '__main__':
    unittest.main()
