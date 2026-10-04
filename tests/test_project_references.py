from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from caddie import agent
from caddie import docs
from caddie import project_references as references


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
