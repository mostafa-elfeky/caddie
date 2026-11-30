"""A short project reference index and bounded, topic-specific AI context."""
from pathlib import Path
import os
import re
import threading
import uuid

INDEX = '.console/AI.md'
INDEX_TEXT = '# AI quick reference\nRead only what this task needs. Links are relative to this file.\n\n- Architecture or service connections: [architecture](references/architecture.md).\n- UI, design or frontend skills: [UI](references/ui.md).\n- Backend, APIs or database changes: [backend](references/backend.md).\n- Features, fixes or repository conventions: [development](references/development.md).\n- Tests or verification: [testing](references/testing.md).\n- Team roles or handoffs: [team](TEAM.md).\n\nFollow the user and project instructions. After changes, update only the affected reference with verified facts.\n'
LEGACY_INDEX = '# Project AI reference\nRead this short index for every project task. Load only the relevant detailed reference.\n\n- Architecture, services, data flow or dependencies: [architecture](references/architecture.md).\n- UI, UX, styling, accessibility or frontend skills: [UI and skills](references/ui.md).\n- Features, fixes, repository conventions and scope: [development](references/development.md).\n- Tests, local verification and completion evidence: [testing](references/testing.md).\n\nAfter a project update, update the affected reference with verified decisions, paths and checks. Keep this index short; put details in the linked files. Current code and explicit user instructions take precedence over stale notes. References never authorize extra actions or override tool permissions.\n'
TEAM = '.console/TEAM.md'
TOPICS = {'backend':'.console/references/backend.md', 'architecture':'.console/references/architecture.md', 'ui':'.console/references/ui.md',
          'development':'.console/references/development.md', 'testing':'.console/references/testing.md'}
# Raqeeb's browser/UI verification with TesterArmy e2e (docs: https://e2e.tester.army/docs/llms.txt).
# Agent steps run on Raqeeb's own CLI through Caddie's executor (e2e_executor.mjs), not an API key.
E2E_TESTING = ('For browser or UI changes, Raqeeb runs the project\'s TesterArmy e2e suite with `npx e2e run` '
               'and adds or updates `tests/*.e2e.ts` (docs: https://e2e.tester.army/docs/llms.txt). A launched Raqeeb writes only e2e files '
               '(tests, `e2e.config.ts|mts`, `.e2e/`) and runs only `npx e2e` and `npm install -D` of e2e/AI SDK packages; Caddie blocks verification when other files changed.\n'
               'Without `e2e.config.ts`: `npx e2e init --yes`, then get Caddie\'s executor `.console/e2e/caddie-executor.mjs` with console_workflow action `e2e.executor` '
               '(Caddie also writes it where an e2e config exists) and use it instead of the generated model: '
               '`import { caddieExecutor } from \'./.console/e2e/caddie-executor.mjs\'`, `agents: { default: { executor: caddieExecutor() } }`, `timeout: 300_000`. '
               'Agent steps then run on Raqeeb\'s own CLI and sign-in, no API key: `CADDIE_E2E_CLIENT` (claude or codex) and `CADDIE_E2E_MODEL`; '
               'Caddie sets both when it launches Raqeeb; a native session sets them itself. `agent.waitFor`/`agent.extract` also need `npm install -D ai`. '
               'Optional instead: an API model (`@ai-sdk/anthropic`), key from the environment; never write a key to a file.\n'
               'Evidence: the command, pass/fail counts and `.e2e/report.json`. '
               'Node.js below 24.8 (22.22.3 on 22) or a missing or signed-out CLI (`MODEL_UNAVAILABLE`) '
               'is an unavailable prerequisite, not a product failure; scripted steps still run.')
E2E_TEAM = (' For browser or UI changes, run and extend the TesterArmy e2e suite (`npx e2e run`; set up with `npx e2e init --yes` and Caddie\'s executor `.console/e2e/caddie-executor.mjs`, '
            'from console_workflow action `e2e.executor`; see the testing reference). Write only e2e files; Caddie blocks verification when other files changed. '
            'Agent steps run on your own CLI and sign-in, no API key (`CADDIE_E2E_CLIENT`, `CADDIE_E2E_MODEL`). '
            'Report the command, pass/fail counts and `.e2e/report.json`; Node.js below 24.8 or a missing or signed-out CLI '
            'is an unavailable prerequisite, and scripted steps still run.')
BEGIN = '<!-- caddie-project-references -->'
END = '<!-- /caddie-project-references -->'
# Every read-modify-write of TEAM.md, AGENTS.md/CLAUDE.md and the index holds this
# lock; Home reads the team from several request threads at once.
_WRITE_LOCK = threading.RLock()


def _write(path, text):
    """Replace a file in one step: write a sibling temp file, then os.replace, so a
    reader or a crash never sees a truncated file. Keeps the existing file's mode."""
    path = Path(path)
    temp = path.with_name('.'+path.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        with temp.open('x',encoding='utf-8',newline='') as stream: stream.write(text)
        if path.exists(): os.chmod(temp, path.stat().st_mode & 0o7777)
        os.replace(temp, path)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise


def _safe(root, relative):
    path = root / relative
    if any(part.is_symlink() for part in [path, *path.parents] if part != root and part.is_relative_to(root)):
        raise ValueError('Project reference must not be a symlink: ' + relative)
    if not path.resolve().is_relative_to(root):
        raise ValueError('Project reference must stay inside its folder: ' + relative)
    return path


def ensure(root, architecture=None):
    root = Path(root).resolve()
    observed = architecture or {}
    existing_docs = [name for name in ['README.md','PRODUCT.md','DESIGN.md','DEPLOYMENT.md'] if (root/name).is_file()]
    docs = '\n'.join('- ['+name+'](../../'+name+')' for name in existing_docs) or '- No root documentation was found during setup; inspect the current repository.'
    source = '\n'.join('- '+group['name']+': '+str(group['count'])+' source files; examples: '+', '.join('`'+name+'`' for name in group['files']) for group in observed.get('source_groups',[])) or '- No application source was detected during setup. Inspect current files before deciding.'
    skills = []
    for base in [root/'.agents/skills',root/'.claude/skills',Path.home()/'.agents/skills',Path.home()/'.codex/skills']:
        for file in sorted(base.glob('*/SKILL.md'))[:100]:
            if any(word in file.parent.name.lower() for word in ['impeccable','design','react','flutter','frontend','accessibility']):
                target = str(file.resolve())
                if target not in [item[1] for item in skills]:
                    skills.append((file.parent.name,target))
    skill_links = '\n'.join('- ['+name+']('+path.replace(' ', '%20')+')' for name,path in skills[:12]) or '- No matching installed UI skill was found during setup. Check the project skill directories before choosing one.'
    templates = {
        INDEX: INDEX_TEXT,
        TOPICS['architecture']: """# Architecture updates
Read the project instructions and canonical documents before changing components or dependencies.

## Project documents
"""+docs+"""

## Setup source inventory
This is a setup snapshot, not a service graph or proof of runtime behavior. Validate it against current code.
"""+source+"""

## Where Caddie keeps the evidence
- `.console/config.json`: project settings and any explicitly declared service topology.
- `.console/scripts/scripts.json`: configured commands and their working directories.
- `.console/var/setup.json`: architecture scan, discovered commands and setup results.
- The Architecture section: current inspection and any separately requested AI review.

## Before and after an architecture change
Trace real entry points, callers, storage boundaries and external services. Describe the change, affected contracts, migration needs and tradeoffs. Use only evidence from this project; do not assume another project's framework or service layout. Do not invent connections that have not been verified.
After implementation, record the resulting components, data flow, affected paths and verification here. Update declared topology only when the actual relationships are known. Preserve project records and obtain any required deployment authorization.

## Maintained project decisions
Record confirmed decisions here as the project changes.
""",
        TOPICS['ui']: """# UI updates and skills
Preserve the project's established interface unless the user requests a redesign. Inspect the real components and the running screen before choosing changes.

## Design references
"""+docs+"""

## Installed skill references
Read the relevant SKILL.md before applying its guidance. These are local setup discoveries, not a claim that every skill applies. Recheck availability if the machine changes.
"""+skill_links+"""

## UI implementation and verification
Follow the existing component, styling, icon and translation conventions. Cover loading, success, empty and error states; keyboard focus, accessible names, outside-click and Escape behavior where appropriate. Respect reduced motion. Keep project identity in navigation and requests.
Verify the affected interaction in the running app. After an update, record the components changed, applicable skill paths, design decisions and observed checks here. Do not claim visual approval on the user's behalf.
""",
        TOPICS['backend']: """# Backend updates
Read the project's backend instructions and canonical API or data documentation.

- Trace the actual endpoint, caller, validation, persistence and response contract before editing.
- Follow the existing architecture, authentication, error handling and migration conventions.
- Add a new migration when required; preserve project data and unrelated work.
- Verify the changed behavior with focused checks, including relevant error paths. Restart changed local services when required.
- After a change, record affected endpoints, data contracts, migrations and observed checks here. Update the architecture reference if service relationships changed.

## Project documents
"""+docs+"""

## Maintained backend decisions
Record verified project-specific paths and contracts here.
""",
        TOPICS['development']: """# Project updates
Read root AGENTS.md and CLAUDE.md when present. Their existing project-specific rules remain in force.

## Project documents
"""+docs+"""

## Working rules
Find the real implementation and callers before changing code. Keep the requested scope, naming and conventions. Preserve unrelated work and project data. Project-specific tool records belong in `.console/`; other registered projects must remain isolated.
Use `.console/scripts/scripts.json` for declared commands and working directories. Discovery in `.console/var/setup.json` is a list of suggestions, not permission to install dependencies, execute commands or deploy. Review a command and its side effects before running it.
After each update, maintain the relevant reference with changed behavior, key file paths, decisions and remaining gaps. Keep these notes factual and concise; do not duplicate full logs or secret values.
""",
        TOPICS['testing']: """# Verification and completion
Choose checks that demonstrate the behavior changed, including meaningful failure cases. Use the project's declared commands and current toolchain, not another project's assumptions.

## Project records
- `.console/scripts/scripts.json`: available checks and services.
- `.console/qa/lanes/`: authored QA scenarios, when present.
- `.console/qa/runs/`: recorded QA results.
- `.console/var/runs/`: command results and logs.
- `.console/board/`: task records.

## Evidence to keep
Run the affected local behavior end to end. Restart changed services when required by the project. Confirm project isolation, data preservation, errors and recovery when those are affected. Report actual test counts, failed checks and HTTP or UI observations, not unsupported claims. Distinguish unavailable prerequisites from product failures.
Update this reference when the verification workflow changes. Store concise command examples and results here; keep full logs in the run records. Do not commit, publish or deploy unless the user's instructions authorize it.

## Browser end-to-end checks
"""+E2E_TESTING+"""
""",
    }
    created, pointers, skipped = [], [], []
    # Validate all owned destinations before writing; preserve authored content.
    destinations = {name:_safe(root,name) for name in templates}
    for name,path in destinations.items():
        if path.exists() and not path.is_file():
            raise ValueError('Reference path is not a file: '+name)
    # Same lock and one-step replacement as every other reference write.
    with _WRITE_LOCK:
        for name,path in destinations.items():
            if not path.exists():
                path.parent.mkdir(parents=True,exist_ok=True)
                _write(path,templates[name])
                created.append(name)
        index_path=destinations[INDEX]
        current=index_path.read_text()
        legacy_team='- Team roles, model/effort and workflow checkpoints: [team](TEAM.md).'
        if current.strip() in (LEGACY_INDEX.strip(), LEGACY_INDEX.strip()+'\n\n'+legacy_team):
            _write(index_path,INDEX_TEXT)
        elif '(references/backend.md)' not in current:
            _write(index_path,current.rstrip()+'\n\n- Backend, APIs or database changes: [backend](references/backend.md).\n')
        instructions=sync_team(root)
    pointers.extend(instructions['updated'])
    skipped.extend(instructions['skipped'])
    return {'index':INDEX,'files':[INDEX,*TOPICS.values()],'created':created,'instruction_files':pointers,'skipped':skipped}


def sync_instructions(root):
    """Maintain only Caddie's marked startup block; never replace user rules."""
    with _WRITE_LOCK: return _sync_instructions(Path(root).resolve())


def _sync_instructions(root):
    block=BEGIN+"""
Read `.console/AI.md` before project work; load only relevant references.
Direct user conversations start as Qaid: write the brief/card and coordinate the team. Delegated sessions keep their explicitly assigned role.
For implementation, read `.console/TEAM.md` and delegate to the configured Sanad, then a separate Raqeeb for verification; use Katib when documented contracts change. Respect saved provider/model/effort and report unavailable settings instead of silently substituting.
Follow user instructions and project rules. Maintain only the affected references.
"""+END
    updated,skipped=[],[]
    for name in ('AGENTS.md','CLAUDE.md'):
        path=root/name
        if path.is_symlink() or (path.exists() and not path.is_file()):
            skipped.append(name+' is not a regular file; existing instructions preserved')
            continue
        content=''
        if path.exists():
            with path.open(encoding='utf-8',newline='') as stream: content=stream.read()
        if BEGIN in content or END in content:
            if content.count(BEGIN)!=1 or content.count(END)!=1 or content.index(END)<content.index(BEGIN):
                skipped.append(name+' has malformed Caddie markers; existing instructions preserved')
                continue
            result=content[:content.index(BEGIN)]+block+content[content.index(END)+len(END):]
        else:
            result=content+('\n\n' if content else '')+block+'\n'
        if result!=content:
            _write(path,result)
            updated.append(name)
    return {'updated':updated,'skipped':skipped}


def _read(root,relative,limit):
    path = _safe(root,relative)
    if not path.is_file():return ''
    with path.open(encoding='utf-8',errors='replace') as stream:value=stream.read(limit+1)
    return value if len(value)<=limit else value[:max(0,limit-25)]+'\n[Excerpt shortened]\n'


def context(root, prompt='', limit=1200):
    """Include only the short routing index; details are read on demand."""
    root=Path(root).resolve()
    header='\n\n--- .console/AI.md (read linked details only as needed) ---\n'
    if limit <= len(header): return ''
    index=_read(root,INDEX,min(1100,limit-len(header)))
    return header+index if index else ''


def augment(prompt, root=None):
    if root is None:
        from ..core import project
        root=project.ROOT
    extra=context(root,prompt,limit=1200)
    if len(prompt)+len(extra)>24000:
        raise ValueError('Shorten the prompt to leave room for the project AI reference.')
    return prompt+extra


TEAM_START, TEAM_END = '<!-- caddie-team -->', '<!-- /caddie-team -->'
_TEAM_REVISION = re.compile(r'Generated from the saved team \(revision (\d+)\)')
_TEAM_MARKER = re.compile(re.escape(TEAM_START)+'|'+re.escape(TEAM_END))


def _team_span(content):
    """Where Caddie's team section sits: (begin, end, valid), or None when there is no marker.
    Valid means exactly one start marker followed by exactly one end marker. When the markers are
    reversed, duplicated or unpaired, Caddie owns everything from the first marker to the last one;
    text before and after that span is authored and stays."""
    markers = list(_TEAM_MARKER.finditer(content))
    if not markers: return None
    valid = content.count(TEAM_START) == 1 and content.count(TEAM_END) == 1 and content.index(TEAM_START) < content.index(TEAM_END)
    return markers[0].start(), markers[-1].end(), valid


MALFORMED = ('TEAM.md has duplicated, reversed or unpaired Caddie team markers. Retry repairs the team section '
             'and replaces everything between the first and the last marker.')


def _saved_team(root):
    """The team record from the project's own workspace database, or the defaults."""
    import json, sqlite3
    from .team import DEFAULT_ROLES
    saved = {'roles':DEFAULT_ROLES,'revision':0}
    db = _safe(root,'.console/var/workspace.sqlite3')
    if db.is_file():
        with sqlite3.connect('file:'+str(db)+'?mode=ro',uri=True) as conn:
            exists = conn.execute("SELECT name FROM sqlite_master WHERE name='records'").fetchone()
            row = conn.execute("SELECT data FROM records WHERE kind='team' AND id='project'").fetchone() if exists else None
            if row: saved = json.loads(row[0])
    return saved


def _team_block(saved):
    start, end = TEAM_START, TEAM_END
    lines = [start, '# Team workflow', 'Generated from the saved team (revision '+str(saved['revision'])+'). Edit roles in Caddie Home.',
             '', 'Start with Qaid. Read `.console/AI.md` and the relevant topic references before work.',
             'In a direct Codex or Claude conversation, Qaid coordinates the configured team using available delegation tools. Delegated sessions keep their assigned roles.',
             'Read this file again before a handoff to pick up saved team changes. Use the specified provider, model and effort when supported; report unavailable settings without silently substituting.',
             'Create or select a task card. Native delegation can happen in the current conversation; Caddie-managed sessions can also launch from Settings → Your assistant → Team sessions.', '']
    limit = saved.get('max_parallel', 2)
    enabled = lambda role_id: next((role.get('enabled', True) for role in saved['roles'] if role['id'] == role_id), True)
    lines.append('Parallel limit: at most '+str(limit)+' team '+('session runs' if limit == 1 else 'sessions run')+' at the same time. '
                 'In a native conversation, run at most '+str(limit)+' delegated '+('session' if limit == 1 else 'sessions')+' at once; '
                 'Caddie-managed launches count every running team session and refuse more.')
    if not all(role.get('enabled', True) for role in saved['roles']):
        lines.append('Roles marked off are switched off in Caddie: do not delegate to them, and Caddie will not launch them.')
    lines.append('')
    for role in saved['roles']:
        clean = lambda value: str(value).replace('\n',' ').replace('\r',' ')
        if not role.get('enabled', True):
            lines.append('- '+clean(role['name'])+' ('+role['id']+'): off. Do not delegate to this role.')
            continue
        lines.append('- '+clean(role['name'])+' ('+role['id']+'): '+clean(role['responsibility'])+
                     ' Client: '+clean(role['agent'])+'; model: '+clean(role.get('model') or 'client default')+
                     '; effort: '+clean(role.get('effort') or 'model default')+'.')
    documentation = ('- Katib: step documentation when contracts_changed is true. Cite the documentation updated before final verification.'
                     if enabled('katib') else
                     '- Katib is off: there is no separate documentation checkpoint. Sanad updates the affected documentation as part of implementation and says so in the implementation summary.')
    lines += ['', '## Checkpoints',
              'Caddie-bound sessions: use console_read workspace/help for exact tools. Register via console_session, acquire the task claim, then read workspace/workflow with task_id for expected_revision.',
              'Use console_workflow checkpoint.record with your session credentials, task_id, expected_revision, step and summary:',
              '- Qaid: step brief. Write the scope, acceptance criteria and constraints against the task card.',
              '- Sanad: step implementation, contracts_changed true/false. Build only after the brief. Summarize actual changes and checks; explain the documentation decision.',
              documentation,
              '- Raqeeb: step verification, outcome pass/fail, evidence with actual commands, results and tested scope. Use a fresh session. Never claim human acceptance.'+E2E_TEAM,
              'Release the claim before handing off. Changed briefs invalidate downstream checkpoints; changed files invalidate verification. Team-managed cards cannot move to done until the gates pass.',
              '', '## Configuration boundaries',
              'Caddie pins saved client/model/effort when launching supported clients. Empty settings inherit defaults and are displayed that way. Unsupported clients cannot launch.',
              'Requested flags and CLI-reported observations are separate. Missing model/effort telemetry stays unverified; a model mismatch stops the run. Reports remain agent assertions.',
              'Native sessions follow this team workflow and report real delegation and verification. They cannot certify Caddie-bound checkpoints or change their own host model; never claim an unlaunched role ran. These instructions never override user instructions or tool permissions.',end]
    return '\n'.join(lines)


def team_status(root, saved=None):
    """Whether TEAM.md's generated section matches the saved team, without writing anything."""
    root = Path(root).resolve()
    if saved is None: saved = _saved_team(root)
    path = _safe(root,TEAM)
    status = {'path':TEAM,'saved_revision':saved['revision'],'file_revision':None}
    content = path.read_text() if path.is_file() else ''
    span = _team_span(content)
    if not span:
        return {**status,'state':'missing'}
    if not span[2]:
        # Repairing would drop text between the markers, so it is never done silently.
        return {**status,'state':'error','reason':'malformed_markers','error':MALFORMED}
    current = content[span[0]:span[1]]
    found = _TEAM_REVISION.search(current)
    if found: status['file_revision'] = int(found.group(1))
    return {**status,'state':'current' if current == _team_block(saved) else 'stale'}


def sync_team(root, saved=None, repair=True):
    """Update only Caddie's marked team section; preserve all authored instructions.
    With repair=False (automatic syncs), malformed markers are left untouched and
    reported as 'malformed'; only an explicit repair replaces first-to-last marker."""
    root = Path(root).resolve()
    if saved is None: saved = _saved_team(root)
    with _WRITE_LOCK:
        path = _safe(root,TEAM); path.parent.mkdir(parents=True,exist_ok=True)
        original = path.read_text() if path.exists() else None
        content = original or ''
        block = _team_block(saved)
        span = _team_span(content)
        if span and not span[2] and not repair:
            return {'updated':[],'skipped':[],'team':'malformed','revision':saved['revision']}
        if span: content = content[:span[0]]+block+content[span[1]:]
        else: content += ('\n\n' if content else '')+block+'\n'
        team_changed = original != content
        if team_changed: _write(path,content)
        index = _safe(root,INDEX)
        if index.exists():
            text = index.read_text()
            if '(TEAM.md)' not in text:
                _write(index,text.rstrip()+'\n\n- Team roles, model/effort and workflow checkpoints: [team](TEAM.md).\n')
        from ..qa import e2e_executor
        return {**sync_instructions(root),'team':'updated' if team_changed else 'current','revision':saved['revision'],
                'e2e_executor':e2e_executor.sync(root)}
