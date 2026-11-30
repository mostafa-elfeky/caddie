from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from caddie.ai import agent
from caddie.reference import docs
from caddie.ai import project_references as references


class ProjectReferencesTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        (self.root/'.console').mkdir()

    def test_short_index_detailed_files_and_existing_instructions_are_preserved(self):
        (self.root/'AGENTS.md').write_text('User rules: do not commit.\n')
        result=references.ensure(self.root)
        self.assertEqual(6,len(result['files']))
        self.assertLess(len((self.root/references.INDEX).read_text()),1200)
        before=(self.root/'AGENTS.md').read_text()
        self.assertTrue(before.startswith('User rules: do not commit.'))
        topic=self.root/references.TOPICS['architecture'];topic.write_text('Authored architecture decisions')
        references.ensure(self.root)
        self.assertEqual('Authored architecture decisions',topic.read_text())
        self.assertEqual(before,(self.root/'AGENTS.md').read_text())
        self.assertEqual(1,before.count(references.BEGIN))

    def test_prompt_includes_only_index_without_changing_task(self):
        references.ensure(self.root)
        prompt='Update the UI styling and accessibility.'
        result=references.augment(prompt,self.root)
        self.assertTrue(result.startswith(prompt))
        self.assertIn('--- .console/AI.md',result)
        self.assertIn('(references/ui.md)',result)
        self.assertNotIn('--- .console/TEAM.md ---',result)
        self.assertLess(len(result)-len(prompt),1200)
        self.assertNotIn('--- .console/references/architecture.md ---',result)
        (self.root/references.TOPICS['ui']).write_text('New verified UI convention')
        self.assertNotIn('New verified UI convention',references.augment(prompt,self.root))
        self.assertLessEqual(len(result),24000)

    def test_both_agent_entry_points_receive_project_references(self):
        references.ensure(self.root)
        with patch.object(agent.project,'ROOT',self.root),patch.object(agent,'_Stream') as stream:
            agent.stream('Review architecture','codex')
            self.assertIn('--- .console/AI.md',stream.call_args.args[0])
            self.assertNotIn('--- .console/references/architecture.md ---',stream.call_args.args[0])
        with patch.object(agent.project,'ROOT',self.root),patch.object(agent,'_run_structured',return_value={}) as call:
            agent.ask('Review architecture',{'type':'object'},'codex')
            self.assertIn('--- .console/AI.md',call.call_args.args[0])

    def test_overlong_prompts_fail_instead_of_silently_dropping_context(self):
        references.ensure(self.root)
        with self.assertRaisesRegex(ValueError,'room'):
            references.augment('x'*24000,self.root)

    def test_symlinked_references_are_rejected_and_instruction_symlink_preserved(self):
        external=self.root.parent/(self.root.name+'-outside.md');external.write_text('external')
        self.addCleanup(external.unlink)
        (self.root/'AGENTS.md').symlink_to(external)
        result=references.ensure(self.root)
        self.assertTrue(result['skipped'])
        self.assertEqual('external',external.read_text())
        index=self.root/references.INDEX;index.unlink();index.symlink_to(external)
        with self.assertRaisesRegex(ValueError,'symlink'):references.augment('Review UI',self.root)

    def test_docs_exposes_the_same_reference_files(self):
        references.ensure(self.root)
        with patch.object(docs.project,'ROOT',self.root),patch.object(docs.project,'CONFIG',{}):
            result=docs.catalogue()
            self.assertEqual(7,result['count'])
            self.assertEqual(self.root/references.INDEX,docs._resolve(references.INDEX))
            self.assertIn('?path=.console%2Freferences%2Farchitecture.md',docs.read(references.INDEX)['html'])


class ReferenceMigrationTest(ProjectReferencesTest):
    def test_migrates_old_generated_index_and_preserves_authored_topics(self):
        (self.root/references.INDEX).write_text(references.LEGACY_INDEX+'\n- Team roles, model/effort and workflow checkpoints: [team](TEAM.md).\n')
        references.ensure(self.root)
        self.assertEqual(references.INDEX_TEXT,(self.root/references.INDEX).read_text())
        self.assertTrue((self.root/references.TOPICS['backend']).is_file())

    def test_preserves_custom_index_and_links_backend(self):
        (self.root/references.INDEX).write_text('# Custom guidance\nUser-authored rule.\n')
        references.ensure(self.root)
        content=(self.root/references.INDEX).read_text()
        self.assertIn('User-authored rule.',content)
        self.assertIn('(references/backend.md)',content)


class StartupInstructionTest(unittest.TestCase):
    setUp=ProjectReferencesTest.setUp

    def test_new_project_generates_both_startup_files_with_brief_qaid_rules(self):
        result=references.ensure(self.root)
        for name in ('AGENTS.md','CLAUDE.md'):
            text=(self.root/name).read_text()
            self.assertIn('Direct user conversations start as Qaid',text)
            self.assertIn('Delegated sessions keep their explicitly assigned role',text)
            self.assertIn('`.console/AI.md`',text)
            self.assertIn('`.console/TEAM.md`',text)
            self.assertLess(len(text),800)
            self.assertIn(name,result['instruction_files'])

    def test_existing_block_is_upgraded_without_touching_surrounding_authored_text(self):
        before='User instructions.\r\nDo not commit.\r\n'
        after='\r\nProject-specific instructions.\r\n'
        path=self.root/'AGENTS.md'
        path.write_bytes((before+references.BEGIN+'\nOld generated pointer\n'+references.END+after).encode())
        references.ensure(self.root)
        first=path.read_bytes()
        self.assertTrue(first.startswith(before.encode()))
        self.assertTrue(first.endswith(after.encode()))
        self.assertNotIn(b'Old generated pointer',first)
        self.assertEqual(1,first.count(references.BEGIN.encode()))
        references.ensure(self.root)
        self.assertEqual(first,path.read_bytes())

    def test_team_sync_repairs_missing_startup_file(self):
        references.ensure(self.root)
        (self.root/'CLAUDE.md').unlink()
        references.sync_team(self.root)
        self.assertIn('start as Qaid',(self.root/'CLAUDE.md').read_text())

    def test_malformed_markers_are_preserved_and_reported(self):
        path=self.root/'AGENTS.md';text='Authored text\n'+references.BEGIN+'\nUnfinished block'
        path.write_text(text)
        result=references.ensure(self.root)
        self.assertEqual(text,path.read_text())
        self.assertTrue(any('malformed' in item for item in result['skipped']))


class E2EGuidanceTest(unittest.TestCase):
    setUp=ProjectReferencesTest.setUp
    POINTS=('npx e2e run','npx e2e init','.console/e2e/caddie-executor.mjs','CADDIE_E2E_CLIENT','CADDIE_E2E_MODEL','no API key',
            '.e2e/report.json','unavailable prerequisite','signed-out CLI','scripted steps still run')

    def test_new_project_testing_reference_and_team_carry_e2e_cli_executor_guidance(self):
        references.ensure(self.root)
        testing=(self.root/references.TOPICS['testing']).read_text()
        for point in self.POINTS+('caddieExecutor()','npx e2e init --yes','e2e.executor','writes only e2e files','Caddie blocks verification','timeout: 300_000','npm install -D ai','MODEL_UNAVAILABLE',
                                  'Caddie sets both when it launches Raqeeb','Optional instead','never write a key to a file','https://e2e.tester.army/docs/llms.txt'):
            self.assertIn(point,testing)
        self.assertLess(len(testing),2500)
        raqeeb=[line for line in (self.root/references.TEAM).read_text().splitlines() if line.startswith('- Raqeeb:')]
        self.assertEqual(1,len(raqeeb))
        for point in self.POINTS+('Never claim human acceptance','e2e.executor','Write only e2e files'):
            self.assertIn(point,raqeeb[0])
        self.assertLess(len(raqeeb[0]),800)
        # The default needs no key: no key variable is required, and none is ever spelled with a value.
        for text in (testing,raqeeb[0]):
            self.assertNotIn('ANTHROPIC_API_KEY',text)
            self.assertNotRegex(text,r'API_KEY\s*=|sk-ant-')
        # No e2e config here, so no executor copy; Raqeeb requests it while setting e2e up.
        self.assertFalse((self.root/'.console/e2e/caddie-executor.mjs').exists())

    def test_existing_testing_reference_is_kept_and_team_section_gains_the_guidance(self):
        testing=self.root/references.TOPICS['testing'];testing.parent.mkdir(parents=True)
        testing.write_text('Authored verification rules\n')
        team=self.root/references.TEAM
        old=references._team_block(references._saved_team(self.root)).replace(references.E2E_TEAM,'')
        team.write_text('Authored team notes\n\n'+old+'\n')
        self.assertEqual('stale',references.team_status(self.root)['state'])
        references.ensure(self.root)
        self.assertEqual('Authored verification rules\n',testing.read_text())
        text=team.read_text()
        self.assertTrue(text.startswith('Authored team notes\n\n'+references.TEAM_START))
        self.assertIn('npx e2e run',text)
        self.assertEqual('current',references.team_status(self.root)['state'])
