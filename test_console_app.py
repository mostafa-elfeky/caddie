import concurrent.futures
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch
import unittest
import integrations
import policy
import project
import runner
import workspace as w
from test_workspace import WorkspaceCase

class ApplicationCase(WorkspaceCase):
    def test_project_environment_prefers_caddie_and_accepts_legacy_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / 'first'
            legacy = Path(directory) / 'legacy'
            first.mkdir()
            legacy.mkdir()
            with patch.dict(os.environ, {project.ENV_VAR: str(first),
                                         project.LEGACY_ENV_VAR: str(legacy)}, clear=True):
                self.assertEqual(first.resolve(), project._resolve_root())
            with patch.dict(os.environ, {project.LEGACY_ENV_VAR: str(legacy)}, clear=True):
                self.assertEqual(legacy.resolve(), project._resolve_root())

    def _record_run(self, run_id, status, exit_code, output=''):
        folder = self.root / '.console/var/runs' / run_id
        folder.mkdir(parents=True)
        (folder / 'meta.json').write_text(json.dumps({'id': run_id, 'script_id': 'check',
            'script_name': 'Check', 'status': status, 'exit_code': exit_code}))
        (folder / 'output.log').write_text(output)

    def test_requested_stop_is_not_a_problem(self):
        import console_app
        self._record_run('stopped-run', 'stopped', 143, 'service stopped')
        self._record_run('stopped-signal', 'stopped', -15, 'service stopped')
        self.assertEqual([], console_app.problems())

    def test_real_nonzero_exit_is_a_problem(self):
        import console_app
        self._record_run('failed-run', 'failed', 2, 'unexpected exit')
        result = console_app.problems()
        self.assertEqual(1, len(result))
        self.assertEqual('unknown', result[0]['category'])

    def test_home_and_workspace_share_stopped_and_failed_presentations(self):
        import console_app
        stopped = runner.present_run({'status': 'stopped', 'exit_code': -15})
        failed = runner.present_run({'status': 'failed', 'exit_code': 2})
        self.assertEqual({'label': 'stopped', 'tone': 'quiet', 'is_problem': False}, stopped)
        self.assertEqual({'label': 'failed', 'tone': 'negative', 'is_problem': True}, failed)
        self._record_run('stopped-run', 'stopped', -15, 'stopped')
        self._record_run('failed-run', 'failed', 2, 'failed')
        workspace_ids = {problem['run_id'] for problem in console_app.problems()}
        self.assertNotIn('stopped-run', workspace_ids)
        self.assertIn('failed-run', workspace_ids)

    def test_benign_failed_word_does_not_claim_failed_check(self):
        import console_app
        self._record_run('benign-word', 'failed', 1, 'Connection attempt failed over but retry completed')
        result = console_app.problems()
        self.assertEqual(1, len(result))
        self.assertNotEqual('failed_check', result[0]['category'])

    def test_beginner_actions_keep_operations_out_of_checks(self):
        for script in ({'id':'docker-down','name':'Docker down'},{'id':'scraper-deploy','name':'Deploy scraper to Docker'},
                       {'id':'deploy-iphone','name':'Deploy to iPhone'},{'id':'deploy-test','name':'Deploy test service'}):
            self.assertEqual('operation',runner.beginner_role(script))
        for script in ({'id':'lint-apps'},{'id':'gradle-test'},{'name':'Build web apps'},{'id':'project-abc','role':'check'}):
            self.assertEqual('check',runner.beginner_role(script))
        self.assertEqual('preview',runner.beginner_role({'id':'storefront','service':True,'port':5173}))
    def test_task_creation_ignores_legacy_locale_and_keeps_english_notes(self):
        import console_app
        with patch.object(console_app.tasks,'create',return_value={'id':'T-1'}) as create:
            console_app.mutate('project','task.create',{**self.ident,'title':'Fixture','outcome':'It works',
                                                        'actual':'It failed','locale':'ar'})
        notes=create.call_args.kwargs['notes']
        self.assertEqual('Expected outcome: It works\nActual behavior: It failed',notes)
    def test_narrow_mcp_session_claim_handoff_and_guards(self):
        import mcp_server as m
        def http(path,payload=None):
            return True,json.dumps(w.mutate(path.rsplit('/',1)[-1],payload,actor='agent'))
        def call(name,args):
            return m.handle({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':name,'arguments':args}})['result']
        definitions={d['name']:d for d in m.TOOLS}
        for name in ('console_session','console_workflow'):
            self.assertFalse(definitions[name]['annotations']['readOnlyHint'])
            self.assertFalse(definitions[name]['annotations']['destructiveHint'])
            self.assertFalse(definitions[name]['annotations']['openWorldHint'])
        self.assertTrue(definitions['console_mutate']['annotations']['destructiveHint'])
        with patch.object(m,'http',side_effect=http):
            registered=call('console_session',{**self.ident,'client':'codex','role':'reviewer'})
            self.assertFalse(registered['isError'])
            session=registered['structuredContent'];self.assertTrue(session['session_token'])
            args={**self.ident,'task_id':'T-1','session_id':session['id'],'session_token':session['session_token']}
            self.assertFalse(call('console_workflow',{**args,'action':'claim.acquire'})['isError'])
            self.assertFalse(call('console_workflow',{**args,'action':'event.add','status':'investigating','summary':'Scoped review'})['isError'])
            evidence=call('console_workflow',{**args,'action':'evidence.add','kind':'agent_assertion','summary':'password=SyntheticPrivateFixtureOnly'})
            self.assertNotIn('SyntheticPrivateFixtureOnly',json.dumps(evidence))
            self.assertTrue(call('console_workflow',{**args,'action':'review.submit','decision':'accept'})['isError'])
            self.assertTrue(call('console_workflow',{**args,'action':'session.launch'})['isError'])
            self.assertTrue(call('console_session',{**self.ident,'client':'codex','role':'reviewer','command':'touch bad'})['isError'])
            self.assertTrue(call('console_workflow',{**args,'session_token':'invalid','action':'claim.acquire'})['isError'])
            self.assertTrue(call('console_workflow',{**args,'session_token':'invalid','action':'check.propose','criterion':'Invalid session'})['isError'])
            self.assertFalse(call('console_workflow',{**args,'action':'handoff.add','goal':'Independent review','next_action':'User reviews findings'})['isError'])
        help=w.read('help',{'task_id':'T-1'})
        self.assertEqual('console_session',help['examples'][0]['tool'])
        import skill_hub
        self.assertIn('console_session',skill_hub.read('content',{'skill_id':'caddie-workflow'})['content'])
    def test_launch_summary_binds_task_role_executable_and_scope(self):
        import console_app
        (self.root/'app.txt').write_text('fixture')
        preview=console_app.launch({'client':'codex','role':'reviewer','task_id':'T-1',
                                    'executable':'/usr/bin/true','snapshot_paths':['app.txt']},'user')
        summary=preview['summary']
        self.assertEqual({'id':'T-1','title':'Fixture'},summary['task'])
        self.assertEqual(str(self.root.resolve()),summary['project']['root'])
        self.assertEqual('reviewer',summary['role'])
        self.assertEqual('/usr/bin/true',summary['executable'])
        self.assertEqual(['app.txt'],summary['scope'])
        self.assertIn('--sandbox read-only',preview['review']['command'])
    def test_durable_history_survives_owner_restart(self):
        folder=self.root/'.console/var/runs/fixture';folder.mkdir(parents=True)
        (folder/'meta.json').write_text(json.dumps({'id':'fixture','script_id':'check','script_name':'Check','status':'running','started':123,'exit_code':None}))
        with patch.object(runner,'RUNS',{}),patch.object(runner,'RUNS_DIR',str(folder.parent)),patch.object(runner,'load_scripts',return_value=[{'id':'check','cmd':'true'}]):
            state=runner.state()
        self.assertEqual('disconnected',state['runs'][0]['status']);self.assertEqual('fixture',state['scripts'][0]['run']['id'])
    def test_one_execution_for_two_approved_requests(self):
        integrations.mutate('explanations.configure',{**self.ident,'enabled':True,'client':'claude'})
        with patch.object(integrations.shutil,'which',return_value='/usr/bin/true'):
            plan=integrations.mutate('explanations.preview',{**self.ident,'text':'fixture failure'})
        approvals=[integrations.mutate('plan.approve',{**self.ident,'id':plan['id'],'digest':plan['review']['digest']})['approval'] for _ in range(2)]
        started=[]
        class FakeRun:
            def __init__(self,*args):self.id='fixture-run'
            def start(self):started.append(self.id)
        def launch(approval):
            try:return integrations.mutate('plan.run',{**self.ident,'id':plan['id'],'approval':approval})
            except ValueError:return None
        with patch.object(integrations.runner,'Run',FakeRun),patch.object(integrations.runner,'RUNS',{}):
            with concurrent.futures.ThreadPoolExecutor(2) as pool:results=list(pool.map(launch,approvals))
        self.assertEqual(1,sum(r is not None for r in results));self.assertEqual(['fixture-run'],started)
    def test_recovery_parent_symlink_is_rejected(self):
        import supervised
        import tempfile
        file=self.root/'app';file.write_text('original')
        point=supervised.mutate('checkpoint.capture',{**self.ident,'title':'before','paths':['app']});file.write_text('changed')
        preview=supervised.read('checkpoint.preview',{'id':point['id']})
        with tempfile.TemporaryDirectory() as outside:
            (self.root/'.console/var/checkpoint-recovery').symlink_to(outside,target_is_directory=True)
            with self.assertRaisesRegex(ValueError,'Recovery'):supervised.mutate('checkpoint.restore',{**self.ident,'id':point['id'],'digest':preview['digest']})
            self.assertEqual([],list(Path(outside).iterdir()))

if __name__=='__main__':unittest.main()
