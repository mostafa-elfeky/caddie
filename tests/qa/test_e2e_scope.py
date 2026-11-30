"""A Caddie-launched Raqeeb writes e2e files only (T-0020 round 2): the launch flags, the
after-run check of changed files, and the verification snapshot that skips e2e files."""
import json
import shlex
import sys
import unittest
from unittest.mock import patch

from caddie.clients import console_app
from caddie.qa import e2e_scope
from caddie.run import runner
from caddie.ai import team_workflow as flow
from caddie.work import workspace as w
from ai import test_team_workflow  # module import, so its tests are not collected here again



class ScopeCase(unittest.TestCase):
    setUp = test_team_workflow.TeamWorkflowCase.setUp
    tearDown = test_team_workflow.TeamWorkflowCase.tearDown
    call = test_team_workflow.TeamWorkflowCase.call
    launched = test_team_workflow.TeamWorkflowCase.launched
    checkpoint = test_team_workflow.TeamWorkflowCase.checkpoint
    brief = test_team_workflow.TeamWorkflowCase.brief

    def write(self, name, text):
        path = self.root/name; path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text)


class RulesTest(ScopeCase):
    def test_claude_rules_name_e2e_paths_per_base_and_ignore_product_globs(self):
        self.write('web/e2e.config.ts', "export default { tests: ['specs/**/*.e2e.ts', 'src/**', '!tests/skip.e2e.ts', '../x/*.e2e.ts'] }\n")
        rules = e2e_scope.claude_rules(self.root)
        for rule in ('Bash(npx e2e run:*)', 'Bash(npx e2e init:*)', 'Bash(npm install -D e2e@*)', 'Bash(npm install -D @ai-sdk/*)',
                     'Edit(tests/**/*.e2e.ts)', 'Edit(e2e.config.ts)', 'Edit(.e2e/**)',
                     'Edit(web/tests/**/*.e2e.ts)', 'Edit(web/specs/**/*.e2e.ts)', 'Edit(web/e2e.config.mts)', 'Edit(web/.e2e/**)'):
            self.assertIn(rule, rules)
        # A config cannot widen the scope: non-test globs, exclusions and parent paths are dropped.
        self.assertFalse([rule for rule in rules if 'src' in rule or 'skip' in rule or '..' in rule])
        self.assertFalse([rule for rule in rules if rule in ('Edit', 'Write', 'Bash') or rule.startswith(('Bash(npm install -D:', 'Bash(npm install -D *'))])

    def test_glob_matching_follows_the_runner_rules(self):
        allowed = e2e_scope.is_e2e_file(self.root)
        for name in ('tests/a.e2e.ts', 'tests/deep/er/b.e2e.ts', 'e2e.config.mts', '.e2e/report.json', '.console/e2e/caddie-executor.mjs'):
            self.assertTrue(allowed(name), name)
        for name in ('tests/helper.ts', 'a.e2e.ts', 'src/tests/a.e2e.ts', 'tests/a.e2e.ts.bak', 'web/tests/a.e2e.ts', '.console/e2e/other.mjs'):
            self.assertFalse(allowed(name), name)


class CheckTest(ScopeCase):
    def setUp(self):
        super().setUp()
        self.write('src/app.js', 'export const x = 1;\n')
        self.write('package.json', json.dumps({'name':'app', 'dependencies':{'react':'^19'}, 'scripts':{'build':'vite build'}}))
        self.write('.gitignore', 'dist/\n')
        self.write('.mcp.json', json.dumps({'mcpServers':{'other':{'command':'x'}}}))
        self.before = e2e_scope.baseline(self.root)

    def test_e2e_files_and_e2e_setup_are_allowed(self):
        self.write('tests/new.e2e.ts', '// test\n'); self.write('e2e.config.ts', 'export default {}\n')
        self.write('.e2e/report.json', '{}'); self.write('.console/e2e/caddie-executor.mjs', '// executor\n')
        self.write('package.json', json.dumps({'name':'app', 'dependencies':{'react':'^19'}, 'scripts':{'build':'vite build', 'test:e2e':'e2e run'},
                                               'devDependencies':{'e2e':'^0.19.0', '@e2e-dev/web':'^0.14.0', 'ai':'^7', '@ai-sdk/gateway':'^1'}}))
        self.write('package-lock.json', '{}'); self.write('.gitignore', 'dist/\nnode_modules/\n.e2e/results/\n')
        self.write('.mcp.json', json.dumps({'mcpServers':{'other':{'command':'x'}, 'e2e':{'command':'npx', 'args':['e2e', 'mcp']}}}))
        self.write('.cursor/mcp.json', json.dumps({'mcpServers':{'e2e':{'command':'npx', 'args':['e2e', 'mcp']}}}))
        self.write('.agents/skills/e2e/SKILL.md', 'skill')
        self.write('web/e2e.config.ts', 'export default {}\n'); self.write('web/tests/w.e2e.ts', '//\n'); self.write('web/package.json', '{"private":true,"type":"module","devDependencies":{"e2e":"^0.19.0"}}')
        result = e2e_scope.check(self.root, self.before)
        self.assertEqual('clean', result['status'], result)
        self.assertEqual(13, result['changed_count'])

    def test_negative_controls_any_other_change_is_outside(self):
        cases = {
            'src/app.js': lambda: self.write('src/app.js', 'export const x = 2;\n'),
            'src/new.js': lambda: self.write('src/new.js', '//\n'),
            'tests/helper.ts': lambda: self.write('tests/helper.ts', '//\n'),
            'web/tests/w.e2e.ts': lambda: self.write('web/tests/w.e2e.ts', '//\n'),  # web has no e2e config
            'package.json': lambda: self.write('package.json', json.dumps({'name':'app', 'dependencies':{'react':'^19'}, 'scripts':{'build':'vite build'}, 'devDependencies':{'left-pad':'1'}})),
            '.gitignore': lambda: self.write('.gitignore', 'src/\n'),
            '.mcp.json': lambda: self.write('.mcp.json', json.dumps({'mcpServers':{'other':{'command':'y'}}})),
        }
        for name, change in cases.items():
            with self.subTest(name=name):
                self.before = e2e_scope.baseline(self.root)
                change()
                result = e2e_scope.check(self.root, self.before)
                self.assertEqual('outside', result['status'], result)
                self.assertIn(name, result['outside'])
        # Deleting a product file is a change too.
        self.before = e2e_scope.baseline(self.root); (self.root/'src/app.js').unlink()
        self.assertEqual(['src/app.js'], e2e_scope.check(self.root, self.before)['outside'])

    def test_package_scripts_other_than_the_e2e_one_are_outside(self):
        self.write('package.json', json.dumps({'name':'app', 'dependencies':{'react':'^19'}, 'scripts':{'build':'rm -rf src'}}))
        self.assertEqual(['package.json'], e2e_scope.check(self.root, self.before)['outside'])


class WorkflowTest(ScopeCase):
    def test_raqeeb_cannot_record_a_pass_after_changing_product_code(self):
        self.write('source.py', 'version=1')
        self.brief(); self.checkpoint('sanad_senior', 'implementation', contracts_changed=False)
        run, args, claim = self.launched('raqeeb_junior')
        self.assertEqual('pending', run.team_config['write_scope']['status'])
        self.write('tests/new.e2e.ts', '// e2e test written by Raqeeb\n'); self.write('.e2e/report.json', '{}')
        self.write('source.py', 'version=2')
        record = lambda outcome: self.call('checkpoint.record', **args, step='verification', expected_revision=flow.read('T-1')['revision'],
                                           summary='Checked', outcome=outcome, evidence='npx e2e run: 1 passed')
        with self.assertRaisesRegex(ValueError, 'outside the allowed e2e paths: source.py'): record('pass')
        self.assertEqual('outside', run.team_config['write_scope']['status'])
        self.write('source.py', 'version=1')  # restored: only e2e files changed
        result = record('pass')
        self.assertEqual('clean', result['verification']['write_scope']['status'])
        self.assertEqual('e2e', result['verification']['snapshot']['excludes'])
        run.done = True
        self.assertTrue(flow.read('T-1')['ready'], flow.read('T-1')['blockers'])

    def test_verification_survives_e2e_changes_but_not_other_changes(self):
        self.write('source.py', 'version=1')
        self.brief(); self.checkpoint('sanad_senior', 'implementation', contracts_changed=False)
        self.checkpoint('raqeeb_junior', 'verification', outcome='pass', evidence='npx e2e run: 2 passed')
        self.assertTrue(flow.read('T-1')['ready'])
        self.write('tests/later.e2e.ts', '//\n'); self.write('.e2e/report.json', '{"again":true}'); self.write('e2e.config.ts', 'export default {}\n')
        self.assertTrue(flow.read('T-1')['ready'], flow.read('T-1')['blockers'])
        self.write('tests/helper.ts', '//\n')
        self.assertIn('verification is stale; check the current files again', flow.read('T-1')['blockers'])

    def test_a_verification_recorded_before_the_e2e_exclusion_keeps_its_old_meaning(self):
        self.write('source.py', 'version=1')
        self.brief(); self.checkpoint('sanad_senior', 'implementation', contracts_changed=False)
        self.checkpoint('raqeeb_junior', 'verification', outcome='pass', evidence='checks passed')
        with w.database() as conn:
            state = w.get(conn, 'team_workflow', 'T-1'); state['verification']['snapshot'] = w.snapshot()
            w.put(conn, 'team_workflow', 'T-1', state)
        self.assertTrue(flow.read('T-1')['ready'])
        self.write('.e2e/report.json', '{}')  # an old full snapshot counts every file
        self.assertIn('verification is stale; check the current files again', flow.read('T-1')['blockers'])

    def test_a_finished_raqeeb_run_that_changed_product_code_fails_and_blocks(self):
        self.write('source.py', 'version=1')
        self.brief(); self.checkpoint('sanad_senior', 'implementation', contracts_changed=False)
        with patch.object(runner, 'RUNS_DIR', str(self.root/'.console/var/runs')):
            run = runner.Run({'id':'assistant-claude', 'name':'raqeeb', 'cmd':'true', 'cwd':'.'})
        self.addCleanup(runner.RUNS.pop, run.id, None); runner.RUNS[run.id] = run; self.addCleanup(run._log_fh.close)
        run.task_id = 'T-1'
        contract = flow.resolve({'team_role':'raqeeb_senior', 'client':'codex'})
        with w.database() as conn: flow.bind_run(conn, run, contract)
        registered = self.call('session.register', client='codex', role='reviewer', run_id=run.id, launch_token=run.env_extra['CADDIE_LAUNCH_TOKEN'])
        args = {'session_id':registered['id'], 'session_token':registered['session_token'], 'task_id':'T-1'}
        claim = self.call('claim.acquire', **args)
        self.call('checkpoint.record', **args, step='verification', expected_revision=flow.read('T-1')['revision'], summary='ok', outcome='pass', evidence='e2e passed')
        self.call('claim.release', **args, expected_revision=claim['revision'])
        self.write('source.py', 'version=2')  # after the checkpoint, before the run ends
        run._finish(0)
        self.assertEqual('failed', run.status)
        self.assertIn('outside the allowed e2e paths: source.py', run.assistant_error)
        blockers = flow.read('T-1')['blockers']
        self.assertTrue(any('outside the allowed e2e paths' in item for item in blockers), blockers)
        # Negative control: a Raqeeb run that changed only e2e files finishes ok.
        run2 = type('R', (), {})(); run2.write_baseline = e2e_scope.baseline(self.root); run2.team_config = {'status':'unverified'}; run2.assistant_error = None
        self.write('tests/x.e2e.ts', '//\n'); flow.finish_write_scope(run2)
        self.assertIsNone(run2.assistant_error); self.assertEqual('clean', run2.team_config['write_scope']['status'])

    def test_other_roles_get_no_write_check(self):
        run, args, claim = self.launched('sanad_senior')
        self.assertIsNone(getattr(run, 'write_baseline', None)); self.assertNotIn('write_scope', run.team_config)


class LaunchFlagsTest(ScopeCase):
    def preview(self, role, client):
        return console_app.launch({'team_role':role, 'client':client, 'task_id':'T-1', 'executable':sys.executable}, 'user')

    def ready_for_review(self):
        self.brief(); self.checkpoint('sanad_senior', 'implementation', contracts_changed=False)

    def test_claude_raqeeb_runs_in_dont_ask_with_e2e_rules_only(self):
        self.ready_for_review()
        preview = self.preview('raqeeb_senior', 'claude')
        command = shlex.split(preview['review']['command'])
        self.assertEqual(['--permission-mode', 'dontAsk'], command[command.index('--permission-mode'):command.index('--permission-mode')+2])
        self.assertNotIn('plan', command)
        allowed = command[command.index('--allowedTools')+1:command.index('--mcp-config')]
        self.assertIn('Bash(npx e2e run:*)', allowed); self.assertIn('Edit(tests/**/*.e2e.ts)', allowed)
        self.assertTrue(any(rule.startswith('mcp__caddie-') for rule in allowed))
        self.assertEqual('--', command[-2])  # ends the variadic option lists before the prompt
        self.assertIn('You may write only e2e files', command[-1])
        self.assertEqual(console_app.RAQEEB_SIDE_EFFECTS, preview['review']['side_effects'])
        self.assertIn('tests/**/*.e2e.ts', preview['summary']['write_scope'])

    def test_codex_raqeeb_gets_the_sandbox_the_suite_runs_in_and_the_after_run_check(self):
        self.ready_for_review()
        preview = self.preview('raqeeb_junior', 'codex')
        command = shlex.split(preview['review']['command'])
        self.assertEqual('danger-full-access', command[command.index('--sandbox')+1])
        self.assertEqual(1, command.count('--sandbox'))
        self.assertIn('Caddie compares the files after your run', command[-1])
        self.assertIn('without its sandbox', preview['review']['side_effects'])
        self.assertIn('tests/**/*.e2e.ts', preview['summary']['write_scope'])

    def test_other_roles_keep_their_modes(self):
        claude = shlex.split(self.preview('qaid', 'claude')['review']['command'])
        self.assertEqual('plan', claude[claude.index('--permission-mode')+1]); self.assertNotIn('--allowedTools', claude)
        self.assertEqual('--', claude[-2])
        codex = shlex.split(self.preview('qaid', 'codex')['review']['command'])
        self.assertEqual('read-only', codex[codex.index('--sandbox')+1])
        self.brief()
        sanad = shlex.split(self.preview('sanad_senior', 'claude')['review']['command'])
        self.assertEqual('default', sanad[sanad.index('--permission-mode')+1])


if __name__ == '__main__':
    unittest.main()
