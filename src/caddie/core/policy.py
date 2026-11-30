"""One identity/digest-bound approval policy for registered console execution."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import secrets
import time

from . import project
from ..work import workspace as w


def token(kind):
    if kind not in {'browser', 'mcp'}:
        raise ValueError('Unknown credential scope')
    directory = Path(project.DATA) / 'var'
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f'{kind}-token'
    if path.is_symlink() or not path.resolve().is_relative_to(Path(project.ROOT).resolve()):
        raise ValueError('Credential path leaves this project')
    try:
        with path.open('x') as stream:
            __import__('os').chmod(path, 0o600)
            stream.write(secrets.token_urlsafe(32))
    except FileExistsError:
        pass
    return path.read_text().strip()


def describe(script, options=None):
    root = Path(project.ROOT).resolve()
    cwd = (root / script.get('cwd', '.')).resolve()
    if not cwd.is_relative_to(root):
        raise ValueError('Registered action working directory leaves this checkout')
    data = {'identity': w.identity(), 'script': script, 'resolved_cwd': str(cwd), 'options': options or {}}
    return {'identity': w.identity(), 'script_id': script['id'], 'name': script.get('name',script['id']),
            'command': script['cmd'], 'cwd': script.get('cwd','.'), 'options': options or {},
            'environment': script.get('env','Local'), 'purpose': script.get('purpose') or script.get('note') or 'Registered project action',
            'side_effects': script.get('side_effects') or 'Runs the project-declared command with your local user permissions.',
            'requires_approval': bool(script.get('confirm') or script.get('env','Local').lower() != 'local' or script.get('permission') == 'approval'),
            'digest': hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()}


def approve(script, options, digest, actor):
    if actor != 'user':
        raise ValueError('An assistant cannot approve its own action')
    view = describe(script, options)
    if digest != view['digest']:
        raise ValueError('Action changed since review; refresh the approval preview')
    approval = secrets.token_urlsafe(32)
    with w.database() as conn:
        w.put(conn,'approval',hashlib.sha256(approval.encode()).hexdigest(),
              {'digest':digest,'expires_at':time.time()+300,'used':False})
    return {'approval':approval,'expires_at':time.time()+300,'review':view}


def authorize(script, options=None, approval=None, consume=True):
    view = describe(script, options)
    if not view['requires_approval']:
        return view
    if not approval:
        raise ValueError('This action requires user approval of its exact command, project, and options')
    with w.database() as conn:
        key=hashlib.sha256(approval.encode()).hexdigest()
        record=w.get(conn,'approval',key)
        if not record or record['used'] or record['expires_at'] < time.time() or record['digest'] != view['digest']:
            raise ValueError('Approval is expired, already used, or does not match this action')
        if consume:
            w.put(conn,'approval',key,{**record,'used':True})
    return view
