"""Caddie's e2e step executor (T-0020): the managed copy, launch wiring, guidance, and the
executor itself driven by node with a fake `claude`/`codex` CLI on PATH."""
import copy
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from caddie.projects import bootstrap
from caddie.clients import console_app
from caddie.qa import e2e_executor
from caddie.ai import project_references, team
from caddie.run import runner
from caddie.work import workspace as w
from caddie.ai import team_workflow as flow
from work import test_workspace  # module import, so WorkspaceCase's own tests are not collected here again


class ManagedCopyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name).resolve()
        self.path = self.root/e2e_executor.PATH
        (self.root/'e2e.config.ts').write_text('export default {}\n')  # only e2e projects get the copy

    def tearDown(self): self.tmp.cleanup()

    def test_created_then_current_with_a_hash_header(self):
        self.assertEqual('created', e2e_executor.sync(self.root)['state'])
        text = self.path.read_text()
        self.assertTrue(text.startswith('// Caddie-managed e2e executor; sha256 '))
        self.assertIn('export function caddieExecutor', text)
        self.assertEqual(e2e_executor.SOURCE.read_text(), text.partition('\n')[2])
        before = self.path.stat().st_mtime_ns
        self.assertEqual('current', e2e_executor.sync(self.root)['state'])
        self.assertEqual(before, self.path.stat().st_mtime_ns)

    def test_an_unedited_older_copy_is_refreshed(self):
        old_body = '// an older Caddie executor\nexport const old = 1;\n'
        import hashlib
        self.path.parent.mkdir(parents=True)
        self.path.write_text('// Caddie-managed e2e executor; sha256 '+hashlib.sha256(old_body.encode()).hexdigest()+'. '+e2e_executor.NOTE+'\n'+old_body)
        self.assertEqual('updated', e2e_executor.sync(self.root)['state'])
        self.assertEqual(e2e_executor.render(), self.path.read_text())

    def test_an_edited_copy_or_a_users_own_file_is_kept_byte_for_byte(self):
        e2e_executor.sync(self.root)
        edited = self.path.read_text().replace("name: 'caddie-cli'", "name: 'my-cli'")
        self.path.write_text(edited)
        self.assertEqual('edited', e2e_executor.sync(self.root)['state'])
        self.assertEqual(edited, self.path.read_text())
        own = 'export const mine = true;\n'
        self.path.write_text(own)
        self.assertEqual('edited', e2e_executor.sync(self.root)['state'])
        self.assertEqual(own, self.path.read_text())
        # Negative control: deleting it brings Caddie's copy back.
        self.path.unlink()
        self.assertEqual('created', e2e_executor.sync(self.root)['state'])

    def test_symlink_or_folder_is_refused_without_writing(self):
        outside = tempfile.TemporaryDirectory(); self.addCleanup(outside.cleanup)
        target = Path(outside.name)/'elsewhere.mjs'; target.write_text('outside\n')
        self.path.parent.mkdir(parents=True); self.path.symlink_to(target)
        result = e2e_executor.sync(self.root)
        self.assertEqual('error', result['state'])
        self.assertEqual('outside\n', target.read_text())
        self.path.unlink(); self.path.mkdir()
        self.assertEqual('error', e2e_executor.sync(self.root)['state'])

    def test_project_setup_and_team_sync_write_the_executor(self):
        project_references.ensure(self.root)
        self.assertEqual(e2e_executor.render(), self.path.read_text())
        self.assertEqual('current', project_references.sync_team(self.root)['e2e_executor']['state'])

    def test_only_a_project_with_an_e2e_config_or_a_request_gets_the_copy(self):
        (self.root/'e2e.config.ts').unlink()
        project_references.ensure(self.root)
        self.assertEqual('not_needed', project_references.sync_team(self.root)['e2e_executor']['state'])
        self.assertFalse(self.path.exists())
        # Two folders down is beyond the detector's rule (negative control); one folder down counts.
        (self.root/'apps/web').mkdir(parents=True); (self.root/'apps/web/e2e.config.ts').write_text('export default {}\n')
        self.assertEqual('not_needed', e2e_executor.sync(self.root)['state']); self.assertFalse(self.path.exists())
        (self.root/'web').mkdir(); (self.root/'web/e2e.config.mts').write_text('export default {}\n')
        self.assertEqual('created', e2e_executor.sync(self.root)['state'])
        (self.root/'web/e2e.config.mts').unlink()

    def test_without_a_config_an_existing_copy_is_kept_and_a_request_writes_it(self):
        (self.root/'e2e.config.ts').unlink()
        import hashlib
        old_body = '// an older Caddie executor\n'
        stale = '// Caddie-managed e2e executor; sha256 '+hashlib.sha256(old_body.encode()).hexdigest()+'. '+e2e_executor.NOTE+'\n'+old_body
        self.path.parent.mkdir(parents=True); self.path.write_text(stale)
        self.assertEqual('not_needed', e2e_executor.sync(self.root)['state'])
        self.assertEqual(stale, self.path.read_text())  # never deleted, not refreshed without a config
        self.assertEqual('updated', e2e_executor.sync(self.root, requested=True)['state'])
        self.path.unlink()
        self.assertEqual('created', e2e_executor.sync(self.root, requested=True)['state'])
        self.assertEqual(e2e_executor.render(), self.path.read_text())

    def test_environment_values(self):
        self.assertEqual({'CADDIE_E2E_CLIENT':'claude','CADDIE_E2E_MODEL':'sonnet'}, e2e_executor.environment('claude','sonnet'))
        self.assertEqual({'CADDIE_E2E_CLIENT':'codex'}, e2e_executor.environment('codex',''))
        self.assertEqual({}, e2e_executor.environment('any','sonnet'))


class LaunchEnvironmentTest(unittest.TestCase):
    setUp = test_workspace.WorkspaceCase.setUp
    tearDown = test_workspace.WorkspaceCase.tearDown
    call = test_workspace.WorkspaceCase.call

    def save(self, **roles):
        saved = team.state(); records = copy.deepcopy(saved['roles'])
        for record in records: record.update(roles.get(record['id'], {}))
        return team.save({**self.ident, 'roles':records, 'expected_revision':saved['revision']})

    def test_launch_review_carries_the_saved_raqeeb_and_the_started_run_gets_it(self):
        self.save(raqeeb_senior={'agent':'claude','model':'sonnet'})
        preview = console_app.launch({'team_role':'qaid','task_id':'T-1','executable':sys.executable},'user')
        expected = {'CADDIE_E2E_CLIENT':'claude','CADDIE_E2E_MODEL':'sonnet'}
        self.assertEqual(expected, preview['summary']['e2e_env'])
        approval = console_app.mutate('project','session.approve',{**self.ident,'plan_id':preview['plan_id'],'digest':preview['review']['digest']})['approval']
        test = self
        class QuietRun(runner.Run):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs); test.addCleanup(runner.RUNS.pop, self.id, None); test.addCleanup(self._log_fh.close)
            def start(self): pass
        with patch.object(runner, 'Run', QuietRun), patch.object(runner, 'RUNS_DIR', str(self.root/'.console/var/runs')):
            console_app.launch({'preview':False,'plan_id':preview['plan_id'],'approval':approval},'user')
        with w.database() as conn: plan = w.get(conn,'launch_plan',preview['plan_id'])
        run = runner.RUNS[plan['run_id']]
        self.assertEqual(expected, {k:v for k,v in run.env_extra.items() if k.startswith('CADDIE_E2E_')})
        self.assertIn('CADDIE_E2E_MODEL=sonnet', run.full_cmd)

    def test_a_raqeeb_launch_uses_its_own_client_and_model(self):
        self.save(raqeeb_senior={'agent':'any','model':''})
        contract = flow.resolve({'team_role':'raqeeb_senior','client':'codex'})
        self.assertEqual({'CADDIE_E2E_CLIENT':'codex'}, flow.e2e_env(contract))

    def test_other_roles_fall_back_to_raqeeb_junior_then_to_nothing(self):
        self.save(raqeeb_senior={'agent':'any'}, raqeeb_junior={'agent':'codex','model':'gpt-6-sol'})
        contract = flow.resolve({'team_role':'qaid','client':'claude'})
        self.assertEqual({'CADDIE_E2E_CLIENT':'codex','CADDIE_E2E_MODEL':'gpt-6-sol'}, flow.e2e_env(contract))
        self.save(raqeeb_junior={'agent':'other','custom_agent':'Gemini'})
        self.assertEqual({}, flow.e2e_env(contract))

    def test_team_read_reports_the_executor_copy(self):
        state = console_app.read('project','team')
        self.assertEqual('not_needed', state['e2e_executor']['state'])
        self.assertFalse((self.root/e2e_executor.PATH).exists())
        (self.root/'e2e.config.ts').write_text('export default {}\n')
        state = console_app.read('project','team')
        self.assertIn(state['e2e_executor']['state'], ('created','current'))
        self.assertTrue((self.root/e2e_executor.PATH).is_file())

    def test_a_registered_session_requests_the_executor(self):
        with self.assertRaisesRegex(ValueError, 'Session credentials'):
            self.call('e2e.executor', session_id='nope', session_token='nope')
        self.assertFalse((self.root/e2e_executor.PATH).exists())
        session = self.call('session.register', client='codex', role='reviewer')
        result = self.call('e2e.executor', session_id=session['id'], session_token=session['session_token'])
        self.assertEqual('created', result['state'])
        self.assertEqual(e2e_executor.render(), (self.root/e2e_executor.PATH).read_text())
        from caddie.clients import mcp_server
        self.assertIn('e2e.executor', mcp_server.WORKFLOW_ACTIONS)


class GuidanceTest(unittest.TestCase):
    setUp = test_workspace.WorkspaceCase.setUp
    tearDown = test_workspace.WorkspaceCase.tearDown

    def test_help_and_suggestion_describe_the_cli_executor_with_no_key(self):
        help_text = w.read('help', {})
        text = json.dumps(help_text)
        self.assertIn('caddie-executor.mjs', text); self.assertIn('no API key', text)
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); root = Path(tmp.name)
        (root/'e2e.config.ts').write_text('export default {}\n')
        side = bootstrap._e2e_recipes(root, [root/'e2e.config.ts'])[0]['side_effects']
        for point in ('caddie-executor.mjs', 'CADDIE_E2E_CLIENT', 'no API key'):
            self.assertIn(point, side)
        self.assertLessEqual(len(side), 500)
        self.assertNotIn('ANTHROPIC_API_KEY', side)


NODE = shutil.which('node')
DRIVER = r'''
import { pathToFileURL } from 'node:url';
const [executorPath, scenarioJson] = process.argv.slice(2);
const scenario = JSON.parse(scenarioJson);
const mod = await import(pathToFileURL(executorPath).href);
if (scenario.judge) {
  const judge = mod.caddieJudge();
  const out = await judge.doGenerate({ prompt: [{ role: 'system', content: 'Judge.' }, { role: 'user', content: [{ type: 'text', text: 'Does it hold?' }] }],
    responseFormat: { type: 'json', schema: { type: 'object', additionalProperties: false, required: ['verdict'], properties: { verdict: { type: 'string' } } } } });
  console.log(JSON.stringify({ judge: out, modelId: judge.modelId, spec: judge.specificationVersion }));
  process.exit(0);
}
const actions = [];
let modelCalls = 0; let turns; let transcript;
const controller = new AbortController();
const deadline = Date.now() + (scenario.stepMs ?? 60000);
const failing = new Set(scenario.failIds ?? []);
const act = (verb) => async (...args) => {
  actions.push([verb, ...args.map((a) => (a && typeof a === 'object' && 'id' in a) ? a.id : a)]);
  const target = args[0];
  if (target && failing.has(target.id)) throw Object.assign(new Error('node is stale'), { code: 'NODE_STALE' });
};
const ctx = {
  step: { kind: scenario.kind ?? 'act', index: 0, instruction: scenario.instruction ?? 'Save the form', params: undefined, secrets: [] },
  attempt: { testId: 't', attemptId: 'a', index: 0, signal: controller.signal, memory: new Map() },
  target: { name: 'web', platform: 'web', verbs: new Set(scenario.verbs ?? ['tap', 'type', 'press', 'select', 'scroll', 'navigate', 'back']) },
  signal: controller.signal, model: undefined, providerOptions: undefined, ledger: '', agentContext: undefined, pixelsTainted: false,
  budgets: {
    maxActions: 25, maxModelCalls: scenario.maxModelCalls ?? 25,
    actionsUsed: () => actions.length, remainingMs: () => deadline - Date.now(),
    recordModelCall(usage) {
      modelCalls += 1;
      if (modelCalls > this.maxModelCalls) throw Object.assign(new Error('budget'), { code: 'STEP_BUDGET_EXHAUSTED' });
    },
    runTool: async () => { throw new Error('not used'); },
  },
  observe: async () => ({ revision: 'r' + modelCalls, text: '#n1 button "Save"\n#n2 textbox "Name"', truncated: false, viewport: { width: 800, height: 600 }, path: '/form' }),
  actions: Object.fromEntries(['tap', 'type', 'typeSecret', 'press', 'select', 'check', 'hover', 'scroll', 'navigate', 'back', 'pressKey'].map((v) => [v, act(v)])),
  attachTranscript: (text) => { transcript = text; },
  attachTurns: (value) => { turns = value; },
  attachScreenshot: async () => 'none',
};
if (scenario.abortAfterMs) setTimeout(() => controller.abort(Object.assign(new Error('cancelled'), { code: 'CANCELLED' })), scenario.abortAfterMs);
const started = Date.now();
let verdict; let thrown;
try { verdict = await mod.caddieExecutor().runStep(ctx); } catch (error) { thrown = { code: error.code, message: error.message }; }
console.log(JSON.stringify({ verdict, thrown, actions, modelCalls, turns, transcript, elapsedMs: Date.now() - started }));
'''

FAKE = r'''#!{python}
import json, os, sys, time
folder = os.environ['FAKE_CLI_DIR']
log = os.path.join(folder, 'calls.jsonl')
index = sum(1 for _ in open(log)) if os.path.exists(log) else 0
responses = json.load(open(os.path.join(folder, 'responses.json')))
response = responses[min(index, len(responses) - 1)]
prompt = sys.stdin.read()
with open(log, 'a') as stream:
    stream.write(json.dumps({{'argv': sys.argv, 'name': os.path.basename(sys.argv[0]), 'prompt': prompt,
                             'leaked': sorted(k for k in os.environ if k in ('ANTHROPIC_API_KEY', 'OPENAI_API_KEY', 'CLAUDECODE', 'CLAUDE_CODE_SESSION_ID', 'CADDIE_LAUNCH_TOKEN'))}}) + '\n')
time.sleep(response.get('sleep', 0))
if 'answer' in response and '--output-last-message' in sys.argv:
    open(sys.argv[sys.argv.index('--output-last-message') + 1], 'w').write(response['answer'])
sys.stdout.write(response.get('stdout', ''))
sys.exit(response.get('exit', 0))
'''


def claude_result(value=None, text=None, is_error=False):
    record = {'type':'result', 'subtype':'error' if is_error else 'success', 'is_error':is_error,
              'result': text if text is not None else '', 'total_cost_usd':0.01,
              'usage':{'input_tokens':10, 'cache_read_input_tokens':90, 'cache_creation_input_tokens':0, 'output_tokens':5}}
    if value is not None: record['structured_output'] = value
    return json.dumps([{'type':'system','subtype':'init'}, record])


def decision(action, target='', value='', reason='because'):
    return {'action':action, 'target':target, 'value':value, 'reason':reason}


@unittest.skipUnless(NODE, 'node is not installed')
class ExecutorNodeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.dir = Path(self.tmp.name)
        self.bin = self.dir/'bin'; self.bin.mkdir()
        for name in ('claude', 'codex'):
            fake = self.bin/name; fake.write_text(FAKE.format(python=sys.executable)); fake.chmod(0o755)
        (self.dir/'driver.mjs').write_text(DRIVER)

    def tearDown(self): self.tmp.cleanup()

    def run_step(self, responses, scenario=None, env=None, path=None):
        (self.dir/'responses.json').write_text(json.dumps(responses))
        environment = {'PATH': str(self.bin) if path is None else path, 'HOME': os.environ.get('HOME', ''), 'FAKE_CLI_DIR': str(self.dir),
                       'TMPDIR': str(self.dir), 'CADDIE_E2E_MODEL': 'sonnet',
                       # Credentials and a parent agent session must never reach the CLI.
                       'ANTHROPIC_API_KEY': 'not-a-real-key', 'CLAUDECODE': '1', 'CLAUDE_CODE_SESSION_ID': 'parent', 'CADDIE_LAUNCH_TOKEN': 'launch'}
        environment.update(env or {})
        done = subprocess.run([NODE, str(self.dir/'driver.mjs'), str(e2e_executor.SOURCE), json.dumps(scenario or {})],
                              capture_output=True, text=True, env=environment, timeout=60, cwd=self.dir)
        self.assertEqual(0, done.returncode, done.stderr)
        return json.loads(done.stdout.strip().splitlines()[-1])

    def calls(self):
        log = self.dir/'calls.jsonl'
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []

    def test_act_runs_actions_through_ctx_actions_then_done_passes(self):
        result = self.run_step([{'stdout':claude_result(decision('type','#n2','Ada'))}, {'stdout':claude_result(decision('tap','n1'))},
                                {'stdout':claude_result(decision('done', reason='Saved as Ada'))}])
        self.assertEqual({'status':'passed','summary':'Saved as Ada'}, result['verdict'])
        self.assertEqual([['type','n2','Ada'], ['tap','n1']], result['actions'])
        self.assertEqual(3, result['modelCalls'])
        self.assertEqual(3, len(result['turns']))
        calls = self.calls()
        argv = calls[0]['argv']
        for flag in ('-p', '--json-schema', '--tools', '--strict-mcp-config'):
            self.assertIn(flag, argv)
        self.assertEqual('plan', argv[argv.index('--permission-mode')+1])
        self.assertEqual('', argv[argv.index('--tools')+1])
        self.assertEqual('sonnet', argv[argv.index('--model')+1])
        self.assertEqual('Edit,Write,NotebookEdit', argv[argv.index('--disallowedTools')+1])
        self.assertEqual([], [leak for call in calls for leak in call['leaked']])
        self.assertIn('#n1 button "Save"', calls[0]['prompt'])
        self.assertIn('type #n2 "Ada" -> ok', calls[2]['prompt'])

    def test_fake_cli_detects_leaked_variables_negative_control(self):
        # The fake reports these variables when it sees them, so the empty list above is meaningful.
        (self.dir/'responses.json').write_text(json.dumps([{'stdout':''}]))
        subprocess.run([str(self.bin/'claude')], input='', text=True, env={'FAKE_CLI_DIR':str(self.dir), 'CLAUDECODE':'1', 'PATH':os.environ['PATH']})
        self.assertEqual(['CLAUDECODE'], self.calls()[0]['leaked'])

    def test_act_failed_is_a_failed_verdict(self):
        result = self.run_step([{'stdout':claude_result(decision('failed', reason='No Save button'))}])
        self.assertEqual({'status':'failed','summary':'No Save button'}, result['verdict'])
        self.assertEqual([], result['actions'])

    def test_assert_holds_fails_and_inconclusive(self):
        for action, expected in (('holds', {'status':'passed','summary':'shown'}),
                                 ('fails', {'status':'failed','summary':'shown','errorCode':'ASSERTION_FAILED'}),
                                 ('inconclusive', {'status':'failed','summary':'shown','errorCode':'ASSERTION_INCONCLUSIVE'})):
            (self.dir/'calls.jsonl').unlink(missing_ok=True)
            result = self.run_step([{'stdout':claude_result(decision(action, reason='shown'))}], {'kind':'assert'})
            self.assertEqual(expected, result['verdict'])
            self.assertEqual([], result['actions'])
            self.assertIn('Assertion to judge', self.calls()[0]['prompt'])

    def test_bad_json_is_repaired_once_then_blocked(self):
        result = self.run_step([{'stdout':claude_result(text='not json')}, {'stdout':claude_result(decision('done'))}])
        self.assertEqual('passed', result['verdict']['status'])
        self.assertEqual(2, result['modelCalls'])
        self.assertIn('not valid JSON', self.calls()[1]['prompt'])
        (self.dir/'calls.jsonl').unlink()
        result = self.run_step([{'stdout':claude_result(text='still not json')}])
        self.assertEqual(('blocked', 'MODEL_UNAVAILABLE'), (result['verdict']['status'], result['verdict']['errorCode']))
        self.assertIn('valid JSON', result['verdict']['summary'])
        self.assertEqual(2, len(self.calls()))

    def test_an_answer_outside_the_schema_is_blocked_after_one_repair(self):
        result = self.run_step([{'stdout':claude_result(decision('explode'))}])
        self.assertEqual(('blocked', 'MODEL_UNAVAILABLE'), (result['verdict']['status'], result['verdict']['errorCode']))
        self.assertIn('action', result['verdict']['summary'])
        self.assertEqual(2, len(self.calls()))
        self.assertEqual([], result['actions'])

    def test_a_slow_cli_times_out_as_blocked(self):
        result = self.run_step([{'sleep':20, 'stdout':claude_result(decision('done'))}], env={'CADDIE_E2E_CALL_TIMEOUT_MS':'1000'})
        self.assertEqual(('blocked', 'MODEL_UNAVAILABLE'), (result['verdict']['status'], result['verdict']['errorCode']))
        self.assertIn('within 1 s', result['verdict']['summary'])
        self.assertLess(result['elapsedMs'], 10000)

    def test_missing_cli_is_blocked_with_a_clear_message(self):
        empty = self.dir/'empty'; empty.mkdir()
        result = self.run_step([], path=str(empty))
        self.assertEqual(('blocked', 'MODEL_UNAVAILABLE'), (result['verdict']['status'], result['verdict']['errorCode']))
        self.assertIn('`claude`) is not on PATH', result['verdict']['summary'])
        result = self.run_step([], env={'CADDIE_E2E_CLIENT':'gemini'})
        self.assertIn('must be claude or codex', result['verdict']['summary'])
        self.assertEqual([], self.calls())

    def test_signed_out_cli_is_blocked_and_says_to_sign_in(self):
        result = self.run_step([{'exit':1, 'stdout':claude_result(text='Not logged in · Please run /login', is_error=True)}])
        self.assertEqual(('blocked', 'MODEL_UNAVAILABLE'), (result['verdict']['status'], result['verdict']['errorCode']))
        self.assertIn('Sign in to Claude Code', result['verdict']['summary'])
        # Negative control: another CLI failure is blocked too, without the sign-in hint.
        (self.dir/'calls.jsonl').unlink()
        result = self.run_step([{'exit':1, 'stdout':claude_result(text='The model is overloaded', is_error=True)}])
        self.assertEqual('blocked', result['verdict']['status'])
        self.assertNotIn('Sign in', result['verdict']['summary'])

    def test_model_call_budget_is_respected(self):
        result = self.run_step([{'stdout':claude_result(decision('tap','n1'))}], {'maxModelCalls':3})
        self.assertEqual(('blocked', 'STEP_BUDGET_EXHAUSTED'), (result['verdict']['status'], result['verdict']['errorCode']))
        self.assertEqual(3, result['modelCalls'])
        self.assertEqual(3, len(self.calls()))
        self.assertEqual([['tap','n1']]*3, result['actions'])

    def test_repeated_action_failures_end_as_failed(self):
        result = self.run_step([{'stdout':claude_result(decision('tap','n1'))}], {'failIds':['n1']})
        self.assertEqual('failed', result['verdict']['status'])
        self.assertIn('5 actions in a row failed', result['verdict']['summary'])
        self.assertIn('NODE_STALE', self.calls()[1]['prompt'])
        self.assertIn('try a different approach', self.calls()[3]['prompt'])

    def test_abort_stops_the_cli_promptly(self):
        result = self.run_step([{'sleep':20, 'stdout':claude_result(decision('done'))}], {'abortAfterMs':500})
        self.assertEqual(('blocked', 'CANCELLED'), (result['verdict']['status'], result['verdict']['errorCode']))
        self.assertLess(result['elapsedMs'], 10000)

    def test_offers_only_the_engines_verbs(self):
        self.run_step([{'stdout':claude_result(decision('done'))}], {'verbs':['tap']})
        argv = self.calls()[0]['argv']
        schema = json.loads(argv[argv.index('--json-schema')+1])
        self.assertEqual(['tap', 'done', 'failed'], schema['properties']['action']['enum'])

    def test_codex_runs_read_only_with_tools_disabled(self):
        result = self.run_step([{'answer':json.dumps(decision('tap','n1')), 'stdout':'{"type":"turn.completed","usage":{"input_tokens":5,"output_tokens":1}}\n'},
                                {'answer':json.dumps(decision('done', reason='ok'))}], env={'CADDIE_E2E_CLIENT':'codex', 'CADDIE_E2E_MODEL':''})
        self.assertEqual({'status':'passed','summary':'ok'}, result['verdict'])
        self.assertEqual([['tap','n1']], result['actions'])
        argv = self.calls()[0]['argv']
        self.assertEqual('codex', self.calls()[0]['name'])
        self.assertEqual(['exec','-s','read-only'], argv[1:4])
        for flag in ('--output-schema', '--ignore-user-config', 'shell_tool', 'apps', 'browser_use', 'multi_agent'):
            self.assertIn(flag, argv)
        self.assertNotIn('--model', argv)
        self.assertEqual([], [leak for call in self.calls() for leak in call['leaked']])

    def test_judge_model_answers_through_the_cli(self):
        result = self.run_step([{'stdout':claude_result({'verdict':'holds'})}], {'judge':True})
        self.assertEqual('v4', result['spec']); self.assertEqual('claude:sonnet', result['modelId'])
        self.assertEqual([{'type':'text','text':'{"verdict":"holds"}'}], result['judge']['content'])
        self.assertEqual(100, result['judge']['usage']['inputTokens']['total'])

    def test_executor_never_drives_the_page_directly(self):
        source = e2e_executor.SOURCE.read_text()
        for forbidden in ('playwright', 'surfaceOf', '.page()', 'API_KEY ='):
            self.assertNotIn(forbidden, source)
        done = subprocess.run([NODE, '--check', str(e2e_executor.SOURCE)], capture_output=True, text=True)
        self.assertEqual(0, done.returncode, done.stderr)


if __name__ == '__main__':
    unittest.main()
