from pathlib import Path
import json
import subprocess
from unittest.mock import patch
import unittest
import concurrent.futures
from work.test_workspace import WorkspaceCase
from caddie.ai import integrations as i
from caddie.core import policy
from caddie.work import workspace as w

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
    def test_claude_default_model_problem_names_the_effective_model(self):
        payload={'is_error':True,'result':"There's an issue with the selected model (fable[1m]). It may not exist.",
                 'modelUsage':{'claude-haiku':{}}}
        client={'available':True,'authenticated':True,'executable':'/bin/claude'}
        with patch.object(i,'_client_state',return_value=client),patch.object(i,'_configured_model',return_value='fable[1m]'), \
             patch.object(i.subprocess,'run',return_value=subprocess.CompletedProcess([],1,json.dumps(payload),'')):
            i._MODEL_CACHE.clear();result=i.model_status('claude','')
        self.assertEqual('fable[1m]',result['effective_model']);self.assertFalse(result['resolves']);self.assertEqual('problem',result['status'])

    def test_selected_model_success_is_ready_without_substitution(self):
        payload={'is_error':False,'result':'READY','modelUsage':{'claude-sonnet':{}}}
        client={'available':True,'authenticated':True,'executable':'/bin/claude'}
        with patch.object(i,'_client_state',return_value=client),patch.object(i,'_configured_model',return_value='fable[1m]'), \
             patch.object(i.subprocess,'run',return_value=subprocess.CompletedProcess([],0,json.dumps(payload),'')):
            i._MODEL_CACHE.clear();result=i.model_status('claude','claude-sonnet')
        self.assertEqual('claude-sonnet',result['effective_model']);self.assertTrue(result['resolves'])
    def test_codex_default_probe_names_and_tests_the_console_safe_default(self):
        client={'available':True,'authenticated':True,'executable':'/bin/codex'}
        completed=subprocess.CompletedProcess([],0,'{"type":"turn.completed"}\n','')
        with patch.object(i,'_client_state',return_value=client),patch.object(i,'_configured_model',return_value='gpt-6-astra'), \
             patch.object(i.subprocess,'run',return_value=completed) as run:
            i._MODEL_CACHE.clear();result=i.model_status('codex','')
        self.assertEqual('CLI default',result['effective_model']);self.assertTrue(result['resolves'])
        self.assertIn('--ignore-user-config',run.call_args.args[0]);self.assertNotIn('--model',run.call_args.args[0])
    def test_codex_selected_model_failure_keeps_the_tested_name(self):
        client={'available':True,'authenticated':True,'executable':'/bin/codex'}
        output='{"type":"error","message":"The selected model is unavailable"}\n'
        with patch.object(i,'_client_state',return_value=client), \
             patch.object(i.subprocess,'run',return_value=subprocess.CompletedProcess([],1,output,'')) as run:
            i._MODEL_CACHE.clear();result=i.model_status('codex','gpt-6-astra')
        self.assertEqual('gpt-6-astra',result['effective_model']);self.assertFalse(result['resolves'])
        command=run.call_args.args[0];self.assertEqual('gpt-6-astra',command[command.index('--model')+1])
    def test_publishing_binds_current_execution_evidence_and_full_adapter(self):
        (self.root/'app').write_text('one');(self.root/'artifact.zip').write_bytes(b'artifact')
        with w.database() as conn:
            w.put(conn,'evidence','run-1',{'task_id':'T-1','kind':'observed_execution','outcome_success':True,'snapshot':w.snapshot(['app'])})
        script={'id':'publish','cmd':'true','publishing':{'provider':'fixture','target':'fixture://test','artifact':'artifact.zip','verification':'fixture status'}}
        with patch.object(i.runner,'find_script',return_value=script):
            preview=self.mutate('publishing.preview',script='publish',task_id='T-1')
            (self.root/'app').write_text('changed')
            with self.assertRaisesRegex(ValueError,'evidence|files'):self.mutate('plan.approve',id=preview['id'],digest=preview['review']['digest'])
            (self.root/'app').write_text('one');script['publishing']['verification']='changed'
            with self.assertRaisesRegex(ValueError,'adapter'):self.mutate('plan.approve',id=preview['id'],digest=preview['review']['digest'])

if __name__=='__main__':unittest.main()
