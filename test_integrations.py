from pathlib import Path
from unittest.mock import patch
import unittest
import concurrent.futures
from test_workspace import WorkspaceCase
import integrations as i
import policy
import workspace as w

class IntegrationsCase(WorkspaceCase):
    def mutate(self,action,**args):return i.mutate(action,{**self.ident,**args})
    def test_disabled_never_calls_client_and_codex_isolation_is_explicit(self):
        with patch.object(i.shutil,'which') as which:
            with self.assertRaisesRegex(ValueError,'disabled'):self.mutate('explanations.preview',text='failure')
            which.assert_not_called()
        self.mutate('explanations.configure',enabled=True,client='codex')
        with patch.object(i.shutil,'which',return_value='/usr/bin/true'):
            with self.assertRaisesRegex(ValueError,'unavailable'):self.mutate('explanations.preview',text='failure')
    def test_claude_preview_redacts_and_disables_external_tools(self):
        self.mutate('explanations.configure',enabled=True,client='claude')
        with patch.object(i.shutil,'which',return_value='/usr/bin/true'):
            preview=self.mutate('explanations.preview',text='FAIL password=fixture-secret')
        self.assertNotIn('fixture-secret',preview['payload']);self.assertIn('--strict-mcp-config',preview['review']['command']);self.assertIn('--disable-slash-commands',preview['review']['command'])
    def test_publishing_binds_current_checks_and_full_adapter(self):
        (self.root/'app').write_text('one');(self.root/'artifact.zip').write_bytes(b'artifact')
        check=self.call('check.propose',task_id='T-1',criterion='works');self.call('check.record',id=check['id'],expected_revision=1,verdict='passed',observation='observed',snapshot_paths=['app'])
        script={'id':'publish','cmd':'true','publishing':{'provider':'fixture','target':'fixture://test','artifact':'artifact.zip','verification':'fixture status'}}
        with patch.object(i.runner,'find_script',return_value=script):
            preview=self.mutate('publishing.preview',script='publish',task_id='T-1')
            (self.root/'app').write_text('changed')
            with self.assertRaisesRegex(ValueError,'checks|files'):self.mutate('plan.approve',id=preview['id'],digest=preview['review']['digest'])
            (self.root/'app').write_text('one');script['publishing']['verification']='changed'
            with self.assertRaisesRegex(ValueError,'adapter'):self.mutate('plan.approve',id=preview['id'],digest=preview['review']['digest'])

if __name__=='__main__':unittest.main()
