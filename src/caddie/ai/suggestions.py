"""Run page suggestions: detected project recipes and a short curated set.

Nothing here executes a suggestion. Adding one goes through the reviewed
import (user only, digest of exactly what was shown); dismissing one hides it
for this project only, in the project's workspace database.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from pathlib import Path

from ..projects import bootstrap
from ..core import project
from ..run import runner
from ..work import workspace as w

DISMISSAL_KIND = 'suggestion_dismissal'
SELECTION_LIMIT = 30
_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,159}')
# One import at a time per process, so two quick Adds cannot drop each other's entry.
REGISTRY_LOCK = threading.Lock()


def digest(recipes, curated=()):
    """Digest of the reviewed proposal. With nothing curated it equals the original recipes-only digest."""
    return hashlib.sha256(json.dumps(list(recipes) + list(curated), sort_keys=True).encode()).hexdigest()


def proposal(root=None):
    """(inspection, curated recipes, digest). Curated ids never shadow a detected recipe."""
    root = Path(root or project.ROOT)
    inspected = bootstrap.inspect(root)
    detected = {recipe['id'] for recipe in inspected['recipes']}
    curated = [recipe for recipe in bootstrap.curated(root) if recipe['id'] not in detected]
    return inspected, curated, digest(inspected['recipes'], curated)


def _cwd(value):
    return os.path.normpath(value or '.')


def registered(recipe, scripts):
    """Already in the registry: the same id, or the same command in the same folder."""
    command = (recipe.get('cmd') or '').strip()
    return any(script.get('id') == recipe['id']
               or ((script.get('cmd') or '').strip() == command and _cwd(script.get('cwd')) == _cwd(recipe.get('cwd')))
               for script in scripts)


def _dismissed():
    with w.database() as conn:
        return {record.get('recipe_id') or record['id']: record for record in w.rows(conn, DISMISSAL_KIND)}


def view(root=None):
    """What the Run page's panel shows: suggestions not yet registered, split by dismissal."""
    inspected, curated, value = proposal(root)
    registry_error = ''
    try:
        scripts = runner.load_scripts()
    except (OSError, ValueError) as error:
        scripts, registry_error = [], str(error)
    dismissed = _dismissed()
    items, hidden = [], []
    for origin, recipes in (('project', inspected['recipes']), ('curated', curated)):
        for recipe in recipes:
            if registered(recipe, scripts):
                continue
            entry = {**recipe, 'origin': origin, 'why': recipe.get('purpose') or recipe.get('note') or ''}
            if recipe['id'] in dismissed:
                hidden.append({**entry, 'dismissed_at': dismissed[recipe['id']].get('dismissed_at')})
            else:
                items.append(entry)
    return {'digest': value, 'items': items, 'dismissed': hidden, 'registry_error': registry_error,
            'note': 'Suggestions are read from project files and never run until you add them. Review a command before running it.'}


def _selection(args):
    chosen = args.get('recipe_ids')
    if (not isinstance(chosen, list) or not chosen or len(chosen) > SELECTION_LIMIT
            or any(not isinstance(item, str) or not _ID.fullmatch(item) for item in chosen)):
        raise ValueError('Choose between 1 and %d suggestions' % SELECTION_LIMIT)
    return list(dict.fromkeys(chosen))


def _registry_path():
    """The project's scripts.json, refused when it is a symlink or resolves outside the project."""
    path = Path(project.SCRIPTS_FILE)
    if path.is_symlink() or not path.resolve().is_relative_to(Path(project.ROOT).resolve()):
        raise ValueError('Registry path leaves project')
    return path


def import_recipes(args, actor):
    """The reviewed import: user only, the digest must match, only proposed ids, never a duplicate."""
    if actor != 'user':
        raise ValueError('Recipe import requires user review')
    # Inspection reads project files and can take a while on a large project, so
    # it happens before the lock; the lock only covers reading and writing the registry.
    inspected, curated, value = proposal()
    if args.get('digest') != value:
        raise ValueError('Setup proposal changed; inspect and review it again')
    candidates = inspected['recipes'] + curated
    chosen = args.get('recipe_ids', [])
    if (not isinstance(chosen, list) or len(chosen) > SELECTION_LIMIT
            or any(key not in {recipe['id'] for recipe in candidates} for key in chosen)):
        raise ValueError('Unknown recipe selected')
    path = _registry_path()
    with REGISTRY_LOCK:
        existing = runner.load_scripts()
        added = []
        for recipe in candidates:
            if recipe['id'] in chosen and not registered(recipe, existing + added):
                added.append(recipe)
        raw = json.loads(path.read_text()) if path.exists() else {'scripts': []}
        if isinstance(raw, list):
            raw += added
        else:
            raw['scripts'] = existing + added
        bootstrap.write_json(path, raw)
    return {'added': [recipe['id'] for recipe in added], 'requires_execution_review': True}


def dismiss(args, actor):
    """Hide suggestions for this project. Stored in this project's workspace database only."""
    if actor != 'user':
        raise ValueError('Dismissing a suggestion requires a user action')
    chosen = _selection(args)
    inspected, curated, _ = proposal()
    known = {recipe['id']: recipe for recipe in inspected['recipes'] + curated}
    if any(key not in known for key in chosen):
        raise ValueError('Unknown suggestion')
    with w.database() as conn:
        for key in chosen:
            w.put(conn, DISMISSAL_KIND, key, {'recipe_id': key, 'name': known[key].get('name', key),
                                              'cmd': known[key].get('cmd', ''), 'dismissed_at': time.time()})
    return {'dismissed': chosen}


def restore(args, actor):
    """Show dismissed suggestions again."""
    if actor != 'user':
        raise ValueError('Restoring a suggestion requires a user action')
    chosen = _selection(args)
    with w.database() as conn:
        removed = [key for key in chosen if w.get(conn, DISMISSAL_KIND, key)]
        conn.executemany('DELETE FROM records WHERE kind=? AND id=?', [(DISMISSAL_KIND, key) for key in removed])
    return {'restored': removed}


# One command a person typed or said, registered on the Run page. Registered only:
# it runs, like every other action, after the Run page shows it and the person
# approves it (confirm is always true).
SCRIPT_NAME_LIMIT = 80
SCRIPT_CMD_LIMIT = 2000
SCRIPT_NOTE_LIMIT = 500


def _plain(value, label, limit, required=False):
    if value is None:
        value = ''
    if not isinstance(value, str):
        raise ValueError('%s must be text' % label)
    value = value.strip()
    if required and not value:
        raise ValueError('A script needs a %s' % label.lower())
    if len(value) > limit:
        raise ValueError('%s must be at most %d characters' % (label, limit))
    if any(ord(char) < 32 and char != '\t' for char in value):
        raise ValueError('%s must be one line of plain text' % label)
    return value


def _script_cwd(value):
    """A folder inside the project, written relative to its root ('.' for the root)."""
    text = _plain(value, 'Folder', 300) or '.'
    candidate = Path(text)
    root = Path(project.ROOT).resolve()
    if candidate.is_absolute() or '\\' in text or '..' in candidate.parts:
        raise ValueError('The folder must be a relative path inside this project')
    folder = (root / candidate).resolve()
    if not folder.is_relative_to(root):
        raise ValueError('The folder must be a relative path inside this project')
    if not folder.is_dir():
        raise ValueError('There is no folder named %s in this project' % text)
    return os.path.normpath(text)


def add_script(args, actor):
    """Register one command on the Run page: user only, never a duplicate, never run here."""
    if actor != 'user':
        raise ValueError('Adding a script requires a user action')
    name = _plain(args.get('name'), 'Name', SCRIPT_NAME_LIMIT, required=True)
    command = _plain(args.get('cmd'), 'Command', SCRIPT_CMD_LIMIT, required=True)
    cwd = _script_cwd(args.get('cwd'))
    side_effects = _plain(args.get('side_effects'), 'Side effects', SCRIPT_NOTE_LIMIT)
    path = _registry_path()
    base = re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')[:60] or 'script'
    with REGISTRY_LOCK:
        existing = runner.load_scripts()
        # The same command in the same folder is the same script, whatever its name.
        same = next((script for script in existing
                     if registered({'id': None, 'cmd': command, 'cwd': cwd}, [script])), None)
        if same:
            raise ValueError('This command is already on the Run page as %s' % (same.get('name') or same['id']))
        taken = {script.get('id') for script in existing}
        key, number = base, 1
        while key in taken:
            number += 1
            key = '%s-%d' % (base, number)
        entry = {'id': key, 'name': name, 'cmd': command, 'cwd': cwd, 'env': 'Local',
                 'group': 'Captured', 'service': False, 'role': 'operation', 'confirm': True,
                 'source': 'capture',
                 'side_effects': side_effects or 'Not described. Review the command before running it.'}
        raw = json.loads(path.read_text()) if path.exists() else {'scripts': []}
        raw['scripts'] = existing + [entry]
        bootstrap.write_json(path, raw)
    return {'added': entry, 'requires_execution_review': True}
