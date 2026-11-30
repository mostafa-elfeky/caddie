"""Notes: the store's rules, the HTTP routes, the pages, and project isolation."""
from __future__ import annotations

import json
import multiprocessing
import os
import re
import signal
import socket
import subprocess
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import caddie
from caddie.work import board, board_store, notes, tasks
from caddie.clients import console_app
from caddie.serving import nav
from caddie.reference import public_package
from caddie import PACKAGE_DIR
from caddie.serving import web_assets

NOTES_PAGE = web_assets.PAGES['notes'].read_text()


def _point_at(root: Path) -> None:
    """Every path notes and the board write through, redirected into `root`."""
    tasks.STORAGE = board_store.FileStore(root / 'board')
    tasks.BOARD_DIR = root / 'board'
    tasks.SHOTS = root / 'board' / 'shots'
    notes.NOTES_DIR = root / 'notes'
    notes.SEQUENCE_FILE = root / 'var' / 'notes-last-id'


def _create_from_process(root: str, number: int) -> None:
    _point_at(Path(root))
    notes.create(f'concurrent {number}')


class NotesStoreTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.originals = (tasks.STORAGE, tasks.BOARD_DIR, tasks.SHOTS, notes.NOTES_DIR, notes.SEQUENCE_FILE)
        _point_at(self.root)

    def tearDown(self):
        (tasks.STORAGE, tasks.BOARD_DIR, tasks.SHOTS, notes.NOTES_DIR, notes.SEQUENCE_FILE) = self.originals
        self.temp.cleanup()

    def test_a_note_is_one_file_with_a_stable_shape(self):
        note = notes.create('  Decided on SQLite  ', 'Because merges.\n')
        self.assertEqual('N-0001', note['id'])
        self.assertEqual('Decided on SQLite', note['title'])
        self.assertEqual('Because merges.\n', note['body'])
        self.assertEqual([], note['cards'])
        self.assertEqual('typed', note['source'])
        self.assertEqual(note['created'], note['updated'])
        path = self.root / 'notes' / 'N-0001.json'
        self.assertEqual(['id', 'title', 'body', 'cards', 'source', 'created', 'updated'],
                         list(json.loads(path.read_text()).keys()))
        self.assertEqual(note, notes.get('n-0001'))
        self.assertEqual('voice', notes.create('Spoken', source='voice')['source'])
        self.assertEqual(['N-0002', 'N-0001'], [n['id'] for n in notes.list_notes()['notes']])

    def test_validation_refuses_with_clear_messages(self):
        cases = [
            (dict(title=''), 'a note needs a title'),
            (dict(title='   '), 'a note needs a title'),
            (dict(title=None), 'a note needs a title'),
            (dict(title=7), 'title must be text'),
            (dict(title='x' * 201), "a note's title must be at most 200 characters"),
            (dict(title='ok', body='x' * 20001), "a note's body must be at most 20000 characters"),
            (dict(title='ok', body=['not text']), 'body must be text'),
            (dict(title='ok', source='email'), 'source must be typed or voice'),
            (dict(title='ok', cards={'T-0001': 1}), 'cards must be a list of card ids'),
            (dict(title='ok', cards=['../T-1']), 'each linked card must be a card id such as T-0012'),
            (dict(title='ok', cards=[12]), 'each linked card must be a card id such as T-0012'),
            (dict(title='ok', cards=['T-0099']), 'no card named T-0099'),
        ]
        for kwargs, message in cases:
            with self.subTest(kwargs=str(kwargs)[:60]):
                with self.assertRaisesRegex(ValueError, re.escape(message)):
                    notes.create(**kwargs)
        cards = [tasks.create(f'card {i}')['id'] for i in range(notes.MAX_CARDS + 1)]
        with self.assertRaisesRegex(ValueError, 'a note links to at most 20 cards'):
            notes.create('too many', cards=cards)
        self.assertEqual(notes.MAX_CARDS, len(notes.create('enough', cards=cards[:-1])['cards']))
        # Nothing refused was written.
        self.assertEqual(['N-0001'], [p.stem for p in (self.root / 'notes').glob('*.json')])
        self.assertEqual('x' * 200, notes.create('x' * 200, 'y' * 20000)['title'])

    def test_links_need_the_card_when_made_and_survive_its_deletion(self):
        story = tasks.create('Sign-in', kind='story')
        task = tasks.create('Add the form')
        note = notes.create('Call notes', cards=[task['id'].lower(), task['id'], story['id']])
        self.assertEqual([task['id'], story['id']], note['cards'])

        bug = tasks.create('Login fails', kind='bug')
        linked = notes.update(note['id'], link=bug['id'])
        self.assertEqual([task['id'], story['id'], bug['id']], linked['cards'])
        self.assertEqual([story['id'], bug['id']], notes.update(note['id'], unlink=task['id'])['cards'])
        self.assertEqual([task['id']], notes.update(note['id'], cards=[task['id']])['cards'])
        with self.assertRaisesRegex(ValueError, 'no card named T-0099'):
            notes.update(note['id'], link='T-0099')

        # A card deleted later stays linked, and editing the note keeps it.
        notes.update(note['id'], link=story['id'])
        tasks.delete(story['id'])
        kept = notes.update(note['id'], title='Call notes, edited')
        self.assertEqual([task['id'], story['id']], kept['cards'])
        self.assertEqual('Call notes, edited', kept['title'])
        self.assertEqual('', kept['body'])
        # Linking it again is a new link to a card that no longer exists.
        notes.update(note['id'], unlink=story['id'])
        with self.assertRaisesRegex(ValueError, 'no card named ' + story['id']):
            notes.update(note['id'], link=story['id'])

    def test_partial_update_leaves_absent_fields_alone(self):
        note = notes.create('Title', 'Body')
        time.sleep(1.1)
        changed = notes.update(note['id'], body='New body')
        self.assertEqual('Title', changed['title'])
        self.assertEqual('New body', changed['body'])
        self.assertEqual(note['created'], changed['created'])
        self.assertGreater(changed['updated'], note['updated'])
        with self.assertRaisesRegex(ValueError, 'a note needs a title'):
            notes.update(note['id'], title=' ')
        with self.assertRaisesRegex(ValueError, 'no note named N-0404'):
            notes.update('N-0404', title='x')
        for bad in ('../N-0001', 'N-1/../../x', '', 'T-0001'):
            with self.assertRaisesRegex(ValueError, 'no note named'):
                notes.get(bad)

    def test_card_filter_and_order(self):
        a = tasks.create('A')['id']
        b = tasks.create('B')['id']
        first = notes.create('one', cards=[a])
        notes.create('two', cards=[b])
        third = notes.create('three', cards=[a, b])
        self.assertEqual({first['id'], third['id']}, {n['id'] for n in notes.list_notes(a)['notes']})
        self.assertEqual({first['id'], third['id']}, {n['id'] for n in notes.list_notes(a.lower())['notes']})
        self.assertEqual(0, notes.list_notes('T-0999')['count'])
        self.assertEqual(3, notes.list_notes()['count'])
        bounded = notes.for_card(a, limit=1, text_limit=2)
        self.assertEqual((1, 2, True), (bounded['returned'], bounded['total'], bounded['has_more']))
        self.assertLessEqual(len(bounded['notes'][0]['body']), 2)

    def test_delete_does_not_hand_the_id_to_a_new_note(self):
        notes.create('one')
        second = notes.create('two')
        self.assertTrue(notes.delete(second['id']))
        self.assertFalse(notes.delete(second['id']))
        self.assertFalse(notes.delete('../etc'))
        self.assertFalse((self.root / 'notes' / 'N-0002.json').exists())
        self.assertEqual('N-0003', notes.create('three')['id'])
        # Without the generated sequence, ids still never collide with a live note.
        notes.SEQUENCE_FILE.unlink()
        self.assertEqual('N-0004', notes.create('four')['id'])

    def test_turn_into_task_creates_the_task_and_links_it(self):
        note = notes.create('Write the migration', 'Rows over 1 MB fail.')
        made = notes.to_task(note['id'])
        task = made['task']
        self.assertEqual(('Write the migration', 'Rows over 1 MB fail.', 'task', 'todo'),
                         (task['title'], task['notes'], task['kind'], task['status']))
        self.assertEqual([task['id']], made['note']['cards'])
        self.assertEqual([task['id']], notes.get(note['id'])['cards'])
        with self.assertRaisesRegex(ValueError, 'no note named N-0404'):
            notes.to_task('N-0404')
        full = notes.create('full', cards=[tasks.create(f'c{i}')['id'] for i in range(notes.MAX_CARDS)])
        before = len(tasks.read()['tasks'])
        with self.assertRaisesRegex(ValueError, 'unlink one first'):
            notes.to_task(full['id'])
        self.assertEqual(before, len(tasks.read()['tasks']))

    def test_concurrent_creates_from_separate_processes_get_distinct_ids(self):
        context = multiprocessing.get_context('spawn')
        workers = [context.Process(target=_create_from_process, args=(str(self.root), n)) for n in range(6)]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(30)
            self.assertEqual(0, worker.exitcode)
        ids = [n['id'] for n in notes.list_notes()['notes']]
        self.assertEqual(6, len(ids))
        self.assertEqual(sorted(ids), ['N-%04d' % i for i in range(1, 7)])

    def test_console_read_offers_notes_read_only(self):
        card = tasks.create('Card')['id']
        note = notes.create('About the card', cards=[card])
        self.assertEqual([note['id']], [n['id'] for n in console_app.read('project', 'notes', {'card': card})['notes']])
        self.assertEqual(note, console_app.read('project', 'note', {'note_id': note['id']}))
        with self.assertRaisesRegex(ValueError, 'note_id is required'):
            console_app.read('project', 'note', {})
        mcp = (PACKAGE_DIR / 'clients' / 'mcp_server.py').read_text()
        self.assertIn('section:notes', mcp)
        self.assertNotIn('/api/notes', mcp)
        workspace = (PACKAGE_DIR / 'work' / 'workspace.py').read_text()
        self.assertIn('"linked_notes": notes.for_card(key)', workspace)


class NotesPageTest(unittest.TestCase):
    def test_notes_is_a_tab_after_tasks_served_from_its_own_page(self):
        self.assertIn(('/notes', 'Notes', 'notes'), nav.ITEMS)
        keys = [key for _route, _label, key in nav.ITEMS]
        self.assertEqual(keys.index('tasks') + 1, keys.index('notes'))
        self.assertNotIn('notes', nav.ENV_SCOPED)
        self.assertIn('class="on">Notes</a>', nav.bar('notes'))
        serve = (PACKAGE_DIR / 'serving' / 'serve.py').read_text()
        self.assertIn('return self._page(NOTES_FILE, "notes", env)', serve)
        self.assertIn('NOTES_FILE = web_assets.PAGES["notes"]', serve)
        self.assertIn(web_assets.PAGES['notes'], web_assets.files())

    def test_page_markers_states_and_shared_dialog(self):
        page = NOTES_PAGE
        self.assertEqual(1, page.count('<!--NAV-->'))
        self.assertIn('ConsoleNav.registerRefresh(load)', page)
        self.assertEqual(1, page.count('<script src="/confirm-dialog.js"></script>'))
        self.assertEqual(1, page.count('<link rel="stylesheet" href="/confirm-dialog.css">'))
        for marker in ('Loading notes', 'No notes yet.', 'Notes could not be loaded', 'Try again',
                       'data-filter="linked"', 'data-filter="unlinked"', 'id="query"',
                       'Turn into task', 'Delete note', "tone:'danger'", 'Card removed from the board',
                       '/api/notes/', "'/task'", 'beforeunload', "'/tasks?card='"):
            self.assertIn(marker, page)
        # Project text is only ever written as text.
        self.assertNotIn('innerHTML', page)
        self.assertNotIn('insertAdjacentHTML', page)
        # A select never widens the page on a phone (the T-0016 lesson).
        self.assertRegex(page, r'\.link-row select \{[^}]*min-width:0; max-width:100%')
        self.assertIn('@media (max-width:760px)', page)

    def test_tasks_detail_has_a_linked_notes_section(self):
        source = (PACKAGE_DIR / 'work' / 'board.py').read_text()
        self.assertIn('id="d-notes-field"', source)
        self.assertIn('fetch("/api/notes?card=" + encodeURIComponent(cardId))', source)
        self.assertIn('{link: cardId} : {unlink: cardId}', source)
        self.assertIn('open.href = "/notes?note=" + encodeURIComponent(n.id)', source)
        self.assertIn('let linkedCard = new URLSearchParams(location.search).get("card");', source)
        fill = source[source.index('async function fillDetailNotes'):source.index('async function setNoteLink')]
        self.assertNotIn('innerHTML', fill)


def _free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


class NotesHttpTest(unittest.TestCase):
    """Two real workers, two projects: routes, the browser token, the assistant
    refusal and isolation, through HTTP."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='caddie-notes-')
        self.root = Path(self.temp.name).resolve()
        self.processes = []
        self.log = (self.root / 'servers.log').open('ab')
        self.addCleanup(self._stop)

    def _stop(self):
        for process in self.processes:
            if process.poll() is None:
                process.send_signal(signal.SIGTERM)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
        self.log.close()
        self.temp.cleanup()

    def _worker(self, name):
        folder = self.root / name
        folder.mkdir()
        port = _free_port()
        env = {**os.environ, 'CADDIE_PROJECT': str(folder), 'CONSOLE_PORT': str(port),
               'CADDIE_PROJECTS_FILE': str(self.root / 'projects.json'),
               'CADDIE_HUB_URL': f'http://localhost:{port}/', 'CONSOLE_URL': f'http://localhost:{port}',
               'PYTHONDONTWRITEBYTECODE': '1'}
        self.processes.append(subprocess.Popen(caddie.command('serve', '--port', port, '--no-open'),
                                               cwd=caddie.HOME, env=env, stdout=self.log, stderr=self.log))
        base = f'http://localhost:{port}'
        for _ in range(150):
            try:
                page = self.call(base + '/notes')
                break
            except OSError:
                time.sleep(.1)
        else:
            self.fail('worker did not start: ' + (self.root / 'servers.log').read_text()[-2000:])
        token = re.search(r'window.CONSOLE_TOKEN="([^"]+)"', page).group(1)
        return base, token, folder

    def call(self, url, body=None, token=None, headers=None):
        merged = {'Content-Type': 'application/json', **(headers or {})}
        if token:
            merged['X-Console-Token'] = token
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(url, data=data, headers=merged)
        with urllib.request.urlopen(request, timeout=15) as response:
            text = response.read().decode()
            return json.loads(text) if response.headers['Content-Type'].startswith('application/json') else text

    def refused(self, code, url, body=None, token=None, headers=None):
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.call(url, body, token, headers)
        self.assertEqual(code, caught.exception.code)
        return json.loads(caught.exception.read().decode())['error']

    def test_routes_tokens_and_isolation(self):
        alpha, alpha_token, alpha_root = self._worker('Alpha')
        beta, beta_token, _beta_root = self._worker('Beta')

        page = self.call(alpha + '/notes')
        self.assertIn('<a href="/notes?env=local" data-nav="notes" class="on">Notes</a>', page)
        self.assertIn('Alpha console', page)

        card = self.call(alpha + '/api/tasks', {'title': 'A card'}, alpha_token)['id']
        made = self.call(alpha + '/api/notes', {'title': 'First', 'body': 'Text', 'cards': [card]}, alpha_token)
        self.assertEqual(('N-0001', [card], 'typed'), (made['id'], made['cards'], made['source']))
        self.assertTrue((alpha_root / '.console' / 'notes' / 'N-0001.json').is_file())
        loose = self.call(alpha + '/api/notes', {'title': 'Loose'}, alpha_token)

        listed = self.call(alpha + '/api/notes')
        self.assertEqual(2, listed['count'])
        self.assertEqual(['N-0001'], [n['id'] for n in self.call(alpha + '/api/notes?card=' + card)['notes']])
        self.assertEqual(made, self.call(alpha + '/api/notes/N-0001'))
        self.assertEqual('no note named N-0404', self.refused(404, alpha + '/api/notes/N-0404'))

        changed = self.call(alpha + '/api/notes/N-0001', {'body': 'Edited', 'ignored': 'x'}, alpha_token)
        self.assertEqual(('First', 'Edited', [card]), (changed['title'], changed['body'], changed['cards']))
        self.assertEqual([], self.call(alpha + '/api/notes/N-0001', {'unlink': card}, alpha_token)['cards'])
        self.assertEqual([card], self.call(alpha + '/api/notes/N-0001', {'link': card}, alpha_token)['cards'])

        self.assertEqual('a note needs a title', self.refused(400, alpha + '/api/notes', {'title': ' '}, alpha_token))
        self.assertEqual('no card named T-0099',
                         self.refused(400, alpha + '/api/notes/N-0001', {'link': 'T-0099'}, alpha_token))
        self.assertEqual('no note named N-0404',
                         self.refused(404, alpha + '/api/notes/N-0404', {'title': 'x'}, alpha_token))

        turned = self.call(alpha + '/api/notes/' + loose['id'] + '/task', {}, alpha_token)
        self.assertEqual('Loose', turned['task']['title'])
        self.assertEqual([turned['task']['id']], turned['note']['cards'])
        self.assertIn(turned['task']['id'], [t['id'] for t in self.call(alpha + '/api/tasks')['tasks']])

        # Mutations need this page's token: none, or another project's, is refused.
        self.refused(403, alpha + '/api/notes', {'title': 'No token'})
        self.refused(403, alpha + '/api/notes', {'title': 'Wrong project'}, beta_token)
        self.refused(403, alpha + '/api/notes/N-0001/delete', {}, beta_token)
        # An assistant with its own valid credential still cannot write notes.
        identity = self.call(alpha + '/api/v1/project/identity')
        mcp = {'X-Console-Client': 'mcp', 'X-Console-Project': identity['project_id'],
               'X-Console-Checkout': identity['checkout_id']}
        mcp_token = (alpha_root / '.console' / 'var' / 'mcp-token').read_text().strip()
        self.assertEqual('Only the person in the console may change notes',
                         self.refused(403, alpha + '/api/notes', {'title': 'From MCP'}, mcp_token, mcp))
        self.assertEqual(2, self.call(alpha + '/api/notes', headers=mcp)['count'])
        self.assertEqual(['N-0001'], [n['id'] for n in
                                      self.call(alpha + '/api/v1/project/notes?card=' + card, headers=mcp)['notes']])

        # The other project sees none of it, and its ids start again at N-0001.
        self.assertEqual({'notes': [], 'count': 0}, self.call(beta + '/api/notes'))
        self.refused(404, beta + '/api/notes/N-0001')
        self.assertEqual('N-0001', self.call(beta + '/api/notes', {'title': 'Beta only'}, beta_token)['id'])
        self.assertEqual(['First', 'Loose'], sorted(n['title'] for n in self.call(alpha + '/api/notes')['notes']))

        self.assertEqual({'deleted': 'N-0001'}, self.call(alpha + '/api/notes/N-0001/delete', {}, alpha_token))
        self.assertEqual('no note named N-0001', self.refused(404, alpha + '/api/notes/N-0001/delete', {}, alpha_token))
        self.assertEqual(['Beta only'], [n['title'] for n in self.call(beta + '/api/notes')['notes']])


if __name__ == '__main__':
    unittest.main()
