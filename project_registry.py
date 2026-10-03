"""Shared project directory; each project keeps its own server and records."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import socket
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request

import bootstrap
import project_transport
import project_setup
from urllib.parse import urlsplit

_LOCK = threading.RLock()


def location():
    configured = os.environ.get('CADDIE_PROJECTS_FILE')
    base = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    return Path(configured).expanduser() if configured else base / 'caddie/projects.json'


@contextmanager
def _registry():
    path = location()
    path.parent.mkdir(parents=True, exist_ok=True)
    with _LOCK, path.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            data = json.loads(path.read_text()) if path.exists() else {'version': 1, 'projects': []}
            if not isinstance(data, dict) or data.get('version') != 1 or not isinstance(data.get('projects'), list):
                raise ValueError('Unsupported project list. Preserve the file and check ' + str(path))
            before = json.dumps(data, sort_keys=True)
            yield data['projects']
            if json.dumps(data, sort_keys=True) != before or not path.exists():
                bootstrap.write_json(path, data)
                path.chmod(0o600)
        except json.JSONDecodeError as exc:
            raise ValueError('Fix the saved project list at ' + str(path)) from exc
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def preview(root, name=None):
    if not isinstance(root, str) or not root.strip():
        raise ValueError('Enter an existing project folder.')
    path = Path(root.strip()).expanduser()
    if not path.is_absolute():
        raise ValueError('Enter the full project folder path, starting with /.')
    path = path.resolve()
    if not path.is_dir():
        raise ValueError('Choose an existing project folder.')
    config = path / '.console/config.json'
    if (path / '.console').is_symlink() or config.is_symlink():
        raise ValueError('Project configuration must stay inside its folder without symlinks.')
    saved = {}
    if config.exists():
        try:
            saved = json.loads(config.read_text())
            if not isinstance(saved, dict):
                raise ValueError('expected an object')
        except (OSError, ValueError) as exc:
            raise ValueError('Fix the project configuration at ' + str(config)) from exc
    chosen = name if name is not None else saved.get('name') or path.name
    if not isinstance(chosen, str) or not chosen.strip() or len(chosen.strip()) > 120 or any(ord(c) < 32 for c in chosen):
        raise ValueError('Enter a project name between 1 and 120 characters.')
    return {'root': str(path), 'name': chosen.strip(), 'initialized': config.is_file(),
            'existing_name': saved.get('name'), 'identity': bootstrap.identity(path)}


def _entry(view):
    return {'id': view['identity']['checkout_id'], 'name': view['name'], 'root': view['root'],
            'identity': view['identity']}


def _find(rows, project_id):
    return next((row for row in rows if row['id'] == project_id), None)


def hub_url():
    return os.environ.get('CADDIE_HUB_URL', 'http://localhost:7777/').rstrip('/')


def project_url(item):
    return item.get('hub_url', hub_url()).rstrip('/') + '/p/' + item['id'] + '/'


def _observe(item):
    result = dict(item)
    result['status'] = 'stopped' if Path(item['root']).is_dir() else 'missing'
    if item.get('socket'):
        connection = project_transport.UnixHTTPConnection(item['socket'],
            urlsplit(item.get('hub_url', hub_url())).netloc, timeout=.5)
        try:
            connection.request('GET', '/api/v1/project/identity')
            response = connection.getresponse()
            identity = json.loads(response.read())
            if response.status == 200 and all(identity.get(key) == item['identity'].get(key)
                    for key in ('root', 'project_id', 'checkout_id')):
                result.update(status='ready', url=project_url(item))
            else:
                result['status'] = 'identity_mismatch'
        except (OSError, ValueError, TypeError, AttributeError):
            if item.get('starting_until', 0) > time.time():
                result['status'] = 'starting'
        finally:
            connection.close()
    return result


def projects(current_root):
    with _registry() as rows:
        saved = [dict(row) for row in rows]
    with ThreadPoolExecutor(max_workers=8) as pool:
        items = list(pool.map(_observe, saved))
    current = str(Path(current_root).resolve()) if current_root else None
    for item in items:
        item['current'] = item['root'] == current
    return {'projects': sorted(items, key=lambda row: (not row['current'], row['name'].casefold(), row['root']))}


def status(project_id):
    with _registry() as rows:
        item = _find(rows, project_id)
        if not item:
            raise ValueError('Project is not in the saved list. Refresh and try again.')
        saved = dict(item)
    return _observe(saved)


def register_running(root, port, socket_file=None):
    view = preview(str(root))
    with _registry() as rows:
        row = _find(rows, view['identity']['checkout_id'])
        if row is None:
            row = _entry(view)
            rows.append(row)
        row.update(_entry(view), pid=os.getpid(), starting_until=0)
        if socket_file:
            row.pop('port', None)
            row.update(socket=str(socket_file), hub_url=hub_url())
        else:
            row.update(port=port)
    return row


def _add(rows, view, initialize, prepare=False, progress=None):
    row = _find(rows, view['identity']['checkout_id'])
    if row is not None:
        if prepare:
            bootstrap.initialize(view['root'])
            if progress: progress('data', 'done', 'Existing project records preserved')
            project_setup.prepare(view['root'], progress, refresh=True)
            if progress: progress('save', 'running', '')
        return row
    if not view['initialized'] and not initialize:
        raise ValueError('Confirm creation of .console/ at the project root before opening it')
    bootstrap.initialize(view['root'], view['name'])
    if view['existing_name'] != view['name']:
        config = Path(view['root']) / '.console/config.json'
        values = json.loads(config.read_text())
        values['name'] = view['name']
        bootstrap.write_json(config, values)
    if prepare:
        if progress: progress('data', 'done', 'Settings, task board, QA folders and logs ready')
        project_setup.prepare(view['root'], progress, refresh=True)
    if progress: progress('save', 'running', '')
    row = _entry(preview(view['root']))
    rows.append(row)
    return row


def add_project(root, name, progress=None):
    if not isinstance(name, str):
        raise ValueError('Enter a project name.')
    if progress: progress('folder', 'running', '')
    view = preview(root, name)
    if progress:
        progress('folder', 'done', view['root'])
        progress('data', 'running', '')
    with _registry() as rows:
        result = dict(_add(rows, view, True, prepare=True, progress=progress))
    if progress: progress('save', 'done', 'Project is ready to open')
    return result


def open_project(root, name=None, initialize=False):
    view = preview(root, name)
    with _registry() as rows:
        row = _find(rows, view['identity']['checkout_id'])
        if row is not None:
            observed = _observe(row)
            if observed['status'] in {'ready', 'starting'}:
                return observed
            if observed['status'] == 'identity_mismatch':
                raise ValueError('A different project owns this socket. Restart Caddie.')
        row = _add(rows, view, initialize)
        socket_file = project_transport.socket_path(location(), row['id'])
        socket_file.unlink(missing_ok=True)
        engine = Path(__file__).resolve().parent
        public_url = hub_url()
        port = urlsplit(public_url).port or 7777
        env = {**os.environ, 'CADDIE_PROJECT': row['root'], 'CONSOLE_HOST': '127.0.0.1',
               'CONSOLE_PORT': str(port), 'CADDIE_HUB_URL': public_url + '/',
               'CADDIE_PROJECTS_FILE': str(location().resolve())}
        log = Path(row['root']) / '.console/var/console.log'
        with log.open('ab') as stream:
            proc = subprocess.Popen([sys.executable, str(engine / 'serve.py'), '--port', str(port),
                                     '--socket', str(socket_file), '--no-open'],
                                    env=env, cwd=engine, stdin=subprocess.DEVNULL, stdout=stream,
                                    stderr=stream, start_new_session=True)
        row.pop('port', None)
        row.update(socket=str(socket_file), hub_url=public_url, pid=proc.pid, starting_until=time.time() + 15)
        return {**row, 'url': project_url(row), 'status': 'starting'}


def _process(pid):
    if not isinstance(pid, int) or pid <= 1:
        return ''
    result = subprocess.run(['ps', '-p', str(pid), '-o', 'stat=', '-o', 'command='],
                            capture_output=True, text=True, timeout=3)
    value = result.stdout.strip()
    return '' if not value or value.split()[0].startswith('Z') else value


def _stop_project(row):
    observed = _observe(row)
    if observed['status'] == 'identity_mismatch':
        raise ValueError('The running console belongs to a different project. Resolve it before removal.')
    if observed['status'] == 'starting':
        raise ValueError('This project is still starting. Wait for it to finish, then remove it.')
    command = _process(row.get('pid'))
    engine = str(Path(__file__).resolve().with_name('serve.py'))
    expected_socket = str(project_transport.socket_path(location(), row['id']))
    matches = bool(command and engine in command and '--socket ' + expected_socket in command)
    if observed['status'] != 'ready':
        if matches:
            raise ValueError('This project is still stopping. Try again after its console exits.')
        return
    if not matches or row.get('socket') != expected_socket:
        raise ValueError('Cannot verify the running project process. Its data has been preserved.')
    try:
        os.kill(row['pid'], signal.SIGTERM)
    except ProcessLookupError:
        return
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        if not _process(row['pid']):
            return
        time.sleep(.1)
    raise ValueError('Project services are still stopping. Its data has been preserved; try again shortly.')


def remove_project(project_id, root, delete_data=False):
    if not isinstance(delete_data, bool):
        raise ValueError('Choose whether to keep or delete .console data.')
    with _registry() as rows:
        row = _find(rows, project_id)
        if row is None:
            raise ValueError('This project is no longer in the saved list. Refresh the list.')
        if not isinstance(root, str) or root != row['root']:
            raise ValueError('Project folder changed. Refresh the list before removing it.')
        folder = Path(row['root'])
        data = folder / '.console'
        if delete_data:
            if folder.resolve() != folder or data.is_symlink():
                raise ValueError('Refusing to delete project data through a symlink. Keep its data instead.')
            if data.exists() and not data.is_dir():
                raise ValueError('.console is not a folder. Keep its data and inspect it manually.')
            if location().resolve().is_relative_to(data.resolve()):
                raise ValueError('The shared project list is inside this folder. Move it before deleting project data.')
        _stop_project(row)
        deleted = False
        if delete_data and data.exists():
            shutil.rmtree(data)
            deleted = True
        rows.remove(row)
        return {'id':project_id,'name':row['name'],'root':row['root'],'removed':True,
                'data_deleted':deleted,'data_kept':not delete_data}


def server_url(root, fallback='http://localhost:7777'):
    if location().exists():
        key = bootstrap.identity(root)['checkout_id']
        with _registry() as rows:
            row = _find(rows, key)
            saved = dict(row) if row else None
        if saved:
            observed = _observe(saved)
            if observed['status'] != 'ready':
                raise ValueError('Open this project from the Caddie project list before using its tools.')
            return observed['url'].rstrip('/')
    return fallback


def ensure_hub(port=None):
    if port:
        os.environ['CADDIE_HUB_URL'] = f'http://localhost:{port}/'
    elif location().exists() and 'CADDIE_HUB_URL' not in os.environ:
        with _registry() as rows:
            previous = next((row.get('hub_url') for row in rows if row.get('hub_url')), None)
        if previous:
            os.environ['CADDIE_HUB_URL'] = previous.rstrip('/') + '/'
    url = hub_url()
    def ready():
        try:
            with urllib.request.urlopen(url + '/api/hub/health', timeout=.5) as response:
                return json.load(response).get('application') == 'caddie'
        except (OSError, ValueError):
            return False
    if ready():
        return
    location().parent.mkdir(parents=True, exist_ok=True)
    with (location().parent / 'hub.log').open('ab') as stream:
        subprocess.Popen([sys.executable, str(Path(__file__).with_name('hub.py')), '--port',
                          str(urlsplit(url).port or 7777), '--no-open'],
                         env=os.environ.copy(), stdin=subprocess.DEVNULL, stdout=stream,
                         stderr=stream, start_new_session=True)
    for _ in range(50):
        if ready():
            return
        time.sleep(.1)
    raise ValueError('Caddie could not start at ' + url + '. Check hub.log beside the project list.')


if __name__ == '__main__':
    import argparse
    import webbrowser
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['url', 'open'])
    parser.add_argument('root')
    parser.add_argument('--no-open', action='store_true')
    parser.add_argument('--port', type=int)
    args = parser.parse_args()
    try:
        if args.command == 'url':
            print(server_url(args.root, os.environ.get('CONSOLE_URL') or 'http://localhost:' + os.environ.get('CONSOLE_PORT', '7777')))
        else:
            ensure_hub(args.port)
            result = open_project(args.root, initialize=True)
            for _ in range(80):
                result = status(result['id'])
                if result['status'] == 'ready': break
                time.sleep(.1)
            else: raise ValueError('Project console did not become ready. Check .console/var/console.log in the project.')
            print(result['url'])
            if not args.no_open: webbrowser.open(result['url'])
    except (OSError, ValueError) as exc:
        parser.exit(1, str(exc) + '\n')
