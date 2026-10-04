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

from . import bootstrap
from . import project
from . import runner
from . import workspace as w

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
    path = Path(project.SCRIPTS_FILE)
    if path.is_symlink() or not path.resolve().is_relative_to(Path(project.ROOT).resolve()):
        raise ValueError('Registry path leaves project')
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
