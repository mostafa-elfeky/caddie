"""Requirement-led architecture advice, with explicit uncertainty and versioned decisions."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import subprocess
from pathlib import Path

import bootstrap
import project
import workspace as w

SOURCES = {
    "sqlite": {"url": "https://www.sqlite.org/whentouse.html", "title": "SQLite: appropriate uses", "version": "living documentation", "reviewed": "2026-09-12"},
    "transactions": {"url": "https://www.postgresql.org/docs/17/transaction-iso.html", "title": "PostgreSQL transaction isolation", "version": "17", "reviewed": "2026-09-12"},
    "offline": {"url": "https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API/Using_Service_Workers", "title": "MDN: using service workers", "version": "Web API; test target browsers", "reviewed": "2026-09-12"},
    "rendering": {"url": "https://nextjs.org/docs/app/getting-started/server-and-client-components", "title": "Next.js: server and client components", "version": "living documentation; verify installed major", "reviewed": "2026-09-12"},
}
SOURCES.update({
    'auth': {'url':'https://docs.djangoproject.com/en/5.2/topics/auth/','title':'Django authentication','version':'5.2','reviewed':'2026-09-12'},
    'jobs': {'url':'https://docs.celeryq.dev/en/v5.5.3/userguide/tasks.html','title':'Celery tasks and delivery','version':'5.5.3','reviewed':'2026-09-12'},
    'realtime': {'url':'https://developer.mozilla.org/en-US/docs/Web/API/WebSockets_API','title':'MDN WebSocket API','version':'Web API; verify target clients','reviewed':'2026-09-12'},
    'files': {'url':'https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html','title':'Amazon S3 object storage','version':'Current service documentation; verify target configuration','reviewed':'2026-09-12'},
})
QUESTIONS = [
    {"id": "actions", "question": "What should people be able to do?", "type": "text"},
    {"id": "platform", "question": "Where will they use it?", "choices": ["web", "mobile", "desktop", "unknown"]},
    {"id": "roles", "question": "Who can see or change whose information?", "type": "text"},
    {"id": "shared_data", "question": "Will several people change the same information?", "choices": ["yes", "no", "unknown"]},
    {"id": "conflicting_writes", "question": "Could two people reserve the same item or change the same record at once?", "choices": ["yes", "no", "unknown"]},
    {"id": "correctness", "question": "What must never go wrong, even when requests happen together?", "type": "text"},
    {"id": "offline", "question": "Must people keep working without internet?", "choices": ["yes", "no", "unknown"]},
    {"id": "realtime", "question": "Should other people's changes appear immediately?", "choices": ["yes", "no", "unknown"]},
    {"id": "background_work", "question": "Are there uploads or jobs that may take minutes or longer?", "choices": ["yes", "no", "unknown"]},
    {"id": "public_search", "question": "Should public pages appear in search engines?", "choices": ["yes", "no", "unknown"]},
    {"id": "integrations", "question": "Which external services or files are needed?", "type": "text"},
    {"id": "registered_users", "question": "How many accounts are expected? Leave blank if unknown.", "type": "number"},
    {"id": "active_users", "question": "How many people may be active during a busy period?", "type": "number"},
    {"id": "concurrent_operations", "question": "How many actions may happen at the same time?", "type": "number"},
    {"id": "hosting", "question": "Where can the app run? Include any restrictions, or say unknown.", "type": "text"},
    {"id": "budget", "question": "What ongoing hosting cost is acceptable? Include currency, or say unknown.", "type": "text"},
    {"id": "maintenance", "question": "Who will maintain it, and how much complexity can they manage?", "type": "text"},
]

CODE_SUFFIXES = {'.py', '.java', '.kt', '.ts', '.tsx', '.js', '.jsx', '.sql', '.dart',
                 '.prisma', '.yaml', '.yml', '.html', '.css', '.scss', '.vue'}
GENERATED_PARTS = {'.git', '.console', 'node_modules', 'dist', 'build', 'outputs', 'coverage', '.venv',
                   '__pycache__', 'vendor'}
AREA_FILE_BUDGET = 120
CLEAN_FILE_BUDGET = 400
INTERFACE_FILE_BUDGET = 240
TOTAL_FILE_BUDGET = 1500

MARKERS = {
    'backend': r'@RestController|@Controller|@RequestMapping|@GetMapping|@PostMapping|\bFlask\s*\(|\bFastAPI\s*\(|\bexpress\s*\(',
    'frontend': r'\bReactDOM\.|\bcreateRoot\s*\(|\bMaterialApp\s*\(|\bWidgetsApp\s*\(|<main\b',
    'database': r'sqlite3?\.connect|postgresql|@Transactional|CREATE\s+UNIQUE|\bUNIQUE\b|transaction\.atomic',
    'identity': r'@PreAuthorize|@AuthenticationPrincipal|@Secured|@RolesAllowed|SecurityContextHolder|permission_classes|django\.contrib\.auth|row.level.security|requireAuth',
    'jobs': r'Celery\(|@shared_task|@Scheduled|BullMQ|create_worker|job_queue',
    'files': r'put_object|upload_file|S3Client|storage\.from|FileSystemStorage',
    'realtime': r'WebSocket|socket\.io|EventSource|ServerSentEvent',
}
AREA_HINTS = {
    'backend': ('controller', 'route', 'api', 'endpoint', 'handler', 'server'),
    'frontend': ('component', 'screen', 'page', 'view', 'widget', 'app'),
    'database': ('database', 'migration', 'schema', 'repository', 'entity', 'model', 'dao', 'db'),
    'identity': ('auth', 'security', 'identity', 'permission', 'session', 'user', 'controller'),
    'jobs': ('worker', 'job', 'queue', 'task', 'schedule', 'cron'),
    'files': ('storage', 'upload', 'file', 'object', 'blob', 'asset'),
    'realtime': ('socket', 'realtime', 'event', 'stream', 'sse'),
}


def _generated(name):
    path = Path(name)
    lowered = name.lower()
    return (any(part.lower() in GENERATED_PARTS or part.startswith('.') for part in path.parts)
            or any(part.lower() in {'test', 'tests', 'fixtures', '__tests__'} for part in path.parts)
            or lowered.endswith(('.g.dart', '.freezed.dart', '.min.js', '.min.css'))
            or re.search(r'(?:^|/)[^/]*(?:_test|\.test|\.spec)\.[^/]+$', lowered) is not None
            or re.search(r'\.pb\.[^.]+$', lowered) is not None)


def _candidate_names(root):
    tracked = set()
    try:
        result = subprocess.run(['git', '-C', str(root), 'ls-files', '-c', '-z'], capture_output=True,
                                timeout=5, check=True)
        tracked = {name for name in result.stdout.decode(errors='replace').split('\0') if name}
        result = subprocess.run(['git', '-C', str(root), 'ls-files', '-c', '-o', '--exclude-standard', '-z'],
                                capture_output=True, timeout=5, check=True)
        names = result.stdout.decode(errors='replace').split('\0')
    except (OSError, subprocess.SubprocessError):
        names = []
        for parent, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d.lower() not in GENERATED_PARTS]
            names.extend(str((Path(parent) / name).relative_to(root)) for name in files)
            if len(names) > 5000:
                break
    candidates = []
    for name in dict.fromkeys(names):
        path = root / name
        if (not name or _generated(name) or path.suffix.lower() not in CODE_SUFFIXES
                or name.startswith('tools/console/') or not path.is_file()
                or not path.resolve().is_relative_to(root)):
            continue
        try:
            size = path.stat().st_size
        except OSError:
            continue
        if size <= 150000:
            candidates.append({'name': name, 'path': path, 'size': size, 'tracked': name in tracked})
    return candidates


def _score(candidate, area):
    name = candidate['name'].lower()
    suffix = candidate['path'].suffix.lower()
    score = sum(25 for hint in AREA_HINTS[area] if hint in name)
    if area == 'database' and suffix in {'.sql', '.prisma'}:
        score += 90
    if area == 'identity' and any(word in name for word in ('controller', 'route', 'api')):
        score += 20
    if area == 'jobs' and any(word in name for word in ('worker', 'schedule', 'queue')):
        score += 30
    if area == 'realtime' and any(word in name for word in ('socket', 'event', 'stream')):
        score += 30
    if suffix in {'.java', '.kt', '.py', '.sql', '.ts', '.tsx'}:
        score += 5
    return score


def _line(content, offset):
    return content.count('\n', 0, offset) + 1


def _finding(category, severity, name, line, what, why):
    return {'category': category, 'severity': severity, 'file': name, 'line': line,
            'what': what, 'why_it_matters': why,
            'provenance': 'observed_code_marker_not_runtime_verification'}


SEVERITY_ORDER = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3, 'info': 4}


def _bounded_findings(findings, limit):
    ordered = sorted(findings, key=lambda item: (SEVERITY_ORDER.get(item['severity'], 99),
                                                  item['file'], item['line'], item['category']))
    returned = ordered[:limit]
    return returned, {'total_found': len(ordered), 'returned_count': len(returned),
                      'limit': limit, 'truncated': len(ordered) > len(returned)}


def _looks_like_real_credential(value):
    known_shape = re.fullmatch(
        r'(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[A-Z0-9]{16}|'
        r'eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}|'
        r'[A-Za-z0-9+/]{40,}={0,2})', value)
    if known_shape:
        return True
    if len(value) < 24:
        return False
    frequencies = {character: value.count(character) / len(value) for character in set(value)}
    entropy = -sum(frequency * math.log2(frequency) for frequency in frequencies.values())
    return entropy >= 3.5


def _clean_code_findings(scanned):
    findings = []
    secret = re.compile(r'''(?im)\b(api[_-]?key|secret|access[_-]?token|password)\b\s*[:=]\s*["']([^"'\n]{12,})["']''')
    placeholders = re.compile(r'example|sample|fixture|dummy|replace|change.?me|your[_-]|\$\{|process\.env|os\.environ', re.I)
    development_value = re.compile(r'^(?:dev|local|test|testing|stage|staging)[-_]', re.I)
    for item, content in scanned:
        name, lower = item['name'], item['name'].lower()
        test_like = any(part in lower for part in ('/test', '/spec', '/fixture', '/example', '/sample', 'mock'))
        if item['tracked'] and not test_like:
            for match in secret.finditer(content):
                value = match.group(2).strip()
                if placeholders.search(value) or development_value.search(value):
                    continue
                if _looks_like_real_credential(value):
                    findings.append(_finding('committed_credential', 'critical', name, _line(content, match.start()),
                            'A value shaped like a real credential is committed directly in this source file.',
                            'Anyone who can read the repository may be able to use it, so revoke it and move the replacement to protected configuration immediately.'))
                else:
                    findings.append(_finding('credential_like_constant', 'medium', name, _line(content, match.start()),
                            'A non-placeholder credential-like constant is stored directly in this source file.',
                            'Confirm whether it grants access; if it does, revoke it and move the replacement to protected configuration.'))
        swallowed = []
        swallowed.extend(re.finditer(r'(?m)^\s*except\s*(?:\([^\n]*\))?\s*:\s*(?:#.*\n\s*)?(?:pass|continue)\s*(?:#.*)?$', content))
        swallowed.extend(re.finditer(r'catch\s*\([^)]*\)\s*\{\s*\}', content, re.S))
        swallowed.extend(re.finditer(r'\.catch\s*\(\s*(?:\([^)]*\)|[A-Za-z_$][\w$]*)?\s*=>\s*\{\s*\}\s*\)', content, re.S))
        for match in swallowed[:4]:
            findings.append(_finding('discarded_error', 'high', name, _line(content, match.start()),
                'This catches an error and then does nothing with it.',
                'A real failure can disappear without telling the user or leaving enough information to diagnose it.'))
        for pattern in (r'\bdebugger\s*;', r'\bSystem\.out\.print(?:ln)?\s*\(', r'\.printStackTrace\s*\('):
            for match in list(re.finditer(pattern, content))[:3]:
                if not test_like:
                    findings.append(_finding('debug_output', 'medium', name, _line(content, match.start()),
                        'A debugging statement remains in code that can be shipped.',
                        'It can expose internal details in logs and makes real operational messages harder to notice.'))
    return findings


def _interface_findings(scanned):
    findings = []
    tokenized = any(re.search(r'--[\w-]*(?:color|background|foreground)[\w-]*\s*:', content, re.I)
                    for _, content in scanned)
    for item, content in scanned:
        name = item['name']
        suffix = item['path'].suffix.lower()
        visible = re.sub(r'<!--.*?-->|\{\s*/\*.*?\*/\s*\}|/\*.*?\*/',
                         lambda match: ' ' * len(match.group(0)), content, flags=re.S)
        if suffix in {'.html', '.tsx', '.jsx', '.vue'}:
            for match in list(re.finditer(r'<img\b[^>]*>', visible, re.I | re.S))[:8]:
                if not re.search(r'\balt\s*=', match.group(0), re.I):
                    findings.append(_finding('image_missing_alt', 'high', name, _line(content, match.start()),
                        'This image has no text alternative.',
                        'People using a screen reader cannot tell what the image communicates.'))
            for match in list(re.finditer(r'<button\b([^>]*)>(.*?)</button\s*>', visible, re.I | re.S))[:12]:
                attrs, body = match.group(1), re.sub(r'<[^>]+>', '', match.group(2)).strip()
                if not body and not re.search(r'\b(?:aria-label|aria-labelledby|title)\s*=', attrs, re.I):
                    findings.append(_finding('control_missing_name', 'high', name, _line(content, match.start()),
                        'This button has no visible text or accessible name.',
                        'People using a screen reader may hear only “button” and cannot know what it does.'))
        # A fixed element width is a declaration, not the `width` suffix inside
        # min-width/max-width or a matchMedia query. Requiring a CSS declaration
        # boundary keeps responsive constraints and breakpoints out.
        for match in list(re.finditer(r'(?:^|[;{]\s*)width\s*:\s*(\d{3,})px', visible,
                                      re.I | re.M))[:6]:
            if int(match.group(1)) >= 768:
                findings.append(_finding('fixed_width', 'medium', name, _line(content, match.start()),
                    f'This interface fixes an element at {match.group(1)} pixels wide.',
                    'On a narrower window or larger text setting, content can overflow instead of reflowing.'))
        if tokenized and suffix in {'.html', '.tsx', '.jsx', '.vue'}:
            for match in list(re.finditer(r'(?:style\s*=|style\s*=\s*\{\{)[^>\n]{0,160}\b(?:color|backgroundColor)\s*:\s*["\']#[0-9a-f]{3,8}', visible, re.I))[:4]:
                findings.append(_finding('hardcoded_color', 'low', name, _line(content, match.start()),
                    'This interface hardcodes a colour even though the project defines reusable colour tokens.',
                    'Theme and contrast fixes can miss this one-off value and leave this control inconsistent or hard to read.'))
    return findings


def _requirements(values):
    if not isinstance(values, dict):
        raise ValueError("requirements must be an object")
    if set(values) - {q["id"] for q in QUESTIONS}:
        raise ValueError("Unknown requirement field")
    result = {}
    for question in QUESTIONS:
        name, value = question["id"], values.get(question["id"])
        if value in (None, "", "unknown", "I don't know"):
            result[name] = None if question.get("type") == "number" else "unknown"
        elif question.get("type") == "number":
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"{name} must be a nonnegative integer or unknown")
            result[name] = value
        elif question.get("choices"):
            if value not in question["choices"]:
                raise ValueError(f"Invalid choice for {name}")
            result[name] = value
        else:
            result[name] = w.clean(value, 2000)
    return result


def inspect_stack():
    detected = bootstrap.inspect(project.ROOT)
    facts = detected["findings"]
    root = Path(project.ROOT).resolve()
    # Filenames/declarations are evidence of configuration, not proof of runtime behavior.
    for name, category in (("Dockerfile", "container"), ("docker-compose.yml", "deployment"),
                           ("compose.yaml", "deployment"), ("requirements.txt", "python"),
                           ("pom.xml", "java"), ("build.gradle", "java"), ("Cargo.toml", "rust"),
                           ("go.mod", "go"), ("prisma/schema.prisma", "database")):
        path = root / name
        if path.is_file() and path.resolve().is_relative_to(root):
            content = path.read_text(errors="replace")[:50000]
            facts.append({"path": name, "category": category, "sha256": hashlib.sha256(content.encode()).hexdigest(),
                          "technology_markers": [t for t in ("postgresql", "sqlite", "mysql", "redis", "mongodb") if t in content.lower()],
                          "provenance": "observed_declaration"})
    for fact in facts:
        fact.setdefault('file', fact.get('path', 'unknown'))
        fact.setdefault('line', 1)
        fact.setdefault('severity', 'info')
        fact.setdefault('what', 'This project file declares part of the application stack.')
        fact.setdefault('why_it_matters', 'It helps identify what the project is built with, but a declaration does not prove that the application works correctly.')
        fact.setdefault('provenance', 'observed_declaration')
    candidates = _candidate_names(root)
    selected = {}
    area_names = {}
    for area in MARKERS:
        ranked = sorted(candidates, key=lambda item: (-_score(item, area), item['name']))[:AREA_FILE_BUDGET]
        area_names[area] = {item['name'] for item in ranked}
        for item in ranked:
            selected[item['name']] = item
    clean_ranked = sorted(candidates, key=lambda item: (
        -sum(word in item['name'].lower() for word in ('config', 'setting', 'secret', 'credential', 'auth', 'environment')),
        -int(item['tracked']), -item['size'], item['name']))[:CLEAN_FILE_BUDGET]
    interface_ranked = sorted((item for item in candidates if item['path'].suffix.lower() in
                               {'.html', '.tsx', '.jsx', '.vue', '.css', '.scss'}),
                              key=lambda item: (-_score(item, 'identity'), item['name']))[:INTERFACE_FILE_BUDGET]
    for item in clean_ranked + interface_ranked:
        selected[item['name']] = item
    selected_items = sorted(selected.values(), key=lambda item: item['name'])[:TOTAL_FILE_BUDGET]
    scanned = []
    for item in selected_items:
        try:
            scanned.append((item, item['path'].read_text(errors='replace')))
        except OSError:
            continue
    evidence = []
    area_counts = {area: 0 for area in MARKERS}
    evidence_text = {
        'backend': ('This file declares a backend request handler.', 'It shows where requests enter the application, but does not prove that validation, permissions, or failure handling work.'),
        'frontend': ('This file declares an interactive user-interface element.', 'It shows that the project has a user interface, but does not prove that the interface is usable or accessible.'),
        'database': ('This file declares database, transaction, or uniqueness behavior.', 'It shows that data safeguards were written down here, but only an exercised write path can prove that they protect real updates.'),
        'identity': ('This file declares an authentication or authorisation check.', 'It shows a visible access-control boundary, but does not prove that every sensitive path is protected.'),
        'jobs': ('This file declares work that can run outside a normal request.', 'Background work can retry or overlap, so its recovery and duplicate-handling behavior still need to be exercised.'),
        'files': ('This file declares external or durable file storage.', 'Stored files need access, retention, deletion, and recovery checks before they can be treated as safe.'),
        'realtime': ('This file declares a live-update connection.', 'Live connections can disconnect or deliver updates out of order, so reconnect and permission behavior still need testing.'),
    }
    for item, content in scanned:
        name = item['name']
        for area, pattern in MARKERS.items():
            if name not in area_names[area] or area_counts[area] >= 12:
                continue
            matches = list(re.finditer(pattern, content, re.I))
            if matches:
                match = matches[0]
                evidence.append({'area':area,'path':name,'file':name,'line':_line(content, match.start()),
                                 'marker':match.group(0), 'occurrences': len(matches), 'severity': 'info',
                                 'what': evidence_text[area][0], 'why_it_matters': evidence_text[area][1],
                                 'provenance':'observed_code_marker_not_runtime_verification'})
                area_counts[area] += 1
    clean_scanned = [(item, content) for item, content in scanned if item['name'] in {x['name'] for x in clean_ranked}]
    interface_scanned = [(item, content) for item, content in scanned if item['name'] in {x['name'] for x in interface_ranked}]
    clean_code_findings, clean_code_summary = _bounded_findings(_clean_code_findings(clean_scanned), 20)
    interface_findings, interface_summary = _bounded_findings(_interface_findings(interface_scanned), 30)
    return {"findings": facts, "code_evidence": evidence,
            "clean_code_findings": clean_code_findings, "clean_code_summary": clean_code_summary,
            "interface_findings": interface_findings, "interface_summary": interface_summary,
            "inspected_code_files": len(scanned), "recipes": detected["recipes"],
            "scan_limits": {"per_marker_area_files": AREA_FILE_BUDGET, "clean_code_files": CLEAN_FILE_BUDGET,
                            "interface_files": INTERFACE_FILE_BUDGET, "total_files": TOTAL_FILE_BUDGET,
                            "maximum_file_bytes": 150000},
            "scope": "Bounded static inspection; observed declarations and code markers are not runtime verification"}


def assess(requirements, observed):
    values = (requirements or {}).get("values", {})
    matrix = []
    def add(area, requirement, recommendation, limitation, sources=(), status="insufficient_evidence", validation="Exercise the requirement in the selected environment"):
        if validation == 'Exercise the requirement in the selected environment':
            validation = {
                'backend':'Create and update the intended record through the real client/API. Verify validation errors, unauthorized requests, record-level access, and unavailable-dependency behavior.',
                'frontend':'Open a direct route, navigate by keyboard, submit valid and invalid inputs, and reload the page. Verify expected content, focus, saved state, and error recovery on the selected platform.',
                'identity':'Use an allowed user, a signed-out session, and a different user. Verify that protected records cannot be read or changed across the defined role/ownership boundaries.',
                'deployment':'After the hosting target is selected, verify the actual preview/readiness URL, required configuration, restart persistence, backup recovery, and documented data/schema rollback limits. Record blocked while the target is unknown.',
                'offline':'Create and edit data without network access, restart, reconnect, and verify persistence, queued changes, and the chosen conflict rule.',
                'files':'Upload an allowed file, reject disallowed type/size and unauthorized access, verify retention/deletion, and restore a representative file from backup.',
                'database':'Create, update, and reload representative records; interrupt a write and verify transactional consistency and backup recovery under the recorded write strategy.'
            }.get(area, 'Define an observable result for this capability before recording a passing check.')
        matrix.append({"area": area, "requirement_ids": requirement, "recommendation": recommendation,
                       "status": "insufficient_evidence", "proposal_status": status, "limitation": limitation, "sources": [SOURCES[s] for s in sources],
                       "provenance": "rule_based_proposal", "validation": validation,
                       "cost": {"amount": None, "currency": None, "as_of": "2026-09-12", "status": "unknown; obtain target-specific quote"}})
    if values.get("conflicting_writes") == "yes":
        add("database", ["shared_data", "conflicting_writes", "correctness"],
            "Use transactions and database constraints for competing writes; compare the current database with PostgreSQL before choosing a migration.",
            "SQLite can remain suitable behind one server with short serialized writes. Multiple direct writers over a network need a different access/deployment strategy.",
            ["sqlite", "transactions"], "suitable_with_changes",
            "Send simultaneous reservations for one item; verify exactly one succeeds, failures retry safely, and measured latency meets the stated target.")
    elif values.get("offline") == "yes" and values.get("shared_data") == "no":
        add("database", ["offline", "shared_data"], "Consider device-local storage such as SQLite for an offline single-device application.",
            "Sharing or synchronizing data later requires a separate conflict and synchronization design.", ["sqlite"], "suitable",
            "Create and edit records offline, restart the device/application, and verify persistence and backup recovery.")
    else:
        add("database", ["shared_data", "conflicting_writes"], "Preserve the current storage until data-sharing and write patterns are known.",
            "User totals alone do not establish database capacity.", ["sqlite", "transactions"])
    add('backend', ['actions','platform','roles','maintenance'],
        'Keep an existing backend when it meets access and data requirements. For a new shared-data web app compare a framework-integrated API with a separate Django service.',
        'A separate service adds deployment, API versioning and authorization boundaries; framework-integrated routes may already meet the need.', ['auth','rendering'])
    if values.get('public_search') != 'yes':
        add('frontend',['platform','offline','realtime'],'Preserve the detected UI framework. For a new app, compare a web UI with a native client only when device or offline requirements justify it.',
            'Device API and offline behavior must be tested on the selected platform; do not change frameworks to accommodate a skill.', ['offline'])
    if values.get('integrations') not in (None,'unknown','') or values.get('background_work')=='yes':
        add('files',['integrations','background_work','hosting'],'Compare application-local files with private object storage for shared or long-lived uploads.',
            'Local files need shared access, backup and durable disk planning. Object storage adds network, permissions, lifecycle policies and provider cost.', ['files'])
    if values.get("offline") == "yes":
        add("offline", ["offline", "platform", "shared_data"],
            "Define local persistence, queued changes, reconnect behavior, and conflict resolution; web apps may use service workers for offline resources.",
            "Offline resource caching does not by itself synchronize edits. Test platform/browser support and data-loss paths.", ["offline"], "suitable_with_changes")
    if values.get("public_search") == "yes":
        add("frontend", ["public_search", "platform"], "Ensure public content has crawlable rendering and metadata. Evaluate existing framework prerendering/server-rendering options.",
            "Client rendering alone is not evidence of an inherent framework mismatch; validate the actual generated response.", ["rendering"], "suitable_with_changes",
            "Fetch a public URL without JavaScript and inspect primary content, metadata, status codes, links, and canonical URLs.")
    if values.get("realtime") == "yes":
        add("realtime", ["realtime", "shared_data"], "Specify update delivery, ordering, reconnect, and conflict behavior before selecting transport.",
            "No transport or capacity recommendation is verified from these manifests; an implementation and version-specific source are needed.", validation="Use two clients; disconnect one, edit concurrently, reconnect, and verify convergence and authorization.")
    if values.get("background_work") == "yes":
        add("jobs", ["background_work", "integrations"], "Plan durable job state, bounded workers, cancellation, retries, and file retention.",
            "A web request timeout is not a durable job system. The existing runtime's worker options need inspection.", validation="Interrupt a long file job, restart its worker, and verify recovery without duplicate effects.")
    for area, ids, description in (("identity", ["roles"], "Validate authentication and record-level access boundaries."),
                                    ("deployment", ["hosting", "budget", "maintenance"], "Choose a hosting target and operational effort that meet the stated constraints.")):
        add(area, ids, description, "Implementation, environment, costs, and version support require explicit evidence.")
    present_areas = {item['area'] for item in matrix}
    observed_areas = {item['area'] for item in observed.get('code_evidence', [])}
    observed_only = {
        'jobs': (['background_work', 'integrations'], 'Review the observed background jobs for bounded concurrency, retry safety, cancellation, and recovery.',
                 'A scheduled or queued declaration does not prove that retries avoid duplicate effects.', 'jobs'),
        'files': (['integrations', 'hosting'], 'Review the observed file storage path for access control, retention, deletion, and recovery.',
                  'A storage call does not prove that private files stay private or can be restored.', 'files'),
        'realtime': (['realtime', 'shared_data'], 'Review the observed live-update path for authorization, ordering, reconnect, and backpressure behavior.',
                     'A live transport declaration does not prove safe reconnect or delivery behavior.', 'realtime'),
    }
    for area in sorted(observed_areas - present_areas):
        if area in observed_only:
            ids, recommendation, limitation, source = observed_only[area]
            add(area, ids, recommendation, limitation, [source])
    arabic = {
        'backend': ('احتفظ بالخادم الحالي إن لبّى احتياجات الوصول والبيانات. لتطبيق ويب جديد ببيانات مشتركة قارن واجهة API ضمن الإطار مع خدمة Django مستقلة.', 'الخدمة المستقلة تضيف نشرًا وحدود صلاحيات وإصدارات API. قد تكفي المسارات المدمجة في الإطار الحالي.', 'اختبر إنشاء وتعديل البيانات والصلاحيات وفشل الاعتمادات من العميل الفعلي.'),
        'files': ('قارن الملفات المحلية للتطبيق مع تخزين كائنات خاص للملفات المشتركة أو طويلة الأجل.', 'الملفات المحلية تحتاج قرصًا دائمًا ونسخًا احتياطية؛ تخزين الكائنات يضيف الشبكة والصلاحيات ودورة حياة الملفات وتكلفة المزوّد.', 'ارفع ملفًا وتحقق من الوصول المصرح والرفض لغير المصرح والاستعادة والحذف حسب سياسة الاحتفاظ.'),
        'database': ('احتفظ بالتخزين الحالي حتى تتضح مشاركة البيانات وتعارض عمليات الكتابة. أعداد المستخدمين وحدها لا تحدد قدرة قاعدة البيانات.', 'تحتاج استراتيجية الكتابة والنشر الفعلية إلى فحص؛ لا توجد قاعدة بيانات مرفوضة بسبب اسمها فقط.', 'حدّد نوع العمليات وحجم البيانات والزمن المقبول ثم اختبر حملًا ممثلًا.'),
        'offline': ('حدّد التخزين المحلي والتغييرات المنتظرة وسلوك إعادة الاتصال وحل التعارضات. يمكن لتطبيق الويب استخدام عامل خدمة لتخزين الموارد دون إنترنت.', 'تخزين موارد الواجهة دون اتصال لا يزامن تعديلات البيانات وحده. تحقّق من دعم المتصفح والمنصة ومن حالات فقد البيانات.', 'أنشئ وعدّل بيانات دون إنترنت ثم أعد الاتصال وتحقق من الحفظ وحل التعارضات.'),
        'frontend': ('وفّر محتوى عامًا وبيانات وصفية يمكن لمحركات البحث قراءتها. افحص خيارات التوليد المسبق أو العرض على الخادم في الإطار الحالي.', 'العرض في المتصفح وحده لا يثبت أن الإطار غير مناسب؛ افحص الاستجابة الفعلية قبل اقتراح تغييره.', 'اجلب صفحة عامة دون JavaScript وافحص المحتوى الأساسي والبيانات الوصفية والروابط وحالة الاستجابة.'),
        'realtime': ('حدّد تسليم التحديثات وترتيبها وإعادة الاتصال وسلوك التعديلات المتعارضة قبل اختيار وسيلة الاتصال.', 'لم تُتحقق وسيلة اتصال أو قدرة استيعاب من ملفات الإعداد؛ يلزم فحص التنفيذ ومصدر رسمي للإصدار.', 'استخدم عميلين وافصل أحدهما وعدّل بالتزامن ثم أعد الاتصال وتحقق من توافق البيانات والصلاحيات.'),
        'jobs': ('خطّط لحالة دائمة للمهام وعدد محدود من العاملين والإلغاء وإعادة المحاولة والاحتفاظ بالملفات.', 'مهلة طلب الويب ليست نظام مهام دائمًا. افحص خيارات المعالجة الخلفية في بيئة التشغيل الحالية.', 'قاطع مهمة ملفات طويلة ثم أعد تشغيل العامل وتحقق من الاستئناف دون تكرار التأثيرات.'),
        'identity': ('تحقق من تسجيل الدخول وحدود الوصول إلى سجلات كل مستخدم.', 'يلزم دليل على التنفيذ والبيئة والإصدار؛ وجود إعداد لا يثبت صحة الصلاحيات.', 'جرّب مستخدمين بأدوار مختلفة وتأكد أن كل مستخدم لا يقرأ أو يعدّل سجلات غير مصرح بها.'),
        'deployment': ('اختر وجهة استضافة وجهد صيانة يناسبان القيود المسجلة.', 'تكاليف البيئة ودعم الإصدارات يحتاجان تأكيدًا صريحًا وعرض تكلفة من الوجهة المختارة.', 'اختبر التشغيل والفشل والاستعادة في بيئة ممثلة لوجهة الاستضافة.')}
    if values.get('conflicting_writes') == 'yes':
        arabic['database'] = ('استخدم المعاملات وقيود قاعدة البيانات لعمليات الكتابة المتعارضة. قارن القاعدة الحالية مع PostgreSQL قبل اختيار الترحيل.', 'قد تظل SQLite مناسبة خلف خادم واحد بعمليات كتابة قصيرة ومتسلسلة. الكتابة المباشرة من أجهزة متعددة عبر الشبكة تحتاج استراتيجية وصول أو نشر مختلفة.', 'أرسل طلبات حجز متزامنة لنفس العنصر وتحقق أن واحدًا فقط ينجح وأن إعادة المحاولة آمنة وأن زمن الاستجابة يحقق الهدف.')
    elif values.get('offline') == 'yes' and values.get('shared_data') == 'no':
        arabic['database'] = ('فكّر في تخزين على الجهاز مثل SQLite لتطبيق يعمل دون إنترنت على جهاز واحد.', 'مشاركة البيانات أو مزامنتها لاحقًا تحتاج تصميمًا مستقلًا للتزامن وحل التعارضات.', 'أنشئ وعدّل بيانات دون اتصال وأعد تشغيل الجهاز أو التطبيق ثم تحقق من الحفظ واستعادة نسخة احتياطية.')
    alternatives = {
        'database': [('Keep current database with measured constraints','Lowest migration effort; validate its actual write/deployment strategy','sqlite'),('PostgreSQL transactional service','Operational database service, migrations and backup; relevant to shared concurrent writes','transactions')],
        'backend': [('Framework-integrated server routes','Fewer deployment components; inspect current framework configuration','rendering'),('Separate Django service','Built-in accounts and permissions; record-level authorization and extra capabilities require implementation','auth')],
        'frontend': [('Existing framework with rendering configuration','Preserves working code; test crawlable output and client interactions','rendering'),('Web UI with offline resource support','Can reuse web deployment; device capabilities and synchronization need validation','offline')],
        'identity': [('Framework authentication and sessions','Keep credentials and authorization within established backend conventions','auth'),('External identity provider integration','Adds provider dependency; validate OIDC, access boundaries, recovery and costs before selection',None)],
        'jobs': [('Database-backed durable job records and a bounded worker','Fewer infrastructure components; implement claiming, retries and recovery',None),('Celery worker with reviewed broker','Task retry/delivery options; broker operations and idempotency still required','jobs')],
        'files': [('Private files on durable application storage','Simple single-host operations; own backup, capacity and shared access',None),('Private S3-compatible object storage','External service with access/lifecycle controls; verify chosen provider rather than assume complete compatibility','files')],
        'realtime': [('Refresh/poll changes using existing API','Simple operations when latency tolerance permits; measure bandwidth',None),('WebSocket delivery','Duplex delivery; implement reconnect, backpressure and authorization','realtime')],
        'deployment': [('One local or managed application service','Start with the smallest deployment meeting constraints; obtain provider-specific costs',None),('Separate services only for a demonstrated requirement','Adds network, observability and operational boundaries; justify with measured workload',None)],
        'offline': [('Local-first client with explicit synchronization','Preserves offline actions; conflict policy and backups are required','offline'),('Online-only flow with clear offline behavior','Lower implementation burden only if requirements permit it',None)]}
    for item in matrix:
        item['options'] = [{'id':item['area']+'-'+str(index),'title':title,'tradeoffs':tradeoff,
                            'requirement_ids':item['requirement_ids'],'sources':[SOURCES[source]] if source else [],
                            'compatibility':'Verify declared version and implementation; not a qualified setup recipe',
                            'uncertainty':'Official capability reference' if source else 'Proposal requiring a selected implementation and source'}
                           for index,(title,tradeoff,source) in enumerate(alternatives.get(item['area'],[]))]
        item['observed_evidence'] = [e for e in observed.get('code_evidence',[]) if e['area']==item['area']]
        if item['observed_evidence']:
            item['status'] = 'observed_not_runtime_verified'
    for item in matrix:
        item['recommendation_ar'], item['limitation_ar'], item['validation_ar'] = arabic[item['area']]
    follow_up_by_area = {'database': 'conflicting_writes', 'identity': 'roles', 'jobs': 'background_work',
                         'files': 'integrations', 'realtime': 'realtime', 'backend': 'actions',
                         'frontend': 'platform'}
    questions_by_id = {q['id']: q for q in QUESTIONS}
    unknown = []
    for evidence in observed.get('code_evidence', []):
        question_id = follow_up_by_area.get(evidence['area'])
        if question_id and values.get(question_id) in (None, 'unknown', ''):
            unknown = [{'id': question_id, 'question': questions_by_id[question_id]['question'],
                        'file': evidence['path'], 'line': evidence['line'],
                        'reason': f"The scan found {evidence['area']} code here, but code alone cannot answer this requirement."}]
            break
    return {"requirements_revision": (requirements or {}).get("revision", 0), "matrix": matrix,
            "observed": observed, "open_questions": unknown, "provenance": "rule_based_proposal",
            "capacity": {"registered_users": values.get("registered_users"), "active_users": values.get("active_users"),
                         "concurrent_operations": values.get("concurrent_operations"),
                         "claim": "Unvalidated; no generic users-supported promise", "validation": "Define peak operations, data size, request mix, latency/error targets, and run a representative load test."},
            "alternatives": [{"id": "preserve", "title": "Keep the existing stack and fill capability gaps", "effort": "Usually lower; verify each unmet requirement"},
                             {"id": "manual", "title": "Select a documented external stack", "effort": "Manual reviewed setup required unless its recipe is qualified"}],
            "reconsider_when": "Requirements, framework/database major versions, deployment topology, or core services change."}


def setup(decision, observed, requirements=None):
    if not decision:
        return {'status':'decision_needed','steps':['Record requirements, review capabilities, and select an approach.'],'tasks':[]}
    assessment = assess(requirements, observed)
    proposals = []
    for capability in assessment['matrix']:
        proposals.append({'id':capability['area'], 'title':f"Implement or verify {capability['area']} for {decision['stack']}",
                          'title_ar':f"نفّذ أو تحقّق من {capability['area']} في {decision['stack']}",
                          'requirement_ids':capability['requirement_ids'],'criterion':capability['validation'],
                          'criterion_ar':capability['validation_ar'],'rationale':capability['recommendation'],
                          'selected_stack':decision['stack'], 'decision_revision':decision['revision']})
    result={'status':'review_required','decision_revision':decision['revision'],'requirements_revision':(requirements or {}).get('revision',0),
            'approach':decision['approach'],'selected_stack':decision['stack'],'tasks':proposals,
            'recipes':observed['recipes'] if decision['approach']=='preserve' else [],
            'manual':decision['approach']!='preserve' or not observed['recipes'],
            'note':'Selected architecture stays authoritative. Available recipes run declared or explicitly reviewed checks; unsupported selected setup remains manual.'}
    result['digest']=hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()
    return result


def _mutate(conn, action, args, actor):
    if action == "requirements.save":
        existing = w.get(conn, "architecture", "requirements")
        if existing:
            w.revised(conn, "architecture", args, "requirements")
        return w.put(conn, "architecture", "requirements", {"values": _requirements(args.get("requirements")), "actor": actor}, expected=args.get("expected_revision", 0))
    if action == "assessment.propose":
        requirements = w.get(conn, "architecture", "requirements")
        if not requirements or args.get("requirements_revision") != requirements["revision"]:
            raise ValueError("Refresh requirements before submitting an assessment")
        findings = args.get("findings", [])
        if not isinstance(findings, list) or len(findings) > 24:
            raise ValueError("Use up to 24 structured findings")
        normalized = []
        valid_ids = {q["id"] for q in QUESTIONS}
        for finding in findings:
            if not isinstance(finding, dict) or finding.get("status") not in {"suitable", "suitable_with_changes", "mismatch", "insufficient_evidence"}:
                raise ValueError("Every finding needs a valid suitability status")
            refs = finding.get("requirement_ids", [])
            if not refs or set(refs) - valid_ids:
                raise ValueError("Each finding must reference recorded requirements")
            normalized.append({"area": w._required(finding, "area", 100), "status": finding["status"], "requirement_ids": refs,
                               "rationale": w._required(finding, "rationale", 3000), "evidence": w.clean(finding.get("evidence", ""), 3000),
                               "source_url": w.clean(finding.get("source_url", ""), 1000), "source_version": w.clean(finding.get("source_version", "unknown"), 100),
                               "source_verification": "client_reported_not_independently_verified", "provenance": "agent_assertion" if actor != "user" else "user_proposal"})
        return w.put(conn, "architecture_proposal", str(__import__("uuid").uuid4()), {"requirements_revision": requirements["revision"], "findings": normalized, "actor": actor})
    if action == 'setup.apply':
        if actor!='user': raise ValueError('Applying architecture setup tasks requires user review')
        requirements=w.get(conn,'architecture','requirements');decision=w.get(conn,'architecture','decision')
        if not decision or decision['requirements_revision']!=(requirements or {}).get('revision'): raise ValueError('Review the architecture decision against current requirements first')
        observed=inspect_stack()
        if decision['observed_digest']!=_digest(observed): raise ValueError('Architecture declarations changed; review the decision before creating setup tasks')
        proposal=setup(decision,observed,requirements)
        if args.get('digest')!=proposal['digest']: raise ValueError('Setup proposal changed; review again')
        ids=args.get('task_ids',[])
        edits=args.get('edits',{})
        if not isinstance(ids,list) or not ids or len(ids)>20 or not isinstance(edits,dict): raise ValueError('Select1to20 proposed setup tasks')
        by_id={item['id']:item for item in proposal['tasks']}
        if set(ids)-set(by_id): raise ValueError('Unknown setup task')
        created=[]
        import tasks
        prepared=[]
        for key in ids:
            item=by_id[key];edit=edits.get(key,{})
            if not isinstance(edit,dict): raise ValueError('Task edits must be objects')
            title=w.clean(edit.get('title',item['title_ar'] if args.get('locale')=='ar' else item['title']),300)
            criterion=w.clean(edit.get('criterion',item['criterion_ar'] if args.get('locale')=='ar' else item['criterion']),3000)
            if not title or not criterion: raise ValueError('Every setup task needs a title and criterion')
            prepared.append((key,item,title,criterion))
        for key,item,title,criterion in prepared:
            marker=f"Architecture decision {decision['revision']} / capability {key} / checkout {w.identity()['checkout_id']}"
            existing=next((card for card in tasks.read().get('tasks',[]) if marker in card.get('notes','')),None)
            card=existing or tasks.create(title,notes=marker+'\nSelected stack: '+decision['stack']+'\n'+item['rationale']+'\nAcceptance: '+criterion,by=actor)
            check_key='architecture-'+str(decision['revision'])+'-'+key
            if not w.get(conn,'check',check_key):
                w.put(conn,'check',check_key,{'task_id':card['id'],'criterion':criterion,'method':'manual','verdict':'pending','provenance':'proposal','proposed_by':actor})
            created.append(card['id'])
        return {'id':'architecture-setup-'+str(decision['revision']),'task_ids':created,'decision_revision':decision['revision'],'checks':'pending; no execution evidence fabricated'}
    if action == "decision.select":
        if actor != "user":
            raise ValueError("Architecture selection is an explicit user decision")
        requirements = w.get(conn, "architecture", "requirements")
        if not requirements or args.get("requirements_revision") != requirements["revision"]:
            raise ValueError("Refresh requirements before selecting an architecture")
        current = w.get(conn, "architecture", "decision")
        if current:
            w.revised(conn, "architecture", args, "decision")
        approach = w._required(args, "approach", 100)
        if approach not in {"preserve", "manual"}:
            raise ValueError("Choose preserve or manual; describe the exact stack in the decision")
        observed = inspect_stack()
        return w.put(conn, "architecture", "decision", {"approach": approach,
                     "stack": w._required(args, "stack", 2000), "rationale": w._required(args, "rationale", 3000),
                     "rejected_alternatives": w.clean(args.get("rejected_alternatives", ""), 2000),
                     "reconsider_when": w.clean(args.get("reconsider_when", "Requirements or core technology changes"), 2000),
                     "requirements_revision": requirements["revision"], "observed_digest": _digest(observed), "actor": actor}, expected=args.get("expected_revision", 0))
    raise ValueError("Unknown architecture action")


def _digest(observed):
    return hashlib.sha256(json.dumps(observed["findings"], sort_keys=True).encode()).hexdigest()


def mutate(action, args, actor="user"):
    return w.change(action, args, actor, _mutate)


def get_state():
    observed = inspect_stack()
    with w.database() as conn:
        requirements = w.get(conn, "architecture", "requirements")
        decision = w.get(conn, "architecture", "decision")
        proposals = w.rows(conn, "architecture_proposal")[-20:]
    return {"identity": w.identity(), "requirements": requirements, "questions": QUESTIONS, "decision": decision,
            "findings": observed["findings"], "code_evidence": observed["code_evidence"],
            "clean_code_findings": observed["clean_code_findings"], "clean_code_summary": observed["clean_code_summary"],
            "interface_findings": observed["interface_findings"], "interface_summary": observed["interface_summary"],
            "inspected_code_files": observed["inspected_code_files"], "recipes": observed["recipes"],
            "scan_limits": observed["scan_limits"],
            "assessment": assess(requirements, observed), "proposals": proposals, "setup": setup(decision, observed, requirements),
            "needs_reassessment": bool(decision and (decision["requirements_revision"] != (requirements or {}).get("revision") or decision["observed_digest"] != _digest(observed)))}


def read(section, args=None):
    value = get_state()
    if section == "state":
        return value
    if section == "intake":
        return {"questions": QUESTIONS, "requirements": value["requirements"]}
    if section in {"assessment", "setup", "decision"}:
        return value[section]
    raise ValueError("Unknown architecture section")
