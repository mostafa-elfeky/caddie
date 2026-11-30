"""Removing scripts from a project's Run page, named by id.

There is no group removal: a group exists only while a script names it, so it
goes with its last script. (Hiding a group is a view preference of the page.)

Only the person in the console removes (the digest proves they saw exactly
what goes). The registry is edited as text, not re-serialised: the removed
entries are cut out together with one adjoining separator each, so every other
byte of scripts.json stays as it was, comment keys and formatting included.
Nothing a script's command names is touched; only its registry entry goes.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
import tempfile

from . import runner
from ..ai import suggestions

ID_LIMIT = 100
_WHITESPACE = ' \t\n\r'
_DECODER = json.JSONDecoder()


def _ids(value):
    """A list of ids, or a comma-separated string of them (a query string)."""
    if isinstance(value, str):
        value = [part.strip() for part in value.split(',') if part.strip()]
    if (not isinstance(value, list) or not value or len(value) > ID_LIMIT
            or any(not isinstance(item, str) or not suggestions._ID.fullmatch(item) for item in value)):
        raise ValueError('Choose between 1 and %d scripts to remove' % ID_LIMIT)
    return list(dict.fromkeys(value))


def _env(script):
    return script.get('env', 'Local')


def _group(script):
    return script.get('group', 'Other')


def select(ids, scripts=None):
    """The registry entries with these exact ids, in registry order."""
    scripts = runner.load_scripts() if scripts is None else scripts
    if ids is None or ids == '' or ids == []:
        raise ValueError('Name the script id(s) to remove')
    wanted = _ids(ids)
    known = {script.get('id') for script in scripts}
    missing = [key for key in wanted if key not in known]
    if missing:
        raise ValueError('Unknown script: %s' % ', '.join(missing))
    return [script for script in scripts if script.get('id') in wanted]


def digest(entries):
    return hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()


def automatic_on(script):
    """On a clock right now, by the same reading the scheduler uses: a service is never automatic."""
    return (script.get('mode') == 'automatic' and script.get('enabled', True) is True
            and not script.get('service'))


def _running(script):
    return runner.live_run_for(script.get('id')) is not None


def preview(ids=None, group=None, env=None):
    if group is not None or env is not None:
        raise ValueError('Scripts are removed by id; a group goes when its last script does')
    entries = select(ids)
    listed = [{'id': script['id'], 'name': script.get('name', script['id']), 'env': _env(script),
               'group': _group(script), 'cmd': script.get('cmd', ''), 'running': _running(script),
               'automatic_on': automatic_on(script)} for script in entries]
    return {'scripts': listed,
            'running': [item['id'] for item in listed if item['running']],
            'schedules_stop': [item['id'] for item in listed if item['automatic_on']],
            'files_kept': True,
            'digest': digest(entries)}


# --- the text-level cut ------------------------------------------------------------

def _skip(text, pos):
    while pos < len(text) and text[pos] in _WHITESPACE:
        pos += 1
    return pos


def _scripts_spans(text):
    """(open bracket, close bracket, [(start, end) of each element]) of the top-level "scripts" array."""
    pos = _skip(text, 0)
    if pos >= len(text) or text[pos] != '{':
        raise ValueError('scripts.json must contain a scripts list')
    pos = _skip(text, pos + 1)
    found = []
    if pos < len(text) and text[pos] == '}':
        pos += 1
    else:
        while True:
            if pos >= len(text) or text[pos] != '"':
                raise ValueError('scripts.json could not be read as JSON')
            key, pos = _DECODER.raw_decode(text, pos)
            pos = _skip(text, pos)
            if pos >= len(text) or text[pos] != ':':
                raise ValueError('scripts.json could not be read as JSON')
            pos = _skip(text, pos + 1)
            start = pos
            _, pos = _DECODER.raw_decode(text, pos)
            if key == 'scripts':
                found.append((start, pos))
            pos = _skip(text, pos)
            if pos < len(text) and text[pos] == ',':
                pos = _skip(text, pos + 1)
                continue
            if pos < len(text) and text[pos] == '}':
                pos += 1
                break
            raise ValueError('scripts.json could not be read as JSON')
    if _skip(text, pos) != len(text):
        raise ValueError('scripts.json could not be read as JSON')
    if len(found) != 1:
        raise ValueError('scripts.json has %s "scripts" key; fix it by hand first'
                         % ('more than one' if found else 'no'))
    start, end = found[0]
    if text[start] != '[':
        raise ValueError('scripts.json must contain a scripts list')
    elements, pos = [], _skip(text, start + 1)
    if text[pos] != ']':
        while True:
            first = pos
            _, pos = _DECODER.raw_decode(text, pos)
            elements.append((first, pos))
            pos = _skip(text, pos)
            if text[pos] == ',':
                pos = _skip(text, pos + 1)
                continue
            break
    if text[pos] != ']' or pos != end - 1:
        raise ValueError('scripts.json could not be read as JSON')
    return start, end - 1, elements


def cut(text, drop):
    """`text` with the scripts-array elements at indexes `drop` removed, each with one adjoining separator."""
    try:
        open_at, close_at, spans = _scripts_spans(text)
    except IndexError:
        raise ValueError('scripts.json could not be read as JSON')
    drop = sorted(set(drop))
    if not drop or drop[0] < 0 or drop[-1] >= len(spans):
        raise ValueError('Nothing to remove')
    if len(drop) == len(spans):
        return text[:open_at + 1] + text[close_at:]
    runs = []
    for index in drop:
        if runs and runs[-1][1] == index - 1:
            runs[-1][1] = index
        else:
            runs.append([index, index])
    cuts = []
    for first, last in runs:
        if last + 1 < len(spans):
            # A kept element follows: take the run up to it, separators after each removed one.
            cuts.append((spans[first][0], spans[last + 1][0]))
        else:
            # The run ends the array: take the separator before it instead.
            cuts.append((spans[first - 1][1], spans[last][1]))
    for start, end in reversed(cuts):
        text = text[:start] + text[end:]
    return text


def _write(path, text):
    """Atomic replace in the same folder, keeping the file's permission bits."""
    mode = stat.S_IMODE(os.stat(path).st_mode)
    fd, name = tempfile.mkstemp(prefix='.console-', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(text.encode('utf-8'))
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(name, mode)
        os.replace(name, str(path))
    finally:
        if os.path.exists(name):
            os.unlink(name)


def remove(args, actor):
    """The reviewed removal: the person only, the digest of exactly what was shown, nothing running."""
    if actor != 'user':
        raise ValueError('Removing a script requires the person in the console')
    wanted = _ids(args.get('ids'))
    path = suggestions._registry_path()
    with suggestions.REGISTRY_LOCK:
        if not path.exists():
            raise ValueError('Unknown script: %s' % ', '.join(wanted))
        with open(path, 'rb') as stream:
            text = stream.read().decode('utf-8')
        try:
            original = json.loads(text)
        except ValueError:
            raise ValueError('scripts.json could not be read as JSON')
        if not isinstance(original, dict) or not isinstance(original.get('scripts'), list):
            raise ValueError('scripts.json must contain a scripts list')
        scripts = original['scripts']
        if any(not isinstance(script, dict) or not script.get('id') for script in scripts):
            raise ValueError('Every script needs an id and a command.')
        entries = select(ids=wanted, scripts=scripts)
        if args.get('digest') != digest(entries):
            raise ValueError('The scripts changed since you reviewed them; review again')
        busy = [script.get('name') or script['id'] for script in entries if _running(script)]
        if busy:
            raise ValueError('Stop %s first' % ', '.join(busy))
        drop = [index for index, script in enumerate(scripts) if script.get('id') in wanted]
        updated = cut(text, drop)
        expected = dict(original)
        expected['scripts'] = [script for index, script in enumerate(scripts) if index not in set(drop)]
        try:
            check = json.loads(updated)
        except ValueError:
            check = None
        if check != expected:
            raise ValueError('scripts.json could not be edited safely; nothing was changed')
        _write(path, updated)
    return {'removed': [script['id'] for script in entries],
            'schedules_stopped': [script['id'] for script in entries if automatic_on(script)]}
