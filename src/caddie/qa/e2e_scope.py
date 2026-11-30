"""What a Caddie-launched Raqeeb may change: the project's TesterArmy e2e files, nothing else.

Raqeeb verifies; it must not edit product code. It may write e2e tests (`tests/**/*.e2e.ts`
or the globs the config's `tests` field names), `e2e.config.ts|mts`, and `.e2e/`, run
`npx e2e run`, and set e2e up with `npx e2e init` / `npm install -D` of the e2e and AI SDK
packages. Each folder holding an e2e config (the project root or one folder down, the
detector's rule in bootstrap) is an e2e base, and the root always is one.

Claude enforces this up front through `claude_rules` (`--permission-mode dontAsk` with
`--allowedTools`). Codex has no per-path rules. Either way Caddie compares the files at
launch with the files afterwards (`baseline` / `check`): a change outside these paths
blocks verification. The verification snapshot skips the e2e files (`is_e2e_file`), so
Raqeeb's own test runs and test edits do not make its verification stale.
"""
from __future__ import annotations

import json
from pathlib import Path
import re

DEFAULT_TESTS = ('tests/**/*.e2e.ts',)
EXECUTOR = '.console/e2e/caddie-executor.mjs'
# What `npx e2e init --yes` (e2e 0.19) and `npm install -D` write beside an e2e config.
_SETUP_PACKAGE = re.compile(r'(?:e2e|ai|zod|@e2e-dev/[a-z0-9._-]+|@ai-sdk/[a-z0-9._-]+|@openrouter/ai-sdk-provider)')
_MCP_ENTRY = {'command':'npx', 'args':['e2e', 'mcp']}
_SETUP_TEXT = ('package.json', '.gitignore', '.mcp.json', '.cursor/mcp.json')
_TESTS_FIELD = re.compile(r'\btests\s*:\s*(\[[^\]]*\]|\'[^\'\n]*\'|"[^"\n]*")')
_STRING = re.compile(r'\'([^\'\n]*)\'|"([^"\n]*)"')
# npm install -D rules: bare name, name@version, and name followed by more packages.
_NPM_NAMES = ('e2e', 'ai', 'zod')
_NPM_SCOPES = ('@e2e-dev', '@ai-sdk')


def config_dirs(root):
    """Folders ('' for the root) holding e2e.config.ts|mts, by the detector's rule:
    the root or one folder down, tracked or not ignored."""
    from ..projects import bootstrap
    root = Path(root).resolve()
    found = set()
    for path in bootstrap._manifest_paths(root):
        relative = path.relative_to(root)
        if relative.name in bootstrap.E2E_CONFIG_NAMES and len(relative.parts) <= 2:
            found.add('' if len(relative.parts) == 1 else relative.parts[0])
    return sorted(found)


def bases(root):
    return sorted({'', *config_dirs(root)})


def _prefix(base):
    return base + '/' if base else ''


def test_globs(root, base=''):
    """The default test glob plus the `tests` globs the base's config names.
    Only globs for `.e2e.ts` files count, so a config cannot widen the scope to product code."""
    globs = list(DEFAULT_TESTS)
    folder = Path(root) / base if base else Path(root)
    for name in ('e2e.config.ts', 'e2e.config.mts'):
        try: text = (folder/name).read_text(encoding='utf-8', errors='replace')[:200000]
        except OSError: continue
        found = _TESTS_FIELD.search(text)
        for match in _STRING.finditer(found.group(1) if found else ''):
            glob = match.group(1) if match.group(1) is not None else match.group(2)
            if glob.endswith('.e2e.ts') and not glob.startswith(('!', '/')) and '..' not in glob.split('/') and glob not in globs:
                globs.append(glob)
        break
    return globs


def _glob_regex(glob):
    parts = []
    for segment in glob.split('/'):
        if segment == '**': parts.append('(?:[^/]+/)*'); continue
        parts.append(''.join('[^/]*' if c == '*' else '[^/]' if c == '?' else re.escape(c) for c in segment) + '/')
    return re.compile(''.join(parts)[:-1])  # test globs end in a file segment (*.e2e.ts)


def is_e2e_file(root, scope=None):
    """A predicate for the brief's e2e paths: test files, e2e.config.ts|mts, .e2e/, plus
    Caddie's managed executor. `scope` is a precomputed {base: [globs]}."""
    scope = scope if scope is not None else {base:test_globs(root, base) for base in bases(root)}
    compiled = {base:[_glob_regex(glob) for glob in globs] for base, globs in scope.items()}
    def matches(name):
        if name == EXECUTOR: return True
        for base, patterns in compiled.items():
            prefix = _prefix(base)
            if not name.startswith(prefix): continue
            rest = name[len(prefix):]
            if rest in ('e2e.config.ts', 'e2e.config.mts') or rest.startswith('.e2e/'): return True
            if rest.endswith('.e2e.ts') and any(pattern.fullmatch(rest) for pattern in patterns): return True
        return False
    return matches


def claude_rules(root):
    """Claude `--allowedTools` rules for a Raqeeb launch (verified with claude 2.1.131 in
    `--permission-mode dontAsk`: these run, other writes and commands are refused)."""
    rules = ['Bash(npx e2e run:*)', 'Bash(npx e2e init:*)']
    for name in _NPM_NAMES:
        rules += ['Bash(npm install -D %s)' % name, 'Bash(npm install -D %s@*)' % name, 'Bash(npm install -D %s *)' % name]
    rules += ['Bash(npm install -D %s/*)' % scope for scope in _NPM_SCOPES]
    for base in bases(root):
        prefix = _prefix(base)
        rules += ['Edit(%s%s)' % (prefix, glob) for glob in test_globs(root, base)]
        rules += ['Edit(%se2e.config.ts)' % prefix, 'Edit(%se2e.config.mts)' % prefix, 'Edit(%s.e2e/**)' % prefix]
    return list(dict.fromkeys(rules))


def describe(root):
    """The allowed write paths, for the launch review."""
    paths = []
    for base in bases(root):
        prefix = _prefix(base)
        paths += [prefix+glob for glob in test_globs(root, base)] + [prefix+'e2e.config.ts', prefix+'e2e.config.mts', prefix+'.e2e/']
    return paths


def _read(path):
    try:
        if path.is_file() and not path.is_symlink() and path.stat().st_size <= 1000000:
            return path.read_text(encoding='utf-8', errors='replace')
    except OSError:
        pass
    return None


def baseline(root):
    """The files at launch: a file-level snapshot plus the text of the setup files that
    `npx e2e init` and `npm install -D` may change, at the root and one folder down."""
    from ..work import workspace
    root = Path(root).resolve()
    folders = ['']
    try: folders += sorted(child.name for child in root.iterdir() if child.is_dir() and not child.is_symlink() and child.name not in ('.git', 'node_modules'))[:200]
    except OSError: pass
    setup = {}
    for folder in folders:
        for name in _SETUP_TEXT:
            relative = _prefix(folder)+name
            text = _read(root/relative)
            if text is not None: setup[relative] = text
    return {'snapshot':workspace.snapshot(include_files=True), 'setup':setup}


def _json(text):
    try: value = json.loads(text) if text and text.strip() else {}
    except ValueError: return None
    return value if isinstance(value, dict) else None


def _package_ok(before, after):
    old, new = _json(before) if before is not None else {}, _json(after)
    if old is None or new is None: return False
    for key in set(old) | set(new):
        if old.get(key) == new.get(key): continue
        if key in ('devDependencies', 'dependencies'):
            left, right = old.get(key) or {}, new.get(key) or {}
            if not isinstance(left, dict) or not isinstance(right, dict): return False
            if any(left.get(dep) != right.get(dep) and not _SETUP_PACKAGE.fullmatch(dep) for dep in set(left) | set(right)): return False
        elif key == 'scripts':
            left, right = old.get(key) or {}, new.get(key) or {}
            if not isinstance(left, dict) or not isinstance(right, dict): return False
            # e2e init only adds a missing test:e2e script.
            if any(left.get(name) != right.get(name) and (name != 'test:e2e' or name in left) for name in set(left) | set(right)): return False
        elif before is None and key in ('private', 'type'):
            continue
        else:
            return False
    return True


def _mcp_ok(before, after):
    old, new = _json(before) if before is not None else {}, _json(after)
    if old is None or new is None: return False
    if {k:v for k, v in old.items() if k != 'mcpServers'} != {k:v for k, v in new.items() if k != 'mcpServers'}: return False
    left, right = old.get('mcpServers') or {}, new.get('mcpServers') or {}
    if not isinstance(left, dict) or not isinstance(right, dict): return False
    if {k:v for k, v in left.items() if k != 'e2e'} != {k:v for k, v in right.items() if k != 'e2e'}: return False
    return left.get('e2e') == right.get('e2e') or right.get('e2e') == _MCP_ENTRY


def _setup_ok(root, rest, name, before):
    if rest == 'package-lock.json' or rest.startswith(('node_modules/', '.agents/skills/e2e/')) or rest == '.claude/skills/e2e' or rest.startswith('.claude/skills/e2e/'):
        return True
    if rest not in _SETUP_TEXT: return False
    after = _read(Path(root)/name)
    if after is None: return False  # removed or unreadable
    previous = before.get(name)
    if rest == '.gitignore': return previous is None or after.startswith(previous)
    if rest == 'package.json': return _package_ok(previous, after)
    return _mcp_ok(previous, after)


def check(root, before):
    """Compare the files now with `baseline`. Returns {'status': 'clean' | 'outside' |
    'incomplete', 'outside': [...first 20 paths], 'outside_count', 'changed_count'}."""
    from ..work import workspace
    root = Path(root).resolve()
    then, now = before['snapshot'], workspace.snapshot(include_files=True)
    if not then.get('complete') or not now.get('complete'):
        return {'status':'incomplete', 'outside':[], 'outside_count':0, 'changed_count':0,
                'note':'The project is too large for a complete file check; verification cannot certify the write scope.'}
    old, new = then.get('file_fingerprints') or {}, now.get('file_fingerprints') or {}
    changed = sorted(name for name in set(old) | set(new) if old.get(name) != new.get(name))
    scope = {base:test_globs(root, base) for base in sorted(set(bases(root)) | {name.split('/')[0] for name in changed if name.endswith(('/e2e.config.ts', '/e2e.config.mts')) and name.count('/') == 1})}
    allowed = is_e2e_file(root, scope)
    outside = []
    for name in changed:
        if allowed(name): continue
        if any(name.startswith(_prefix(base)) and _setup_ok(root, name[len(_prefix(base)):], name, before.get('setup') or {}) for base in scope): continue
        outside.append(name)
    return {'status':'outside' if outside else 'clean', 'outside':outside[:20], 'outside_count':len(outside), 'changed_count':len(changed)}
