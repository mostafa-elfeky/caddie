import concurrent.futures
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import bootstrap
import project_registry as registry


class ProjectRegistryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.file = self.root / 'shared/projects.json'
        self.environment = patch.dict(os.environ, {'CADDIE_PROJECTS_FILE': str(self.file)})
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.first = self.root / 'one'; self.first.mkdir()
        self.second = self.root / 'two'; self.second.mkdir()

    def test_add_creates_project_data_and_persists_name_and_path(self):
        added = registry.add_project(str(self.first), 'First project')
        self.assertEqual(str(self.first.resolve()), added['root'])
        self.assertEqual('First project', bootstrap.identity(self.first)['name'])
        for relative in ['scripts/scripts.json', 'board/cards', 'qa/runs', 'var']:
            self.assertTrue((self.first / '.console' / relative).exists(), relative)
        self.assertEqual([added], json.loads(self.file.read_text())['projects'])
        self.assertFalse((self.root / '.console').exists())

    def test_duplicate_and_symlink_paths_keep_one_project_and_existing_name(self):
        original = registry.add_project(str(self.first), 'Original')
        alias = self.root / 'alias'; alias.symlink_to(self.first, target_is_directory=True)
        repeated = registry.add_project(str(alias), 'Accidental rename')
        self.assertEqual(original, repeated)
        self.assertEqual(1, len(registry.projects(self.second)['projects']))
        self.assertEqual('Original', bootstrap.identity(self.first)['name'])

    def test_invalid_paths_and_names_create_nothing(self):
        for path, name in [(str(self.root / 'missing'), 'Missing'), ('relative', 'Relative'),
                           (str(self.first), ''), (str(self.first), 'x' * 121),
                           (str(self.first), 'line\nbreak')]:
            with self.subTest(path=path, name=name), self.assertRaises(ValueError):
                registry.add_project(path, name)
        self.assertFalse((self.first / '.console').exists())
        self.assertFalse(self.file.exists())

    def test_existing_project_records_and_settings_are_preserved(self):
        bootstrap.initialize(self.first, 'Old')
        config = self.first / '.console/config.json'
        settings = json.loads(config.read_text()); settings['prod'] = {'base_url': 'https://example.test'}
        config.write_text(json.dumps(settings))
        task = self.first / '.console/board/cards/T-1.json'; task.write_text('{"title":"Keep"}')
        registry.add_project(str(self.first), 'New display name')
        current = json.loads(config.read_text())
        self.assertEqual(settings['project_id'], current['project_id'])
        self.assertEqual(settings['prod'], current['prod'])
        self.assertEqual('{"title":"Keep"}', task.read_text())

    def test_symlinked_or_invalid_configuration_is_rejected_without_overwrite(self):
        (self.first / '.console').symlink_to(self.second, target_is_directory=True)
        with self.assertRaises(ValueError): registry.add_project(str(self.first), 'Bad')
        self.assertEqual([], list(self.second.iterdir()))
        (self.first / '.console').unlink(); (self.first / '.console').mkdir()
        config = self.first / '.console/config.json'; config.write_text('not json')
        with self.assertRaises(ValueError): registry.add_project(str(self.first), 'Bad')
        self.assertEqual('not json', config.read_text())

    def test_same_list_is_visible_from_both_projects_and_survives_reload(self):
        a = registry.add_project(str(self.first), 'A'); b = registry.add_project(str(self.second), 'B')
        self.assertEqual([a['id'], b['id']], [p['id'] for p in registry.projects(self.first)['projects']])
        self.assertEqual([b['id'], a['id']], [p['id'] for p in registry.projects(self.second)['projects']])
        self.assertEqual(2, len(json.loads(self.file.read_text())['projects']))

    def test_concurrent_adds_do_not_lose_a_project(self):
        with concurrent.futures.ThreadPoolExecutor() as pool:
            futures = [pool.submit(registry.add_project, str(folder), folder.name) for folder in [self.first, self.second]]
            for future in futures: future.result()
        self.assertEqual(2, len(registry.projects(self.root)['projects']))

    def test_open_reuses_verified_running_server(self):
        added = registry.add_project(str(self.first), 'A')
        with patch.object(registry, '_observe', return_value={**added, 'status': 'ready', 'url': 'http://localhost:7790/'}), \
             patch.object(registry.subprocess, 'Popen') as spawn:
            self.assertEqual('ready', registry.open_project(str(self.first))['status'])
        spawn.assert_not_called()

    def test_open_uses_destination_for_environment_and_logs(self):
        fake = type('Process', (), {'pid': 12345})()
        with patch.object(registry.subprocess, 'Popen', return_value=fake) as spawn:
            opened = registry.open_project(str(self.first), 'A', initialize=True)
        args = spawn.call_args.kwargs
        self.assertEqual(str(self.first), args['env']['CADDIE_PROJECT'])
        self.assertEqual(str(self.file), args['env']['CADDIE_PROJECTS_FILE'])
        self.assertEqual(self.first / '.console/var/console.log', Path(args['stdout'].name))
        self.assertEqual('starting', opened['status'])

    def test_socket_answering_for_a_different_project_is_not_reused(self):
        added = registry.add_project(str(self.first), 'A')
        payload = json.dumps(bootstrap.identity(self.second)).encode()
        with patch.object(registry.project_transport, 'UnixHTTPConnection') as connection:
            response = connection.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = payload
            self.assertEqual('identity_mismatch', registry._observe({**added, 'socket': '/tmp/example.sock'})['status'])


    def test_unknown_project_and_corrupt_list_do_not_overwrite_records(self):
        with self.assertRaises(ValueError): registry.status('unknown')
        self.file.write_text('broken')
        with self.assertRaises(ValueError): registry.projects(self.root)
        self.assertEqual('broken', self.file.read_text())


if __name__ == '__main__':
    unittest.main()
