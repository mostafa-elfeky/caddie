"""Initialize and inspect a project without executing its code."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import uuid

from .. import CHECKOUT


MANIFEST_NAMES = {
    "package.json", "pubspec.yaml", "pyproject.toml", "requirements.txt",
    "build.gradle", "build.gradle.kts", "pom.xml", "go.mod", "Cargo.toml",
    "Dockerfile", "docker-compose.yml", "compose.yaml", "schema.prisma",
    "docker-compose.yaml", "compose.yml", "Makefile", "makefile", "GNUmakefile",
    "e2e.config.ts", "e2e.config.mts",
}
MANIFEST_FILE_BUDGET = 200
MANIFEST_DEPTH_BUDGET = 8
MANIFEST_ENUMERATION_BUDGET = 5000
IGNORED_PARTS = {".git", ".console", "node_modules", "dist", "build", "outputs", "coverage",
                 ".venv", "__pycache__", "vendor"}


def _manifest_paths(root):
    """Return project declarations with one traversal policy for every ecosystem."""
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-c", "-o", "--exclude-standard", "-z"],
            capture_output=True, timeout=5, check=True)
        names = result.stdout.decode(errors="replace").split("\0")
    except (OSError, subprocess.SubprocessError):
        names = []
        for parent, dirs, files in os.walk(root):
            dirs[:] = [name for name in dirs if name.lower() not in IGNORED_PARTS and not name.startswith(".")]
            names.extend(str((Path(parent) / name).relative_to(root)) for name in files)
            if len(names) >= MANIFEST_ENUMERATION_BUDGET:
                break
    paths = []
    for name in sorted(dict.fromkeys(names)):
        relative = Path(name)
        if (not name or len(relative.parts) > MANIFEST_DEPTH_BUDGET + 1
                or any(part.lower() in IGNORED_PARTS or part.startswith(".") for part in relative.parts[:-1])
                or relative.name not in MANIFEST_NAMES):
            continue
        path = root / relative
        if path.is_file() and path.resolve().is_relative_to(root):
            paths.append(path)
            if len(paths) >= MANIFEST_FILE_BUDGET:
                break
    return paths


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".console-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def initialize(root, name=None):
    root = Path(root).expanduser().resolve()
    if not root.is_dir():
        raise ValueError("Choose an existing project folder.")
    data = root / ".console"
    created = []
    required_dirs = [data, *(data / rel for rel in ("scripts", "board", "board/cards", "qa", "qa/lanes", "qa/runs", "qa/docs", "var"))]
    for path in required_dirs:
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError(f"Setup path must stay inside this project without symlinks: {path}")
        if path.exists() and not path.is_dir():
            raise ValueError(f"Setup needs a directory at {path}; preserve and relocate the existing file first")
    defaults = {
        "config.json": {"name": name or root.name, "project_id": str(uuid.uuid4()), "schema_version": 1},
        "scripts/scripts.json": {"scripts": []},
        "board/meta.json": {"sprints": [], "sprint": ""},
    }
    # Validate before writing anything; don't silently replace broken user files.
    for rel in defaults:
        path = data / rel
        if path.is_symlink():
            raise ValueError(f"Setup will not follow or replace a symlink: {path}")
        if path.exists():
            try:
                value = json.loads(path.read_text())
                if not isinstance(value, dict):
                    raise ValueError("expected an object")
            except (ValueError, OSError) as exc:
                raise ValueError(f"Fix {path}: {exc}") from exc
    for rel, value in defaults.items():
        path = data / rel
        if not path.exists():
            write_json(path, value)
            created.append(rel)
    for rel in ("board/cards", "qa/lanes", "qa/runs", "qa/docs", "var"):
        (data / rel).mkdir(parents=True, exist_ok=True)
    ignore = data / ".gitignore"
    if not ignore.exists():
        ignore.write_text("var/\n", encoding="utf-8")
    return {"root": str(root), "created": created, "preserved_existing": True}


def identity(root):
    root = Path(root).resolve()
    config = root / ".console/config.json"
    try:
        value = json.loads(config.read_text())
    except (OSError, ValueError):
        value = {}
    if not isinstance(value, dict):
        value = {}
    # Existing configurations are never edited just to view a project.
    checkout = hashlib.sha256(str(root).encode()).hexdigest()[:24]
    return {"project_id": value.get("project_id") or f"local-{checkout}",
            "checkout_id": checkout, "root": str(root), "name": value.get("name") or root.name}


# Detectors below only read files, within the manifest budgets above; nothing
# they find is executed or installed. Commands they propose avoid fetching
# dependencies where the tool has a flag for it (like Flutter's --no-pub).
PYTHON_TEST_FILE_BUDGET = 10
PYTHON_TEST_COUNT_BUDGET = 500
MAKE_TARGETS = ('test', 'check', 'lint', 'typecheck', 'build', 'run', 'dev', 'serve', 'start', 'clean')
MAKE_SERVICES = {'run', 'dev', 'serve', 'start'}
MAKEFILE_NAMES = ('GNUmakefile', 'makefile', 'Makefile')  # make's own lookup order
MAKE_LINE_LIMIT = 4096
_MAKE_NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]*')  # no nested repetition: linear
COMPOSE_NAMES = ('compose.yaml', 'compose.yml', 'docker-compose.yaml', 'docker-compose.yml')  # compose's order


def _read_bounded(path, limit=100000):
    try:
        with open(path, encoding='utf-8', errors='replace') as stream:
            return stream.read(limit)
    except OSError:
        return ''


def _scoped_id(prefix, cwd):
    """A readable id that stays the same for the same folder on every inspection."""
    return prefix if cwd == '.' else prefix + '-' + hashlib.sha256(cwd.encode()).hexdigest()[:8]


def _inside(path, root):
    return not path.is_symlink() and path.resolve().is_relative_to(root)


def _top_most(paths):
    """Drop declarations nested under another one of the same family (workspace members)."""
    folders = [path.parent for path in paths]
    return [path for path in paths if not any(other != path.parent and path.parent.is_relative_to(other) for other in folders)]


def _test_files(folder, patterns, root):
    """Test files matching any pattern, deterministically ordered and within the count budget."""
    found = []
    for path in sorted({path for pattern in patterns for path in folder.glob(pattern)}):
        # A symlinked folder is not followed even when it resolves back inside the project.
        if path.parent != folder and path.parent.is_symlink():
            continue
        if path.is_file() and '__pycache__' not in path.parts and _inside(path, root):
            found.append(path)
            if len(found) >= PYTHON_TEST_COUNT_BUDGET:
                break
    return found


def _python_framework(folder, files, config, marker_dir=None):
    texts = [_read_bounded(path, 10000) for path in files[:PYTHON_TEST_FILE_BUDGET]]
    # conftest.py/pytest.ini count only where pytest honours them: the manifest folder and
    # tests/ itself, never a folder further down (pytest reads them at the rootdir).
    places = {folder} if marker_dir is None else {folder, marker_dir}
    # [ \t] rather than \s: \s also matches newlines, which makes ^\s* quadratic on blank lines.
    if (any(re.search(r'(?m)^[ \t]*(?:import|from)[ \t]+pytest\b', text) for text in texts)
            or any((place / name).is_file() for place in places for name in ('conftest.py', 'pytest.ini'))
            or '[tool.pytest' in config):
        return 'pytest'
    if any('unittest' in text for text in texts):
        return 'unittest'
    if any(re.search(r'(?m)^def test_', text) for text in texts):
        return 'pytest'
    return None


def _python_test_recipes(root, manifests):
    """Python tests in tests/ or at the top of a Python folder (the project root always counts)."""
    folders = {}
    for path in manifests:
        if path.name in {'pyproject.toml', 'requirements.txt'}:
            folders.setdefault(path.parent, str(path.relative_to(root)))
    folders.setdefault(root, None)
    recipes = []
    for folder, manifest in sorted(folders.items(), key=lambda item: str(item[0])):
        tests = folder / 'tests'
        has_tests = tests.is_dir() and _inside(tests, root)
        top = _test_files(folder, ('test_*.py',), root)
        files, layout, nested = [], '', False
        if has_tests:
            files, layout = _test_files(tests, ('test*.py',), root), 'tests'
        if not files and top:
            files, layout = top, 'top'
        if not files and has_tests:
            # Only when tests/ holds no flat test file: grouped suites one folder down, not two.
            # Flat files stay the framework signal, so nested files can never outvote them.
            files, layout, nested = _test_files(tests, ('*/test*.py',), root), 'tests', True
        if not files:
            continue
        config = _read_bounded(folder / 'pyproject.toml', 100000) if (folder / 'pyproject.toml').is_file() else ''
        framework = _python_framework(folder, files, config, tests if layout == 'tests' else None)
        if not framework:
            continue
        if nested and framework == 'unittest':
            # discover only recurses into importable folders. A recipe for non-package folders
            # would collect nothing and still exit 0, which reads as a suite that passed.
            files = [path for path in files if (path.parent / '__init__.py').is_file()]
            if not files:
                continue
        cwd = str(folder.relative_to(root))
        python = './.venv/bin/python' if (folder / '.venv/bin/python').is_file() else 'python3'
        shown = ', '.join(str(path.relative_to(folder)) for path in files[:2]) + (', …' if len(files) > 2 else '')
        where = 'tests/' if layout == 'tests' else 'the top of this folder' if cwd != '.' else 'the repository root'
        count = ('%d+ test files' % len(files)) if len(files) >= PYTHON_TEST_COUNT_BUDGET else '1 test file' if len(files) == 1 else '%d test files' % len(files)
        side_effects = 'Runs the test suite with %s; installs nothing.' % ('the installed pytest' if framework == 'pytest' else python)
        if cwd == '.' and is_caddie_engine(root):
            # Caddie's own suite, run in place, writes into this checkout's project data.
            side_effects += (' In this Caddie checkout it also adds test runs to .console/var/runs and checks'
                             ' Codex and Claude sign-in; testing.md describes a clean run from an isolated copy.')
        if framework == 'unittest':
            # The tests/ form keeps the id, name and command it had before root-level detection.
            # -s tests is dropped only when test files also sit outside tests/ AND tests/ is a
            # package, so plain discover reaches both; for a non-package tests/ plain discover
            # would not recurse into it and would run the stray file alone.
            narrow = layout == 'tests' and not (top and (tests / '__init__.py').is_file())
            cmd = python + (' -m unittest discover -s tests -v' if narrow else ' -m unittest discover -v')
            if layout == 'tests' and config and (folder / 'src').is_dir():
                # A src layout (pyproject.toml beside src/): the tests import the package from src/.
                cmd = 'PYTHONPATH=src ' + cmd
            declared = 'Discovered unittest imports in tests/' if layout == 'tests' else 'Discovered unittest imports in %s at %s (%s)' % (count, where, shown)
            recipes.append({'id': _scoped_id('python-unittest', cwd), 'role': 'check', 'name': 'Python unittest checks', 'cmd': cmd, 'cwd': cwd, 'service': False,
                            'env': 'Local', 'group': 'Python', 'source': manifest or str(files[0].relative_to(root)), 'declared_command': declared, 'confirm': True,
                            'purpose': 'Execute the existing standard-library unittest suite', 'side_effects': side_effects,
                            'recipe_version': '1', 'compatibility': 'Requires a compatible Python interpreter and already-installed project dependencies.'})
        else:
            cmd = python + ' -m pytest' + (' tests' if layout == 'tests' else '')
            recipes.append({'id': _scoped_id('python-pytest', cwd), 'role': 'check', 'name': 'Python pytest checks', 'cmd': cmd, 'cwd': cwd, 'service': False,
                            'env': 'Local', 'group': 'Python', 'source': manifest or str(files[0].relative_to(root)),
                            'declared_command': 'Discovered pytest tests in %s at %s (%s)' % (count, where, shown), 'confirm': True,
                            'purpose': 'Execute the existing pytest suite', 'side_effects': side_effects,
                            'recipe_version': '1', 'compatibility': 'Requires a compatible Python interpreter with pytest and project dependencies already installed.'})
    return recipes


def _make_recipes(root, manifests):
    """Common targets declared in a Makefile at the root or one folder down."""
    chosen = {}
    for path in manifests:
        if path.name in MAKEFILE_NAMES and len(path.relative_to(root).parts) <= 2:
            current = chosen.get(path.parent)
            if current is None or MAKEFILE_NAMES.index(path.name) < MAKEFILE_NAMES.index(current.name):
                chosen[path.parent] = path
    recipes = []
    for folder, path in sorted(chosen.items(), key=lambda item: str(item[0])):
        relative = str(path.relative_to(root))
        cwd = str(folder.relative_to(root))
        lines = _read_bounded(path, 200000).splitlines()
        declared = {}
        for index, line in enumerate(lines):
            targets = _make_rule_targets(line)
            if not targets:
                continue
            body = []
            for following in lines[index + 1:index + 6]:
                if not following.startswith('\t') or len(following) > MAKE_LINE_LIMIT:
                    break
                command = following.strip().lstrip('@-+').strip()
                if command:
                    body.append(command)
            # The rule line (target and its prerequisites), then the first commands, as Make spells them.
            rule = line.split('#')[0].strip()[:200]
            summary = '\n'.join([rule] + ['\t' + command[:200] for command in body])
            for target in targets:
                if target in MAKE_TARGETS and target not in declared:
                    declared[target] = summary
        for target in MAKE_TARGETS:
            if target not in declared:
                continue
            service = target in MAKE_SERVICES
            recipes.append({'id': _scoped_id('make-' + target, cwd), 'name': 'Make ' + target + ('' if cwd == '.' else ' · ' + cwd),
                            'cmd': 'make ' + target, 'cwd': cwd, 'service': service,
                            'role': 'preview' if service else 'operation' if target == 'clean' else 'check',
                            'env': 'Local', 'group': 'Make', 'source': relative, 'declared_command': declared[target], 'confirm': True,
                            'purpose': 'Runs the %s target this project declares in %s' % (target, relative),
                            **({'side_effects': 'Usually deletes build output; check the commands below.'} if target == 'clean' else {})})
    return recipes


def _make_rule_targets(line):
    """Targets a Makefile rule line names, parsed without backtracking; [] for anything else."""
    if len(line) > MAKE_LINE_LIMIT or not line[:1].isalnum():
        return []
    head, colon, rest = line.partition(':')
    if not colon or rest.startswith('=') or rest.startswith(':='):   # := and ::= are assignments
        return []
    names = head.split()
    if not names or not all(_MAKE_NAME.fullmatch(name) for name in names):
        return []
    return names


def _compose_recipes(root, manifests):
    """Everyday docker compose commands for each folder with a compose file."""
    chosen = {}
    for path in manifests:
        if path.name in COMPOSE_NAMES:
            current = chosen.get(path.parent)
            if current is None or COMPOSE_NAMES.index(path.name) < COMPOSE_NAMES.index(current.name):
                chosen[path.parent] = path
    recipes = []
    actions = [
        ('up', 'Compose up', 'docker compose up -d --pull never', 'operation',
         'Starts the declared services in the background', 'Uses images already on this machine (--pull never); services with a build section may still build one.'),
        ('down', 'Compose down', 'docker compose down', 'operation',
         'Stops the declared services', 'Removes this project\'s containers and networks; named volumes are kept.'),
        ('logs', 'Compose logs', 'docker compose logs --tail 200', 'check',
         'Shows the last 200 log lines of the declared services', 'Read-only.'),
        ('ps', 'Compose status', 'docker compose ps', 'check',
         'Lists the declared services and whether they are running', 'Read-only.'),
    ]
    for folder, path in sorted(chosen.items(), key=lambda item: str(item[0])):
        relative = str(path.relative_to(root))
        cwd = str(folder.relative_to(root))
        for action, name, cmd, role, purpose, side_effects in actions:
            recipes.append({'id': _scoped_id('compose-' + action, cwd), 'name': name + ('' if cwd == '.' else ' · ' + cwd),
                            'cmd': cmd, 'cwd': cwd, 'service': False, 'role': role, 'env': 'Local', 'group': 'Docker',
                            'source': relative, 'declared_command': 'Services declared in ' + relative, 'confirm': True,
                            'purpose': purpose, 'side_effects': side_effects})
    return recipes


def _toolchain_recipes(root, manifests):
    """go test, cargo test/build, Gradle and Maven tests, offline so nothing is fetched."""
    recipes = []

    def add(prefix, path, name, cmd, group, purpose, side_effects):
        cwd = str(path.parent.relative_to(root))
        relative = str(path.relative_to(root))
        recipes.append({'id': _scoped_id(prefix, cwd), 'name': name + ('' if cwd == '.' else ' · ' + cwd), 'cmd': cmd, 'cwd': cwd,
                        'service': False, 'role': 'check', 'env': 'Local', 'group': group, 'source': relative,
                        'declared_command': 'Declared by ' + relative, 'confirm': True, 'purpose': purpose, 'side_effects': side_effects})

    for path in (path for path in manifests if path.name == 'go.mod'):
        add('go-test', path, 'Go test', 'GOPROXY=off go test ./...', 'Go', 'Runs the tests of this Go module',
            'GOPROXY=off: uses only modules already downloaded.')
    for path in _top_most([path for path in manifests if path.name == 'Cargo.toml']):
        add('cargo-test', path, 'Cargo test', 'cargo test --offline', 'Rust', 'Runs the tests of this Rust package or workspace',
            '--offline: uses only crates already downloaded.')
        add('cargo-build', path, 'Cargo build', 'cargo build --offline', 'Rust', 'Builds this Rust package or workspace',
            'Writes to target/; --offline: no crate downloads.')
    for path in _top_most([path for path in manifests if path.name in {'build.gradle', 'build.gradle.kts'}]):
        wrapper = (path.parent / 'gradlew').is_file()
        add('gradle-test', path, 'Gradle test', ('./gradlew' if wrapper else 'gradle') + ' test --offline', 'Gradle', 'Runs this Gradle build\'s tests',
            '--offline: no dependency downloads.' + (' The wrapper may download Gradle itself on first use.' if wrapper else ''))
    for path in _top_most([path for path in manifests if path.name == 'pom.xml']):
        wrapper = (path.parent / 'mvnw').is_file()
        add('maven-test', path, 'Maven test', ('./mvnw' if wrapper else 'mvn') + ' -o test', 'Maven', 'Runs this Maven project\'s tests',
            '-o (offline): no dependency downloads.' + (' The wrapper may download Maven itself on first use.' if wrapper else ''))
    return recipes


E2E_CONFIG_NAMES = ('e2e.config.ts', 'e2e.config.mts')  # the names the e2e runner looks for


def _e2e_recipes(root, manifests):
    """TesterArmy e2e (npm `e2e`): `npx e2e run` for a config at the root or one folder down."""
    chosen = {}
    for path in manifests:
        if path.name in E2E_CONFIG_NAMES and len(path.relative_to(root).parts) <= 2:
            current = chosen.get(path.parent)
            if current is None or E2E_CONFIG_NAMES.index(path.name) < E2E_CONFIG_NAMES.index(current.name):
                chosen[path.parent] = path
    recipes = []
    for folder, path in sorted(chosen.items(), key=lambda item: str(item[0])):
        relative = str(path.relative_to(root))
        cwd = str(folder.relative_to(root))
        recipes.append({'id': _scoped_id('e2e-run', cwd), 'name': 'E2E tests' + ('' if cwd == '.' else ' · ' + cwd),
                        'cmd': 'npx e2e run', 'cwd': cwd, 'service': False, 'role': 'check', 'env': 'Local', 'group': 'E2E',
                        'source': relative, 'declared_command': 'TesterArmy e2e suite configured in ' + relative, 'confirm': True,
                        'purpose': 'Runs this project\'s e2e browser tests (tests/**/*.e2e.ts unless the config says otherwise)',
                        'side_effects': ('Writes the report and results to .e2e/. The first run downloads Playwright\'s browser '
                                         'into its cache, and npx fetches e2e when it is not installed. Agent steps wired to Caddie\'s executor '
                                         '(.console/e2e/caddie-executor.mjs) ask the claude or codex CLI (CADDIE_E2E_CLIENT, default claude) '
                                         'on your existing sign-in and plan, with no API key; a config that names an API model uses that '
                                         'provider\'s key from the environment instead.'),
                        'compatibility': 'Requires Node.js 24.8 or newer (22.22.3 or newer on Node.js 22) and the project\'s npm dependencies.'})
    return recipes


def _git_dir(root):
    """The repository's git folder, read from .git (a folder, or a file naming one); None when absent."""
    marker = root / '.git'
    if marker.is_dir():
        return marker
    if not marker.is_file():
        return None
    text = _read_bounded(marker, 4096).strip()
    if not text.startswith('gitdir:'):
        return None
    target = Path(text[len('gitdir:'):].strip())
    target = target if target.is_absolute() else root / target
    if not target.is_dir():
        return None
    common = target / 'commondir'
    if common.is_file():
        shared = Path(_read_bounded(common, 4096).strip())
        shared = shared if shared.is_absolute() else target / shared
        if shared.is_dir():
            return shared
    return target


def is_caddie_engine(root):
    """True when this project is the Caddie checkout that is serving it."""
    root = Path(root).resolve()
    script = root / 'update-local'
    return CHECKOUT is not None and root == CHECKOUT and script.is_file() and os.access(script, os.X_OK)


def curated(root):
    """A short list of generally useful actions, each only when its prerequisite exists."""
    root = Path(root).resolve()
    items = []
    git = _git_dir(root)
    if git is not None and shutil.which('git'):
        config = _read_bounded(git / 'config', 65536)
        base = {'cwd': '.', 'env': 'Local', 'group': 'Git', 'service': False, 'confirm': True, 'source': '.git'}
        items.append({**base, 'id': 'git-status', 'name': 'Changed files', 'cmd': 'git status --short', 'role': 'check',
                      'declared_command': 'This folder is a git repository',
                      'purpose': 'Lists files you have changed, added or deleted since the last commit', 'side_effects': 'Read-only.'})
        items.append({**base, 'id': 'git-log', 'name': 'Recent commits', 'cmd': 'git log --oneline -20', 'role': 'check',
                      'declared_command': 'This folder is a git repository',
                      'purpose': 'Shows the last 20 commits, one line each', 'side_effects': 'Read-only.'})
        if re.search(r'(?m)^[ \t]*\[remote[ \t]+"origin"\]', config):
            items.append({**base, 'id': 'git-fetch', 'name': 'Fetch from origin', 'cmd': 'git fetch --prune', 'role': 'operation',
                          'declared_command': 'The repository has an origin remote',
                          'purpose': 'Downloads new commits and branches from origin without changing your files',
                          'side_effects': 'Contacts origin; updates and prunes remote-tracking branches. Your files and branches are untouched.'})
    if is_caddie_engine(root):
        # The same entry Caddie's own registry ships, so adding it matches a fresh checkout.
        items.append({'id': 'update-local', 'name': 'Update and restart Caddie', 'env': 'Local', 'group': 'Caddie',
                      'cmd': './update-local --detach', 'cwd': '.', 'service': False, 'role': 'operation',
                      'note': 'Fetch this branch from GitHub and restart Caddie', 'confirm': False, 'source': 'update-local',
                      'declared_command': 'This project is the Caddie checkout serving this page',
                      'purpose': 'Fetches this branch, fast-forwards it and restarts Caddie',
                      'side_effects': 'Restarts this Caddie hub and its workers; services they started stop too. Never stashes or resets.'})
    return items


def inspect(root):
    root = Path(root).resolve()
    findings, recipes = [], []
    manifests = _manifest_paths(root)
    for path in (path for path in manifests if path.name == "package.json"):
        try:
            value = json.loads(path.read_text())
        except (ValueError, OSError):
            findings.append({"path": str(path.relative_to(root)), "error": "Invalid package.json"})
            continue
        if not isinstance(value, dict):
            findings.append({"path": str(path.relative_to(root)), "error": "package.json must contain an object"})
            continue
        if any(not isinstance(value.get(k, {}), dict) for k in ("dependencies", "devDependencies", "scripts")):
            findings.append({"path": str(path.relative_to(root)), "error": "dependencies, devDependencies, and scripts must be objects when present"})
            continue
        deps = {**value.get("dependencies", {}), **value.get("devDependencies", {})}
        detected = [key for key in ("react", "next", "vue", "vite", "react-native", "expo", "@angular/core") if key in deps]
        cwd = str(path.parent.relative_to(root))
        findings.append({"path": str(path.relative_to(root)), "frameworks": detected,
                         "versions": {k: deps[k] for k in detected},
                         "declarations_digest": hashlib.sha256(json.dumps({"dependencies": deps, "engines": value.get("engines", {})}, sort_keys=True).encode()).hexdigest()})
        manager = "npm"
        for filename, command in (("pnpm-lock.yaml", "corepack pnpm"), ("yarn.lock", "corepack yarn")):
            if (root / filename).exists() or (path.parent / filename).exists():
                manager = command
                break
        for action in ("dev", "start", "build", "test", "lint", "typecheck", "demo-failure"):
            if not isinstance(value.get("scripts", {}).get(action), str) or not value["scripts"][action].strip():
                continue
            recipes.append({"id": "project-" + hashlib.sha256(f"{cwd}:{action}".encode()).hexdigest()[:10],
                            "name": f"{action.title()} · {cwd if cwd != '.' else root.name}",
                            "cmd": f"{manager} run {shlex.quote(action)}", "cwd": cwd,
                            "service": action in ("dev", "start"), "role": "preview" if action in ("dev", "start") else "check", "env": "Local", "group": "Project",
                            "source": str(path.relative_to(root)), "declared_command": value["scripts"][action],
                            "confirm": True, "note": "Runs a command declared by this project."})
        preview = value.get('caddie', {})
        if isinstance(preview, dict) and isinstance(preview.get('preview_port'), int) and 1024 <= preview['preview_port'] <= 65535:
            for recipe in recipes:
                if recipe['source'] == str(path.relative_to(root)) and recipe['service']:
                    recipe['port'] = preview['preview_port']
                    if isinstance(preview.get('health_path'), str) and preview['health_path'].startswith('/') and not preview['health_path'].startswith('//'):
                        recipe['health_path'] = preview['health_path']
    for path in (path for path in manifests if path.name == "pubspec.yaml"):
        relative = str(path.relative_to(root))
        content = path.read_text(errors="replace")[:100000]
        is_flutter = bool(re.search(r"(?m)^[ \t]+flutter[ \t]*:", content) and re.search(r"sdk\s*:\s*flutter", content))
        findings.append({"path": relative, "frameworks": ["flutter"] if is_flutter else ["dart"],
                         "declarations_digest": hashlib.sha256(content.encode()).hexdigest(),
                         "version_constraints": re.findall(r"(?m)^[ \t]+(?:sdk|flutter):\s*['\"]?([^\n]+)", content)[:5]})
        if not is_flutter:
            continue
        cwd = str(path.parent.relative_to(root))
        for action, command in [('flutter-analyze','flutter analyze --no-pub'),('flutter-test','flutter test --no-pub')]:
            recipe_id = action if cwd == '.' else action + '-' + hashlib.sha256(cwd.encode()).hexdigest()[:8]
            recipes.append({'id':recipe_id,'name':action.replace('-',' ').title(),'role':'check','cmd':command,'cwd':cwd,'service':False,'env':'Local','group':'Flutter',
                            'source':relative,'declared_command':'Reviewed Flutter SDK check; does not run pub get','confirm':True,
                            'purpose':'Check the existing Flutter project using its installed dependencies','side_effects':'Executes project analysis/tests; --no-pub prevents dependency fetching.',
                            'recipe_version':'1','compatibility':'Requires installed Flutter SDK and resolved project packages; declared SDK constraints must be checked.'})
    for path in (path for path in manifests if path.name in {'pyproject.toml', 'requirements.txt'}):
        relative = str(path.relative_to(root))
        content=path.read_text(errors='replace')[:100000]
        findings.append({'path':relative,'frameworks':['python'],'declarations_digest':hashlib.sha256(content.encode()).hexdigest()})
        # Test recipes for this folder come from _python_test_recipes below.
    for path in (path for path in manifests if path.name in {'build.gradle', 'build.gradle.kts', 'pom.xml'}):
        relative = str(path.relative_to(root))
        content = path.read_text(errors='replace')[:100000]
        lowered = content.lower()
        frameworks = ['kotlin'] if ('org.jetbrains.kotlin' in lowered or 'kotlin-maven-plugin' in lowered
                                    or re.search(r'\bkotlin\s*\(', lowered)) else ['java']
        if 'org.springframework.boot' in lowered or 'spring-boot' in lowered or 'springboot' in lowered:
            frameworks.append('spring')
        findings.append({'path': relative, 'frameworks': frameworks,
                         'declarations_digest': hashlib.sha256(content.encode()).hexdigest()})
    for path in (path for path in manifests if path.name in {'go.mod', 'Cargo.toml'}):
        relative = str(path.relative_to(root))
        content = path.read_text(errors='replace')[:100000]
        findings.append({'path': relative, 'frameworks': ['go'] if path.name == 'go.mod' else ['rust'],
                         'declarations_digest': hashlib.sha256(content.encode()).hexdigest()})
    recipes.extend(_python_test_recipes(root, manifests))
    recipes.extend(_make_recipes(root, manifests))
    recipes.extend(_compose_recipes(root, manifests))
    recipes.extend(_toolchain_recipes(root, manifests))
    recipes.extend(_e2e_recipes(root, manifests))
    declaration_categories = {'Dockerfile': 'container', 'docker-compose.yml': 'deployment',
                              'compose.yaml': 'deployment', 'docker-compose.yaml': 'deployment',
                              'compose.yml': 'deployment', 'schema.prisma': 'database'}
    for path in (path for path in manifests if path.name in declaration_categories):
        relative = str(path.relative_to(root))
        content = path.read_text(errors='replace')[:50000]
        findings.append({'path': relative, 'category': declaration_categories[path.name],
                         'sha256': hashlib.sha256(content.encode()).hexdigest(),
                         'technology_markers': [name for name in ('postgresql', 'sqlite', 'mysql', 'redis', 'mongodb') if name in content.lower()]})
    for finding in findings:
        finding.setdefault('provenance', 'observed_declaration')
    return {"identity": identity(root), "findings": findings, "recipes": recipes,
            "prerequisites": [{"name": k, "available": shutil.which(k) is not None}
                              for k in ("python3", "node", "npm", "corepack", "git", "flutter")],
            "manifest_budget": {"max_depth": MANIFEST_DEPTH_BUDGET, "max_files": MANIFEST_FILE_BUDGET,
                                "fallback_enumeration_limit": MANIFEST_ENUMERATION_BUDGET},
            "note": "Inspection reads declared manifests only; declarations do not prove that the application works correctly. Review commands before adding or running them."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--name")
    parser.add_argument("--inspect", action="store_true")
    args = parser.parse_args()
    result = inspect(args.root) if args.inspect else initialize(args.root, args.name)
    if not args.inspect:
        from . import project_setup
        result['setup'] = project_setup.prepare(args.root, refresh=True)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
