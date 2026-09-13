#!/usr/bin/env python3
"""Cockpit — one project's scripts, QA cases and tasks on one port.

    python3 tools/console/serve.py            # http://localhost:7777
    python3 tools/console/serve.py --port 8888 --no-open

Seven pages, one process:

    /            home — what is up, what ran, the rules worth remembering
    /scripts     the script runner: click one, watch it stream
    /qa          the QA catalogue and its verdicts
    /tasks       the work board, including decisions waiting for your review
    /logs        what the servers said — production's fetched JSON and the
                 local containers, which is what the ELK stack used to be for
    /docs        the project's configured Markdown documentation, read-only
    /info        the project's own notes, from .console/home.html

They used to be two servers on two ports, which meant two places to look and
two answers to "where does this stand". Everything the tool knows about a
project lives in that project's own `.console/`: `config.json` (what the tool
cannot guess), `scripts/` (the registry and the scripts it points at), `qa/`
(the case markdown and the run files), `board/` (the cards and their
screenshots) and `var/` (everything generated). Which project that is comes
from $COCKPIT_PROJECT, or from walking up for a `.console/` — see project.py.

Start it from a terminal so it inherits that shell's PATH — pnpm, flutter,
gcloud and docker all have to be findable by the scripts it runs.

Stdlib only, on the system python3. No venv, no dependencies, no login.
"""

from __future__ import annotations

import argparse
import base64
import csv
import io
import json
import os
import signal
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import board  # noqa: E402
import build  # noqa: E402
import health  # noqa: E402
import docs  # noqa: E402
import logs  # noqa: E402
import nav  # noqa: E402
import project
import runner  # noqa: E402
import store  # noqa: E402
import tasks  # noqa: E402
import verify  # noqa: E402
import console_app
import policy
import secrets
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = runner.REPO_ROOT
HOME_FILE = os.path.join(HERE, "home.html")
SCRIPTS_FILE = os.path.join(HERE, "scripts.html")
LOGS_FILE = os.path.join(HERE, "logs.html")
DOCS_FILE = os.path.join(HERE, "docs.html")
INFO_FILE = os.path.join(HERE, "info.html")
PAGES_DIR = runner.PAGES_DIR

# 127.0.0.1 by default: this is a local tool, not something on the network.
HOST = os.environ.get("CONSOLE_HOST", "127.0.0.1")
DEFAULT_PORT = int(os.environ.get("CONSOLE_PORT", "7777"))
DEFAULT_RUN = "current"


# ---------------------------------------------------------------- QA helpers

def _current_run(requested: str | None) -> dict:
    """The run being looked at, created on first use rather than on install."""
    if requested:
        run = store.read(requested)
        if run:
            return run
    runs = store.list_runs()
    if runs and not requested:
        return store.read(runs[0]["id"]) or store.create(DEFAULT_RUN, "Current run")
    return store.create(requested or DEFAULT_RUN, requested or "Current run")


def _export_csv(run: dict, catalogue: dict) -> bytes:
    """One row per recorded verdict — the shape a spreadsheet wants."""
    by_id = {c["id"]: c for c in catalogue["cases"]}
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow([
        "run", "case", "surface", "lane", "priority", "title",
        "environment", "status", "note", "at", "by",
    ])
    for case_id, per_env in sorted(run.get("results", {}).items()):
        case = by_id.get(case_id, {})
        for environment, result in sorted(per_env.items()):
            writer.writerow([
                run["id"], case_id, case.get("surface_name", ""), case.get("lane", ""),
                case.get("priority", ""), case.get("title", ""), environment,
                result["status"], result.get("note", ""), result.get("at", ""),
                result.get("by", ""),
            ])
    return out.getvalue().encode("utf-8")


def _history_csv(hist: dict, catalogue: dict) -> bytes:
    """One row per verdict ever recorded — the whole execution record, flat."""
    by_id = {c["id"]: c for c in catalogue["cases"]}
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow([
        "case", "surface", "lane", "priority", "title", "run", "run_title",
        "environment", "status", "at", "by", "note", "case_version",
    ])
    for case_id in sorted(hist):
        case = by_id.get(case_id, {})
        for row in hist[case_id]["entries"]:
            writer.writerow([
                case_id, case.get("surface_name", ""), case.get("lane", ""),
                case.get("priority", ""), case.get("title", ""), row["run"],
                row["run_title"], row["environment"], row["status"], row["at"],
                row["by"], row["note"], row["fingerprint"],
            ])
    return out.getvalue().encode("utf-8")


def _tasks_csv(data: dict) -> bytes:
    """One row per task — the shape a spreadsheet or a status mail wants."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["id", "kind", "status", "archived", "priority", "title", "owner", "cases",
                     "screenshots", "created", "updated", "notes"])
    for task in data.get("tasks", []):
        writer.writerow([
            task.get("id", ""), task.get("kind", "task"), task.get("status", ""),
            task.get("archived", False),
            task.get("priority", ""), task.get("title", ""), task.get("owner", ""),
            " ".join(task.get("cases", [])), len(tasks.shots_for(task.get("id", ""))),
            task.get("created", ""), task.get("updated", ""), task.get("notes", ""),
        ])
    return out.getvalue().encode("utf-8")


def qa_state(requested: str | None = None) -> dict:
    """"Where does QA stand" — the run in front, and the whole history behind it."""
    catalogue = build.read()
    run = _current_run(requested)
    tally = {"PASS": 0, "FAIL": 0, "BLOCKED": 0}
    for per_env in run.get("results", {}).values():
        for result in per_env.values():
            tally[result["status"]] = tally.get(result["status"], 0) + 1
    report = verify.run()
    hist = store.history()
    stamps = [h["last_at"] for h in hist.values() if h["last_at"]]
    return {
        "run": run["id"],
        "cases": catalogue["count"],
        "executed_cases": len(run.get("results", {})),
        "verdicts": tally,
        # Across every run, not just this one: "has it ever run".
        "ever_executed": len(hist),
        "never_executed": catalogue["count"] - len(hist),
        "last_execution_at": max(stamps) if stamps else "",
        "runs": len(store.list_runs()),
        "verified": report["ok"],
        "problems": report["problems"],
        # Whether this project supplies any route inventory at all. "Verified"
        # over nothing is not the same claim as "verified" over 221 entry
        # points, and the page should not make the second one on the first's
        # evidence.
        "traced": bool(report["counts"].get("traced inventories", 1)),
    }


def qa_next(requested: str | None = None) -> dict:
    """"Where was I" as data, so the page, the CLI and an agent read one answer."""
    catalogue = build.read()
    run = _current_run(requested)
    judged = run.get("results", {})
    hist = store.history()
    order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3, "": 4}
    pending = []
    for case in catalogue["cases"]:
        if judged.get(case["id"]):
            continue
        seen = hist.get(case["id"])
        pending.append({
            "id": case["id"],
            "priority": case["priority"],
            "title": case["title"],
            "surface": case["surface_name"],
            "lane": case["lane"],
            "last_status": seen["last_status"] if seen else "",
            "last_at": seen["last_at"] if seen else "",
        })
    pending.sort(key=lambda c: (order.get(c["priority"], 9), c["id"]))
    rank = {"doing": 0, "testing": 1, "todo": 2, "review": 3}
    # Parked work is not offered to agents as their next active card.
    cards = [t for t in tasks.read()["tasks"]
             if t["status"] not in ("done", "backlog")]
    cards.sort(key=lambda t: (rank.get(t["status"], 9),
                              order.get(t.get("priority") or "", 9), t["id"]))
    return {
        "run": run["id"],
        "run_title": run.get("title", ""),
        "cases": catalogue["count"],
        "pending_count": len(pending),
        "pending": pending,
        "open_count": len(cards),
        "cards": [{
            "id": t["id"], "kind": t.get("kind", "task"),
            "status": t["status"], "priority": t.get("priority", ""),
            "title": t["title"], "owner": t.get("owner", ""),
            "cases": t.get("cases") or [],
        } for t in cards],
    }


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # quiet; the page is the interface
        pass

    # -- plumbing ----------------------------------------------------------

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if 'text/html' in ctype:
            if isinstance(body, bytes):
                body = body.decode('utf-8')
            script = '<script>window.CONSOLE_IDENTITY=' + json.dumps(console_app.w.identity()).replace("<", "\\u003c") + ';window.CONSOLE_TOKEN=' + json.dumps(policy.token('browser')) + ';' + "const consoleFetch=window.fetch.bind(window);window.fetch=(url,opts={})=>{const target=new URL(url,location.href);if(target.origin===location.origin&&opts.method&&opts.method.toUpperCase()!=='GET'){opts.headers={...opts.headers,'X-Console-Token':window.CONSOLE_TOKEN};}return consoleFetch(url,opts);};</script>"
            body = body.replace('</head>', script + '</head>', 1)
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    def _error(self, code, message):
        self._json({"error": message}, code)

    def _page(self, path, active, env=None):
        """A static page, with the one navigation bar dropped into its marker."""
        env = nav.normalise(env)
        with open(path, "r", encoding="utf-8") as fh:
            body = fh.read()
        body = body.replace("<!--NAV-->", nav.bar(active, REPO_ROOT, env))
        # The tab strip has to tell two projects apart, so the title is the
        # project's name rather than the one this page was authored with.
        body = body.replace("Rafeeqy console \u2014", "%s console \u2014" % project.NAME)
        if "<!--PROJECT-NOTES-->" in body:
            # A project's own front-page notes. It is trusted content — it lives
            # in the repository the tool was pointed at, beside its config.
            try:
                notes = (project.DATA / "home.html").read_text(encoding="utf-8")
            except OSError:
                notes = ""
            body = body.replace("<!--PROJECT-NOTES-->", notes)
        head = "<style>%s</style>" % nav.CSS
        # Which environment the address asked for, so the page does not have to
        # parse its own URL and cannot disagree with the lit half of the switch.
        # Every page gets it, not just the runner: the switch is global now.
        head += "<script>window.CONSOLE_ENV=%s;</script>" % json.dumps(env)
        body = body.replace("</head>", head + "</head>", 1)
        return self._send(200, body, "text/html; charset=utf-8")

    def _file(self, path):
        with open(path, "rb") as fh:
            return self._send(200, fh.read(), "text/html; charset=utf-8")

    def _guard(self, mutation=False):
        host = self.headers.get('Host', '')
        allowed = {f'localhost:{self.server.server_port}', f'127.0.0.1:{self.server.server_port}', f'[::1]:{self.server.server_port}'}
        if host not in allowed:
            raise PermissionError('This console accepts only the selected local host and port')
        origin = self.headers.get('Origin')
        if origin and origin not in {'http://' + value for value in allowed}:
            raise PermissionError('Browser origin does not match this local console')
        if self.headers.get('X-Console-Client') == 'mcp':
            ident = console_app.w.identity()
            if self.headers.get('X-Console-Project') != ident['project_id'] or self.headers.get('X-Console-Checkout') != ident['checkout_id']:
                raise PermissionError('Assistant project identity does not match this server')
        if mutation:
            client = 'mcp' if self.headers.get('X-Console-Client') == 'mcp' else 'browser'
            supplied = self.headers.get('X-Console-Token', '')
            if not secrets.compare_digest(supplied, policy.token(client)):
                raise PermissionError('Reconnect this page or assistant: its local mutation credential is missing or stale')

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length < 0 or length > 2000000:
            raise ValueError("Request exceeds the 2 MB limit")
        if not length:
            return {}
        try:
            return json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON body") from exc

    def _run_param(self, query):
        run_id = (query.get("run") or [""])[0]
        with runner.RUNS_LOCK:
            return runner.RUNS.get(run_id)

    # -- pages -------------------------------------------------------------

    def do_GET(self):  # noqa: N802
        url = urlparse(self.path)
        query = parse_qs(url.query)
        path = url.path

        try:
            self._guard()
            if path == '/studio':
                return self._page(os.path.join(HERE, 'studio.html'), 'studio', env='Local')
            if path.startswith('/api/v1/'):
                parts = path[len('/api/v1/'):].strip('/').split('/')
                if len(parts) != 2:
                    return self._error(404, 'Unknown console read')
                args = {k: v[0] for k, v in query.items()}
                if 'options' in args:
                    args['options'] = json.loads(args['options'])
                return self._json(console_app.read(parts[0], parts[1], args))
            # The environment every page is being read against. It arrives in
            # the query string because the switch puts it on every link; it is
            # not a path segment any more, since it is no longer a place.
            env = nav.normalise((query.get("env") or [""])[0])

            if path == "/":
                return self._page(HOME_FILE, "home", env)

            # /scripts/local and /scripts/production were the two runner tabs
            # before the environments moved into the switch, and /console was
            # the runner before that. All three still resolve; the two that
            # name an environment still choose it.
            if path in ("/scripts/production", "/scripts/production/"):
                return self._page(SCRIPTS_FILE, "scripts", "Production")
            if path in ("/scripts", "/scripts/", "/scripts/local", "/scripts/local/",
                        "/console", "/console/"):
                chosen = "Local" if path.endswith(("local", "local/")) else env
                return self._page(SCRIPTS_FILE, "scripts", chosen)

            if path in ("/logs", "/logs/"):
                return self._page(LOGS_FILE, "logs", env)

            if path in ("/docs", "/docs/"):
                return self._page(DOCS_FILE, "docs", env)
            if path in ("/info", "/info/"):
                return self._page(INFO_FILE, "info", env)

            if path in ("/qa", "/qa/", "/tasks", "/tasks/", "/backlog", "/backlog/"):
                catalogue = build.read()
                run = _current_run((query.get("run") or [None])[0])
                runs = store.list_runs() or [{
                    "id": run["id"], "title": run["title"],
                    "created": run["created"], "verdicts": 0,
                }]
                # /backlog is no longer a tab of its own — the backlog is the
                # board's first column — but the address still resolves: the
                # board opens with every other column folded away.
                active = ("backlog" if path.startswith("/backlog") else
                          "tasks" if path.startswith("/tasks") else "qa")
                html = board.page(catalogue, run, runs, verify.run(), active,
                                  REPO_ROOT, env)
                return self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")

            if path.startswith("/pages/"):
                # basename only: the address may not walk out of pages/.
                name = os.path.basename(unquote(path[len("/pages/"):]))
                target = os.path.join(PAGES_DIR, name)
                if not name.endswith(".html") or not os.path.isfile(target):
                    return self._error(404, "no such page")
                return self._file(target)

            # -- one call that answers "where does everything stand" --------
            if path == "/api/state":
                scripts = runner.state()
                return self._json({
                    "repo": REPO_ROOT,
                    "scripts": scripts["scripts"],
                    "runs": scripts["runs"],
                    "qa": qa_state((query.get("run") or [None])[0]),
                    "tasks": tasks.state(),
                    # Whatever the last prod reading said. Never fetched from
                    # here: one call for local state must not wait on a
                    # round trip to somebody else's server.
                    "prod": health.prod_cached(),
                    "git": health.repo(),
                })

            # -- health ------------------------------------------------------
            if path == "/api/health/prod":
                forced = (query.get("force") or ["0"])[0] not in ("0", "", "false")
                return self._json(health.prod(force=forced))

            if path == "/api/health/repo":
                return self._json(health.repo())

            # -- logs -------------------------------------------------------
            if path == "/api/logs/sources":
                return self._json(logs.sources())

            if path == "/api/logs":
                return self._json(logs.read(
                    source=(query.get("source") or ["prod"])[0],
                    limit=(query.get("limit") or [logs.DEFAULT_LIMIT])[0],
                    level=(query.get("level") or [""])[0],
                    q=(query.get("q") or [""])[0],
                    since=(query.get("since") or [""])[0],
                    order=(query.get("order") or ["desc"])[0],
                ))

            # -- documentation ---------------------------------------------
            if path == "/api/docs":
                return self._json(docs.catalogue())

            if path == "/api/docs/file":
                return self._json(docs.read((query.get("path") or [""])[0]))

            if path == "/api/docs/search":
                return self._json(docs.search((query.get("q") or [""])[0]))

            # -- scripts ----------------------------------------------------
            if path == "/api/scripts/state":
                return self._json(runner.state())

            if path == "/api/scripts/pages":
                return self._json({"pages": runner.pages()})

            if path == "/api/scripts/report":
                run = self._run_param(query)
                if not run:
                    return self._error(404, "no such run")
                return self._send(200, run.claude_report(), "text/plain; charset=utf-8")

            if path == "/api/scripts/stream":
                run = self._run_param(query)
                if not run:
                    return self._error(404, "no such run")
                return self._stream(run)

            # -- QA ---------------------------------------------------------
            if path == "/api/qa/state":
                return self._json(qa_state((query.get("run") or [None])[0]))

            if path == "/api/qa/next":
                return self._json(qa_next((query.get("run") or [None])[0]))

            if path == "/api/qa/cases":
                return self._json(build.read())

            if path == "/api/qa/cases.csv":
                return self._send(200, build.csv_bytes(build.read()), "text/csv; charset=utf-8")

            if path == "/api/qa/history":
                return self._json(store.history())

            if path == "/api/qa/history.csv":
                return self._send(200, _history_csv(store.history(), build.read()),
                                  "text/csv; charset=utf-8")

            if path.startswith("/api/qa/history/"):
                case_id = path[len("/api/qa/history/"):]
                hist = store.history().get(case_id)
                if not hist:
                    return self._json({"case": case_id, "executions": 0, "entries": []})
                return self._json(dict(hist, case=case_id))

            if path == "/api/qa/verify":
                return self._json(verify.run())

            if path == "/api/qa/runs":
                return self._json(store.list_runs())

            if path.startswith("/api/qa/runs/"):
                rest = path[len("/api/qa/runs/"):]
                if rest.endswith("/export.csv"):
                    run_id = rest[: -len("/export.csv")]
                    run = store.read(run_id)
                    if not run:
                        return self._error(404, f"no run named {run_id}")
                    return self._send(200, _export_csv(run, build.read()),
                                      "text/csv; charset=utf-8")
                run = store.read(rest)
                if not run:
                    return self._error(404, f"no run named {rest}")
                return self._json(run)

            # -- tasks ------------------------------------------------------
            if path == "/api/tasks/version":
                # Deliberately tiny: the page asks this every few seconds and
                # only fetches the board itself when the answer changes.
                return self._json({"version": tasks.version()})

            if path == "/api/tasks":
                return self._json(tasks.payload())

            if path == "/api/sprints":
                return self._json(tasks.sprints())

            if path == "/api/tasks.csv":
                return self._send(200, _tasks_csv(tasks.read()), "text/csv; charset=utf-8")

            if path.startswith("/api/tasks/") and "/shots/" in path:
                task_id, _, name = path[len("/api/tasks/"):].partition("/shots/")
                shot = tasks.shot_path(task_id, name)
                if not shot:
                    return self._error(404, "no such screenshot")
                return self._send(200, shot.read_bytes(), tasks.IMAGE_TYPES[shot.suffix.lower()])

            if path.startswith("/api/tasks/") and path.endswith("/commits"):
                card = path[len("/api/tasks/"): -len("/commits")]
                return self._json(health.commits_for(card))

            if path.startswith("/api/tasks/"):
                task_id = path[len("/api/tasks/"):]
                task = next((t for t in tasks.payload()["tasks"]
                             if t.get("id") == task_id), None)
                if not task:
                    return self._error(404, f"no task named {task_id}")
                return self._json(task)

            return self._error(404, f"no route for {path}")
        except (ValueError, PermissionError) as exc:
            return self._error(403 if isinstance(exc, PermissionError) else 400, str(exc))
        except Exception as exc:  # keep the server up; the message is the point
            return self._error(500, f"{type(exc).__name__}: {exc}")

    def do_POST(self):  # noqa: N802
        url = urlparse(self.path)
        path = url.path
        try:
            self._guard(mutation=True)
            body = self._body()
            if not isinstance(body, dict):
                return self._error(400, 'Expected a JSON object')
            actor = 'agent' if self.headers.get('X-Console-Client') == 'mcp' else 'user'
            if path.startswith('/api/v1/'):
                parts = path[len('/api/v1/'):].strip('/').split('/')
                if len(parts) != 2:
                    return self._error(404, 'Unknown console action')
                return self._json(console_app.mutate(parts[0], parts[1], body, actor))

            # -- scripts ----------------------------------------------------
            if path == "/api/scripts/run":
                run, note = runner.start_script(body.get("script") or body.get("task"),
                                                body.get("options"), approval=body.get("approval"),
                                                task_id=body.get("task_id"), idempotency_key=body.get("idempotency_key"))
                if not run:
                    return self._error(400, note)
                return self._json({"run": run.meta(), "note": note})

            if path == "/api/scripts/stop":
                with runner.RUNS_LOCK:
                    run = runner.RUNS.get(body.get("run"))
                if run:
                    run.stop()
                    return self._json({"ok": True})
                # A service this console did not start has no run to stop, and
                # is stopped through the port it is actually holding instead.
                script = None  # Never stop an unowned process merely because its port matches.
                if script and script.get("port"):
                    ok, note = runner.stop_listener(script["port"])
                    if not ok:
                        return self._error(409, note)
                    return self._json({"ok": True, "note": note})
                return self._error(404, "no such run")

            # -- QA ---------------------------------------------------------
            if path == "/api/qa/runs":
                title = body.get("title") or body.get("id") or "run"
                return self._json(store.create(body.get("id") or title, title))

            if path.startswith("/api/qa/runs/") and path.endswith("/result"):
                run_id = path[len("/api/qa/runs/"): -len("/result")]
                case_id = body.get("case")
                if not case_id:
                    return self._error(400, "case is required")
                known = {c["id"]: c for c in build.read()["cases"]}
                if case_id not in known:
                    return self._error(400, f"{case_id} is not a case in this repository")
                environment = body.get("environment") or "Unspecified"
                try:
                    run = store.record(
                        run_id, case_id, environment,
                        body.get("status", ""), body.get("note", ""), body.get("by", ""),
                        known[case_id].get("fingerprint", ""),
                    )
                except ValueError as exc:
                    return self._error(400, str(exc))
                return self._json(run)

            if path == "/api/qa/build":
                return self._json({"built": build.build()["count"]})

            # -- tasks ------------------------------------------------------
            if path == "/api/sprints":
                try:
                    made = tasks.create_sprint(body.get("name", ""), body.get("by", "board"),
                                               bool(body.get("adopt")))
                except ValueError as exc:
                    return self._error(400, str(exc))
                return self._json(made)

            if path == "/api/tasks":
                try:
                    created = tasks.create(
                        body.get("title", ""), body.get("status", "todo"),
                        body.get("notes", ""), body.get("owner", ""),
                        body.get("priority", ""), body.get("cases"), body.get("by", "board"),
                        body.get("kind", "task"), body.get("sprint"),
                    )
                except ValueError as exc:
                    return self._error(400, str(exc))
                return self._json(created)

            if path.startswith("/api/tasks/") and "/shots" in path:
                task_id, _, rest = path[len("/api/tasks/"):].partition("/shots")
                if rest.endswith("/delete"):
                    name = rest[len("/"): -len("/delete")]
                    if not tasks.delete_shot(task_id, name):
                        return self._error(404, "no such screenshot")
                    return self._json({"deleted": name, "shots": tasks.shots_for(task_id)})
                # The image arrives as a data: URL or bare base64 — the board has
                # a FileReader and no multipart parser worth writing here.
                raw = str(body.get("data") or "")
                if "," in raw and raw.startswith("data:"):
                    raw = raw.split(",", 1)[1]
                try:
                    blob = base64.b64decode(raw, validate=True)
                except (ValueError, TypeError):
                    return self._error(400, "data must be base64 or a data: URL")
                try:
                    added = tasks.add_shot(task_id, body.get("name", ""), blob)
                except ValueError as exc:
                    code = 404 if str(exc).startswith("no task") else 400
                    return self._error(code, str(exc))
                return self._json({"added": added, "shots": tasks.shots_for(task_id)})

            if path.startswith("/api/tasks/"):
                rest = path[len("/api/tasks/"):]
                if rest.endswith("/delete"):
                    task_id = rest[: -len("/delete")]
                    if not tasks.delete(task_id):
                        return self._error(404, f"no task named {task_id}")
                    return self._json({"deleted": task_id})
                # Absent keys are left alone, so the board can send one field.
                fields = {k: body[k] for k in
                          ("title", "status", "notes", "owner", "priority", "cases", "kind",
                           "archived", "sprint")
                          if k in body}
                try:
                    return self._json(tasks.update(rest, body.get("by", "board"), **fields))
                except ValueError as exc:
                    code = 404 if str(exc).startswith("no task") else 400
                    return self._error(code, str(exc))

            return self._error(404, f"no route for {path}")
        except (ValueError, PermissionError) as exc:
            return self._error(403 if isinstance(exc, PermissionError) else 400, str(exc))
        except Exception as exc:
            return self._error(500, f"{type(exc).__name__}: {exc}")

    # -- the live output of a running script -------------------------------

    def _stream(self, run):
        """Server-sent events: the run's output, then a final status event."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        # There is no Content-Length on a live stream, so EOF is what tells an
        # HTTP/1.1 client the final `end` event was the final frame.
        self.send_header("Connection", "close")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        cursor = 0
        idle = 0
        partial = None
        try:
            while True:
                with run._lock:
                    chunk = run.lines[cursor:]
                    cursor = len(run.lines)
                if chunk:
                    idle = 0
                    payload = "".join("data: %s\n" % line for line in chunk)
                    self.wfile.write((payload + "\n").encode("utf-8"))
                    self.wfile.flush()
                if run.partial != partial:
                    idle = 0
                    partial = run.partial
                    self.wfile.write(
                        ("event: partial\ndata: %s\n\n" % json.dumps(partial)).encode("utf-8"))
                    self.wfile.flush()
                if chunk:
                    continue        # drain the backlog before sleeping
                if run.done:
                    self.wfile.write(
                        ("event: end\ndata: %s\n\n" % json.dumps(run.meta())).encode("utf-8")
                    )
                    self.wfile.flush()
                    return
                idle += 1
                if idle >= 50:      # ~10s keepalive so proxies/browsers hold on
                    idle = 0
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
                time.sleep(0.2)
        except (BrokenPipeError, ConnectionResetError, OSError):
            return


def main():
    parser = argparse.ArgumentParser(description="Cockpit — the project console")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-open", action="store_true", help="don't open a browser")
    args = parser.parse_args()

    if HOST not in {'127.0.0.1', 'localhost', '::1'}:
        parser.error('Remote binding is disabled until a deployment and trust model is configured and qualified')
    os.environ['CONSOLE_PORT'] = str(args.port)
    policy.token('browser')
    policy.token('mcp')
    os.makedirs(runner.RUNS_DIR, exist_ok=True)
    # Compile the case markdown before the first request, so /qa is never the
    # thing that discovers a broken scenario file.
    build.build()

    try:
        server = ThreadingHTTPServer((HOST, args.port), Handler)
    except OSError as exc:
        parser.error(f'Cannot open local port {args.port}: {exc}. Open the existing console or choose another --port.')
    server.daemon_threads = True
    url = "http://localhost:%d" % args.port
    print("console   →  %s   (/scripts · /qa · /tasks · /docs · /logs)" % url)
    print("project   →  %s%s" % (project.NAME,
                                 "" if project.CONFIG_FILE.exists() else "  (no config.json)"))
    print("repo      →  %s" % REPO_ROOT)
    print("data      →  %s" % project.relative(project.DATA))
    print("run logs  →  %s" % project.relative(runner.RUNS_DIR))
    print("Ctrl-C to quit (running scripts are killed with it).")
    if not args.no_open:
        threading.Timer(0.4, lambda: webbrowser.open(url + "/studio")).start()

    # Ctrl-C is not the only way this process dies: started as a background job
    # it inherits SIGINT ignored, and a plain `kill` would then leave every
    # service it owns orphaned on its port. Answer both signals the same way.
    def _shutdown(_signum, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopping running scripts…")
        with runner.RUNS_LOCK:
            runs = list(runner.RUNS.values())
        for run in runs:
            run.stop()


if __name__ == "__main__":
    main()
