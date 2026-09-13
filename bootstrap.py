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
import tempfile
import uuid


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


def inspect(root):
    root = Path(root).resolve()
    findings, recipes = [], []
    manifests = [root / "package.json"]
    for parent in (root / "apps", root / "packages"):
        if parent.is_dir():
            manifests.extend(sorted(parent.glob("*/package.json"))[:20])
    for path in manifests:
        if not path.is_file() or not path.resolve().is_relative_to(root):
            continue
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
        preview = value.get('buildcompass', {})
        if isinstance(preview, dict) and isinstance(preview.get('preview_port'), int) and 1024 <= preview['preview_port'] <= 65535:
            for recipe in recipes:
                if recipe['source'] == str(path.relative_to(root)) and recipe['service']:
                    recipe['port'] = preview['preview_port']
                    if isinstance(preview.get('health_path'), str) and preview['health_path'].startswith('/') and not preview['health_path'].startswith('//'):
                        recipe['health_path'] = preview['health_path']
    if (root / "pubspec.yaml").is_file() and (root / "pubspec.yaml").resolve().is_relative_to(root):
        content = (root / "pubspec.yaml").read_text(errors="replace")[:100000]
        is_flutter = bool(re.search(r"(?m)^\s+flutter\s*:", content) and re.search(r"sdk\s*:\s*flutter", content))
        findings.append({"path": "pubspec.yaml", "frameworks": ["flutter"] if is_flutter else ["dart"],
                         "declarations_digest": hashlib.sha256(content.encode()).hexdigest(),
                         "version_constraints": re.findall(r"(?m)^\s+(?:sdk|flutter):\s*['\"]?([^\n]+)", content)[:5]})
    if (root / 'pubspec.yaml').is_file() and any('flutter' in f.get('frameworks',[]) for f in findings):
        for action, command in [('flutter-analyze','flutter analyze --no-pub'),('flutter-test','flutter test --no-pub')]:
            recipes.append({'id':action,'name':action.replace('-',' ').title(),'role':'check','cmd':command,'cwd':'.','service':False,'env':'Local','group':'Flutter',
                            'source':'pubspec.yaml','declared_command':'Reviewed Flutter SDK check; does not run pub get','confirm':True,
                            'purpose':'Check the existing Flutter project using its installed dependencies','side_effects':'Executes project analysis/tests; --no-pub prevents dependency fetching.',
                            'recipe_version':'1','compatibility':'Requires installed Flutter SDK and resolved project packages; declared SDK constraints must be checked.'})
    if (root / 'pyproject.toml').is_file() and (root / 'pyproject.toml').resolve().is_relative_to(root):
        content=(root/'pyproject.toml').read_text(errors='replace')[:100000]
        findings.append({'path':'pyproject.toml','frameworks':['python'],'declarations_digest':hashlib.sha256(content.encode()).hexdigest()})
        tests=root/'tests'
        if tests.is_dir() and tests.resolve().is_relative_to(root):
            unittest_files=[p for p in sorted(tests.glob('test*.py'))[:10] if p.is_file() and p.resolve().is_relative_to(root) and 'unittest' in p.read_text(errors='replace')[:10000]]
            if unittest_files:
                python='./.venv/bin/python' if (root/'.venv/bin/python').is_file() else 'python3'
                recipes.append({'id':'python-unittest','role':'check','name':'Python unittest checks','cmd':python+' -m unittest discover -s tests -v','cwd':'.','service':False,
                                'env':'Local','group':'Python','source':'pyproject.toml','declared_command':'Discovered unittest imports in tests/','confirm':True,
                                'purpose':'Execute the existing standard-library unittest suite','side_effects':'Executes project tests with the selected Python interpreter; no dependency installation.',
                                'recipe_version':'1','compatibility':'Requires a compatible Python interpreter and already-installed project dependencies.'})
    return {"identity": identity(root), "findings": findings, "recipes": recipes,
            "prerequisites": [{"name": k, "available": shutil.which(k) is not None}
                              for k in ("python3", "node", "npm", "corepack", "git", "flutter")],
            "note": "Inspection reads manifests only. Review commands before adding or running them."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--name")
    parser.add_argument("--inspect", action="store_true")
    args = parser.parse_args()
    print(json.dumps(inspect(args.root) if args.inspect else initialize(args.root, args.name), indent=2))


if __name__ == "__main__":
    main()
