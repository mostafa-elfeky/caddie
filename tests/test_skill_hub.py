import unittest
from pathlib import Path
import tempfile
from unittest.mock import patch
from test_workspace import WorkspaceCase
from caddie import skill_hub as h

class SkillCase(WorkspaceCase):
    def install(self):
        preview=h.preview('caddie-workflow')
        return h.mutate('skill.install',{**self.ident,'skill_id':'caddie-workflow','review_digest':preview['review_digest']})
    def test_install_requires_review_and_preserves_edits(self):
        with self.assertRaisesRegex(ValueError,'Review'): h.mutate('skill.install',{**self.ident,'skill_id':'caddie-workflow'})
        installed=self.install(); path=self.root/installed['path']/'SKILL.md'; path.write_text('my changes')
        with self.assertRaisesRegex(ValueError,'modified'): h.mutate('skill.remove',{**self.ident,'skill_id':'caddie-workflow','expected_revision':1})
        self.assertEqual('my changes',path.read_text())
    def test_disable_moves_out_of_discovery_then_removes_owned_files(self):
        installed=self.install()
        disabled=h.mutate('skill.disable',{**self.ident,'skill_id':'caddie-workflow','expected_revision':1})
        self.assertFalse((self.root/installed['path']).exists());self.assertTrue((self.root/disabled['path']).exists())
        h.mutate('skill.remove',{**self.ident,'skill_id':'caddie-workflow','expected_revision':2})
        self.assertFalse((self.root/disabled['path']).exists())
    def test_agent_cannot_install_and_selection_is_not_usage(self):
        preview=h.preview('caddie-workflow')
        self.assertEqual('Project work and evidence',preview['name'])
        with self.assertRaisesRegex(ValueError,'user action'): h.mutate('skill.install',{**self.ident,'skill_id':'caddie-workflow','review_digest':preview['review_digest']},actor='codex')
        h.mutate('skill.select',{**self.ident,'skill_id':'caddie-workflow'})
        with patch.object(h,'inventory',return_value=[]): state=h.get_state()
        self.assertEqual([],state['installed']);self.assertEqual([],state['usage']);self.assertTrue(state['selections'])
    def test_recommendations_include_whole_stack_and_manifest_evidence(self):
        findings = [
            {'path': 'apps/storefront/package.json', 'frameworks': ['react']},
            {'path': 'apps/mobile/pubspec.yaml', 'frameworks': ['flutter']},
        ]
        task = {'title': 'Polish database reservation interface', 'notes': ''}
        with patch.object(h, 'inventory', return_value=[]), \
                patch.object(h, '_inspect_stack', return_value={'findings': findings}), \
                patch.object(h.w, 'task', return_value=task):
            state = h.get_state('T-1')
        self.assertEqual(5, len(state['recommendations']))
        flutter = next(item for item in state['recommendations'] if item['skill_id'] == 'caddie-flutter')
        self.assertIn('flutter', flutter['reason'])
        self.assertIn('apps/mobile/pubspec.yaml', flutter['reason'])
    def test_data_skill_matches_postgres_and_names_that_signal(self):
        detected={'findings':[{'path':'docker-compose.yml','frameworks':['spring'],
                              'technology_markers':['postgresql']}],'code_evidence':[]}
        with patch.object(h,'inventory',return_value=[]),patch.object(h,'_inspect_stack',return_value=detected):
            state=h.get_state()
        data=next(item for item in state['recommendations'] if item['skill_id']=='caddie-data')
        self.assertIn('postgresql in docker-compose.yml',data['reason'])
        self.assertNotIn('framework',data['reason'])

    def test_stack_inspection_cache_invalidates_for_edits_and_new_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'app.py'
            source.write_text('first')
            calls = []
            with patch.object(h.project, 'ROOT', root), \
                    patch('caddie.advisor.inspect_stack', side_effect=lambda: calls.append(1) or {'findings': []}):
                h._STACK_CACHE.update(signature=None, value=None)
                first = h._inspect_stack()
                self.assertIs(first, h._inspect_stack())
                source.write_text('edited content')
                second = h._inspect_stack()
                (root / 'new.py').write_text('new entry')
                third = h._inspect_stack()
            self.assertEqual(3, len(calls))
            self.assertIsNot(first, second)
            self.assertIsNot(second, third)

    def test_inventory_sees_skill_edits_and_new_directory_entries_immediately(self):
        with patch.object(h.project, 'ROOT', self.root.resolve()):
            first = self.root / '.agents/skills/first/SKILL.md'
            first.parent.mkdir(parents=True)
            first.write_text('name: First\ndescription: Before\n')
            project_items = lambda: [item for item in h.inventory() if item['scope'] == 'project']
            self.assertEqual('Before', next(item for item in project_items() if item['id'] == 'first')['description'])
            first.write_text('name: First\ndescription: After\n')
            second = self.root / '.agents/skills/second/SKILL.md'
            second.parent.mkdir()
            second.write_text('name: Second\ndescription: New directory\n')
            current = project_items()
            self.assertEqual('After', next(item for item in current if item['id'] == 'first')['description'])
            self.assertIn('second', {item['id'] for item in current})

    def test_symlink_destination_rejected(self):
        with __import__('tempfile').TemporaryDirectory() as outside:
            (self.root/'.agents').symlink_to(outside,target_is_directory=True)
            with self.assertRaisesRegex(ValueError,'inside|symlink'): self.install()
            self.assertEqual([],list(Path(outside).iterdir()))


if __name__=='__main__': unittest.main()

class SkillUpdateCase(WorkspaceCase):
    def test_owned_update_has_diff_and_preserves_old_revision(self):
        import tempfile
        import hashlib
        import shutil
        with tempfile.TemporaryDirectory() as folder:
            bundle=Path(folder);shutil.copytree(h.BUNDLED,bundle/'skills')
            with patch.object(h,'BUNDLED',bundle/'skills'):
                preview=h.preview('caddie-workflow')
                installed=h.mutate('skill.install',{**self.ident,'skill_id':'caddie-workflow','review_digest':preview['review_digest']})
                path=bundle/'skills/caddie-workflow/SKILL.md';path.write_text(path.read_text()+'\nAdditional reviewed fixture instruction.\n')
                updated=h.preview('caddie-workflow')
                self.assertIn('+Additional reviewed',updated['update_diff'])
                record=h.mutate('skill.update',{**self.ident,'skill_id':'caddie-workflow','review_digest':updated['review_digest'],'expected_revision':1})
                self.assertNotEqual(installed['digest'],record['digest'])
                self.assertEqual(installed['digest'],hashlib.sha256((self.root/record['backup']/'SKILL.md').read_bytes()).hexdigest())
                self.assertEqual('unconfirmed',record['available_to_client'])
