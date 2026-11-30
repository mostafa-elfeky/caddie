"""web_assets is the one table from served URL to file under web/.

The layout under web/ may change; the served URLs may not. These tests hold the
table to the files on disk, to what the pages link, to the archive, and to what
the two real servers answer.
"""
import http.client
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import tempfile
import time
import unittest
import zipfile

import caddie
from caddie import CHECKOUT, PACKAGE_DIR, WEB_DIR
from caddie.reference import public_package
from caddie.serving import nav, project_routes, web_assets

# The addresses pages, nav.py and the voice widget use. Published: people have
# them open, so a move under web/ must not change any of them.
PUBLISHED_URLS = {
    '/confirm-dialog.js', '/confirm-dialog.css', '/diagram-viewer.js', '/diagram-viewer.css',
    '/folder-picker.js', '/folder-picker.css', '/question-asker.js', '/team.js', '/team.css',
    '/voice-capture.js', '/voice-capture.css', '/voice-worker.js',
}
# A quoted root-relative .js/.css address, as written in markup or a script.
LOCAL_ASSET = re.compile(r"""["'](/[A-Za-z0-9._/-]+\.(?:js|css))["'?#]""")


def _on_disk():
    return {path for path in WEB_DIR.rglob('*') if path.is_file() and '__pycache__' not in path.parts}


class TableTest(unittest.TestCase):
    def test_every_listed_file_exists_under_web(self):
        for path in web_assets.files():
            self.assertTrue(path.is_file(), path)
            self.assertTrue(path.resolve().is_relative_to(WEB_DIR.resolve()), path)

    def test_every_file_under_web_is_listed(self):
        """A file nobody listed is neither served nor packaged: an orphan."""
        self.assertEqual(_on_disk(), set(web_assets.files()))
        self.assertEqual(21, len(web_assets.files()))

    def test_nothing_is_left_flat_in_web(self):
        self.assertEqual([], [path.name for path in WEB_DIR.iterdir() if path.is_file()])

    def test_served_urls_are_the_published_ones(self):
        self.assertEqual(PUBLISHED_URLS, set(web_assets.ASSETS))
        for url, path in web_assets.ASSETS.items():
            self.assertEqual('/' + path.name, url)

    def test_inlined_routing_has_no_url(self):
        self.assertNotIn('/project-routing.js', web_assets.ASSETS)
        self.assertNotIn(web_assets.INLINE_ROUTING, web_assets.ASSETS.values())
        self.assertTrue(web_assets.INLINE_ROUTING.is_file())
        scoped = project_routes.scope_html('<html><head></head><body></body></html>', '/p/abc')
        self.assertIn(web_assets.INLINE_ROUTING.read_text(), scoped)

    def test_hub_serves_only_the_folder_picker_and_the_worker_serves_every_asset(self):
        self.assertEqual({'/folder-picker.js', '/folder-picker.css'}, set(web_assets.HUB_ASSETS))
        self.assertLess(web_assets.HUB_ASSETS, set(web_assets.ASSETS))
        self.assertEqual(set(web_assets.ASSETS), set(web_assets.WORKER_ASSETS))

    def test_content_types(self):
        self.assertEqual('text/html; charset=utf-8', web_assets.content_type(web_assets.PAGES['home']))
        self.assertEqual('text/css; charset=utf-8', web_assets.content_type(web_assets.ASSETS['/team.css']))
        self.assertEqual('text/javascript; charset=utf-8', web_assets.content_type(web_assets.ASSETS['/team.js']))
        with self.assertRaises(KeyError):
            web_assets.content_type('x.png')

    def test_every_address_a_page_or_script_asks_for_is_in_the_table(self):
        sources = {path.relative_to(WEB_DIR).as_posix(): path.read_text() for path in web_assets.files()}
        sources['board.py'] = (PACKAGE_DIR / 'work' / 'board.py').read_text()
        sources['nav.bar'] = nav.bar('home')
        asked = {}
        for name, text in sources.items():
            for url in LOCAL_ASSET.findall(text):
                asked.setdefault(url, name)
        self.assertIn('/voice-worker.js', asked)  # the widget's Worker, not a page link
        self.assertIn('/voice-capture.js', asked)  # written by nav.py, not by a page
        self.assertEqual({}, {url: name for url, name in asked.items() if url not in web_assets.ASSETS})

    def test_only_the_table_knows_where_web_files_are(self):
        users = sorted(path.relative_to(PACKAGE_DIR).as_posix() for path in PACKAGE_DIR.rglob('*.py')
                       if '__pycache__' not in path.parts and 'WEB_DIR' in path.read_text())
        self.assertEqual(['__init__.py', 'serving/web_assets.py'], users)


@unittest.skipIf(CHECKOUT is None, 'the archive is built from a source checkout')
class ArchiveTest(unittest.TestCase):
    def test_the_public_archive_carries_every_web_file_at_its_place(self):
        with tempfile.TemporaryDirectory() as directory:
            archive_path = Path(directory) / 'console.zip'
            public_package.build(archive_path)
            with zipfile.ZipFile(archive_path) as archive:
                names = set(archive.namelist())
        web = {name for name in names if name.startswith('caddie/src/caddie/web/')}
        expected = {'caddie/' + path.relative_to(CHECKOUT).as_posix() for path in _on_disk()}
        self.assertEqual(expected, web)
        self.assertIn('caddie/src/caddie/web/lib/project-routing.js', web)
        self.assertIn('caddie/src/caddie/web/components/voice/voice-worker.js', web)


def _free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


class ServedTest(unittest.TestCase):
    """A real project worker and a real hub, asked for every address in the table."""

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='caddie-web-assets-')
        root = Path(cls.temp.name).resolve()
        (root / 'project').mkdir()
        cls.log = (root / 'servers.log').open('ab')
        cls.processes = []
        base = {**os.environ, 'CADDIE_PROJECTS_FILE': str(root / 'projects.json'), 'PYTHONDONTWRITEBYTECODE': '1'}
        cls.worker_port, cls.hub_port = _free_port(), _free_port()
        worker_env = {**base, 'CADDIE_PROJECT': str(root / 'project'), 'CONSOLE_PORT': str(cls.worker_port),
                      'CADDIE_HUB_URL': f'http://localhost:{cls.worker_port}/',
                      'CONSOLE_URL': f'http://localhost:{cls.worker_port}'}
        hub_env = dict(base)
        hub_env.pop('CADDIE_PROJECT', None)
        for program, port, env in (('serve', cls.worker_port, worker_env), ('hub', cls.hub_port, hub_env)):
            cls.processes.append(subprocess.Popen(caddie.command(program, '--port', port, '--no-open'),
                                                  cwd=caddie.HOME, env=env, stdout=cls.log, stderr=cls.log))
        for port, ready in ((cls.worker_port, '/notes'), (cls.hub_port, '/api/hub/health')):
            for _ in range(150):
                try:
                    if cls.get(port, ready)[0] == 200:
                        break
                except OSError:
                    pass
                time.sleep(.1)
            else:
                cls.tearDownClass()
                raise RuntimeError('server on %d did not start' % port)

    @classmethod
    def tearDownClass(cls):
        for process in cls.processes:
            if process.poll() is None:
                process.send_signal(signal.SIGTERM)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
        cls.processes = []
        cls.log.close()
        cls.temp.cleanup()

    @staticmethod
    def get(port, path):
        """The request path is sent as written, without normalising '..'."""
        connection = http.client.HTTPConnection('localhost', port, timeout=15)
        try:
            connection.request('GET', path)
            response = connection.getresponse()
            return response.status, response.getheader('Content-Type'), response.read()
        finally:
            connection.close()

    def test_the_worker_serves_every_page(self):
        for path in ('/', '/scripts', '/logs', '/docs', '/notes', '/skills', '/settings'):
            status, kind, body = self.get(self.worker_port, path)
            self.assertEqual(200, status, path)
            self.assertEqual('text/html; charset=utf-8', kind, path)
            self.assertIn(b'<html', body.lower(), path)

    def test_the_worker_serves_every_asset_byte_for_byte(self):
        for url, path in web_assets.ASSETS.items():
            status, kind, body = self.get(self.worker_port, url)
            self.assertEqual(200, status, url)
            self.assertEqual(web_assets.content_type(path), kind, url)
            self.assertEqual(path.read_bytes(), body, url)

    def test_the_hub_serves_its_page_and_the_folder_picker_only(self):
        status, kind, body = self.get(self.hub_port, '/projects')
        self.assertEqual((200, 'text/html; charset=utf-8'), (status, kind))
        for url, path in web_assets.ASSETS.items():
            status, kind, body = self.get(self.hub_port, url)
            if url in web_assets.HUB_ASSETS:
                self.assertEqual((200, web_assets.content_type(path), path.read_bytes()), (status, kind, body), url)
            else:
                self.assertEqual(404, status, url)

    def test_disk_paths_and_unlisted_names_are_not_served(self):
        for path in ('/project-routing.js', '/lib/project-routing.js', '/pages/home.html', '/home.html',
                     '/components/team/team.js', '/web/components/team/team.js', '/../pyproject.toml',
                     '/../../pyproject.toml', '/%2e%2e/pyproject.toml'):
            for port in (self.worker_port, self.hub_port):
                self.assertEqual(404, self.get(port, path)[0], (port, path))



if __name__ == '__main__':
    unittest.main()
