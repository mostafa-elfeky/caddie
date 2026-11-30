"""Caddie's TesterArmy e2e step executor, kept in each project at `.console/e2e/caddie-executor.mjs`.

The executor (source: `e2e_executor.mjs` beside this file) runs e2e agent steps on the
Raqeeb agent's own CLI and sign-in instead of an API key. A project's `e2e.config.ts`
imports the managed copy, which Caddie writes only in projects with an e2e config or on
request (workspace action e2e.executor). Like TEAM.md's marked section, the copy is Caddie's: its
first line records the SHA-256 of the rest, so Caddie refreshes an unedited copy and
leaves an edited one alone (state 'edited') instead of overwriting it silently.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import re

PATH = '.console/e2e/caddie-executor.mjs'
SOURCE = Path(__file__).with_name('e2e_executor.mjs')
_HEADER = re.compile(r'// Caddie-managed e2e executor; sha256 ([0-9a-f]{64})\. ')
NOTE = 'Caddie refreshes this file while it is unedited; once edited, Caddie leaves it alone (delete it to get the current copy back).'


def _digest(body):
    return hashlib.sha256(body.encode('utf-8')).hexdigest()


def render():
    """The managed file: one header line, then the executor source."""
    body = SOURCE.read_text(encoding='utf-8')
    return '// Caddie-managed e2e executor; sha256 '+_digest(body)+'. '+NOTE+'\n'+body


def state_of(content):
    """'current' when it is Caddie's latest copy, 'stale' for an unedited older copy, 'edited' otherwise."""
    if content == render(): return 'current'
    header, _, body = content.partition('\n')
    found = _HEADER.match(header)
    return 'stale' if found and found.group(1) == _digest(body) else 'edited'


def sync(root, requested=False):
    """Write the executor when it is missing, refresh Caddie's unedited copy, keep an edited one.
    Only a project with an e2e config (root or one folder down, the detector's rule) gets it,
    unless `requested` (Raqeeb's e2e.executor action while it sets e2e up). Never deletes a copy.
    Returns {'path', 'state'}: created, updated, current, edited, not_needed, or error with a reason."""
    from ..ai.project_references import _safe, _write, _WRITE_LOCK
    root = Path(root).resolve()
    if not requested:
        from . import e2e_scope
        if not e2e_scope.config_dirs(root): return {'path':PATH, 'state':'not_needed'}
    try:
        with _WRITE_LOCK:
            path = _safe(root, PATH)
            if path.exists() and not path.is_file():
                return {'path':PATH, 'state':'error', 'error':PATH+' is not a regular file; left unchanged'}
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                _write(path, render())
                return {'path':PATH, 'state':'created'}
            with path.open(encoding='utf-8', errors='replace', newline='') as stream: content = stream.read()
            state = state_of(content)
            if state == 'stale':
                _write(path, render())
                return {'path':PATH, 'state':'updated'}
            return {'path':PATH, 'state':state}
    except (OSError, ValueError) as error:
        return {'path':PATH, 'state':'error', 'error':str(error) or type(error).__name__}


def environment(client, model):
    """CADDIE_E2E_CLIENT / CADDIE_E2E_MODEL for a launched session, or {} for an unsupported client."""
    if client not in ('claude', 'codex'): return {}
    env = {'CADDIE_E2E_CLIENT':client}
    if model: env['CADDIE_E2E_MODEL'] = str(model).replace('\n', ' ').replace('\r', ' ').strip()[:200]
    return env
