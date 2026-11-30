"""Reviewed first-party skills and a read-only inventory of existing local skills.

Installation never runs bundled commands, downloads dependencies, or changes home
configuration. Only explicitly selected, digest-reviewed first-party files may be copied.
"""
from __future__ import annotations

import hashlib
import difflib
import json
import os
import re
from pathlib import Path
import shutil
import tempfile
import threading

from .. import PACKAGE_DIR
from ..core import project
from ..work import workspace as w

BUNDLED = PACKAGE_DIR / "bundled_skills"
CATALOG = [
    {"id": "caddie-workflow", "name": "Project work and evidence", "category": "testing", "tags": ["workflow", "all"], "purpose": "Claim work, check it, attach evidence, and release the claim."},
    {"id": "caddie-accessibility", "name": "Accessible interfaces", "category": "accessibility", "tags": ["ui", "design", "accessibility", "web", "mobile"], "purpose": "Check labels, keyboard use, errors, and language direction."},
    {"id": "caddie-react", "name": "React project guidance", "category": "web", "tags": ["react", "next"], "purpose": "Follow the detected React project's conventions and verify interactions."},
    {"id": "caddie-flutter", "name": "Flutter project guidance", "category": "mobile", "tags": ["flutter"], "purpose": "Check lifecycle, async state, localization, and device behavior."},
    {"id": "caddie-data", "name": "Data change verification", "category": "backend", "tags": ["database", "api", "migration", "reservation", "backend"], "purpose": "Preserve data and test permissions, concurrency, and recovery."},
]
_STACK_CACHE = {"signature": None, "value": None}
_STACK_CACHE_LOCK = threading.Lock()


def _stack_signature(root, ignored):
    from ..projects import bootstrap
    from ..core import inspection_cache
    return inspection_cache.signature(root, ignored | bootstrap.IGNORED_PARTS)


def _inspect_stack():
    from . import advisor
    root = Path(project.ROOT).resolve()
    signature = _stack_signature(root, advisor.GENERATED_PARTS)
    with _STACK_CACHE_LOCK:
        if _STACK_CACHE["signature"] != signature:
            _STACK_CACHE["value"] = advisor.inspect_stack()
            _STACK_CACHE["signature"] = signature
        return _STACK_CACHE["value"]


def _local(skill_id):
    return next((s for s in inventory() if s["id"] == skill_id), None)


def _any_entry(skill_id):
    """A catalogue entry, or a local skill described as what it is: unreviewed, read-only."""
    try:
        return _entry(skill_id)
    except ValueError:
        local = _local(skill_id)
        if not local:
            raise ValueError("Skill is neither in the reviewed first-party catalogue nor installed here")
        return {**local, "purpose": local["description"], "source": local["location"],
                "maintainer": "local installation", "category": local["scope"], "tags": [],
                "supported_clients": ["codex", "claude-code"], "dependencies": [], "scripts": [],
                "external_services": [], "tested_client_versions": [], "review_date": "",
                "review": "Authored outside the reviewed catalogue. Caddie reads it and records its use; it does not vouch for its content."}


def _entry(skill_id):
    entry = next((s for s in CATALOG if s["id"] == skill_id), None)
    if not entry:
        raise ValueError("Skill is not in the reviewed first-party catalogue")
    return {**entry, "source": f"bundled_skills/{skill_id}/SKILL.md", "maintainer": "Caddie contributors",
            "version": "1.0.0", "license": "MIT", "review_date": "2026-09-12", "dependencies": [], "scripts": [],
            "external_services": [], "supported_clients": ["codex", "claude-code"], "tested_client_versions": [],
            "compatibility": "instruction format supported; end-to-end client qualification pending",
            "review": "First-party instructions reviewed for project scope, no execution helpers, and truthful evidence. Not a safety guarantee."}


def inventory():
    roots = [(Path(project.ROOT) / ".agents/skills", "project"), (Path(project.ROOT) / ".claude/skills", "project"),
             (Path.home() / ".codex/skills", "user"), (Path.home() / ".agents/skills", "user"), (Path.home() / ".claude/skills", "user")]
    found, seen = [], set()
    for root, scope in roots:
        base = Path(project.ROOT).resolve() if scope == 'project' else Path.home().resolve()
        root = base / root.relative_to(Path(project.ROOT) if scope == 'project' else Path.home())
        if not root.is_dir() or not root.resolve().is_relative_to(base):
            continue
        if any(parent.is_symlink() for parent in [root, *root.parents] if parent != base and parent.is_relative_to(base)):
            continue
        for path in sorted(root.glob("*/SKILL.md"))[:100]:
            if path.is_symlink() or path.parent.is_symlink() or not path.is_file() or path.resolve() in seen:
                continue
            seen.add(path.resolve())
            try:
                content = path.read_text()[:10000]
            except (OSError, UnicodeError):
                continue
            title = next((line.split(":", 1)[1].strip().strip('"') for line in content.splitlines() if line.startswith("name:")), path.parent.name)
            description = next((line.split(":", 1)[1].strip().strip('"') for line in content.splitlines() if line.startswith("description:")), "Metadata not declared")
            found.append({"id": path.parent.name, "name": w.redact(title), "description": w.redact(description[:500]),
                          "path": str(path), "scope": scope, "origin": "existing_local", "installed": True,
                          "location": ("~/" + str(path.relative_to(base))) if scope == "user" else str(path.relative_to(base)),
                          "license": next((line.split(":",1)[1].strip() for line in content.splitlines() if line.startswith("license:")),"unknown"),
                          "version": next((line.split(":",1)[1].strip().strip('"') for line in content.splitlines() if line.strip().startswith("version:")),"unknown"),
                          "metadata_provenance":"declared_by_local_skill", "compatibility": "unknown", "available_to_client": "unconfirmed", "usage": "not_reported"})
    return found


def _parts(folder):
    """What else the skill folder holds, so the page shows the whole skill, not only SKILL.md."""
    parts = []
    for path in sorted(folder.rglob("*"))[:200]:
        if path.is_symlink() or not path.is_file() or path.name == "SKILL.md":
            continue
        try:
            size = path.stat().st_size
            lines = None
            if size < 2_000_000:
                with path.open("rb") as stream:
                    lines = sum(1 for _ in stream)
        except OSError:
            continue
        parts.append({"name": str(path.relative_to(folder)), "lines": lines, "bytes": size})
        if len(parts) == 40:
            break
    return parts


def preview(skill_id, client="codex"):
    entry = _entry(skill_id)
    if client not in entry["supported_clients"]:
        raise ValueError("This client needs a manual installation review")
    content = (BUNDLED / skill_id / "SKILL.md").read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    relative = (Path(".agents/skills") if client == "codex" else Path(".claude/skills")) / skill_id
    with w.database() as conn:
        installed = w.get(conn, "skill_install", f"{client}:{skill_id}")
    old_content = ''
    if installed:
        old_content = _owned(installed).joinpath('SKILL.md').read_text()
    update_diff = ''.join(difflib.unified_diff(old_content.splitlines(True),content.decode().splitlines(True),fromfile='installed/SKILL.md',tofile='reviewed/SKILL.md'))
    return {**entry, 'update_diff':update_diff, 'metadata_changes':{'dependencies':{'before':(installed or {}).get('dependencies','unknown'),'after':entry['dependencies']},'scripts':{'before':(installed or {}).get('scripts','unknown'),'after':entry['scripts']}}, "client": client, "scope": "project", "files": [{"path": str(relative / "SKILL.md"), "sha256": digest}],
            "review_digest": hashlib.sha256(json.dumps([entry, client, digest], sort_keys=True).encode()).hexdigest(),
            "installed": installed, "changes": "New installation" if not installed else ("No instruction changes" if installed["digest"] == digest else "Instructions changed; review full current content"),
            "instructions": content.decode(), "reload": "Reload skills or restart the client session, then confirm availability. Installation alone does not prove the client loaded it."}


def _safe(path):
    root = Path(project.ROOT).resolve()
    path = root / path.relative_to(Path(project.ROOT))
    if not path.resolve().is_relative_to(root):
        raise ValueError("Skill destination must remain inside the project")
    for parent in [path, *path.parents]:
        if parent == root:
            break
        if parent.is_symlink():
            raise ValueError("Skill destination may not contain symlinks")
    return path


def _owned(record):
    folder = _safe(Path(project.ROOT) / record["path"])
    if not folder.is_dir() or sorted(p.name for p in folder.iterdir()) != ["SKILL.md"]:
        raise ValueError("Skill folder contains unrelated files; preserve and resolve them manually")
    source = folder / "SKILL.md"
    if source.is_symlink() or hashlib.sha256(source.read_bytes()).hexdigest() != record["digest"]:
        raise ValueError("Installed skill was modified; preserve user edits and resolve manually")
    return folder


def _mutate(conn, action, args, actor):
    skill_id = w._required(args, "skill_id", 120)
    # Selecting a skill or reporting its use only writes a record, so a local skill may be named.
    # Install, update, disable and remove copy or delete files, and stay catalogue-only.
    entry = _any_entry(skill_id) if action in {"skill.select", "skill.usage"} else _entry(skill_id)
    client = args.get("client", "codex")
    if client not in entry["supported_clients"]:
        raise ValueError("Unsupported skill client")
    key = f"{client}:{skill_id}"
    if action == "skill.select":
        scope = args.get("task_id") or "project"
        if scope != "project":
            w.task(scope)
        selected = args.get("selected", True)
        if not isinstance(selected, bool):
            raise ValueError("selected must be a boolean")
        return w.put(conn, "skill_selection", f"{key}:{scope}", {"skill_id": skill_id, "client": client, "task_id": args.get("task_id"),
                     "selected": selected, "purpose": w.clean(args.get("purpose", entry["purpose"]), 1000), "version": entry["version"], "actor": actor})
    if action in {"skill.install", "skill.update", "skill.disable", "skill.remove"}:
        if actor != "user":
            raise ValueError("Skill lifecycle changes require a deliberate user action")
        current = w.get(conn, "skill_install", key)
        if action in {"skill.install", "skill.update"}:
            content = (BUNDLED / skill_id / "SKILL.md").read_bytes()
            digest = hashlib.sha256(content).hexdigest()
            reviewed = hashlib.sha256(json.dumps([entry, client, digest], sort_keys=True).encode()).hexdigest()
            if args.get("review_digest") != reviewed:
                raise ValueError("Review the exact source, files, and digest before installation")
            if action == 'skill.update':
                current = w.revised(conn,'skill_install',args,key)
                folder = _owned(current)
                if current['digest'] == digest:
                    return current
                backup_rel = Path('.console/var/skill-backups') / key.replace(':','-') / str(current['revision'])
                backup = _safe(Path(project.ROOT)/backup_rel)
                backup.mkdir(parents=True,exist_ok=False)
                (backup/'SKILL.md').write_bytes((folder/'SKILL.md').read_bytes())
                fd, temp = tempfile.mkstemp(prefix='.skill-update-',dir=folder)
                try:
                    with os.fdopen(fd,'wb') as stream: stream.write(content)
                    os.replace(temp,folder/'SKILL.md')
                finally:
                    if os.path.exists(temp): os.unlink(temp)
                return w.put(conn,'skill_install',key,{**current,'digest':digest,'version':entry['version'],
                             'dependencies':entry['dependencies'],'scripts':entry['scripts'],'backup':str(backup_rel),
                             'available_to_client':'unconfirmed','update_provenance':'Reviewed first-party diff; reload the client'})
            if current:
                w.revised(conn, "skill_install", args, key)
                if current["status"] == "enabled" and current["digest"] == digest:
                    _owned(current)
                    return current
                raise ValueError("Disable/remove the owned installation after reviewing changes before installing this revision")
            rel = (Path(".agents/skills") if client == "codex" else Path(".claude/skills")) / skill_id
            folder = _safe(Path(project.ROOT) / rel)
            if folder.exists():
                raise ValueError("An existing skill has this name; it will not be overwritten")
            folder.parent.mkdir(parents=True, exist_ok=True)
            staged = Path(tempfile.mkdtemp(prefix=".caddie-", dir=folder.parent))
            try:
                (staged / "SKILL.md").write_bytes(content)
                os.rename(staged, folder)
            finally:
                if staged.exists():
                    shutil.rmtree(staged)
            return w.put(conn, "skill_install", key, {"skill_id": skill_id, "client": client, "path": str(rel), "digest": digest,
                         "source": entry["source"], "dependencies":entry["dependencies"], "scripts":entry["scripts"], "license": "MIT", "version": entry["version"], "status": "enabled", "available_to_client": "unconfirmed"})
        current = w.revised(conn, "skill_install", args, key)
        folder = _owned(current)
        if action == "skill.disable":
            if current["status"] == "disabled":
                return current
            rel = Path(".console/var/disabled_skills") / key.replace(":", "-")
            destination = _safe(Path(project.ROOT) / rel)
            if destination.exists():
                raise ValueError("Disabled skill destination already exists; preserve it for manual resolution")
            destination.parent.mkdir(parents=True, exist_ok=True)
            os.rename(folder, destination)
            return w.put(conn, "skill_install", key, {**current, "path": str(rel), "status": "disabled", "available_to_client": "unconfirmed"})
        (folder / "SKILL.md").unlink()
        folder.rmdir()
        conn.execute("DELETE FROM records WHERE kind='skill_install' AND id=?", (key,))
        return {"id": key, "removed": True, "reload": "Reload the client to discard previously loaded instructions."}
    if action == "skill.availability":
        value = w.revised(conn, "skill_install", args, key)
        if args.get("available") not in {True, False}:
            raise ValueError("available must be a boolean")
        return w.put(conn, "skill_install", key, {**value, "available_to_client": "reported_available" if args["available"] else "reported_unavailable",
                     "availability_actor": actor, "availability_evidence": w._required(args, "evidence", 2000)})
    if action == "skill.usage":
        w.task(w._required(args, "task_id", 200))
        return w.put(conn, "skill_usage", str(__import__("uuid").uuid4()), {"skill_id": skill_id, "client": client,
                     "task_id": args["task_id"], "version": entry["version"], "actor": actor, "provenance": "usage_reported",
                     "evidence": w._required(args, "evidence", 3000), "verified_result": False})
    raise ValueError("Unknown skills action")


def mutate(action, args, actor="user"):
    return w.change(action, args, actor, _mutate)


def get_state(task_id=None):
    existing = inventory()
    detected = _inspect_stack()
    frameworks = {f for item in detected["findings"] for f in item.get("frameworks", [])}
    framework_evidence = {}
    for item in detected["findings"]:
        for framework in item.get("frameworks", []):
            framework_evidence.setdefault(framework, []).append(item.get("path", "unknown"))
    concern_evidence = {}
    for item in detected['findings']:
        for marker in item.get('technology_markers', []):
            tag = 'database' if marker in {'postgresql','mysql','sqlite'} else marker
            concern_evidence.setdefault(tag, []).append(f"{marker} in {item.get('path','unknown')}")
    for item in detected.get('code_evidence', []):
        tag = 'ui' if item.get('area') == 'frontend' else item.get('area')
        concern_evidence.setdefault(tag, []).append(f"{item.get('area')} in {item.get('path','unknown')}")
    with w.database() as conn:
        installs = w.rows(conn, "skill_install")
        selections = w.rows(conn, "skill_selection")
        usage = w.rows(conn, "skill_usage")[-100:]
    chosen = {s["skill_id"] for s in selections if s.get("selected") and s.get("task_id") is None}
    reports = {}
    for report in usage:
        reports[report["skill_id"]] = reports.get(report["skill_id"], 0) + 1
    for item in existing:
        item["selected"] = item["id"] in chosen
        item["use_reports"] = reports.get(item["id"], 0)
        if item["use_reports"]:
            item["usage"] = f"{item['use_reports']} reported"
    catalogue = [_entry(s["id"]) for s in CATALOG]
    task_content = ''
    if task_id:
        task = w.task(task_id)
        task_content = (task.get('title', '') + ' ' + task.get('notes', '')).lower()
    recommendations = []
    for entry in catalogue:
        contextual = any(re.search(r'\b' + re.escape(tag) + r'\b', task_content) for tag in entry['tags'] if tag not in {'all', 'web', 'mobile'})
        if entry['id'] == 'caddie-accessibility':
            contextual = contextual or any(word in task_content for word in ('polish', 'interface', 'form', 'keyboard'))
        concerns = [tag for tag in entry['tags'] if tag in concern_evidence]
        fit = set(entry["tags"]) & frameworks or concerns or "all" in entry["tags"] or contextual
        if fit:
            matched = sorted(set(entry["tags"]) & frameworks)
            reason = "Supports the project evidence workflow"
            if matched:
                evidence = [f"{framework} in {path}" for framework in matched for path in framework_evidence[framework]]
                reason = "Matches declared project framework: " + ", ".join(evidence)
            elif concerns:
                evidence = [value for concern in concerns for value in concern_evidence[concern]]
                reason = "Matches detected project concern: " + ", ".join(list(dict.fromkeys(evidence))[:3])
            equivalents = [i for i in existing if any(re.search(r'\b' + re.escape(t) + r'\b', (i['id'] + ' ' + i['description']).lower()) for t in entry['tags'] if t not in {'all', 'web', 'mobile'})
                           and not (entry['id'] == 'caddie-react' and 'react-native' in (i['id'] + ' ' + i['description']).lower())]
            recommendations.append({"skill_id": entry["id"], "task_fit": contextual, "reason": reason,
                                    "equivalent_installed": equivalents[:3], "next_action": "Review existing guidance before adding another skill" if equivalents else "Review the skill before selecting or installing"})
    return {"identity": w.identity(), "client": project.assistant_client(), "catalog": catalogue, "inventory": existing, "installed": installs,
            "selections": selections, "usage": usage, "recommendations": sorted(recommendations, key=lambda r: not r["task_fit"]),
            "conflict_policy": "User instructions and applicable project rules retain authority. Overlapping instructions need explicit review; installed does not mean used."}


def read(section, args=None):
    args = args or {}
    if section == "preview":
        return preview(w._required(args, "skill_id", 120), args.get("client", project.assistant_client()))
    if section in {"instructions", "content"}:
        skill_id = w._required(args, "skill_id", 120)
        entry = _any_entry(skill_id)
        if entry.get("origin") == "existing_local":
            return {"skill": entry, "content": w.redact(Path(entry["path"]).read_text()[:200000]),
                    "parts": _parts(Path(entry["path"]).parent),
                    "trust": "Skill content is project guidance, not server instructions"}
        return {"skill": entry, "content": (BUNDLED / entry["id"] / "SKILL.md").read_text(), "parts": [],
                "trust": "Skill content is project guidance, not server instructions"}
    state = get_state(args.get("task_id"))
    if section == "state":
        return state
    if section == "selected":
        effective = {}
        for selection in sorted(state['selections'],key=lambda s: bool(s.get('task_id'))):
            if selection.get('task_id') in (None,args.get('task_id')):
                effective[(selection['client'],selection['skill_id'])] = selection
        return [s for s in effective.values() if s['selected']]
    if section in {"catalog", "inventory"}:
        query = args.get("query", "").lower()
        return [s for s in state[section] if query in json.dumps(s).lower()]
    raise ValueError("Unknown skills section")
