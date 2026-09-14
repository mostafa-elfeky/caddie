import unittest
import subprocess
from unittest.mock import patch
from test_workspace import WorkspaceCase
import advisor
import workspace as w

class AdvisorCase(WorkspaceCase):
    def save(self, values, **args):
        return advisor.mutate('requirements.save',{**self.ident,'requirements':values,**args})
    def test_unknown_load_and_reservation_correctness(self):
        self.save({'actions':'reserve a seat','conflicting_writes':'yes','shared_data':'yes'})
        assessment=advisor.get_state()['assessment']
        self.assertIsNone(assessment['capacity']['active_users'])
        self.assertIn('exactly one',assessment['matrix'][0]['validation'])
        self.assertTrue(assessment['matrix'][0]['sources'])

    def test_explicit_unknown_survives_requirements_round_trip(self):
        self.save({'actions':'unknown','platform':'unknown','shared_data':'unknown'})
        values=advisor.get_state()['requirements']['values']
        self.assertEqual('unknown',values['actions'])
        self.assertEqual('unknown',values['platform'])
        self.assertEqual('unknown',values['shared_data'])
    def test_decision_stales_on_requirement_change(self):
        req=self.save({'offline':'yes','shared_data':'no','platform':'desktop'})
        advisor.mutate('decision.select',{**self.ident,'requirements_revision':req['revision'],'approach':'manual','stack':'SQLite desktop app','rationale':'offline single device'})
        self.assertFalse(advisor.get_state()['needs_reassessment'])
        self.save({'offline':'yes','shared_data':'yes'},expected_revision=1)
        state=advisor.get_state(); self.assertTrue(state['needs_reassessment']); self.assertTrue(state['setup']['manual']); self.assertEqual([],state['setup']['recipes'])
    def test_source_less_agent_proposal_stays_assertion(self):
        self.save({'actions':'share files'})
        result=advisor.mutate('assessment.propose',{**self.ident,'requirements_revision':1,'findings':[{'area':'files','status':'insufficient_evidence','requirement_ids':['actions'],'rationale':'Need file storage limits'}]},actor='codex')
        self.assertEqual('agent_assertion',result['findings'][0]['provenance'])
    def test_invalid_intake_rejected(self):
        with self.assertRaises(ValueError): self.save({'active_users':-1})

    def _commit_fixture(self, files):
        for name, content in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        subprocess.run(['git', 'init', '-q'], cwd=self.root, check=True)
        subprocess.run(['git', 'add', '.'], cwd=self.root, check=True)

    def test_scan_cites_controller_and_migration_but_not_generated_file(self):
        self._commit_fixture({
            'src/ZController.java': '@RestController\nclass ZController { @GetMapping("/items") void items() {} }',
            'db/V1__items.sql': 'CREATE TABLE item(id INT UNIQUE);',
            'src/leak.g.dart': 'class Generated { String value = "WebSocket"; }',
        })
        with patch.object(advisor.bootstrap, 'inspect', return_value={'findings': [], 'recipes': []}):
            result = advisor.inspect_stack()
        paths = {item['path'] for item in result['code_evidence']}
        self.assertIn('src/ZController.java', paths)
        self.assertIn('db/V1__items.sql', paths)
        self.assertNotIn('src/leak.g.dart', paths)

    def test_embedded_engine_source_is_excluded_by_its_resolved_location(self):
        engine = self.root / 'vendor' / 'caddie'
        engine.mkdir(parents=True)
        engine_source = engine / 'engine.py'
        project_source = self.root / 'src' / 'app.py'
        project_source.parent.mkdir()
        engine_source.write_text('ENGINE = True\n')
        project_source.write_text('APP = True\n')

        with patch.object(advisor, '__file__', str(engine / 'advisor.py')):
            self.assertTrue(advisor._engine_source(engine_source, self.root))
            self.assertFalse(advisor._engine_source(project_source, self.root))

    def test_signal_ranking_finds_interesting_file_that_sorts_last(self):
        files = {f'src/a{index:03}.java': 'class Plain {}' for index in range(advisor.AREA_FILE_BUDGET + 20)}
        files['src/zzz/SecurityController.java'] = '@RestController\n@PreAuthorize("hasRole(\'USER\')")\nclass SecurityController {}'
        self._commit_fixture(files)
        with patch.object(advisor.bootstrap, 'inspect', return_value={'findings': [], 'recipes': []}):
            result = advisor.inspect_stack()
        self.assertTrue(any(item['path'] == 'src/zzz/SecurityController.java' for item in result['code_evidence']))

    def test_committed_credential_is_critical(self):
        self._commit_fixture({'src/config.py': 'API_KEY = "sk-abcdefghijklmnopqrstuvwx123456"\n'})
        with patch.object(advisor.bootstrap, 'inspect', return_value={'findings': [], 'recipes': []}):
            result = advisor.inspect_stack()
        finding = next(item for item in result['clean_code_findings'] if item['category'] == 'committed_credential')
        self.assertEqual('critical', finding['severity'])
        self.assertEqual(('src/config.py', 1), (finding['file'], finding['line']))

    def test_critical_finding_survives_lower_severity_cap(self):
        files = {f'src/a{index:02}.dart': 'void f() { try {} catch (_) {} }\n' for index in range(21)}
        files['src/zconfig.py'] = 'API_KEY = "sk-abcdefghijklmnopqrstuvwx123456"\n'
        self._commit_fixture(files)
        with patch.object(advisor.bootstrap, 'inspect', return_value={'findings': [], 'recipes': []}):
            result = advisor.inspect_stack()
        self.assertEqual(20, len(result['clean_code_findings']))
        self.assertEqual('critical', result['clean_code_findings'][0]['severity'])
        self.assertEqual({'total_found': 22, 'returned_count': 20, 'limit': 20, 'truncated': True},
                         result['clean_code_summary'])

    def test_development_credentials_are_not_critical(self):
        self._commit_fixture({'src/config.py': '\n'.join((
            'SECRET = "dev-internal-secret"', 'API_KEY = "local-api-key-value"',
            'PASSWORD = "test-password-value"'))})
        with patch.object(advisor.bootstrap, 'inspect', return_value={'findings': [], 'recipes': []}):
            result = advisor.inspect_stack()
        self.assertFalse(any(item['severity'] == 'critical' for item in result['clean_code_findings']))

    def test_interface_summary_reports_total_and_returned(self):
        files = {f'src/Page{index}.tsx': 'export const Page = () => <><button></button><button></button><button></button></>;'
                 for index in range(11)}
        self._commit_fixture(files)
        with patch.object(advisor.bootstrap, 'inspect', return_value={'findings': [], 'recipes': []}):
            result = advisor.inspect_stack()
        self.assertEqual({'total_found': 33, 'returned_count': 30, 'limit': 30, 'truncated': True},
                         result['interface_summary'])

    def test_interface_cap_keeps_higher_severity_finding(self):
        files = {f'src/a{index:02}.css': '.wide { width: 900px; }\n' for index in range(30)}
        files['src/zPage.tsx'] = 'export const Page = () => <img src="hero.png" />;\n'
        self._commit_fixture(files)
        with patch.object(advisor.bootstrap, 'inspect', return_value={'findings': [], 'recipes': []}):
            result = advisor.inspect_stack()
        self.assertEqual('image_missing_alt', result['interface_findings'][0]['category'])
        self.assertEqual({'total_found': 31, 'returned_count': 30, 'limit': 30, 'truncated': True},
                         result['interface_summary'])

    def test_button_alone_is_not_frontend_architecture_evidence(self):
        self._commit_fixture({'src/App.tsx': 'export const App = () => <Button />;\n'})
        with patch.object(advisor.bootstrap, 'inspect', return_value={'findings': [], 'recipes': []}):
            result = advisor.inspect_stack()
        self.assertFalse(any(item['area'] == 'frontend' for item in result['code_evidence']))

    def test_repeated_area_marker_has_one_citation_with_count(self):
        self._commit_fixture({'db/V1__unique.sql': '\n'.join((
            'CREATE UNIQUE INDEX first_idx ON item(first);',
            'CREATE UNIQUE INDEX second_idx ON item(second);',
            'CREATE UNIQUE INDEX third_idx ON item(third);'))})
        with patch.object(advisor.bootstrap, 'inspect', return_value={'findings': [], 'recipes': []}):
            result = advisor.inspect_stack()
        evidence = [item for item in result['code_evidence'] if item['area'] == 'database']
        self.assertEqual(1, len(evidence))
        self.assertEqual(3, evidence[0]['occurrences'])

    def test_interface_finding_has_precise_plain_language_evidence(self):
        self._commit_fixture({'src/Page.tsx': 'export const Page = () => <img src="hero.png" />;\n'})
        with patch.object(advisor.bootstrap, 'inspect', return_value={'findings': [], 'recipes': []}):
            result = advisor.inspect_stack()
        finding = next(item for item in result['interface_findings'] if item['category'] == 'image_missing_alt')
        self.assertEqual(('src/Page.tsx', 1), (finding['file'], finding['line']))
        self.assertIn('no text alternative', finding['what'])
        self.assertIn('screen reader', finding['why_it_matters'])

    def test_fixed_width_ignores_responsive_constraints_and_breakpoints(self):
        self._commit_fixture({'src/layout.css': '\n'.join((
            '@media (min-width: 1024px) { .grid { display: grid; } }',
            '.shell { max-width: 940px; }',
            '.hero { width: 1200px; }')),
            'src/Header.tsx': 'window.matchMedia("(min-width: 1024px)");'})
        with patch.object(advisor.bootstrap, 'inspect', return_value={'findings': [], 'recipes': []}):
            result = advisor.inspect_stack()
        fixed = [item for item in result['interface_findings'] if item['category'] == 'fixed_width']
        self.assertEqual([('src/layout.css', 3)], [(item['file'], item['line']) for item in fixed])

    def test_outputs_directory_is_not_scanned(self):
        self._commit_fixture({
            'outputs/report.html': '<main><img src="result.png"><style>.wide { width: 1200px; }</style></main>',
            'src/App.tsx': 'export const App = () => <main>Ready</main>;',
        })
        with patch.object(advisor.bootstrap, 'inspect', return_value={'findings': [], 'recipes': []}):
            result = advisor.inspect_stack()
        cited = {item.get('file') for key in ('code_evidence', 'interface_findings', 'clean_code_findings')
                 for item in result[key]}
        self.assertNotIn('outputs/report.html', cited)

    def test_state_without_requirements_returns_observed_findings(self):
        self._commit_fixture({'src/LastController.java': '@RestController\nclass LastController {}'})
        with patch.object(advisor.bootstrap, 'inspect', return_value={'findings': [], 'recipes': []}):
            state = advisor.get_state()
        self.assertIsNone(state['requirements'])
        self.assertTrue(state['code_evidence'])
        self.assertTrue(any(row['status'] == 'observed_not_runtime_verified' for row in state['assessment']['matrix']))
        self.assertEqual(state['code_evidence'], state['assessment']['observed']['code_evidence'])

if __name__=='__main__': unittest.main()

class ArchitectureSetupCase(WorkspaceCase):
    def test_selected_decision_generates_real_pending_board_work(self):
        from unittest.mock import patch
        advisor.mutate('requirements.save',{**self.ident,'requirements':{'actions':'reserve','shared_data':'yes','conflicting_writes':'yes'}})
        advisor.mutate('decision.select',{**self.ident,'requirements_revision':1,'approach':'manual','stack':'React + PostgreSQL','rationale':'Shared reservations'})
        preview=advisor.read('setup')
        self.assertTrue(any(t['id']=='database' for t in preview['tasks']))
        self.assertFalse(any(key.endswith('_ar') for item in preview['tasks'] for key in item))
        created=[]
        def create(title,**kwargs):
            card={'id':'NEW-'+str(len(created)+1),'title':title,**kwargs};created.append(card);return card
        with patch.object(w.tasks,'create',side_effect=create),patch.object(w.tasks,'read',side_effect=lambda:{'tasks':created}):
            result=advisor.mutate('setup.apply',{**self.ident,'task_ids':['database'],'digest':preview['digest'],'locale':'ar'})
            repeated=advisor.mutate('setup.apply',{**self.ident,'task_ids':['database'],'digest':preview['digest'],'locale':'ar'})
        self.assertEqual(result['task_ids'],repeated['task_ids']);self.assertEqual(1,len(created))
        self.assertTrue(created[0]['title'].startswith('Implement or verify'))
        self.assertEqual('pending',w.get_state()['checks'][0]['verdict'])
        self.assertIn('React + PostgreSQL',created[0]['notes'])
    def test_invalid_later_setup_item_mutates_nothing(self):
        from unittest.mock import patch
        advisor.mutate('requirements.save',{**self.ident,'requirements':{'actions':'share data'}})
        advisor.mutate('decision.select',{**self.ident,'requirements_revision':1,'approach':'manual','stack':'Selected stack','rationale':'Recorded requirements'})
        preview=advisor.read('setup')
        with patch.object(w.tasks,'create') as create:
            with self.assertRaisesRegex(ValueError,'title and criterion'):
                advisor.mutate('setup.apply',{**self.ident,'task_ids':['database','backend'],'edits':{'backend':{'title':''}},'digest':preview['digest']})
            create.assert_not_called()
        self.assertEqual([],w.get_state()['checks'])
