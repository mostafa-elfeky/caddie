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

from caddie.reference import public_package
from caddie.serving import web_assets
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
                        # The served address, not a disk path: the table says which file answers it.
                        self.assertIn(reference, web_assets.ASSETS, '%s references unserved %s' % (page, reference))
                        packaged = 'caddie/' + web_assets.ASSETS[reference].relative_to(CHECKOUT).as_posix()
                        self.assertIn(packaged, names, '%s references missing %s' % (page, packaged))

                tests_root = Path(__file__).resolve().parents[1]
                source_tests = {path.relative_to(tests_root).as_posix() for path in tests_root.rglob('test_*.py')
                                if '__pycache__' not in path.parts}
                packaged_tests = {name[len('caddie/tests/'):] for name in names
                                  if name.startswith('caddie/tests/') and Path(name).name.startswith('test_')}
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
            modules = sorted(path.relative_to(PACKAGE_DIR).as_posix() for path in PACKAGE_DIR.rglob('*.py')
                             if '__pycache__' not in path.parts)
            for name in modules + [path.relative_to(PACKAGE_DIR).as_posix() for path in WEB_DIR.rglob('*') if path.is_file()]:
                self.assertIn('caddie/src/caddie/' + name, names)
            for name in ('ai/agent.py', 'core/icons.py', 'ai/suggestions.py', 'qa/export_review.py', '__main__.py'):
                self.assertIn('caddie/src/caddie/' + name, names)
            self.assertTrue({'caddie/console', 'caddie/pyproject.toml', 'caddie/LICENSE'} <= names)
            extracted = Path(directory) / 'x' / 'caddie'
            project = Path(directory) / 'project'
            project.mkdir()
            probe = ('import importlib, pkgutil, caddie\n'
                     'names = sorted(m.name for m in pkgutil.walk_packages(caddie.__path__, "caddie."))\n'
                     'for name in names: importlib.import_module(name)\n'
                     'print(caddie.CHECKOUT); print(len(names))')
            environment = {**os.environ, 'PYTHONPATH': str(extracted / 'src'), 'PYTHONDONTWRITEBYTECODE': '1',
                           'CADDIE_PROJECT': str(project), 'CADDIE_PROJECTS_FILE': str(Path(directory) / 'projects.json')}
            result = subprocess.run([sys.executable, '-c', probe], cwd=directory, env=environment,
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(0, result.returncode, result.stderr)
            # Every module and subpackage; each subpackage stands for its own __init__.py, so only
            # the package's root __init__.py has no name of its own.
            self.assertEqual([str(extracted.resolve()), str(len(modules) - 1)], result.stdout.split())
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
        migration = (PACKAGE_DIR / 'core' / 'migrate.py').read_text(encoding='utf-8')
        self.assertEqual(2, migration.count(embedded_path + '/scripts/'))

    def test_next_case_picker_has_no_silent_cap(self):
        board = (PACKAGE_DIR / 'work' / 'board.py').read_text(encoding='utf-8')
        self.assertNotIn('pend.slice(', board)


if __name__ == '__main__':
    unittest.main()
