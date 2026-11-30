"""Run page suggestions: detectors, curated set, reviewed add, dismissals and the page."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from caddie.projects import bootstrap
from caddie.clients import console_app
from caddie.core import project
from caddie.run import runner
from caddie.ai import suggestions
from caddie.work import workspace as w
from caddie import CHECKOUT
from caddie.serving import web_assets

# The Caddie checkout these tests run from.
HERE = CHECKOUT


def write(root, files):
    for name, content in files.items():
        path = Path(root) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


def recipes(root):
    return {recipe['id']: recipe for recipe in bootstrap.inspect(root)['recipes']}


FIXTURE = {
    'package.json': '{"scripts":{"dev":"vite","test":"touch npm-ran"}}',
    'Makefile': ('.PHONY: test\ninstall:\n\tnpm ci\ntest:\n\t@touch make-ran\n\tpython3 -m pytest -q\n'
                 'lint: ## Lint\n\truff check .\nbuild: lint\nrun:\n\tdocker compose up\nclean:\n\trm -rf dist\ndeploy:\n\t./deploy.sh\n'),
    'compose.yaml': 'services:\n  db:\n    image: postgres:16\n',
    'tests/test_app.py': 'import pytest\n\ndef test_ok():\n    open("pytest-ran", "w")\n',
}


class DetectorCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def test_root_level_unittest_files_are_found_like_caddie(self):
        write(self.root, {'test_one.py': 'import unittest\nclass T(unittest.TestCase): pass\n',
                          'test_two.py': 'import unittest\n', 'helper.py': 'x = 1\n'})
        recipe = recipes(self.root)['python-unittest']
        self.assertEqual(('python3 -m unittest discover -v', '.', 'test_one.py'),
                         (recipe['cmd'], recipe['cwd'], recipe['source']))
        self.assertIn('2 test files at the repository root', recipe['declared_command'])
        self.assertTrue(recipe['confirm'])

    def test_caddie_checkout_itself_gets_its_unittest_suite(self):
        recipe = recipes(HERE).get('python-unittest')
        self.assertIsNotNone(recipe)
        # A src layout: the suite in tests/ imports the caddie package from src/.
        self.assertEqual('PYTHONPATH=src python3 -m unittest discover -s tests -v', recipe['cmd'])
        self.assertEqual('pyproject.toml', recipe['source'])
        if bootstrap.is_caddie_engine(HERE):
            self.assertIn('.console/var/runs', recipe['side_effects'])
            self.assertIn('isolated copy', recipe['side_effects'])
        self.assertNotIn('isolated copy', str(recipes(self.root)))

    def test_existing_tests_folder_recipe_keeps_its_id_command_and_source(self):
        write(self.root, {'pyproject.toml': '[project]\nname="x"\n',
                          'tests/test_app.py': 'import unittest\nclass T(unittest.TestCase): pass\n'})
        recipe = recipes(self.root)['python-unittest']
        self.assertEqual(('python3 -m unittest discover -s tests -v', 'pyproject.toml', 'Discovered unittest imports in tests/'),
                         (recipe['cmd'], recipe['source'], recipe['declared_command']))

    def test_pytest_is_recognised_in_tests_and_nested_folders(self):
        write(self.root, {'tests/test_app.py': 'import pytest\n',
                          'services/api/pyproject.toml': '[tool.pytest.ini_options]\n',
                          'services/api/test_api.py': 'def test_api():\n    assert True\n'})
        found = recipes(self.root)
        self.assertEqual('python3 -m pytest tests', found['python-pytest']['cmd'])
        nested = 'python-pytest-' + hashlib.sha256(b'services/api').hexdigest()[:8]
        self.assertEqual(('python3 -m pytest', 'services/api', 'services/api/pyproject.toml'),
                         (found[nested]['cmd'], found[nested]['cwd'], found[nested]['source']))

    # Grouped-suite detection (tests/ and one folder down). The cases below pin the
    # precedence that keeps flat tests/ files the framework signal, so a nested walk can
    # neither hide them, outvote them, change the command nor invent an empty run.
    def test_grouped_tests_one_folder_down_are_detected(self):
        write(self.root, {'pyproject.toml': '[project]\nname="x"\n', 'src/x/__init__.py': '',
                          'tests/alpha/__init__.py': '', 'tests/alpha/test_a.py': 'import unittest\n',
                          'tests/beta/__init__.py': '', 'tests/beta/test_b.py': 'import unittest\n'})
        recipe = recipes(self.root)['python-unittest']
        self.assertEqual(('PYTHONPATH=src python3 -m unittest discover -s tests -v', 'pyproject.toml',
                          'Discovered unittest imports in tests/'),
                         (recipe['cmd'], recipe['source'], recipe['declared_command']))

    def test_flat_tests_outweigh_more_nested_files_than_the_read_budget(self):
        """A flat marker file must still be read when nested files outnumber the budget."""
        for marker, expected in (('import pytest\n', 'python-pytest'), ('import unittest\n', 'python-unittest')):
            with self.subTest(marker=marker.strip()):
                root = Path(tempfile.mkdtemp(dir=self.root))
                files = {'pyproject.toml': '[project]\nname="x"\n', 'tests/test_flat.py': marker}
                for index in range(bootstrap.PYTHON_TEST_FILE_BUDGET + 2):
                    files['tests/aa_group/test_%02d.py' % index] = 'VALUE = 1\n'
                write(root, files)
                found = recipes(root)
                self.assertIn(expected, found)
                # No nested file is presented as the evidence for the recipe.
                self.assertNotIn('aa_group', str(found[expected]))

    def test_a_nested_pytest_file_does_not_flip_a_flat_unittest_suite(self):
        write(self.root, {'pyproject.toml': '[project]\nname="x"\n',
                          'tests/test_flat.py': 'import unittest\n',
                          'tests/aa_group/test_nested.py': 'import pytest\n'})
        found = recipes(self.root)
        self.assertIn('python-unittest', found)
        self.assertNotIn('python-pytest', found)

    def test_source_names_the_flat_test_file_not_a_nested_one(self):
        write(self.root, {'tests/test_flat.py': 'import unittest\n',
                          'tests/aa_group/test_nested.py': 'import unittest\n'})
        self.assertEqual('tests/test_flat.py', recipes(self.root)['python-unittest']['source'])

    def test_a_root_test_file_keeps_plain_discover_when_tests_is_only_nested(self):
        """discover -s tests would never run the root file, so the root layout wins."""
        write(self.root, {'pyproject.toml': '[project]\nname="x"\n', 'test_a.py': 'import unittest\n',
                          'tests/__init__.py': '', 'tests/a/__init__.py': '', 'tests/a/test_x.py': 'import unittest\n'})
        recipe = recipes(self.root)['python-unittest']
        self.assertEqual('python3 -m unittest discover -v', recipe['cmd'])
        self.assertIn('the repository root', recipe['declared_command'])

    def test_pytest_ini_below_tests_is_not_a_rootdir_marker(self):
        """pytest reads conftest.py/pytest.ini at the rootdir, not in a nested folder."""
        shared = {'pyproject.toml': '[project]\nname="x"\n', 'tests/aa_group/__init__.py': '',
                  'tests/aa_group/test_x.py': 'import unittest\n'}
        below = Path(tempfile.mkdtemp(dir=self.root))
        write(below, {**shared, 'tests/aa_group/pytest.ini': '[pytest]\n'})
        self.assertIn('python-unittest', recipes(below))
        self.assertNotIn('python-pytest', recipes(below))
        at_tests = Path(tempfile.mkdtemp(dir=self.root))
        write(at_tests, {**shared, 'tests/pytest.ini': '[pytest]\n'})
        self.assertIn('python-pytest', recipes(at_tests))

    def test_a_symlinked_folder_under_tests_is_not_followed(self):
        write(self.root, {'pyproject.toml': '[project]\nname="x"\n', 'real/__init__.py': '',
                          'real/test_linked.py': 'import unittest\n'})
        (self.root / 'tests').mkdir()
        (self.root / 'tests' / 'linked').symlink_to(self.root / 'real')
        self.assertNotIn('python-unittest', recipes(self.root))
        # The same tree with a real folder is detected, so only the symlink is refused.
        (self.root / 'tests' / 'linked').unlink()
        write(self.root, {'tests/linked/__init__.py': '', 'tests/linked/test_linked.py': 'import unittest\n'})
        self.assertIn('python-unittest', recipes(self.root))

    def test_nested_tests_outside_a_package_get_no_recipe_that_runs_nothing(self):
        """unittest discover does not recurse into a non-package folder: it would run 0 tests."""
        loose = Path(tempfile.mkdtemp(dir=self.root))
        write(loose, {'pyproject.toml': '[project]\nname="x"\n', 'tests/api/test_a.py': 'import unittest\n'})
        self.assertNotIn('python-unittest', recipes(loose))
        packaged = Path(tempfile.mkdtemp(dir=self.root))
        write(packaged, {'pyproject.toml': '[project]\nname="x"\n', 'tests/api/__init__.py': '',
                         'tests/api/test_a.py': 'import unittest\n'})
        self.assertIn('python-unittest', recipes(packaged))

    def test_test_files_without_a_framework_are_not_guessed(self):
        write(self.root, {'test_notes.py': 'VALUE = 1\n'})
        self.assertNotIn('python-unittest', recipes(self.root))
        self.assertNotIn('python-pytest', recipes(self.root))

    def test_makefile_common_targets_with_source_and_declared_body(self):
        write(self.root, {'Makefile': FIXTURE['Makefile'], 'tools/Makefile': 'test:\n\tgo test ./...\n',
                          'a/b/Makefile': 'test:\n\techo deep\n'})
        found = recipes(self.root)
        make = {key: value for key, value in found.items() if key.startswith('make-')}
        sub = hashlib.sha256(b'tools').hexdigest()[:8]
        self.assertEqual({'make-test', 'make-lint', 'make-build', 'make-run', 'make-clean', 'make-test-' + sub}, set(make))
        self.assertEqual(('make test', '.', 'Makefile'), (make['make-test']['cmd'], make['make-test']['cwd'], make['make-test']['source']))
        self.assertEqual('test:\n\ttouch make-ran\n\tpython3 -m pytest -q', make['make-test']['declared_command'])
        self.assertEqual('build: lint', make['make-build']['declared_command'])
        self.assertEqual(('tools', 'tools/Makefile'), (make['make-test-' + sub]['cwd'], make['make-test-' + sub]['source']))
        self.assertTrue(make['make-run']['service'])
        self.assertEqual('operation', make['make-clean']['role'])
        self.assertTrue(all(recipe['confirm'] for recipe in make.values()))

    def test_make_card_shows_the_rule_line_with_prerequisites_and_the_commands(self):
        write(self.root, {'Makefile': 'test: deploy  # checks\n\t@echo ok\n'})
        self.assertEqual('test: deploy\n\techo ok', recipes(self.root)['make-test']['declared_command'])

    def test_make_rule_lines_are_parsed_without_backtracking(self):
        parse = bootstrap._make_rule_targets
        self.assertEqual(['test', 'lint'], parse('test lint: deps'))
        self.assertEqual(['test'], parse('test:: deps'))
        for line in ('FOO := x', 'test := x', 'test ::= x', 'FOO = a:b', '\ttest:', '.PHONY: test', 'test', '',
                     'a' + ' ' * 5000 + 'x:', 'a' + ' ' * 200000 + 'x'):
            self.assertEqual([], parse(line), line[:20])

    def test_hostile_files_are_inspected_in_linear_time(self):
        import time
        write(self.root, {'Makefile': 'a' + ' ' * 190000 + 'x\n' + 'b' + ' ' * 4000 + 'y\ntest:\n\techo ok\n',
                          'test_hostile.py': '\n' * 20000 + 'import unittest\n',
                          'pubspec.yaml': '\n' * 100000,
                          '.git/config': '\n' * 60000 + '[remote "origin"]\n'})
        started = time.perf_counter()
        found = recipes(self.root)
        curated = bootstrap.curated(self.root)
        elapsed = time.perf_counter() - started
        self.assertLess(elapsed, 0.5)
        self.assertIn('make-test', found)
        self.assertIn('git-fetch', [item['id'] for item in curated])

    def test_compose_files_give_up_down_logs_and_status(self):
        write(self.root, {'compose.yaml': FIXTURE['compose.yaml'], 'infra/docker-compose.yml': 'services: {}\n'})
        found = recipes(self.root)
        self.assertEqual('docker compose up -d --pull never', found['compose-up']['cmd'])
        self.assertEqual({'docker compose down', 'docker compose logs --tail 200', 'docker compose ps'},
                         {found['compose-' + action]['cmd'] for action in ('down', 'logs', 'ps')})
        nested = 'compose-ps-' + hashlib.sha256(b'infra').hexdigest()[:8]
        self.assertEqual(('infra', 'infra/docker-compose.yml'), (found[nested]['cwd'], found[nested]['source']))
        self.assertIn('infra/docker-compose.yml', {item['path'] for item in bootstrap.inspect(self.root)['findings']})

    def test_go_cargo_gradle_and_maven_offline_checks(self):
        write(self.root, {'go/go.mod': 'module x\n', 'rust/Cargo.toml': '[workspace]\nmembers=["crate"]\n',
                          'rust/crate/Cargo.toml': '[package]\nname="c"\n', 'app/build.gradle': '', 'app/lib/build.gradle': '',
                          'app/gradlew': '#!/bin/sh\n', 'svc/pom.xml': '<project/>', 'svc/mod/pom.xml': '<project/>'})
        found = recipes(self.root)
        scoped = lambda prefix, cwd: prefix + '-' + hashlib.sha256(cwd.encode()).hexdigest()[:8]
        self.assertEqual('GOPROXY=off go test ./...', found[scoped('go-test', 'go')]['cmd'])
        self.assertEqual('cargo test --offline', found[scoped('cargo-test', 'rust')]['cmd'])
        self.assertEqual('cargo build --offline', found[scoped('cargo-build', 'rust')]['cmd'])
        self.assertNotIn(scoped('cargo-test', 'rust/crate'), found)          # workspace member
        self.assertEqual('./gradlew test --offline', found[scoped('gradle-test', 'app')]['cmd'])
        self.assertNotIn(scoped('gradle-test', 'app/lib'), found)
        self.assertEqual('mvn -o test', found[scoped('maven-test', 'svc')]['cmd'])
        self.assertNotIn(scoped('maven-test', 'svc/mod'), found)
        self.assertTrue(all(recipe['source'] for recipe in found.values()))

    def test_e2e_config_at_the_root_and_one_folder_down_suggests_npx_e2e_run(self):
        config = "import type { E2EConfig } from 'e2e';\nexport default { targets: [] } satisfies E2EConfig;\n"
        write(self.root, {'e2e.config.ts': config, 'web/e2e.config.mts': config,
                          'apps/site/e2e.config.ts': config, 'node_modules/pkg/e2e.config.ts': config,
                          'other/e2e.config.js': config, 'both/e2e.config.ts': config, 'both/e2e.config.mts': config})
        found = recipes(self.root)
        root = found['e2e-run']
        self.assertEqual(('npx e2e run', '.', 'e2e.config.ts', 'check', True, False),
                         (root['cmd'], root['cwd'], root['source'], root['role'], root['confirm'], root['service']))
        # Agent steps run on the CLI through Caddie's executor by default, with no key.
        for point in ('.console/e2e/caddie-executor.mjs', 'CADDIE_E2E_CLIENT', 'no API key'):
            self.assertIn(point, root['side_effects'])
        self.assertNotIn('ANTHROPIC_API_KEY', root['side_effects'])
        self.assertIn('.e2e/', root['side_effects'])
        self.assertIn('24.8', root['compatibility'])
        web = found['e2e-run-' + hashlib.sha256(b'web').hexdigest()[:8]]
        self.assertEqual(('web', 'web/e2e.config.mts', 'E2E tests · web'), (web['cwd'], web['source'], web['name']))
        both = found['e2e-run-' + hashlib.sha256(b'both').hexdigest()[:8]]
        self.assertEqual('both/e2e.config.ts', both['source'])
        # Two folders down, inside node_modules, or another file name: no suggestion.
        e2e = {key: recipe for key, recipe in found.items() if key.startswith('e2e-run')}
        self.assertEqual({'.', 'web', 'both'}, {recipe['cwd'] for recipe in e2e.values()})
        self.assertEqual(e2e, {key: recipe for key, recipe in recipes(self.root).items() if key.startswith('e2e-run')})

    def test_no_e2e_config_no_e2e_suggestion(self):
        write(self.root, {'package.json': '{"devDependencies":{"e2e":"^0.19.0"}}', 'tests/example.e2e.ts': 'test()\n'})
        self.assertFalse([key for key in recipes(self.root) if key.startswith('e2e-run')])

    def test_e2e_detection_executes_nothing(self):
        write(self.root, {'e2e.config.ts': 'throw new Error("ran")\n', 'tests/a.e2e.ts': 'require("fs").writeFileSync("e2e-ran", "")\n'})
        with patch.object(subprocess, 'Popen', side_effect=OSError('no process')) as popen, patch('os.system') as system:
            found = recipes(self.root)
        self.assertIn('e2e-run', found)
        system.assert_not_called()
        self.assertTrue(all(call.args[0][:1] == ['git'] for call in popen.call_args_list), popen.call_args_list)
        self.assertFalse((self.root / 'e2e-ran').exists())

    def test_ids_are_unique_and_stable_across_inspections(self):
        write(self.root, FIXTURE)
        first, second = bootstrap.inspect(self.root)['recipes'], bootstrap.inspect(self.root)['recipes']
        self.assertEqual(first, second)
        self.assertEqual(len(first), len({recipe['id'] for recipe in first}))
        self.assertEqual({'cwd', 'source', 'cmd', 'confirm'} - set(first[0]), set())

    def test_inspection_executes_nothing_but_the_file_listing(self):
        write(self.root, FIXTURE)
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        calls = []
        real = subprocess.Popen.__init__

        def record(instance, args, *rest, **options):
            calls.append(list(args) if isinstance(args, (list, tuple)) else [args])
            return real(instance, args, *rest, **options)
        with patch.object(subprocess.Popen, '__init__', record), patch('os.system') as system:
            bootstrap.inspect(self.root)
            bootstrap.curated(self.root)
            system.assert_not_called()
        self.assertTrue(all(call[:1] == ['git'] and 'ls-files' in call for call in calls), calls)
        for marker in ('npm-ran', 'make-ran', 'pytest-ran'):
            self.assertFalse((self.root / marker).exists())


class CuratedCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def ids(self, root=None):
        return [item['id'] for item in bootstrap.curated(root or self.root)]

    def test_nothing_without_a_repository(self):
        self.assertEqual([], self.ids())

    def test_git_items_follow_the_repository_and_origin(self):
        (self.root / '.git').mkdir()
        (self.root / '.git/config').write_text('[core]\n\tbare = false\n')
        self.assertEqual(['git-status', 'git-log'], self.ids())
        (self.root / '.git/config').write_text('[remote "origin"]\n\turl = https://example.invalid/x.git\n')
        self.assertEqual(['git-status', 'git-log', 'git-fetch'], self.ids())
        commands = {item['id']: item['cmd'] for item in bootstrap.curated(self.root)}
        self.assertEqual({'git-status': 'git status --short', 'git-log': 'git log --oneline -20', 'git-fetch': 'git fetch --prune'}, commands)
        self.assertTrue(all(item['purpose'] and item['confirm'] for item in bootstrap.curated(self.root)))

    def test_worktree_git_file_reads_the_shared_config(self):
        common = self.root / 'main.git'
        (common / 'worktrees/wt').mkdir(parents=True)
        (common / 'config').write_text('[remote "origin"]\n\turl = x\n')
        (common / 'worktrees/wt/commondir').write_text('../..\n')
        checkout = self.root / 'checkout'
        checkout.mkdir()
        (checkout / '.git').write_text('gitdir: ' + str(common / 'worktrees/wt') + '\n')
        self.assertEqual(['git-status', 'git-log', 'git-fetch'], self.ids(checkout))
        (checkout / '.git').write_text('gitdir: /nonexistent/place\n')
        self.assertEqual([], self.ids(checkout))

    def test_git_items_need_git_on_the_path(self):
        (self.root / '.git').mkdir()
        with patch.object(bootstrap.shutil, 'which', return_value=None):
            self.assertEqual([], self.ids())

    def test_update_and_restart_only_for_the_serving_caddie_checkout(self):
        script = self.root / 'update-local'
        script.write_text('#!/bin/sh\n')
        script.chmod(0o755)
        self.assertNotIn('update-local', self.ids())                 # another folder with the same file
        engine = CHECKOUT
        executable = (engine / 'update-local').is_file() and os.access(engine / 'update-local', os.X_OK)
        self.assertEqual(executable, 'update-local' in self.ids(engine))
        if executable:
            item = next(item for item in bootstrap.curated(engine) if item['id'] == 'update-local')
            self.assertEqual(('./update-local --detach', 'Update and restart Caddie', 'Caddie', False),
                             (item['cmd'], item['name'], item['group'], item['confirm']))


class SuggestionFlowCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        bootstrap.initialize(self.root)
        self.patches = [patch.object(project, 'ROOT', self.root), patch.object(project, 'DATA', self.root / '.console'),
                        patch.object(project, 'RUN_LOGS', self.root / '.console/var/runs')]
        for patcher in self.patches:
            patcher.start()
            self.addCleanup(patcher.stop)
        self.ident = {key: value for key, value in w.identity().items() if key in ('project_id', 'checkout_id')}
        write(self.root, FIXTURE)
        (self.root / '.git').mkdir()
        (self.root / '.git/config').write_text('[remote "origin"]\n\turl = x\n')
        scripts = self.root / '.console/scripts/scripts.json'
        for target, name in ((project, 'SCRIPTS_FILE'), (runner, 'SCRIPTS_FILE')):
            patcher = patch.object(target, name, scripts if target is project else str(scripts))
            patcher.start()
            self.addCleanup(patcher.stop)
        self.scripts = scripts

    def registry(self):
        return [script['id'] for script in json.loads(self.scripts.read_text())['scripts']]

    def view(self):
        return console_app.read('project', 'suggestions')

    def mutate(self, action, actor='user', **args):
        return console_app.mutate('project', action, {**self.ident, **args}, actor)

    def test_view_lists_project_then_curated_items_with_sources(self):
        view = self.view()
        origins = [item['origin'] for item in view['items']]
        self.assertEqual(sorted(origins, key=lambda origin: origin != 'project'), origins)
        by_id = {item['id']: item for item in view['items']}
        self.assertEqual('curated', by_id['git-status']['origin'])
        self.assertEqual('Makefile', by_id['make-test']['source'])
        self.assertTrue(all(item['why'] and item['cmd'] and item['cwd'] for item in view['items']))
        self.assertEqual(view['digest'], console_app.read('project', 'inspect')['digest'])

    def test_digest_matches_the_original_formula_when_nothing_is_curated(self):
        with patch.object(bootstrap, 'curated', return_value=[]):
            inspected = console_app.read('project', 'inspect')
        self.assertEqual(hashlib.sha256(json.dumps(inspected['recipes'], sort_keys=True).encode()).hexdigest(), inspected['digest'])

    def test_add_moves_items_from_the_panel_into_the_registry(self):
        view = self.view()
        result = self.mutate('setup.import', digest=view['digest'], recipe_ids=['make-test', 'git-status'])
        self.assertEqual(['make-test', 'git-status'], result['added'])
        self.assertEqual(['make-test', 'git-status'], self.registry())
        remaining = {item['id'] for item in self.view()['items']}
        self.assertFalse({'make-test', 'git-status'} & remaining)
        self.assertTrue(runner.find_script('git-status')['confirm'])
        # Adding again never duplicates; the digest is unchanged by registration.
        again = self.mutate('setup.import', digest=self.view()['digest'], recipe_ids=['make-test'])
        self.assertEqual([], again['added'])
        self.assertEqual(['make-test', 'git-status'], self.registry())

    def test_import_inspects_outside_the_registry_lock(self):
        held = []
        real = bootstrap.inspect

        def watched(root):
            held.append(suggestions.REGISTRY_LOCK.locked())
            return real(root)
        digest = self.view()['digest']
        with patch.object(bootstrap, 'inspect', watched):
            self.mutate('setup.import', digest=digest, recipe_ids=['make-test'])
        self.assertEqual([False], held)
        self.assertEqual(['make-test'], self.registry())

    def test_a_registered_command_under_another_id_is_not_suggested_or_duplicated(self):
        self.scripts.write_text(json.dumps({'scripts': [{'id': 'mine', 'name': 'Status', 'cmd': 'git status --short', 'cwd': '.'}]}))
        self.assertNotIn('git-status', {item['id'] for item in self.view()['items']})
        self.assertEqual([], self.mutate('setup.import', digest=self.view()['digest'], recipe_ids=['git-status'])['added'])
        self.assertEqual(['mine'], self.registry())

    def test_add_requires_the_user_and_the_reviewed_digest(self):
        digest = self.view()['digest']
        with self.assertRaisesRegex(ValueError, 'requires user review'):
            self.mutate('setup.import', actor='agent', digest=digest, recipe_ids=['make-test'])
        with self.assertRaisesRegex(ValueError, 'proposal changed'):
            self.mutate('setup.import', digest='0' * 64, recipe_ids=['make-test'])
        with self.assertRaisesRegex(ValueError, 'Unknown recipe'):
            self.mutate('setup.import', digest=digest, recipe_ids=['not-proposed'])
        (self.root / 'Makefile').write_text('test:\n\techo changed\n')      # the files changed after review
        with self.assertRaisesRegex(ValueError, 'proposal changed'):
            self.mutate('setup.import', digest=digest, recipe_ids=['make-test'])
        self.assertEqual([], self.registry())

    def test_add_refuses_a_symlinked_registry(self):
        outside = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False)
        outside.write('{"scripts": []}')
        outside.close()
        self.addCleanup(os.unlink, outside.name)
        self.scripts.unlink()
        self.scripts.symlink_to(outside.name)
        with self.assertRaisesRegex(ValueError, 'leaves project'):
            self.mutate('setup.import', digest=self.view()['digest'], recipe_ids=['make-test'])
        self.assertEqual('{"scripts": []}', Path(outside.name).read_text())

    def test_dismiss_persists_per_project_and_can_be_restored(self):
        self.mutate('setup.dismiss', recipe_ids=['compose-down'])
        view = self.view()
        self.assertNotIn('compose-down', {item['id'] for item in view['items']})
        self.assertEqual(['compose-down'], [item['id'] for item in view['dismissed']])
        self.assertTrue(view['dismissed'][0]['dismissed_at'])
        # Stored in this project's workspace database, nowhere else.
        database = self.root / '.console/var/workspace.sqlite3'
        import sqlite3
        with sqlite3.connect(database) as conn:
            rows = conn.execute("SELECT id FROM records WHERE kind='suggestion_dismissal'").fetchall()
        self.assertEqual([('compose-down',)], rows)
        self.assertEqual([], self.registry())
        self.assertEqual(['compose-down'], self.mutate('setup.restore', recipe_ids=['compose-down'])['restored'])
        self.assertIn('compose-down', {item['id'] for item in self.view()['items']})
        self.assertEqual([], self.view()['dismissed'])

    def test_dismissals_do_not_leak_into_another_project(self):
        self.mutate('setup.dismiss', recipe_ids=['make-lint'])
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        second = Path(other.name)
        bootstrap.initialize(second)
        write(second, {'Makefile': 'lint:\n\techo\n'})
        with patch.object(project, 'ROOT', second), patch.object(project, 'DATA', second / '.console'), \
                patch.object(runner, 'SCRIPTS_FILE', str(second / '.console/scripts/scripts.json')):
            view = suggestions.view(second)
        self.assertIn('make-lint', {item['id'] for item in view['items']})
        self.assertEqual([], view['dismissed'])

    def test_dismiss_and_restore_require_the_user_and_known_ids(self):
        for action in ('setup.dismiss', 'setup.restore'):
            with self.assertRaisesRegex(ValueError, 'requires a user action'):
                self.mutate(action, actor='agent', recipe_ids=['make-test'])
            for bad in ([], 'make-test', ['x'] * 31, ['../etc'], [7]):
                with self.assertRaisesRegex(ValueError, 'Choose between'):
                    self.mutate(action, recipe_ids=bad)
        with self.assertRaisesRegex(ValueError, 'Unknown suggestion'):
            self.mutate('setup.dismiss', recipe_ids=['not-proposed'])
        with self.assertRaisesRegex(ValueError, 'identity mismatch'):
            console_app.mutate('project', 'setup.dismiss', {'recipe_ids': ['make-test']}, 'user')

    def test_assistants_cannot_import_dismiss_or_restore_through_mcp(self):
        from caddie.clients import mcp_server
        for action in ('setup.import', 'setup.dismiss', 'setup.restore'):
            with self.assertRaisesRegex(ValueError, 'requires the user'):
                mcp_server.tool_console_mutate({'domain': 'project', 'action': action, 'args': {}})

    def test_broken_registry_is_reported_not_hidden(self):
        self.scripts.write_text('{"scripts": "nope"}')
        view = self.view()
        self.assertIn('scripts list', view['registry_error'])
        self.assertTrue(view['items'])


class RunPageCase(unittest.TestCase):
    PAGE = web_assets.PAGES['scripts'].read_text()

    def test_empty_state_points_to_suggestions_instead_of_an_empty_search(self):
        # A Manual/Automatic filter that hides every script is not an empty registry (T-0021).
        self.assertIn("if (!shown.length && !query && (modeFilter === 'all' || !inEnv.length)) "
                      "host.appendChild(emptyActions());", self.PAGE)
        self.assertIn("if (!host.childNodes.length && query) {", self.PAGE)
        self.assertIn("'No actions yet'", self.PAGE)
        self.assertIn("'Show suggestions'", self.PAGE)

    def test_panel_toggle_is_remembered_per_project_with_guarded_storage(self):
        self.assertIn("const SUGG_KEY = (window.CADDIE_PROJECT_PREFIX||'') + 'console.suggestions.panel';", self.PAGE)
        self.assertIn("try { suggPref = localStorage.getItem(SUGG_KEY); } catch (e) {}", self.PAGE)
        self.assertIn("try { localStorage.setItem(SUGG_KEY, suggPref); } catch (e) {}", self.PAGE)
        self.assertRegex(self.PAGE, r'id="btn-sugg"[^>]*aria-controls="sugg"[^>]*aria-expanded=')

    def test_add_and_dismiss_use_the_reviewed_actions(self):
        self.assertIn("postSuggestion('setup.import', { digest: sugg.digest, recipe_ids: [item.id] })", self.PAGE)
        self.assertIn("changeSuggestion('setup.dismiss', item, dismiss)", self.PAGE)
        self.assertIn("changeSuggestion('setup.restore', item, restore)", self.PAGE)
        self.assertIn("fetch('/api/v1/project/suggestions')", self.PAGE)
        # Suggestion text is set as text, never as markup.
        self.assertNotRegex(self.PAGE, r'innerHTML\s*=\s*[^;]*item\.')

    def test_script_derived_text_never_reaches_innerhtml(self):
        # Only clears, the trusted icon SVG and the fold glyphs may be assigned as markup.
        allowed = re.compile(r"^(?:''|ConsoleIcons\.icon\([^)]*\)|anyOpen \? FOLD_IN : FOLD_OUT)$")
        assignments = re.findall(r'innerHTML\s*=\s*([^;\n]+)', self.PAGE)
        self.assertTrue(assignments)
        self.assertEqual([], [rhs for rhs in assignments if not allowed.match(rhs.strip())])
        self.assertNotIn('insertAdjacentHTML', self.PAGE)
        self.assertNotIn('outerHTML', self.PAGE)
        self.assertNotIn('<span class="name">${script.name}</span>', self.PAGE)   # the old rail sink

    def test_suggestions_are_one_line_rows_with_a_plus_and_a_dismiss(self):
        # T-0014: no cards, command boxes, source/side-effect lines, group headings or footnote.
        self.assertNotRegex(self.PAGE, r'sugg-item\b')
        for removed in ("sugg-info", "sugg-declared", "sugg-foot", "From this project", "Nice to have",
                        "sentence(item.side_effects)", "item.declared_command", "item.source"):
            self.assertNotIn(removed, self.PAGE, removed)
        self.assertIn("'Add ' + spoken", self.PAGE)
        self.assertIn("'Dismiss ' + spoken", self.PAGE)
        self.assertIn("'Show ' + spoken + ' again'", self.PAGE)
        # Each row's own hidden command is what its buttons are described by.
        self.assertEqual(3, self.PAGE.count("setAttribute('aria-describedby', cmdId)"))
        self.assertRegex(self.PAGE, r'\.sugg-cmd \{ display: none; \}')

    def test_command_shows_in_a_fixed_line_under_the_list_never_over_a_row(self):
        # No floating box and no click-to-pin: nothing is positioned over a row, link or button.
        self.assertNotRegex(self.PAGE, r'\.sugg-cmd[^{]*\{[^}]*position')
        self.assertNotRegex(self.PAGE, r'\.sugg-row[^{]*\{[^}]*position')
        self.assertNotIn("classList.toggle('open')", self.PAGE)
        self.assertNotIn('.sugg-row.open', self.PAGE)
        # The line has a fixed height and is hidden from screen readers (they use aria-describedby).
        self.assertRegex(self.PAGE, r'\.sugg-detail \{\s*height: 20px;')
        self.assertIn("detail.setAttribute('aria-hidden', 'true')", self.PAGE)
        self.assertIn("list.addEventListener('focusin', showDetail)", self.PAGE)
        self.assertIn("list.addEventListener('mouseover'", self.PAGE)
        # Tapping a row selects it so touch screens can read its command.
        self.assertIn("suggSelected = item.id;", self.PAGE)

    def test_add_shows_a_spinner_while_it_is_in_flight(self):
        self.assertIn("button.appendChild(el('span', 'spin'));", self.PAGE)
        self.assertIn("button.setAttribute('aria-busy', 'true');", self.PAGE)

    def test_top_five_then_show_n_more(self):
        self.assertIn("const SUGG_TOP = 5;", self.PAGE)
        self.assertIn("'Show ' + hidden + ' more'", self.PAGE)
        self.assertIn("'Show fewer'", self.PAGE)
        self.assertIn("'Show dismissed'", self.PAGE)

    def _run_node(self, body):
        if not shutil.which('node'):
            self.skipTest('node is not installed')
        match = re.search(r'// <suggestion-list>(.*?)// </suggestion-list>', self.PAGE, re.S)
        self.assertTrue(match)
        out = subprocess.run(['node', '-e', match.group(1) + body], capture_output=True, text=True, check=True)
        return json.loads(out.stdout)

    def test_ranking_puts_tests_then_dev_build_lint_then_changed_files(self):
        items = [
            {'id': 'git-log', 'name': 'Recent commits', 'role': 'check'},
            {'id': 'git-status', 'name': 'Changed files', 'role': 'check'},
            {'id': 'project-lint', 'name': 'Lint · app', 'role': 'check'},
            {'id': 'compose-up', 'name': 'Compose up', 'role': 'operation'},
            {'id': 'project-build', 'name': 'Build · app', 'role': 'check'},
            {'id': 'project-dev', 'name': 'Dev · app', 'role': 'preview', 'service': True},
            {'id': 'make-test', 'name': 'Make test', 'role': 'check'},
            {'id': 'python-unittest', 'name': 'Python unittest checks', 'role': 'check'},
            {'id': 'project-t', 'name': 'Test · app', 'role': 'check'},
            {'id': 'go-test-1', 'name': 'Go test · svc', 'role': 'check'},
            {'id': 'flutter-analyze', 'name': 'Flutter Analyze', 'role': 'check'},
            {'id': 'make-clean', 'name': 'Make clean', 'role': 'operation'},
            # A folder called "test" or "build" must not promote an unrelated action.
            {'id': 'compose-logs', 'name': 'Compose logs · test', 'role': 'check'},
        ]
        ranked = self._run_node('console.log(JSON.stringify(rankSuggestions(%s).map(i => i.id)));' % json.dumps(items))
        self.assertEqual(['make-test', 'python-unittest', 'project-t', 'go-test-1',
                          'project-dev', 'project-build', 'project-lint', 'flutter-analyze', 'git-status',
                          'git-log', 'compose-up', 'make-clean', 'compose-logs'], ranked)

    def test_names_are_short_and_carry_the_folder_only_where_two_would_collide(self):
        items = [
            {'id': 'a', 'name': 'Dev · my-app'}, {'id': 'b', 'name': 'Build · my-app'},
            {'id': 'python-pytest', 'name': 'Python pytest checks', 'cwd': '.'},
            {'id': 'make-test', 'name': 'Make test'}, {'id': 'go-test-1', 'name': 'Go test · services/worker', 'cwd': 'services/worker'},
            {'id': 'c', 'name': 'Dev · web', 'cwd': 'web'},
            {'id': 'git-status', 'name': 'Changed files'},
        ]
        labels = self._run_node('console.log(JSON.stringify(suggestionLabels(%s)));' % json.dumps(items))
        self.assertEqual([
            {'name': 'Dev', 'where': 'my-app'}, {'name': 'Build', 'where': ''}, {'name': 'Python tests', 'where': ''},
            {'name': 'Make test', 'where': ''}, {'name': 'Go test', 'where': ''}, {'name': 'Dev', 'where': 'web'},
            {'name': 'Changed files', 'where': ''}], labels)

    def test_narrow_layouts_stack_the_panel(self):
        self.assertIn('@media (max-width: 1180px)', self.PAGE)
        self.assertIn('@media (max-width: 720px)', self.PAGE)
        self.assertIn('prefers-reduced-motion', self.PAGE)


if __name__ == '__main__':
    unittest.main()
