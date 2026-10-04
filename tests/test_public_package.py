import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import unittest
import zipfile
from pathlib import Path

from caddie import public_package
from caddie import CHECKOUT, PACKAGE_DIR, WEB_DIR


class PackagedPageAssetsTest(unittest.TestCase):
    def test_every_local_page_asset_and_test_is_in_the_built_package(self):
        with tempfile.TemporaryDirectory() as directory:
            archive_path = Path(directory) / 'console.zip'
            public_package.build(archive_path)
            with zipfile.ZipFile(archive_path) as archive:
                names = set(archive.namelist())
                pages = [name for name in names if name.endswith('.html')]
                for page in pages:
                    source = archive.read(page).decode('utf-8')
                    references = re.findall(
                        r'(?:src|href)=["\'](/[^"\']+\.(?:css|js))(?:\?[^"\']*)?["\']',
                        source,
                    )
                    for reference in references:
                        packaged = 'caddie/src/caddie/web/' + reference.lstrip('/')
                        self.assertIn(packaged, names, '%s references missing %s' % (page, packaged))

                source_tests = {path.name for path in Path(__file__).parent.glob('test_*.py')}
                packaged_tests = {Path(name).name for name in names if name.startswith('caddie/tests/test_')}
                self.assertEqual(source_tests, packaged_tests)

    def test_archive_carries_every_module_and_web_asset_and_its_modules_import(self):
        """The flat-layout list missed agent.py, icons.py, suggestions.py and export_review.py,
        so an extracted archive could not start a worker."""
        with tempfile.TemporaryDirectory() as directory:
            archive_path = Path(directory) / 'console.zip'
            public_package.build(archive_path)
            with zipfile.ZipFile(archive_path) as archive:
                names = set(archive.namelist())
                archive.extractall(Path(directory) / 'x')
            modules = sorted(path.name for path in PACKAGE_DIR.glob('*.py'))
            for name in modules + ['web/' + path.name for path in WEB_DIR.iterdir() if path.is_file()]:
                self.assertIn('caddie/src/caddie/' + name, names)
            for name in ('agent.py', 'icons.py', 'suggestions.py', 'export_review.py', '__main__.py'):
                self.assertIn('caddie/src/caddie/' + name, names)
            self.assertTrue({'caddie/console', 'caddie/pyproject.toml', 'caddie/LICENSE'} <= names)
            extracted = Path(directory) / 'x' / 'caddie'
            project = Path(directory) / 'project'
            project.mkdir()
            probe = ('import importlib, pkgutil, caddie\n'
                     'names = sorted(m.name for m in pkgutil.iter_modules(caddie.__path__))\n'
                     'for name in names: importlib.import_module("caddie." + name)\n'
                     'print(caddie.CHECKOUT); print(len(names))')
            environment = {**os.environ, 'PYTHONPATH': str(extracted / 'src'), 'PYTHONDONTWRITEBYTECODE': '1',
                           'CADDIE_PROJECT': str(project), 'CADDIE_PROJECTS_FILE': str(Path(directory) / 'projects.json')}
            result = subprocess.run([sys.executable, '-c', probe], cwd=directory, env=environment,
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual([str(extracted.resolve()), str(len(modules) - 1)], result.stdout.split())  # every module but __init__
            usage = subprocess.run([sys.executable, str(extracted / 'src/caddie')], cwd=directory, env=environment,
                                   capture_output=True, text=True, timeout=30)
            self.assertEqual(2, usage.returncode)
            self.assertIn('programs: hub, serve', usage.stderr)
            with socket.socket() as sock:
                sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
            hub_environment = {key: value for key, value in environment.items() if key != 'CADDIE_PROJECT'}
            hub = subprocess.Popen(['bash', str(extracted / 'console'), 'serve', '--no-open'], cwd=directory,
                                   env={**hub_environment, 'CONSOLE_PORT': str(port)},
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                answer = None
                for _ in range(100):
                    try:
                        with urllib.request.urlopen(f'http://localhost:{port}/projects', timeout=1) as response:
                            answer = response.read().decode()
                        break
                    except OSError:
                        time.sleep(0.1)
                self.assertIn('<title>', answer or '')
                command = subprocess.run(['ps', '-p', str(hub.pid), '-o', 'command='], capture_output=True, text=True).stdout
                self.assertIn(str(extracted / 'src/caddie') + ' hub', command)
            finally:
                hub.terminate(); hub.wait(10)

    def test_packaged_source_contains_no_legacy_or_project_identity(self):
        banned = [
            'build' + 'compass',
            'cockpit_' + 'project',
            'rafee' + 'qy',
            'rafee' + 'ky',
            'tryn' + 'buy',
        ]
        with tempfile.TemporaryDirectory() as directory:
            archive_path = Path(directory) / 'console.zip'
            public_package.build(archive_path)
            with zipfile.ZipFile(archive_path) as archive:
                for name in archive.namelist():
                    if name.endswith('/') or name.endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp')):
                        continue
                    source = archive.read(name).decode('utf-8', 'ignore').casefold()
                    for old_name in banned:
                        self.assertNotIn(old_name, source, '%s carries %s' % (name, old_name))

    def test_engine_source_and_docs_do_not_name_an_embedded_checkout_path(self):
        root = CHECKOUT
        embedded_path = 'tools' + '/console'
        text_suffixes = {'.css', '.html', '.js', '.md', '.py', '.sh', ''}
        checked = []
        for path in root.rglob('*'):
            if (not path.is_file() or path.name == 'migrate.py'
                    or '__pycache__' in path.parts or path.suffix not in text_suffixes):
                continue
            checked.append(path)
            self.assertNotIn(
                embedded_path,
                path.read_text(encoding='utf-8', errors='ignore'),
                '%s names the engine as though it were still embedded' % path.relative_to(root),
            )
        self.assertTrue(checked)
        migration = (PACKAGE_DIR / 'migrate.py').read_text(encoding='utf-8')
        self.assertEqual(2, migration.count(embedded_path + '/scripts/'))

    def test_next_case_picker_has_no_silent_cap(self):
        board = (PACKAGE_DIR / 'board.py').read_text(encoding='utf-8')
        self.assertNotIn('pend.slice(', board)


if __name__ == '__main__':
    unittest.main()
