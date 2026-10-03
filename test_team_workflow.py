import copy
import json
import shlex
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch, Mock
import console_app
import project_references
import runner
import team
import team_workflow as flow
import workspace as w
from test_workspace import WorkspaceCase


class TeamWorkflowCase(unittest.TestCase):
    setUp = WorkspaceCase.setUp
    tearDown = WorkspaceCase.tearDown
    call = WorkspaceCase.call

    def launched(self, role, client='codex', model='', effort=''):
        contract=flow.resolve({'team_role':role,'client':client,'model':model,'effort':effort})
        run=SimpleNamespace(id='fixture-'+role, task_id='T-1', env_extra={}, done=False, proc=None, assistant_error=None)
        run.meta=lambda:{'status':'ok' if run.done else 'running','team_config':run.team_config}
        run._persist_meta=Mock()
        with w.database() as conn: flow.bind_run(conn,run,contract)
        self.addCleanup(runner.RUNS.pop,run.id,None);runner.RUNS[run.id]=run
        registered=self.call('session.register',client='claude-code' if client=='claude' else client,
            role=contract['role'],run_id=run.id,launch_token=run.env_extra['CADDIE_LAUNCH_TOKEN'])
        args={'session_id':registered['id'],'session_token':registered['session_token'],'task_id':'T-1'}
        claim=self.call('claim.acquire',**args)
        return run,args,claim

    def checkpoint(self, role, step, **extra):
        run,args,claim=self.launched(role)
        result=self.call('checkpoint.record',**args,step=step,expected_revision=flow.read('T-1')['revision'],summary='Actual scoped work and decision',**extra)
        self.call('claim.release',**args,expected_revision=claim['revision'])
        run.done=True
        return result,run,args

    def brief(self): return self.checkpoint('qaid','brief')

    def test_fresh_independent_verification_allows_completion_but_source_changes_revoke_it(self):
        (self.root/'source.py').write_text('version=1')
        self.brief()
        self.checkpoint('sanad_senior','implementation',contracts_changed=False)
        result,run,_=self.checkpoint('raqeeb_junior','verification',outcome='pass',evidence='python checks: 8 passed')
        self.assertEqual('agent_report',result['verification']['provenance'])
        self.assertTrue(flow.read('T-1')['ready']);flow.guard_done('T-1')
        (self.root/'source.py').write_text('version=2')
        with self.assertRaisesRegex(ValueError,'stale'):flow.guard_done('T-1')

    def test_contract_change_requires_katib_before_review(self):
        self.brief();self.checkpoint('sanad_junior','implementation',contracts_changed=True)
        with self.assertRaisesRegex(ValueError,'Katib'):flow.gate_launch('T-1',flow.resolve({'team_role':'raqeeb_senior'}))
        self.checkpoint('katib','documentation')
        self.checkpoint('raqeeb_senior','verification',outcome='pass',evidence='Contract tests passed')
        self.assertTrue(flow.read('T-1')['ready'])

    def test_missing_checkpoints_block_board_done(self):
        self.brief()
        with self.assertRaisesRegex(ValueError,'implementation required'):w.tasks.update('T-1',status='done')

    def test_builder_cannot_report_reviewer_checkpoint(self):
        self.brief();run,args,claim=self.launched('sanad_senior')
        with self.assertRaisesRegex(ValueError,'different team role'):
            self.call('checkpoint.record',**args,step='verification',expected_revision=flow.read('T-1')['revision'],summary='Self approval',outcome='pass',evidence='claim')

    def test_unbound_session_cannot_certify_role_or_steal_binding(self):
        run,args,claim=self.launched('qaid')
        with self.assertRaisesRegex(ValueError,'credentials'):
            self.call('session.register',client='codex',role='observer',run_id=run.id,launch_token='wrong')
        with self.assertRaisesRegex(ValueError,'already registered'):
            self.call('session.register',client='codex',role='observer',run_id=run.id,launch_token=run.env_extra['CADDIE_LAUNCH_TOKEN'])
        self.call('claim.release',**args,expected_revision=claim['revision'])
        session=self.call('session.register',client='codex',role='reviewer')
        other={'session_id':session['id'],'session_token':session['session_token'],'task_id':'T-1'}
        self.call('claim.acquire',**other)
        with self.assertRaisesRegex(ValueError,'team session'):
            self.call('checkpoint.record',**other,step='verification',summary='claim',expected_revision=1)

    def test_stale_revisions_fail_and_brief_updates_clear_downstream(self):
        self.brief();self.checkpoint('sanad_senior','implementation',contracts_changed=False)
        run,args,claim=self.launched('qaid')
        with self.assertRaisesRegex(ValueError,'Stale revision'):
            self.call('checkpoint.record',**args,step='brief',summary='new',expected_revision=0)
        result=self.call('checkpoint.record',**args,step='brief',summary='new scope',expected_revision=flow.read('T-1')['revision'])
        self.assertNotIn('implementation',result)

    def test_reported_failure_and_unfinished_session_do_not_pass_completion(self):
        self.brief();self.checkpoint('sanad_senior','implementation',contracts_changed=False)
        _,run,_=self.checkpoint('raqeeb_senior','verification',outcome='fail',evidence='Actual test failed')
        with self.assertRaisesRegex(ValueError,'has not passed'):flow.guard_done('T-1')
        run.done=False
        self.assertIn('verification session must finish successfully',flow.read('T-1')['blockers'])

    def test_task_notes_change_revokes_brief(self):
        self.brief()
        with patch.object(w.tasks,'read',return_value={'tasks':[{'id':'T-1','title':'Changed scope'}]}):
            with self.assertRaisesRegex(ValueError,'brief changed'):flow.gate_launch('T-1',flow.resolve({'team_role':'sanad_senior'}))

    def test_runtime_alias_is_observed_but_effort_is_not_invented_and_mismatch_latches(self):
        run,_,_=self.launched('qaid','claude','sonnet','high')
        flow.observed(run,json.dumps({'type':'assistant','message':{'model':'sonnet'}}))
        self.assertEqual({},run.team_config['observed'])
        flow.observed(run,json.dumps({'type':'system','subtype':'init','model':'claude-sonnet-4-6'}))
        self.assertEqual('partially_observed',run.team_config['status'])
        self.assertNotIn('effort',run.team_config['observed'])
        flow.observed(run,json.dumps({'type':'system','subtype':'init','model':'claude-opus-4-6'}))
        self.assertEqual('mismatch',run.team_config['status'])
        flow.observed(run,json.dumps({'type':'system','subtype':'init','model':'claude-sonnet-4-6'}))
        self.assertEqual('mismatch',run.team_config['status'])

    def save_role(self, **values):
        saved=team.state();roles=copy.deepcopy(saved['roles']);roles[0].update(values)
        return team.save({**self.ident,'roles':roles,'expected_revision':saved['revision']})

    def test_team_launch_pins_saved_client_model_and_effort_and_refreshes_reference(self):
        project_references.ensure(self.root)
        self.save_role(agent='claude',model='sonnet',effort='high')
        preview=console_app.launch({'team_role':'qaid','client':'codex','task_id':'T-1','executable':sys.executable},'user')
        self.assertEqual('claude',preview['summary']['client'])
        with w.database() as conn: plan=w.get(conn,'launch_plan',preview['plan_id'])
        argv=shlex.split(plan['script']['cmd'])
        self.assertEqual('sonnet',argv[argv.index('--model')+1]);self.assertEqual('high',argv[argv.index('--effort')+1])
        self.assertIn('model: sonnet',(self.root/project_references.TEAM).read_text())
        self.assertIn('(TEAM.md)',(self.root/project_references.INDEX).read_text())
        with self.assertRaisesRegex(ValueError,'conflicts'):flow.resolve({'team_role':'qaid','model':'opus'})

    def test_codex_launch_passes_effort_and_mcp_binding_env_without_token_in_command(self):
        self.save_role(agent='codex',model='gpt-6-sol',effort='high')
        preview=console_app.launch({'team_role':'qaid','task_id':'T-1','executable':sys.executable},'user')
        with w.database() as conn: plan=w.get(conn,'launch_plan',preview['plan_id'])
        argv=shlex.split(plan['script']['cmd'])
        self.assertIn('model_reasoning_effort="high"',argv)
        self.assertTrue(any('env_vars=' in a and 'CADDIE_LAUNCH_TOKEN' in a for a in argv))
        run=runner.Run(plan['script']);run.task_id='T-1'
        self.addCleanup(run._log_fh.close)
        with w.database() as conn:flow.bind_run(conn,run,plan['team_config'])
        self.assertNotIn(run.env_extra['CADDIE_LAUNCH_TOKEN'],json.dumps(run.meta()))
        self.assertNotIn(run.env_extra['CADDIE_LAUNCH_TOKEN'],run.full_cmd)

    def test_changed_team_after_preview_requires_review_again(self):
        preview=console_app.launch({'team_role':'qaid','task_id':'T-1','executable':sys.executable},'user')
        self.save_role(name='Project lead')
        with self.assertRaisesRegex(ValueError,'Team changed'):
            console_app.launch({'preview':False,'plan_id':preview['plan_id']},'user')

    def test_unsupported_and_resumed_roles_are_rejected(self):
        self.save_role(agent='other',custom_agent='Fixture')
        with self.assertRaisesRegex(ValueError,'unsupported'):flow.resolve({'team_role':'qaid'})
        with self.assertRaisesRegex(ValueError,'fresh'):flow.resolve({'team_role':'raqeeb_senior','resume_session':'old'})

    def test_reference_sync_preserves_authored_text(self):
        project_references.ensure(self.root)
        path=self.root/project_references.TEAM
        path.write_text('User guidance before\n'+path.read_text()+'\nUser guidance after')
        self.save_role(name='The lead')
        text=path.read_text();self.assertIn('User guidance before',text);self.assertIn('User guidance after',text)
        self.assertEqual(1,text.count('<!-- caddie-team -->'))

    def test_real_fixture_process_reports_mismatch_and_is_stopped(self):
        import time
        command=[sys.executable,'-u','-c', 'import json,time;print(json.dumps({"type":"system","subtype":"init","model":"claude-opus-fixture"}));time.sleep(10)']
        run=runner.Run({'id':'assistant-claude','name':'Fixture CLI','cmd':shlex.join(command),'cwd':'.'})
        run.task_id='T-1'
        contract=flow.resolve({'team_role':'qaid','client':'claude','model':'sonnet'})
        with w.database() as conn:flow.bind_run(conn,run,contract)
        self.addCleanup(lambda:run.stop() if not run.done else None)
        run.start()
        deadline=time.time()+5
        while not run.done and time.time()<deadline:time.sleep(.02)
        self.assertTrue(run.done)
        self.assertEqual('failed',run.status)
        self.assertEqual('mismatch',run.meta()['team_config']['status'])
        self.assertNotIn(run.env_extra['CADDIE_LAUNCH_TOKEN'],(run.folder/'meta.json').read_text() if hasattr(run,'folder') else json.dumps(run.meta()))

    def test_mcp_registration_injects_launch_binding_without_accepting_it_from_the_model(self):
        import os, mcp_server
        with patch.dict(os.environ,{'CADDIE_RUN_ID':'fixture-run','CADDIE_LAUNCH_TOKEN':'private-binding'}),patch.object(mcp_server,'tool_console_mutate',return_value={}) as call:
            mcp_server.tool_console_session({**self.ident,'client':'codex','role':'observer'})
        self.assertEqual('private-binding',call.call_args.args[0]['args']['launch_token'])
        schema=next(t['inputSchema'] for t in mcp_server.TOOLS if t['name']=='console_session')
        self.assertNotIn('launch_token',schema['properties'])
        self.assertNotIn('run_id',schema['properties'])

if __name__=='__main__':unittest.main()
