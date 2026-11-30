import concurrent.futures
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
import unittest
import caddie
from caddie.ai import integrations
from caddie.core import policy
from caddie.core import project
from caddie.run import runner
from caddie.work import workspace as w
from work.test_workspace import WorkspaceCase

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

    def test_engine_root_is_derived_for_embedded_and_standalone_checkouts(self):
        from caddie.core import project
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'repo'; embedded=root/'tools'/'console'; embedded.mkdir(parents=True)
            (root/'.git').mkdir()
            self.assertEqual(root,project._repository_root(embedded))
            standalone=Path(directory)/'standalone'; standalone.mkdir()
            self.assertEqual(standalone,project._repository_root(standalone))

    def _record_run(self, run_id, status, exit_code, output=''):
        folder = self.root / '.console/var/runs' / run_id
        folder.mkdir(parents=True)
        (folder / 'meta.json').write_text(json.dumps({'id': run_id, 'script_id': 'check',
            'script_name': 'Check', 'status': status, 'exit_code': exit_code}))
        (folder / 'output.log').write_text(output)

    def test_requested_stop_is_not_a_problem(self):
        from caddie.clients import console_app
        self._record_run('stopped-run', 'stopped', 143, 'service stopped')
        self._record_run('stopped-signal', 'stopped', -15, 'service stopped')
        self.assertEqual([], console_app.problems())

    def test_real_nonzero_exit_is_a_problem(self):
        from caddie.clients import console_app
        self._record_run('failed-run', 'failed', 2, 'unexpected exit')
        result = console_app.problems()
        self.assertEqual(1, len(result))
        self.assertEqual('unknown', result[0]['category'])

    def test_home_and_workspace_share_stopped_and_failed_presentations(self):
        from caddie.clients import console_app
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
        from caddie.clients import console_app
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
        from caddie.clients import console_app
        with patch.object(console_app.tasks,'create',return_value={'id':'T-1'}) as create:
            console_app.mutate('project','task.create',{**self.ident,'title':'Fixture','outcome':'It works',
                                                        'actual':'It failed','locale':'ar'})
        notes=create.call_args.kwargs['notes']
        self.assertEqual('Expected outcome: It works\nActual behavior: It failed',notes)
    def test_narrow_mcp_session_claim_evidence_release_and_guards(self):
        from caddie.clients import mcp_server as m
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
            claim=call('console_workflow',{**args,'action':'claim.acquire'})
            self.assertFalse(claim['isError'])
            self.assertFalse(call('console_workflow',{**args,'action':'event.add','status':'investigating','summary':'Scoped review'})['isError'])
            evidence=call('console_workflow',{**args,'action':'evidence.add','kind':'agent_assertion','summary':'password=SyntheticPrivateFixtureOnly'})
            self.assertNotIn('SyntheticPrivateFixtureOnly',json.dumps(evidence))
            self.assertTrue(call('console_workflow',{**args,'action':'review.submit','decision':'accept'})['isError'])
            self.assertTrue(call('console_workflow',{**args,'action':'session.launch'})['isError'])
            self.assertTrue(call('console_session',{**self.ident,'client':'codex','role':'reviewer','command':'touch bad'})['isError'])
            self.assertTrue(call('console_workflow',{**args,'session_token':'invalid','action':'claim.acquire'})['isError'])
            self.assertTrue(call('console_workflow',{**args,'action':'check.propose','criterion':'Removed'})['isError'])
            self.assertFalse(call('console_workflow',{**args,'action':'claim.release','expected_revision':claim['structuredContent']['revision']})['isError'])
        help=w.read('help',{'task_id':'T-1'})
        self.assertEqual('console_session',help['examples'][0]['tool'])
        from caddie.ai import skill_hub
        self.assertIn('console_session',skill_hub.read('content',{'skill_id':'caddie-workflow'})['content'])
    def test_launch_summary_binds_task_role_executable_and_scope(self):
        from caddie.clients import console_app
        (self.root/'app.txt').write_text('fixture')
        preview=console_app.launch({'client':'codex','role':'reviewer','task_id':'T-1',
                                    'executable':'/usr/bin/true'},'user')
        summary=preview['summary']
        self.assertEqual({'id':'T-1','title':'Fixture'},summary['task'])
        self.assertEqual(str(self.root.resolve()),summary['project']['root'])
        self.assertEqual('reviewer',summary['role'])
        self.assertEqual('/usr/bin/true',summary['executable'])
        self.assertEqual(['.'],summary['scope'])
        self.assertIn('--sandbox read-only',preview['review']['command'])
        self.assertIn('--ignore-user-config',preview['review']['command'])

    def test_launch_preview_passes_an_explicit_model(self):
        from caddie.clients import console_app
        (self.root/'app.txt').write_text('fixture')
        preview=console_app.launch({'client':'codex','role':'reviewer','task_id':'T-1',
                                    'executable':'/usr/bin/true',
                                    'model':'gpt-test'},'user')
        self.assertEqual('gpt-test',preview['summary']['model'])
        self.assertIn('--model gpt-test',preview['review']['command'])
    def test_blank_launch_scope_accepts_a_bounded_whole_project_fingerprint(self):
        from caddie.clients import console_app
        briefing={'task':{'id':'T-1','title':'Fixture'},'snapshot':{'complete':False,'paths':None,
                  'revision':'one','fingerprint':'bounded','file_count':10000}}
        with patch.object(console_app.w,'read',return_value=briefing):
            preview=console_app.launch({'client':'codex','role':'reviewer','task_id':'T-1',
                                       'executable':'/usr/bin/true'},'user')
        self.assertEqual(['.'],preview['summary']['scope'])
    def test_settings_task_picker_payload_contains_only_open_unarchived_work(self):
        from caddie.clients import console_app
        cards=[{'id':'T-1','title':'Open','status':'todo'},{'id':'T-2','title':'Done','status':'done'},
               {'id':'T-3','title':'Hidden','status':'todo','archived':True}]
        clients=[{'id':'codex','available':True,'authenticated':True,'label':'Codex','version':'test'}]
        with patch.object(console_app.tasks,'read',return_value={'tasks':cards}), \
             patch.object(console_app,'capabilities',return_value={'clients':clients}), \
             patch.object(console_app.supervised,'restore_points_state',return_value={'available':False,'points':[]}):
            value=console_app.settings(False)
        self.assertEqual([{'id':'T-1','title':'Open'}],value['tasks'])
    def _register_before_src_layout(self, client):
        """Install a connection exactly as the flat layout did: python3 <checkout>/mcp_server.py."""
        from caddie.clients import console_app
        legacy = lambda program, *args: [sys.executable, str(caddie.HOME / (program + '.py'))]
        with patch.object(console_app.caddie, 'command', legacy):
            view = console_app.connection(client)
            console_app.install_connection({'client': client, 'digest': view['digest']}, 'user')
        return Path(view['path']), view['name']

    def _settings_for(self, client):
        from caddie.clients import console_app
        clients = [{'id': 'codex', 'available': True, 'authenticated': True, 'label': 'Codex', 'version': 'test'},
                   {'id': 'claude', 'available': True, 'authenticated': True, 'label': 'Claude Code', 'version': 'test'}]
        with patch.object(console_app.project, 'assistant_client', return_value=client), \
             patch.object(console_app, 'capabilities', return_value={'clients': clients}), \
             patch.object(console_app.supervised, 'restore_points_state', return_value={'available': False, 'points': []}):
            return console_app.settings(False)

    def test_mcp_registration_from_before_the_src_layout_is_stale_and_reconnecting_replaces_only_caddies_entry(self):
        from caddie.clients import console_app
        current = json.dumps(caddie.command('mcp_server')[1:])
        for client, settings_client in (('claude-code', 'claude'), ('codex', 'codex')):
            with self.subTest(client=client):
                path, name = self._register_before_src_layout(client)
                if client == 'claude-code':
                    data = json.loads(path.read_text()); data['mcpServers']['user-other'] = {'command': 'echo', 'args': ['hi']}
                    path.write_text(json.dumps(data))
                else:
                    path.write_text(path.read_text() + '\n[mcp_servers.user-other]\ncommand = "echo"\n')
                self.assertIn('mcp_server.py', path.read_text())
                with w.database() as conn: record = w.get(conn, 'connection', client)
                self.assertTrue(console_app.connection_stale(record))
                self.assertTrue(self._settings_for(settings_client)['connection_stale'])
                view = console_app.connection(client)
                console_app.install_connection({'client': client, 'digest': view['digest']}, 'user')
                text = path.read_text()
                self.assertNotIn('mcp_server.py', text)
                if client == 'claude-code':
                    servers = json.loads(text)['mcpServers']
                    self.assertEqual({'user-other', name}, set(servers))
                    self.assertEqual({'command': 'echo', 'args': ['hi']}, servers['user-other'])
                    self.assertEqual(caddie.command('mcp_server')[1:], servers[name]['args'])
                else:
                    self.assertIn('[mcp_servers.user-other]\ncommand = "echo"', text)
                    self.assertEqual(1, text.count(f'[mcp_servers.{name}]'))
                    self.assertIn('args = ' + current, text)
                with w.database() as conn: record = w.get(conn, 'connection', client)
                self.assertFalse(console_app.connection_stale(record))
                self.assertFalse(self._settings_for(settings_client)['connection_stale'])
                self.assertFalse(console_app.connection_stale(None))

    def test_an_edited_stale_mcp_entry_is_refused_and_left_as_it_is(self):
        from caddie.clients import console_app
        for client in ('claude-code', 'codex'):
            with self.subTest(client=client):
                path, name = self._register_before_src_layout(client)
                path.write_text(path.read_text().replace('mcp_server.py', 'mcp_server.py", "--edited'))
                before = path.read_text()
                view = console_app.connection(client)
                with self.assertRaisesRegex(ValueError, 'Connection was edited; preserve and resolve manually'):
                    console_app.install_connection({'client': client, 'digest': view['digest']}, 'user')
                self.assertEqual(before, path.read_text())

    def test_project_state_carries_task_references_not_board_records(self):
        from caddie.clients import console_app
        cards=[{'id':'T-1','title':'Open','notes':'large','moves':[{'to':'todo'}]}]
        with patch.object(console_app.runner,'state',return_value={}), \
             patch.object(console_app.tasks,'read',return_value={'tasks':cards}), \
             patch.object(console_app.w,'identity',return_value={}), \
             patch.object(console_app.w,'get_state',return_value={}), \
             patch.object(console_app.advisor,'poll_state',return_value={}), \
             patch.object(console_app.skill_hub,'get_state',return_value={}), \
             patch.object(console_app,'capabilities',return_value={}), \
             patch.object(console_app,'settings',return_value={}), \
             patch.object(console_app,'problems',return_value=[]), \
             patch.object(console_app.supervised,'state',return_value={}), \
             patch.object(console_app.integrations,'state',return_value={}):
            value=console_app.state()
        self.assertEqual([{'id':'T-1','title':'Open'}],value['tasks'])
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
    def test_restore_point_api_plainly_rejects_a_non_git_project(self):
        from caddie.ai import supervised
        with self.assertRaisesRegex(ValueError,'Git repository'):
            supervised.mutate('restore-point.create',{**self.ident})

if __name__=='__main__':unittest.main()
