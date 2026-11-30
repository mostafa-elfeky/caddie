"""QA surfaces and environments come from the project, never from this source.

The lane folders a project created are its surface list, their titles and the
environments come from its own configuration, and the defaults name no product.
A case is never dropped for sitting in a lane this module has not heard of.
"""
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from caddie.core import migrate, project
from caddie.qa import cases

SCENARIO = """# Reports — Monthly totals

## `QA-1` — Totals add up

| Priority | P1 |
"""


class SurfaceCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.lanes = self.root / 'lanes'
        self.lanes.mkdir()
        for name, value in (('FLOWS', self.lanes), ('REPO', self.root)):
            patch = mock.patch.object(cases, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def lane(self, name, scenario=''):
        folder = self.lanes / name / 'scenarios'
        folder.mkdir(parents=True, exist_ok=True)
        if scenario:
            (folder / 'checks.md').write_text(scenario, encoding='utf-8')

    def qa_config(self, value):
        patch = mock.patch.dict(project.CONFIG, {'qa': value}, clear=False)
        patch.start()
        self.addCleanup(patch.stop)

    def test_general_is_always_offered_and_titled(self):
        self.assertEqual({'general': 'General'}, cases.surfaces())

    def test_a_lane_in_no_config_map_is_titled_from_its_folder_and_its_cases_load(self):
        self.lane('billing-desk', SCENARIO)
        self.lane('order_flow')
        found = cases.surfaces()
        self.assertEqual({'general': 'General', 'order_flow': 'Order Flow', 'billing-desk': 'Billing Desk'}, found)
        loaded = cases.load()
        self.assertEqual([('QA-1', 'billing-desk', 'Billing Desk', 'Monthly totals')],
                         [(c.id, c.surface, c.surface_name, c.group) for c in loaded])

    def test_a_configured_title_overrides_the_derived_one(self):
        self.lane('billing-desk', SCENARIO)
        self.qa_config({'surfaces': {'billing-desk': 'Partner Console'}})
        self.assertEqual('Partner Console', cases.surfaces()['billing-desk'])
        self.assertEqual('Partner Console', cases.load()[0].surface_name)

    def test_environments_come_from_the_project_configuration(self):
        self.qa_config({'environments': ['Kiosk', ' Tablet ']})
        self.assertEqual(['Kiosk', 'Tablet'], cases.environments())

    def test_malformed_qa_configuration_falls_back_to_the_neutral_defaults(self):
        for value in ('nonsense', 42, [], None,
                      {'surfaces': 'nope', 'environments': 'nope'},
                      {'environments': []}, {'environments': ['', '   ']}, {'environments': [1, 2]},
                      {'surfaces': {'general': 7}}, {'surfaces': {'general': '   '}}):
            with self.subTest(value=value), mock.patch.dict(project.CONFIG, {'qa': value}, clear=False):
                self.assertEqual(['Desktop', 'Mobile'], cases.environments())
                self.assertEqual('General', cases.surfaces()['general'])

    def test_the_module_carries_no_taxonomy_of_its_own(self):
        """A surface or environment table belonging to some project cannot come back.

        Naming the old entries here to forbid them would put them back in the
        repository, so the guard is structural: no module-level table at all, and
        a project with no lanes gets the general one and the neutral defaults.
        """
        self.assertEqual(['Desktop', 'Mobile'], cases.DEFAULT_ENVIRONMENTS)
        source = Path(cases.__file__).read_text(encoding='utf-8')
        self.assertIsNone(re.search(r'(?m)^(?:SURFACES|ENVIRONMENTS)\s*=', source))
        self.assertEqual({'general': 'General'}, cases.surfaces())


class LegacyLaneDiscoveryTest(unittest.TestCase):
    def test_lane_discovery_finds_folders_a_fixed_list_would_miss(self):
        with tempfile.TemporaryDirectory() as folder:
            qa = Path(folder) / 'qa'
            for name in ('runs', 'templates', 'order-flow', 'reporting'):
                (qa / name).mkdir(parents=True)
            (qa / 'notes.md').write_text('a note\n', encoding='utf-8')
            self.assertEqual(['order-flow', 'reporting'], [path.name for path in migrate._legacy_lanes(qa)])

    def test_lane_discovery_on_a_project_with_no_legacy_qa_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual([], migrate._legacy_lanes(Path(folder) / 'qa'))


if __name__ == '__main__':
    unittest.main()
