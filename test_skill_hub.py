import unittest
from pathlib import Path
from unittest.mock import patch
from test_workspace import WorkspaceCase
import skill_hub as h

class SkillCase(WorkspaceCase):
    def install(self):
        preview=h.preview('buildcompass-workflow')
        return h.mutate('skill.install',{**self.ident,'skill_id':'buildcompass-workflow','review_digest':preview['review_digest']})
    def test_install_requires_review_and_preserves_edits(self):
        with self.assertRaisesRegex(ValueError,'Review'): h.mutate('skill.install',{**self.ident,'skill_id':'buildcompass-workflow'})
        installed=self.install(); path=self.root/installed['path']/'SKILL.md'; path.write_text('my changes')
        with self.assertRaisesRegex(ValueError,'modified'): h.mutate('skill.remove',{**self.ident,'skill_id':'buildcompass-workflow','expected_revision':1})
        self.assertEqual('my changes',path.read_text())
    def test_disable_moves_out_of_discovery_then_removes_owned_files(self):
        installed=self.install()
        disabled=h.mutate('skill.disable',{**self.ident,'skill_id':'buildcompass-workflow','expected_revision':1})
        self.assertFalse((self.root/installed['path']).exists());self.assertTrue((self.root/disabled['path']).exists())
        h.mutate('skill.remove',{**self.ident,'skill_id':'buildcompass-workflow','expected_revision':2})
        self.assertFalse((self.root/disabled['path']).exists())
    def test_agent_cannot_install_and_selection_is_not_usage(self):
        preview=h.preview('buildcompass-workflow')
        self.assertEqual('Project work and evidence',preview['name'])
        with self.assertRaisesRegex(ValueError,'user action'): h.mutate('skill.install',{**self.ident,'skill_id':'buildcompass-workflow','review_digest':preview['review_digest']},actor='codex')
        h.mutate('skill.select',{**self.ident,'skill_id':'buildcompass-workflow'})
        with patch.object(h,'inventory',return_value=[]): state=h.get_state()
        self.assertEqual([],state['installed']);self.assertEqual([],state['usage']);self.assertTrue(state['selections'])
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
                preview=h.preview('buildcompass-workflow')
                installed=h.mutate('skill.install',{**self.ident,'skill_id':'buildcompass-workflow','review_digest':preview['review_digest']})
                path=bundle/'skills/buildcompass-workflow/SKILL.md';path.write_text(path.read_text()+'\nAdditional reviewed fixture instruction.\n')
                updated=h.preview('buildcompass-workflow')
                self.assertIn('+Additional reviewed',updated['update_diff'])
                record=h.mutate('skill.update',{**self.ident,'skill_id':'buildcompass-workflow','review_digest':updated['review_digest'],'expected_revision':1})
                self.assertNotEqual(installed['digest'],record['digest'])
                self.assertEqual(installed['digest'],hashlib.sha256((self.root/record['backup']/'SKILL.md').read_bytes()).hexdigest())
                self.assertEqual('unconfirmed',record['available_to_client'])
