"""Prepare a project's local records and discovery without running its commands."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import caddie

VERSION = 2
STEPS = [('folder', 'Check project folder'), ('data', 'Prepare project data'),
         ('workspace', 'Initialize workspace'), ('qa', 'Build QA catalogue'),
         ('architecture', 'Scan architecture'), ('commands', 'Discover services and checks'),
         ('references', 'Prepare AI references'), ('docs', 'Index documentation'), ('runtime', 'Check local tools'),
         ('save', 'Save project')]


def read(root):
    from . import bootstrap
    path = Path(root) / '.console/var/setup.json'
    if path.is_symlink():
        raise ValueError('Project setup must remain inside the project.')
    try:
        value = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    identity = bootstrap.identity(root)
    if not isinstance(value, dict) or value.get('version') != VERSION or value.get('identity') != identity:
        return None
    return value


def prepare(root, progress=None, refresh=False):
    root = Path(root).resolve()
    existing = read(root)
    if not refresh and existing:
        from ..ai import project_references
        project_references.ensure(root, existing.get('architecture'))
        return existing
    def emit(step, state, detail=''):
        if progress:
            progress(step, state, detail)
    # The subprocess binds every existing subsystem to the destination project.
    # In particular, the hub must never reuse its own imported project globals.
    environment = {**os.environ, 'CADDIE_PROJECT':str(root), 'PYTHONDONTWRITEBYTECODE':'1'}
    with tempfile.TemporaryFile(mode='w+') as errors:
        process = subprocess.Popen(caddie.command('project_setup', root),
            cwd=caddie.HOME, env=environment, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=errors, text=True)
        for line in process.stdout:
            event = json.loads(line)
            emit(event['step'], event['state'], event.get('detail', ''))
        process.stdout.close()
        code = process.wait()
        if code:
            errors.seek(0)
            raise ValueError(errors.read(3000).strip() or 'Project setup could not finish. Try again.')
    result = read(root)
    if result is None:
        raise ValueError('Project setup did not produce a valid result.')
    return result


def _run(root):
    from . import bootstrap
    from ..work import workspace
    from ..qa import build
    from ..ai import advisor
    from ..run import runner
    from ..reference import docs
    report = {'version':VERSION, 'identity':bootstrap.identity(root), 'completed_at':time.time(), 'steps':[]}
    def step(key, work, describe):
        print(json.dumps({'step':key,'state':'running'}), flush=True)
        value = work()
        detail = describe(value)
        report['steps'].append({'id':key,'state':'done','detail':detail})
        print(json.dumps({'step':key,'state':'done','detail':detail}), flush=True)
        return value
    def workspace_ready():
        with workspace.database():
            pass
    step('workspace',workspace_ready,lambda _: 'Project identity and local database ready')
    step('qa',build.build,lambda value: str(value['count'])+' QA cases indexed')
    architecture = step('architecture',advisor.inspect_stack,
        lambda value: str(value['inspected_code_files'])+' source files inspected; '+str(len(value['findings']))+' declarations found')
    report['architecture'] = {key:architecture[key] for key in ['findings','source_groups','inspected_code_files','scan_limits']}
    def commands():
        return {'configured':len(runner.load_scripts()), 'suggested':architecture['recipes']}
    report['commands'] = step('commands',commands,
        lambda value: str(value['configured'])+' configured commands; '+str(len(value['suggested']))+' suggestions to review')
    from ..ai import project_references
    report['references'] = step('references',lambda:project_references.ensure(root, architecture),
        lambda value: str(len(value['files']))+' AI reference files ready'+('; '+ '; '.join(value['skipped']) if value['skipped'] else ''))
    documentation = step('docs',docs.catalogue,lambda value: str(value['count'])+' documents indexed')
    report['docs'] = {key:documentation[key] for key in ['root','exists','count','capped']}
    report['tools'] = step('runtime',lambda:bootstrap.inspect(root)['prerequisites'],
        lambda value: str(sum(item['available'] for item in value))+' local tools available')
    destination = Path(root)/'.console/var/setup.json'
    if destination.is_symlink():
        raise ValueError('Project setup must remain inside the project.')
    report['completed_at'] = time.time()
    bootstrap.write_json(destination, report)


if __name__ == '__main__':
    try:
        _run(Path(sys.argv[1]).resolve())
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
