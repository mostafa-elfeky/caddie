"""Removing scripts from the Run page: the reviewed removal, the text-level cut, the wiring, the page and the CLI."""
from __future__ import annotations

import io
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import types
import unittest
from unittest.mock import patch

from caddie.projects import bootstrap
from caddie.clients import cli_client
from caddie.clients import console_app
from caddie.core import project
from caddie.run import runner
from caddie.run import script_removal
from caddie.work import workspace as w
from caddie import PACKAGE_DIR
from caddie.serving import web_assets

# Odd but valid: comment keys before, between and after, uneven indentation and
# spacing, non-ASCII, a key named "scripts" inside an entry, no space after a colon.
FIXTURE = '''{
  "//": "Every action on the Run page. Café ☕ — edit by hand.",
  "//cmd": "cmd runs in cwd",
  "scripts": [
    {"id": "build", "name": "Build", "cmd": "make build", "env": "Local", "group": "Checks"},
      {
        "id":"test",   "name": "Tests ✓", "cmd": "./scripts/test.sh",
        "env": "Local", "group": "Checks", "notes": {"scripts": ["not the registry"]}
      } ,
    {"id": "post", "name": "Post to the Page", "cmd": "./scripts/post.sh", "env": "Local", "group": "Social",
     "mode": "automatic", "schedule": "13:00"},
    {"id": "digest", "name": "Daily digest", "cmd": "./scripts/digest.sh", "env": "Local", "group": "social",
     "mode": "automatic", "enabled": false, "schedule": "21:00"},
    {"id": "prod-post", "name": "Post (prod)", "cmd": "./scripts/post.sh --prod", "env": "Production", "group": "Social"},
    {"id": "ungrouped", "name": "Plain", "cmd": "echo hi"}
  ],
  "//fields": "id, name, cmd, cwd, env, group — 日本語 Ελληνικά"
}
'''
IDS = ['build', 'test', 'post', 'digest', 'prod-post', 'ungrouped']


class _Project(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        bootstrap.initialize(self.root)
        for target, name, value in ((project, 'ROOT', self.root), (project, 'DATA', self.root / '.console'),
                                    (project, 'RUN_LOGS', self.root / '.console/var/runs')):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.scripts = self.root / '.console/scripts/scripts.json'
        for target, name in ((project, 'SCRIPTS_FILE'), (runner, 'SCRIPTS_FILE')):
            patcher = patch.object(target, name, self.scripts if target is project else str(self.scripts))
            patcher.start()
            self.addCleanup(patcher.stop)
        self.scripts.write_bytes(FIXTURE.encode('utf-8'))
        for name in ('test.sh', 'post.sh', 'digest.sh'):
            path = self.root / 'scripts' / name
            path.parent.mkdir(exist_ok=True)
            path.write_text('#!/bin/sh\necho %s\n' % name)
        self.ident = {key: value for key, value in w.identity().items() if key in ('project_id', 'checkout_id')}

    def ids(self):
        return [entry['id'] for entry in json.loads(self.scripts.read_text(encoding='utf-8'))['scripts']]

    def remove(self, ids, actor='user', digest=None):
        if digest is None:
            digest = script_removal.preview(ids=ids)['digest']
        return script_removal.remove({'ids': ids, 'digest': digest}, actor)

    def running(self, script_id):
        key = 'fake-run-' + script_id
        with runner.RUNS_LOCK:
            runner.RUNS[key] = types.SimpleNamespace(script_id=script_id, done=False)

        def gone():
            with runner.RUNS_LOCK:
                runner.RUNS.pop(key, None)
        self.addCleanup(gone)


def without(text, *snippets):
    """The fixture with exact snippets cut out: what a byte-preserving removal must leave."""
    for snippet in snippets:
        assert text.count(snippet) == 1, snippet
        text = text.replace(snippet, '')
    return text


BUILD = '{"id": "build", "name": "Build", "cmd": "make build", "env": "Local", "group": "Checks"},\n      '
TEST = ('{\n        "id":"test",   "name": "Tests ✓", "cmd": "./scripts/test.sh",\n'
        '        "env": "Local", "group": "Checks", "notes": {"scripts": ["not the registry"]}\n      } ,\n    ')
UNGROUPED = ',\n    {"id": "ungrouped", "name": "Plain", "cmd": "echo hi"}'


class TextCutTest(_Project):
    def test_first_middle_and_last_keep_every_other_byte(self):
        self.remove(['build'])
        self.assertEqual(without(FIXTURE, BUILD), self.scripts.read_text(encoding='utf-8'))
        self.scripts.write_text(FIXTURE, encoding='utf-8')
        self.remove(['test'])
        self.assertEqual(without(FIXTURE, TEST), self.scripts.read_text(encoding='utf-8'))
        self.scripts.write_text(FIXTURE, encoding='utf-8')
        self.remove(['ungrouped'])
        self.assertEqual(without(FIXTURE, UNGROUPED), self.scripts.read_text(encoding='utf-8'))

    def test_several_non_adjacent_and_adjacent_at_once(self):
        self.remove(['build', 'post', 'ungrouped'])
        self.assertEqual(['test', 'digest', 'prod-post'], self.ids())
        text = self.scripts.read_text(encoding='utf-8')
        for kept in ('"//": "Every action on the Run page. Café ☕ — edit by hand."', '"//cmd": "cmd runs in cwd"',
                     '"//fields": "id, name, cmd, cwd, env, group — 日本語 Ελληνικά"\n}\n', TEST.rstrip()):
            self.assertIn(kept, text)
        self.assertNotIn('make build', text)
        self.assertTrue(text.endswith('}\n'))

    def test_removing_everything_leaves_a_valid_empty_array(self):
        self.remove(list(IDS))
        text = self.scripts.read_text(encoding='utf-8')
        self.assertEqual([], json.loads(text)['scripts'])
        start, end = FIXTURE.index('['), FIXTURE.rindex(']')
        self.assertEqual(FIXTURE[:start] + '[]' + FIXTURE[end + 1:], text)
        self.assertEqual([], runner.load_scripts())

    def test_crlf_and_compact_files_are_preserved_too(self):
        compact = '{"scripts":[{"id":"a","cmd":"x"},{"id":"b","cmd":"y"}],"//":"ü"}'
        self.scripts.write_bytes(compact.encode())
        self.remove(['a'])
        self.assertEqual('{"scripts":[{"id":"b","cmd":"y"}],"//":"ü"}', self.scripts.read_text(encoding='utf-8'))
        crlf = '{\r\n  "scripts": [\r\n    {"id": "a", "cmd": "x"},\r\n    {"id": "b", "cmd": "y"}\r\n  ]\r\n}\r\n'
        self.scripts.write_bytes(crlf.encode())
        self.remove(['b'])
        self.assertEqual(b'{\r\n  "scripts": [\r\n    {"id": "a", "cmd": "x"}\r\n  ]\r\n}\r\n', self.scripts.read_bytes())

    def test_permission_bits_are_kept_and_no_temp_file_is_left(self):
        os.chmod(self.scripts, 0o640)
        self.remove(['build'])
        self.assertEqual(0o640, stat.S_IMODE(os.stat(self.scripts).st_mode))
        self.assertEqual(['scripts.json'], sorted(path.name for path in self.scripts.parent.iterdir()
                                                  if path.name.startswith(('.console-', 'scripts'))))

    def test_the_files_a_command_names_are_untouched(self):
        before = {path.name: path.read_bytes() for path in (self.root / 'scripts').iterdir()}
        self.remove(['test', 'post', 'digest'])
        self.assertEqual(before, {path.name: path.read_bytes() for path in (self.root / 'scripts').iterdir()})

    def test_a_duplicate_scripts_key_is_refused_and_nothing_written(self):
        text = '{"scripts": [{"id": "a", "cmd": "x"}], "scripts": [{"id": "a", "cmd": "x"}, {"id": "b", "cmd": "y"}]}\n'
        self.scripts.write_text(text)
        with self.assertRaisesRegex(ValueError, 'more than one "scripts" key'):
            self.remove(['b'])
        self.assertEqual(text, self.scripts.read_text())

    def test_a_registry_that_is_not_an_object_is_refused(self):
        self.scripts.write_text('[{"id": "a", "cmd": "x"}]\n')
        with self.assertRaisesRegex(ValueError, 'scripts list'):
            script_removal.remove({'ids': ['a'], 'digest': 'x'}, 'user')

    def test_the_safety_check_refuses_a_cut_that_would_change_anything_else(self):
        with patch.object(script_removal, 'cut', side_effect=lambda text, drop: text.replace('Café', 'Cafe')):
            with self.assertRaisesRegex(ValueError, 'could not be edited safely'):
                self.remove(['build'])
        self.assertEqual(FIXTURE, self.scripts.read_text(encoding='utf-8'))

    def test_a_symlinked_registry_is_refused(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        target = Path(outside.name) / 'scripts.json'
        target.write_text(FIXTURE, encoding='utf-8')
        self.scripts.unlink()
        self.scripts.symlink_to(target)
        with self.assertRaisesRegex(ValueError, 'Registry path leaves project'):
            script_removal.remove({'ids': ['build'], 'digest': 'x'}, 'user')
        self.assertEqual(FIXTURE, target.read_text(encoding='utf-8'))


class SelectionAndGuardsTest(_Project):
    def test_group_is_case_insensitive_and_spans_envs_unless_narrowed(self):
        self.assertEqual(['post', 'digest', 'prod-post'], [s['id'] for s in script_removal.select(group='SOCIAL')])
        self.assertEqual(['post', 'digest'], [s['id'] for s in script_removal.select(group='social', env='local')])
        self.assertEqual(['prod-post'], [s['id'] for s in script_removal.select(group='Social', env='Production')])
        # No group in the entry is the page's "Other" section.
        self.assertEqual(['ungrouped'], [s['id'] for s in script_removal.select(group='Other', env='Local')])
        with self.assertRaisesRegex(ValueError, 'no scripts in the group Nope'):
            script_removal.select(group='Nope')

    def test_removing_a_group_through_its_preview(self):
        preview = script_removal.preview(group='Social', env='Local')
        result = script_removal.remove({'ids': [s['id'] for s in preview['scripts']], 'digest': preview['digest']}, 'user')
        self.assertEqual(['post', 'digest'], result['removed'])
        self.assertEqual(['build', 'test', 'prod-post', 'ungrouped'], self.ids())

    def test_unknown_ids_and_bad_selections_are_refused(self):
        with self.assertRaisesRegex(ValueError, 'Unknown script: nope, other'):
            script_removal.preview(ids=['build', 'nope', 'other'])
        for bad in ([], ['../x'], [''], [1], ['a'] * 0, ['x%d' % n for n in range(101)]):
            with self.assertRaisesRegex(ValueError, 'between 1 and 100'):
                script_removal.remove({'ids': bad, 'digest': 'x'}, 'user')
        with self.assertRaisesRegex(ValueError, 'Name the scripts or the group'):
            script_removal.preview()
        self.assertEqual(FIXTURE, self.scripts.read_text(encoding='utf-8'))

    def test_an_assistant_cannot_remove(self):
        digest = script_removal.preview(ids=['build'])['digest']
        with self.assertRaisesRegex(ValueError, 'requires the person in the console'):
            script_removal.remove({'ids': ['build'], 'digest': digest}, 'agent')
        self.assertEqual(FIXTURE, self.scripts.read_text(encoding='utf-8'))

    def test_a_changed_entry_or_wrong_digest_is_refused(self):
        digest = script_removal.preview(ids=['build'])['digest']
        self.scripts.write_text(FIXTURE.replace('make build', 'make all'), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'changed since you reviewed them; review again'):
            script_removal.remove({'ids': ['build'], 'digest': digest}, 'user')
        with self.assertRaisesRegex(ValueError, 'review again'):
            script_removal.remove({'ids': ['build'], 'digest': None}, 'user')
        self.assertIn('make all', self.scripts.read_text(encoding='utf-8'))

    def test_a_running_script_is_reported_and_refused(self):
        self.running('test')
        preview = script_removal.preview(group='Checks')
        self.assertEqual(['test'], preview['running'])
        self.assertEqual([False, True], [s['running'] for s in preview['scripts']])
        with self.assertRaisesRegex(ValueError, 'Stop Tests ✓ first'):
            script_removal.remove({'ids': ['build', 'test'], 'digest': preview['digest']}, 'user')
        self.assertEqual(FIXTURE, self.scripts.read_text(encoding='utf-8'))
        # A finished run does not block.
        with runner.RUNS_LOCK:
            runner.RUNS['fake-run-test'].done = True
        self.assertEqual(['build', 'test'], self.remove(['build', 'test'])['removed'])

    def test_an_automatic_script_that_is_on_is_named_in_the_preview_and_result(self):
        preview = script_removal.preview(group='social')
        self.assertEqual(['post'], preview['schedules_stop'])   # digest is paused, prod-post is manual
        self.assertTrue(preview['files_kept'])
        by_id = {s['id']: s for s in preview['scripts']}
        self.assertEqual({'id': 'post', 'name': 'Post to the Page', 'env': 'Local', 'group': 'Social',
                          'cmd': './scripts/post.sh', 'running': False, 'automatic_on': True}, by_id['post'])
        result = script_removal.remove({'ids': list(by_id), 'digest': preview['digest']}, 'user')
        self.assertEqual(['post'], result['schedules_stopped'])
        self.assertNotIn('post', [s['id'] for s in runner.load_scripts()])

    def test_automatic_on_follows_the_scheduler(self):
        self.assertTrue(script_removal.automatic_on({'mode': 'automatic'}))
        self.assertTrue(script_removal.automatic_on({'mode': 'automatic', 'enabled': True}))
        for off in ({'mode': 'automatic', 'enabled': False}, {'mode': 'automatic', 'enabled': 'yes'},
                    {'mode': 'manual'}, {}, {'mode': 'automatic', 'service': True}):
            self.assertFalse(script_removal.automatic_on(off), off)

    def test_the_digest_is_of_exactly_the_selected_entries(self):
        import hashlib
        entries = [entry for entry in json.loads(FIXTURE)['scripts'] if entry['id'] in ('build', 'ungrouped')]
        self.assertEqual(hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest(),
                         script_removal.preview(ids='ungrouped,build')['digest'])


class WiringTest(_Project):
    def test_console_read_previews_and_mutate_removes(self):
        preview = console_app.read('project', 'scripts.remove', {'ids': 'build,post'})
        self.assertEqual(['build', 'post'], [s['id'] for s in preview['scripts']])
        self.assertEqual(self.ident['checkout_id'], preview['identity']['checkout_id'])
        group = console_app.read('project', 'scripts.remove', {'group': 'checks', 'env': 'Local'})
        self.assertEqual(['build', 'test'], [s['id'] for s in group['scripts']])
        with self.assertRaisesRegex(ValueError, 'requires the person'):
            console_app.mutate('project', 'scripts.remove', {**self.ident, 'ids': ['build'], 'digest': preview['digest']}, 'agent')
        with self.assertRaisesRegex(ValueError, 'identity mismatch'):
            console_app.mutate('project', 'scripts.remove', {'project_id': 'x', 'checkout_id': 'y', 'ids': ['build']}, 'user')
        result = console_app.mutate('project', 'scripts.remove', {**self.ident, 'ids': ['build', 'post'], 'digest': preview['digest']}, 'user')
        self.assertEqual({'removed': ['build', 'post'], 'schedules_stopped': ['post']}, result)
        self.assertEqual(['test', 'digest', 'prod-post', 'ungrouped'], self.ids())
        # The registry is read per request: the scripts state no longer lists them.
        self.assertEqual(['test', 'digest', 'prod-post', 'ungrouped'], [s['id'] for s in runner.load_scripts()])

    def test_assistants_may_read_the_preview_but_not_remove(self):
        from caddie.clients import mcp_server
        with self.assertRaisesRegex(ValueError, 'requires the user in the console'):
            mcp_server.tool_console_mutate({'domain': 'project', 'action': 'scripts.remove', 'args': {'ids': ['build']}})
        self.assertEqual(FIXTURE, self.scripts.read_text(encoding='utf-8'))


class RunPageTest(unittest.TestCase):
    PAGE = web_assets.PAGES['scripts'].read_text()

    def test_removal_asks_in_caddies_dialog_with_the_reviewed_digest(self):
        page = self.PAGE
        flow = page[page.index('async function removeScripts('):page.index('// The clipboard is only writable')]
        self.assertIn("fetch('/api/v1/project/scripts.remove?' + query)", flow)
        self.assertIn("fetch('/api/v1/project/scripts.remove', {", flow)
        self.assertIn('digest: preview.digest', flow)
        self.assertIn('CaddieConfirm.ask({', flow)
        self.assertIn('CaddieConfirm.notify({', flow)
        self.assertIn("tone: 'danger'", flow)
        self.assertIn("confirmLabel: 'Remove'", flow)
        self.assertIn('schedule stops too: ', flow)
        self.assertIn('stay where they are', flow)
        self.assertNotRegex(flow, r'(?<![\w$.])(?:window\.)?(?:confirm|alert|prompt)\s*\(')

    def test_a_remove_control_on_each_group_and_on_the_selected_script(self):
        page = self.PAGE
        self.assertIn('id="btn-remove"', page)
        self.assertIn("rm.setAttribute('aria-label', 'Remove group ' + title)", page)
        self.assertIn("removeScripts({ group: title, env }, rm)", page)
        self.assertIn("removeScripts({ ids: [t.id] }, $('btn-remove'))", page)
        self.assertIn("ConsoleIcons.icon('trash')", page)


class CliTest(_Project):
    def call(self, argv, replies, tty=True, answer='y'):
        sent = []

        def request(path, data=None):
            sent.append((path, data))
            return replies(path, data)
        out, err = io.StringIO(), io.StringIO()
        with patch.object(cli_client, 'request', request), patch('sys.stdout', out), patch('sys.stderr', err), \
                patch('sys.stdin', types.SimpleNamespace(isatty=lambda: tty)), patch('builtins.input', lambda prompt: answer):
            code = cli_client.main(argv)
        return code, out.getvalue(), err.getvalue(), sent

    def live(self, path, data):
        """The console's answers, from the real code against the temporary project."""
        from urllib.parse import parse_qsl, urlsplit
        parts = urlsplit(path)
        section = parts.path.rsplit('/', 1)[1]
        if data is None:
            return console_app.read('project', section, dict(parse_qsl(parts.query)))
        return console_app.mutate('project', section, data, 'user')

    def test_lists_asks_then_removes_with_the_digest(self):
        code, out, err, sent = self.call(['scripts-rm', '--group', 'social', '--env', 'Local'], self.live)
        self.assertEqual((0, ''), (code, err))
        self.assertRegex(out, r'post\s+Local/Social\s+Post to the Page  \[schedule stops\]')
        self.assertRegex(out, r'digest\s+Local/social\s+Daily digest\n')
        self.assertIn('The files they run are not deleted.', out)
        self.assertIn('Removed: post, digest. Schedules stopped: post.', out)
        self.assertEqual('/api/v1/project/scripts.remove?group=social&env=Local', sent[0][0])
        self.assertEqual(['post', 'digest'], sent[1][1]['ids'])
        self.assertEqual(self.ident['checkout_id'], sent[1][1]['checkout_id'])
        self.assertEqual(['build', 'test', 'prod-post', 'ungrouped'], self.ids())

    def test_ids_with_yes_skip_the_question_even_without_a_terminal(self):
        code, out, _, _ = self.call(['scripts-rm', 'build', 'ungrouped', '--yes'], self.live, tty=False, answer='n')
        self.assertEqual(0, code)
        self.assertIn('Removed: build, ungrouped.', out)
        self.assertEqual(['test', 'post', 'digest', 'prod-post'], self.ids())

    def test_no_terminal_without_yes_and_a_no_answer_both_remove_nothing(self):
        code, _, err, sent = self.call(['scripts-rm', 'build'], self.live, tty=False)
        self.assertEqual(1, code)
        self.assertIn('pass --yes', err)
        self.assertEqual(1, len(sent))
        code, out, _, sent = self.call(['scripts-rm', 'build'], self.live, answer='')
        self.assertEqual(1, code)
        self.assertIn('Nothing removed.', out)
        self.assertEqual(1, len(sent))
        self.assertEqual(FIXTURE, self.scripts.read_text(encoding='utf-8'))

    def test_a_running_script_is_marked_and_refused(self):
        self.running('test')
        code, out, err, sent = self.call(['scripts-rm', '--group', 'Checks', '--yes'], self.live)
        self.assertEqual(1, code)
        self.assertIn('running — stop it first', out)
        self.assertIn('Stop test first', err)
        self.assertEqual(1, len(sent))
        self.assertEqual(FIXTURE, self.scripts.read_text(encoding='utf-8'))

    def test_errors_from_the_console_and_another_checkout_are_reported(self):
        code, _, err, _ = self.call(['scripts-rm', 'nope', '--yes'], self.live)
        self.assertEqual((1, 'Unknown script: nope\n'), (code, err))

        def foreign(path, data):
            value = self.live(path, data)
            return {**value, 'identity': {**value['identity'], 'checkout_id': 'someone-else'}} if data is None else value
        code, _, err, sent = self.call(['scripts-rm', 'build', '--yes'], foreign)
        self.assertEqual(1, code)
        self.assertIn('different checkout', err)
        self.assertEqual(1, len(sent))

    def test_ids_and_a_group_together_are_a_usage_error(self):
        with self.assertRaises(SystemExit):
            self.call(['scripts-rm', 'build', '--group', 'Checks'], self.live)
        with self.assertRaises(SystemExit):
            self.call(['scripts-rm'], self.live)

    def test_run_behaves_as_before(self):
        def replies(path, data):
            if path.startswith('/api/v1/project/action?'):
                return {'identity': w.identity(), 'requires_approval': False, 'digest': 'd'}
            return {'run': {'id': 'r1'}, 'note': None}
        code, out, _, sent = self.call(['run', 'build'], replies)
        self.assertEqual(0, code)
        self.assertEqual('/api/v1/project/action?script=build', sent[0][0])
        self.assertEqual('/api/v1/project/action.run', sent[1][0])
        self.assertEqual({'run': {'id': 'r1'}, 'note': None}, json.loads(out))

    def test_the_launcher_branches_to_scripts_rm(self):
        launcher = (PACKAGE_DIR.parent.parent / 'console').read_text()
        self.assertIn('exec "$PY" "$CADDIE" cli_client scripts-rm "${@:3}"', launcher)
        self.assertIn('./console scripts rm <id>...', launcher)


if __name__ == '__main__':
    unittest.main()
