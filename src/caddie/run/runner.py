#!/usr/bin/env python3
"""The console's script runner — the engine behind the Scripts tab.

Every script in `scripts/scripts.json` is run here: on a pty, in its own
process group, streamed into the page line by line and written to
`.ops-runs/<timestamp>_<script>/output.log`. This module owns the processes
and nothing else; the HTTP routes that expose them live in serve.py.

Commands are shelled out — nothing here reimplements what a script already
does. The registry is re-read on every request, so adding a script never needs
a restart.

Stdlib only. Works on the system python3 (3.9+), no venv, no dependencies.
"""

import errno
import fcntl
import json
import os
import pty
import re
import select
import shlex
import shutil
import struct
import signal
import socket
import subprocess
import sys
import termios
import threading
import time

from ..core import project

HERE = os.path.dirname(os.path.abspath(__file__))
# The project the console is pointed at — not the repository this file sits in.
REPO_ROOT = str(project.ROOT)
RUNS_DIR = str(project.RUN_LOGS)
SCRIPTS_FILE = str(project.SCRIPTS_FILE)
# Standalone pages an agent produced for a human to open — a bench of deep
# links to tap on a phone, a report to read. The console serves them so they
# have an address on the LAN instead of living in someone's scratch dir.
PAGES_DIR = str(project.PAGES_DIR)

# The landing page's usage panel scans every Claude and Codex transcript — about a second
# on a fortnight of logs, which is too slow to redo on every poll of a page that refreshes
# itself. One shared answer, rebuilt at most this often.

MAX_MEM_LINES = 4000     # kept in memory for the page; the log file keeps everything
CLAUDE_TAIL = 200        # lines included in the "Copy for Claude" report

# Scripts inherit the PATH of the shell that started the server. Launched from
# Finder or a bare cron-ish context that PATH is /usr/bin:/bin, and every script
# dies with "command not found", so top it up with the usual mac dev dirs.
ANDROID_SDK = "/opt/homebrew/share/android-commandlinetools"
PATH_EXTRA = [
    "/opt/homebrew/bin",
    "/usr/local/bin",
    os.path.expanduser("~/flutter/bin"),
    os.path.expanduser("~/.pub-cache/bin"),
    ANDROID_SDK + "/platform-tools",     # adb
    ANDROID_SDK + "/emulator",           # emulator
]


def corepack_shims():
    """Where corepack keeps its `pnpm` / `yarn` executables, if anywhere.

    This repo is a pnpm workspace, but pnpm is only installed here as a
    corepack shim that nothing has linked onto PATH — and `pnpm run` scripts
    call `pnpm` again from a nested shell. Putting the shim directory on PATH
    makes those work without a sudo-level `corepack enable`.
    """
    corepack = shutil.which("corepack")
    if not corepack:
        return None
    shims = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(corepack))), "shims")
    return shims if os.path.isdir(shims) else None

# Progress bars and colour codes are fine in a terminal and noise in a log file.
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*(?:\x07|\x1b\\)|\x1b[@-Z\\-_]")


# ---------------------------------------------------------------- the host
#
# The console runs two ways: as a process in a terminal on this Mac, and as a
# container in the `monitoring` Compose project. The container is the one that
# is always up, and it can do most of what the console is for — the boards, the
# logs, health, and every script that is really just docker or curl or git.
#
# What it cannot do is the Mac. There is no Xcode in a Linux container, no
# Simulator, no adb, and a `pnpm dev` started in here would serve a port nobody
# mapped and talk to a database that is not on its localhost. Those scripts are
# marked `"host": true` in the registry and refused with a reason rather than
# run into a "command not found" buried three hundred lines down a pty log.
#
# Marked explicitly rather than sniffed: eight entries are cheap to maintain and
# a guess that is wrong here fails in the least legible way there is.
IN_CONTAINER = (
    os.path.exists("/.dockerenv")
    or os.environ.get("CONSOLE_IN_CONTAINER") == "1"
)


def host_repo_root() -> str:
    """REPO_ROOT as the Mac sees it.

    Inside the container the repo is a bind mount at /repo, so the path this
    process knows is meaningless in the terminal the reader is being sent to.
    The daemon knows where the mount came from and its socket is already here
    for `docker logs`, so ask it once and remember the answer.
    """
    global _HOST_REPO
    if _HOST_REPO is not None:
        return _HOST_REPO
    _HOST_REPO = REPO_ROOT
    if IN_CONTAINER:
        me = os.environ.get("HOSTNAME", "")
        fmt = ('{{range .Mounts}}{{if eq .Destination "%s"}}{{.Source}}'
               "{{end}}{{end}}" % REPO_ROOT)
        try:
            out = subprocess.run(
                ["docker", "inspect", "--format", fmt, me],
                capture_output=True, text=True, timeout=5,
            ).stdout.strip()
            if out.startswith("/"):
                _HOST_REPO = out
        except Exception:
            pass
    return _HOST_REPO


_HOST_REPO = None


def host_cwd(script) -> str:
    """The directory to stand in, spelled the way the Mac spells it."""
    rel = script.get("cwd", ".")
    root = host_repo_root()
    return root if rel in (".", "", "./") else os.path.normpath(
        os.path.join(root, rel))


def blocked(script) -> str:
    """Why this script cannot run where the console is running, or ""."""
    if IN_CONTAINER and script.get("host"):
        return script.get("host_reason") or "needs the Mac's own tooling"
    return ""


def load_scripts():
    try:
        with open(SCRIPTS_FILE, "r", encoding="utf-8") as fh:
            value = json.load(fh)
    except FileNotFoundError:
        return []
    if not isinstance(value, dict) or not isinstance(value.get("scripts"), list):
        raise ValueError("scripts.json must contain a scripts list. Run console init for a fresh project.")
    for script in value["scripts"]:
        if not isinstance(script, dict) or not script.get("id") or not isinstance(script.get("cmd"), str):
            raise ValueError("Every script needs an id and a command.")
    return value["scripts"]


def find_script(script_id):
    for script in load_scripts():
        if script["id"] == script_id:
            return script
    return None


def resolve_options(script, chosen):
    """Turn the picked choices into env vars for the process.

    A script declares `options`; each choice carries the env that expresses it —
    which is how "Deploy to iPhone" points at a local or a production backend
    without needing two near-identical entries.
    """
    env, labels = {}, []
    for opt in script.get("options", []):
        wanted = (chosen or {}).get(opt["id"], opt.get("default"))
        choice = next((c for c in opt["choices"] if c["id"] == wanted), None) or opt["choices"][0]
        env.update(choice.get("env", {}))
        labels.append({"label": opt.get("label", opt["id"]),
                       "value": choice.get("label", choice["id"])})
    return env, labels


# Where "localhost" is, for a check written before the console had its own.
# Every service on this page runs on the Mac; in here 127.0.0.1 is the
# container, which answers nothing, so the panel called four running servers
# down. Docker Desktop publishes the Mac as host.docker.internal, and it is
# tried last so a console started from a terminal behaves exactly as before.
PORT_HOSTS = ("127.0.0.1", "::1") + (
    ("host.docker.internal",) if IN_CONTAINER else ()
)


def port_open(port, timeout=0.25):
    # Both loopbacks: vite binds ::1 only, so a v4-only check calls a service
    # down while it is serving pages perfectly well.
    for host in PORT_HOSTS:
        try:
            with socket.create_connection((host, port), timeout):
                return True
        except OSError:
            continue
    return False


def listener_on(port):
    """The process holding a port, or None — pid and the command that owns it.

    A service the console started is in RUNS and stops through its Run. A
    service anything ELSE started is invisible to RUNS and perfectly visible
    to the port check, so the page showed it up and could not stop it: quit
    the console, or start it as a different process the way moving off the
    container did, and every service it managed became an orphan — green,
    unstoppable, and offering to start a second copy on a taken port.

    lsof rather than psutil: stdlib only, and this is the question lsof is for.
    """
    try:
        out = subprocess.run(
            ["lsof", "-nP", "-iTCP:%d" % int(port), "-sTCP:LISTEN", "-F", "pc"],
            capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    pid, command = None, ""
    for line in out.stdout.splitlines():
        if line.startswith("p"):
            # A second p line is a second listener; the first is the parent the
            # others were forked from, and its group takes them all with it.
            if pid is not None:
                break
            pid = int(line[1:] or 0) or None
        elif line.startswith("c"):
            command = line[1:]
    return {"pid": pid, "command": command} if pid else None


def stop_listener(port):
    """Stop whatever is serving a port, politely and then not.

    The whole process group, because a dev server is usually a shell that
    forked node: killing the pid alone leaves the child holding the socket,
    which looks exactly like the stop having failed.
    """
    found = listener_on(port)
    if not found:
        return False, "nothing is listening on %s" % port
    pid = found["pid"]
    try:
        group = os.getpgid(pid)
    except OSError:
        group = None
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(group, sig) if group else os.kill(pid, sig)
        except OSError:
            break
        for _ in range(20):
            if not port_open(port):
                return True, "stopped %s (pid %d)" % (found["command"], pid)
            time.sleep(0.25)
    return (not port_open(port),
            "sent SIGKILL to %s (pid %d)" % (found["command"], pid))


class Run:
    """One execution of one script: a process, its output, and where it landed."""

    _seq = 0
    _seq_lock = threading.Lock()

    def __init__(self, script, env_extra=None, options=None):
        self.team_config = None
        self.write_baseline = None  # a Raqeeb launch's files at start (team_workflow.bind_run)
        self.review_role = script.get("review_role")
        self.assistant_error = None
        self.reported_usage = None
        self.task_id = None
        self.snapshot = None
        # "manual" for the Scripts tab, the tools and the API; "schedule" when
        # an automatic script's clock started it (schedule.py).
        self.trigger = "manual"
        self.trigger_note = ""
        self.env_extra = env_extra or {}
        self.options = options or []
        with Run._seq_lock:
            Run._seq += 1
            seq = Run._seq
        stamp = time.strftime("%Y-%m-%dT%H-%M-%S")
        self.id = "%s_%s-%s" % (stamp, script["id"], __import__("uuid").uuid4().hex[:8])
        if os.path.exists(os.path.join(RUNS_DIR, self.id)):
            self.id = "%s-%d" % (self.id, seq)

        self.script_id = script["id"]
        self.script_name = script.get("name", script["id"])
        self.cmd = script["cmd"]
        self.rel_cwd = script.get("cwd", ".")
        self.cwd = os.path.abspath(os.path.join(REPO_ROOT, self.rel_cwd))
        self.service = bool(script.get("service"))

        self.dir = os.path.join(RUNS_DIR, self.id)
        os.makedirs(self.dir, exist_ok=True)
        # "read .ops-runs/latest/output.log" beats reading out a timestamp.
        link = os.path.join(RUNS_DIR, "latest")
        try:
            if os.path.islink(link) or os.path.exists(link):
                os.remove(link)
            os.symlink(self.id, link)
        except OSError:
            pass
        self.log_path = os.path.join(self.dir, "output.log")
        self.rel_log_path = os.path.relpath(self.log_path, REPO_ROOT)

        self.started = time.time()
        self.finished = None
        self.exit_code = None
        self.done = False
        self.stopped_by_user = False
        self.lines = []
        self.total_lines = 0
        # The line being written right now, with no newline yet. Shown live in
        # the page but never committed to the log file — a build that prints
        # "Running Xcode build..." and then spins for eight minutes must not
        # look like a hang.
        self.partial = ""
        self.proc = None
        self._lock = threading.Lock()
        self._log_fh = open(self.log_path, "w", encoding="utf-8", buffering=1)

    # -- lifecycle ---------------------------------------------------------

    @property
    def full_cmd(self):
        """The command as a line you can paste into a terminal and re-run.

        `VAR=x <cmd>` is only valid when <cmd> is a *simple* command; scripts that
        start with a `for` or an `if` turn that form into a syntax error. Show
        the `bash -c` the server actually runs instead, so the line in the log
        header and in the Claude report stays runnable.
        """
        if not self.env_extra:
            return self.cmd
        prefix = " ".join("%s=%s" % (k, shlex.quote(v))
                          for k, v in sorted(self.env_extra.items()) if k != "CADDIE_LAUNCH_TOKEN")
        return "%s bash -c %s" % (prefix, shlex.quote(self.cmd))

    def start(self):
        self._persist_meta()
        if self.trigger_note:
            self._append("# " + self.trigger_note)
        self._append("$ cd %s && %s" % (self.rel_cwd, self.full_cmd))
        self._append("")
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        master_fd, slave_fd = pty.openpty()
        # A pty defaults to 80 columns and hard-wraps mid-word, which corrupts
        # the log Claude has to read. Give it a wide window instead.
        fcntl.ioctl(master_fd, termios.TIOCSWINSZ, struct.pack("HHHH", 60, 220, 0, 0))

        env = dict(os.environ)
        env["TERM"] = "xterm-256color"
        env.setdefault("PYTHONUNBUFFERED", "1")
        # The pty makes tools think they're interactive, so git and friends
        # reach for a pager that nobody can page.
        env["PAGER"] = "cat"
        env["GIT_PAGER"] = "cat"
        parts = env.get("PATH", "").split(":")
        extra = [p for p in PATH_EXTRA if os.path.isdir(p)]
        shims = corepack_shims()
        if shims:
            extra.append(shims)
        env["PATH"] = ":".join(parts + [p for p in extra if p not in parts])
        if os.path.isdir(ANDROID_SDK):
            env.setdefault("ANDROID_HOME", ANDROID_SDK)
            env.setdefault("ANDROID_SDK_ROOT", ANDROID_SDK)
        env.update(self.env_extra)
        # How this run began, for a script that words its log differently
        # when its schedule started it: "manual" or "schedule".
        env["CADDIE_TRIGGER"] = self.trigger
        try:
            self.proc = subprocess.Popen(
                ["/bin/bash", "-c", self.cmd],
                cwd=self.cwd,
                env=env,
                stdin=slave_fd,
                stdout=slave_fd,
                stderr=slave_fd,
                close_fds=True,
                # Own process group, so Stop can take the whole tree (a dev
                # server started through pnpm is several processes deep).
                start_new_session=True,
            )
        except Exception as exc:  # bad cwd, missing bash, ...
            os.close(master_fd)
            os.close(slave_fd)
            self._append("console: failed to start — %s" % exc)
            self._finish(127)
            return

        self._persist_meta()
        if self.stopped_by_user:
            self.stop()
        os.close(slave_fd)
        pending = ""
        try:
            while True:
                try:
                    ready, _, _ = select.select([master_fd], [], [], 0.2)
                except (OSError, ValueError):
                    break
                if ready:
                    try:
                        chunk = os.read(master_fd, 65536)
                    except OSError as exc:
                        # EIO is how a pty reports "the child closed it".
                        if exc.errno != errno.EIO:
                            raise
                        chunk = b""
                    if not chunk:
                        break
                    pending = self._consume(pending + chunk.decode("utf-8", "replace"))
                    self.partial = ANSI_RE.sub("", self._backspaces(pending)).rstrip()
                elif self.proc.poll() is not None:
                    break
        finally:
            try:
                os.close(master_fd)
            except OSError:
                pass

        if pending:
            self._append(pending)
        self.partial = ""
        self._finish(self.proc.wait())

    def _consume(self, text):
        text = text.replace("\r\n", "\n")
        parts = text.split("\n")
        for part in parts[:-1]:
            # A \r-rewritten line (progress bar) only needs its final state.
            self._append(part.split("\r")[-1])
        return parts[-1]

    @staticmethod
    def _backspaces(text):
        """Resolve \\b the way a terminal would.

        Flutter animates its spinner by printing a braille frame and backing
        over it. Nothing here moves a cursor, so without this every frame piles
        up and one build emits a 300-character braille snake.
        """
        out = []
        for ch in text:
            if ch == "\b":
                if out:
                    out.pop()
            else:
                out.append(ch)
        return "".join(out)

    def _append(self, line):
        line = ANSI_RE.sub("", line)
        if "\b" in line:
            line = self._backspaces(line)
        line = line.rstrip()
        if self.team_config:
            from ..ai import team_workflow
            team_workflow.observed(self,line)
        with self._lock:
            self.lines.append(line)
            self.total_lines += 1
            if len(self.lines) > MAX_MEM_LINES:
                del self.lines[: len(self.lines) - MAX_MEM_LINES]
            try:
                self._log_fh.write(line + "\n")
            except ValueError:
                pass

    def _finish(self, code):
        if self.script_id.startswith(('assistant-','explain-')):
            for line in self.lines[-200:]:
                try:
                    event=json.loads(line)
                except (TypeError,ValueError):
                    continue
                if not isinstance(event,dict):
                    continue
                failed=(event.get('type') in {'error','turn.failed'} or event.get('is_error') or
                        (event.get('type')=='item.completed' and isinstance(event.get('item'),dict)
                         and event['item'].get('type')=='error'))
                if event.get('type')=='result' or failed:
                    from ..ai import agent
                    self.assistant_error=agent._error_message(event,'Client returned an error')[:2000] if failed else None
                usage=event.get('usage')
                if isinstance(usage,dict):
                    self.reported_usage={'provenance':'client_reported','tokens':{k:v for k,v in usage.items() if isinstance(v,(int,float)) and not isinstance(v,bool) and v>=0}}
                cost=event.get('total_cost_usd')
                if isinstance(cost,(int,float)) and not isinstance(cost,bool) and cost>=0:
                    self.reported_usage={**(self.reported_usage or {}),'provenance':'client_reported','cost':cost,'currency':'USD'}
        if self.team_config and self.team_config['status']=='mismatch':
            self.assistant_error=self.team_config['note']
        if self.write_baseline:
            from ..ai import team_workflow
            try: team_workflow.finish_write_scope(self)
            except Exception as error:
                self.assistant_error = self.assistant_error or 'Write check failed: '+(str(error) or type(error).__name__)[:300]
        self.exit_code = code
        self.finished = time.time()
        self.done = True
        try:
            self._log_fh.close()
        except Exception:
            pass
        self._persist_meta()

    def _persist_meta(self):
        from ..projects import bootstrap
        from pathlib import Path
        bootstrap.write_json(Path(self.dir) / 'meta.json', self.meta())

    @staticmethod
    def _group_alive(pgid):
        try:
            os.killpg(pgid, 0)
            return True
        except OSError:
            return False

    def stop(self):
        if self.done:
            return False
        self.stopped_by_user = True
        if not self.proc or self.proc.poll() is not None:
            return False
        try:
            pgid = os.getpgid(self.proc.pid)
        except OSError:
            return False
        os.killpg(pgid, signal.SIGTERM)
        # Waiting on the shell alone is not enough: bash dies immediately while
        # what it launched (a flutter run, a dev server) can ignore SIGTERM and
        # outlive it, holding its port and looking stopped in the UI. Escalate
        # on the whole group instead.
        deadline = time.time() + 5
        while time.time() < deadline and self._group_alive(pgid):
            time.sleep(0.1)
        if self._group_alive(pgid):
            os.killpg(pgid, signal.SIGKILL)
        return True

    # -- views -------------------------------------------------------------

    @property
    def status(self):
        if not self.done:
            return "running"
        if self.stopped_by_user:
            return "stopped"
        return "ok" if self.exit_code == 0 and not self.assistant_error else "failed"

    def meta(self):
        return {
            "id": self.id,
            "task_id": self.task_id,
            "trigger": self.trigger,
            "trigger_note": self.trigger_note,
            "review_role": self.review_role,
            "team_config": self.team_config,
            "assistant_error": self.assistant_error,
            "reported_usage": self.reported_usage,
            "snapshot": self.snapshot,
            "owner_pid": os.getpid(),
            "pid": self.proc.pid if self.proc else None,
            "script_id": self.script_id,
            "script_name": self.script_name,
            "cmd": self.cmd,
            "cwd": self.rel_cwd,
            "status": self.status,
            "exit_code": self.exit_code,
            "started": self.started,
            "finished": self.finished,
            "duration": round((self.finished or time.time()) - self.started, 1),
            "log": self.rel_log_path,
            "service": self.service,
            "lines": self.total_lines,
            "options": self.options,
            "full_cmd": self.full_cmd,
            "presentation": present_run({"status": self.status}),
        }

    def tail(self, count):
        with self._lock:
            return list(self.lines[-count:])

    def claude_report(self):
        """A self-contained paste for Claude Code."""
        m = self.meta()
        verdict = {
            "failed": "failed with exit code %s" % m["exit_code"],
            "ok": "succeeded (exit 0)",
            "stopped": "was stopped by hand",
            "running": "is still running",
        }[m["status"]]
        head = [
            "The console script **%s** %s." % (m["script_name"], verdict),
            "",
            "- Command: `%s`" % m["full_cmd"],
            "- Working directory: `%s`" % m["cwd"],
        ]
        if m["trigger_note"]:
            head.append("- Started: %s" % m["trigger_note"])
        for opt in m["options"]:
            head.append("- %s: %s" % (opt["label"], opt["value"]))
        head += [
            "- Duration: %ss" % m["duration"],
            "- Full log: `%s`" % m["log"],
            "",
        ]
        lines = self.tail(CLAUDE_TAIL)
        if self.total_lines > len(lines):
            head.append(
                "Last %d of %d output lines (read the log file for the rest):"
                % (len(lines), self.total_lines)
            )
        else:
            head.append("Output:")
        head += ["", "```", "\n".join(lines), "```"]
        if m["status"] == "failed":
            head += ["", "Please diagnose the failure and fix it."]
        return "\n".join(head)


RUNS = {}            # run_id -> Run, newest last
RUNS_LOCK = threading.Lock()


RUN_PRESENTATIONS = {
    "running": {"label": "running", "tone": "active", "is_problem": False},
    "stopped": {"label": "stopped", "tone": "quiet", "is_problem": False},
    "ok": {"label": "ok", "tone": "positive", "is_problem": False},
    "failed": {"label": "failed", "tone": "negative", "is_problem": True},
    "disconnected": {"label": "unconfirmed", "tone": "caution", "is_problem": False},
}

SERVICE_PRESENTATIONS = {
    "port_answering": {"label": "running", "tone": "positive", "indicator": "up", "is_problem": False},
    "starting": {"label": "starting", "tone": "active", "indicator": "starting", "is_problem": False},
    "running_unchecked": {"label": "running", "tone": "active", "indicator": "up", "is_problem": False},
    "not_started": {"label": "not started", "tone": "quiet", "indicator": "idle", "is_problem": False},
    "normal_absence": {"label": "not answering; normally off", "tone": "quiet", "indicator": "idle", "is_problem": False},
    "port_unavailable": {"label": "not running", "tone": "negative", "indicator": "down", "is_problem": True},
    "unchecked": {"label": "unchecked", "tone": "quiet", "indicator": "unchecked", "is_problem": False},
}

SERVICE_STARTUP_BUDGET_SECONDS = 60.0


def present_run(run):
    """The one UI verdict for a run whose authoritative status is already known."""
    status = run.get("status", "disconnected")
    return dict(RUN_PRESENTATIONS.get(
        status, {"label": status or "unknown", "tone": "caution", "is_problem": False}))


def presented_run(run):
    return {**run, "presentation": present_run(run)}


def present_service(script, live_run=None, is_port_open=None):
    """Resolve service status once from both measurements the runner owns.

    A declared port is an observable readiness contract. Without one, only a
    live run can establish that the service is running; having no live run is
    an absence, not a failure.
    """
    if live_run is not None:
        if script.get("port") and is_port_open:
            state = "port_answering"
        elif script.get("port"):
            started = (live_run.get("started") if isinstance(live_run, dict)
                       else getattr(live_run, "started", None))
            within_budget = started is None or time.time() - started <= SERVICE_STARTUP_BUDGET_SECONDS
            state = "starting" if within_budget else "port_unavailable"
        else:
            state = "running_unchecked"
    elif script.get("port"):
        state = ("port_answering" if is_port_open else
                 "normal_absence" if script.get("absence_is_normal") else
                 "port_unavailable")
    else:
        state = "not_started"
    return {"state": state, **SERVICE_PRESENTATIONS[state]}


def present_service_group(members):
    """Roll member observations into one presentation without losing their count."""
    presentations = [member.get("presentation") or {} for member in members]
    running = sum(item.get("state") in ("port_answering", "running_unchecked")
                  for item in presentations)
    starting = sum(item.get("state") == "starting" for item in presentations)
    if any(item.get("is_problem") for item in presentations):
        state = "port_unavailable"
    elif running == len(presentations) and presentations and all(
            item.get("state") == "port_answering" for item in presentations):
        state = "port_answering"
    elif starting:
        state = "starting"
    elif running:
        state = "running_unchecked"
    elif any(item.get("state") == "normal_absence" for item in presentations):
        state = "normal_absence"
    else:
        state = "not_started"
    label = ("%d of %d starting" % (starting, len(presentations)) if state == "starting"
             else "%d of %d running" % (running, len(presentations)))
    return {"state": state, **SERVICE_PRESENTATIONS[state], "label": label}


DOCKER_TTL = 5.0
DOCKER_TIMEOUT = 1.0
_DOCKER_LOCK = threading.Lock()
_DOCKER_CACHE = {"read": 0.0, "checked": None, "available": False, "containers": {}}


def docker_containers(now=None):
    """Read all running containers once per poll cadence.

    Docker is optional. A missing or slow daemon is an unknown observation,
    never a reason for the Home page itself to fail.
    """
    now = time.time() if now is None else now
    with _DOCKER_LOCK:
        if _DOCKER_CACHE["read"] and now - _DOCKER_CACHE["read"] < DOCKER_TTL:
            return dict(_DOCKER_CACHE, containers=dict(_DOCKER_CACHE["containers"]))
        containers = {}
        available = False
        try:
            out = subprocess.run(
                ["docker", "ps", "--format", "{{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"],
                capture_output=True, text=True, timeout=DOCKER_TIMEOUT, check=False,
            )
            available = out.returncode == 0
            if available:
                for line in out.stdout.splitlines():
                    fields = line.split("\t", 3)
                    if len(fields) == 4 and fields[0]:
                        name, image, status, ports = fields
                        containers[name] = {
                            "name": name, "image": image, "status": status, "ports": ports,
                        }
        except (OSError, subprocess.TimeoutExpired):
            pass
        value = {"read": now, "checked": now, "available": available,
                 "containers": containers}
        _DOCKER_CACHE.update(value)
        return dict(value, containers=dict(containers))


def topology_state(scripts):
    """Enrich the project's declared topology with observations and verdicts."""
    declared = project.CONFIG.get("topology") or {}
    nodes = declared.get("nodes") if isinstance(declared.get("nodes"), list) else []
    tiers = declared.get("tiers") if isinstance(declared.get("tiers"), list) else []
    edges = declared.get("edges") if isinstance(declared.get("edges"), list) else []
    groups = declared.get("groups") if isinstance(declared.get("groups"), list) else []
    by_script = {script["id"]: script for script in scripts}
    docker = docker_containers() if any(node.get("kind") == "container" for node in nodes) else None
    checked = time.time()
    rendered = []
    for declared_node in nodes:
        if not isinstance(declared_node, dict) or not declared_node.get("id"):
            continue
        node = dict(declared_node)
        kind = node.get("kind", "external")
        source = by_script.get(node.get("script")) if kind == "script" else None
        if source:
            for key in ("name", "note", "port", "reveal"):
                if key not in node and source.get(key) not in (None, ""):
                    node[key] = source[key]
            node["script_id"] = source["id"]
            node["presentation"] = dict(
                source.get("presentation") or SERVICE_PRESENTATIONS["unchecked"])
            node["presentation"].setdefault("state", "unchecked")
            node["checked"] = checked
        elif kind == "container":
            info = docker["containers"].get(node.get("container")) if docker and docker["available"] else None
            node["checked"] = docker["checked"] if docker else checked
            if docker and docker["available"]:
                node["container_info"] = info
                if info and node.get("port"):
                    answering = port_open(node["port"])
                    node["presentation"] = present_service(node, is_port_open=answering)
                elif info:
                    node["presentation"] = dict(SERVICE_PRESENTATIONS["running_unchecked"], state="running_unchecked")
                else:
                    node["presentation"] = present_service(node, is_port_open=False)
            else:
                node["presentation"] = dict(SERVICE_PRESENTATIONS["unchecked"], state="unchecked")
        elif kind == "port":
            node["checked"] = checked
            node["presentation"] = present_service(node, is_port_open=port_open(node.get("port")))
        else:
            node["checked"] = None
            node["presentation"] = dict(SERVICE_PRESENTATIONS["unchecked"], state="unchecked")
        if node["presentation"]["state"] == "port_answering":
            if node.get("url"):
                node["link"] = node["url"]
            elif kind == "script" and node.get("port"):
                node["link"] = "http://localhost:%s" % node["port"]
        rendered.append(node)
    by_id = {node["id"]: node for node in rendered}
    member_ids = {member for group in groups if isinstance(group, dict)
                  for member in group.get("members", []) if isinstance(member, str)}
    contradictory = any(by_id.get(member, {}).get("full_only") for member in member_ids)
    rendered_groups = []
    if not contradictory:
        for declared_group in groups:
            if not isinstance(declared_group, dict) or not declared_group.get("id"):
                continue
            members = [by_id[member] for member in declared_group.get("members", [])
                       if member in by_id]
            if not members:
                continue
            group = dict(declared_group)
            group["kind"] = "group"
            group["members"] = members
            group["presentation"] = present_service_group(members)
            group["checked"] = max(
                (member.get("checked") or 0 for member in members), default=0) or None
            rendered_groups.append(group)
    return {"tiers": tiers, "nodes": rendered, "groups": rendered_groups, "edges": edges}


def live_run_for(script_id):
    with RUNS_LOCK:
        for run in reversed(list(RUNS.values())):
            if run.script_id == script_id and not run.done:
                return run
    return None


START_LOCK = threading.RLock()


def start_script(script_id, chosen=None, approval=None, task_id=None, idempotency_key=None,
                 trigger=None, schedule_slot=None):
    """Start a registered script. `trigger="schedule"` is the scheduler's own,
    in-process call and never reachable from a request: switching a schedule on
    is the consent its runs carry instead of a per-run approval."""
    with START_LOCK:
        return _start_script(script_id, chosen, approval, task_id, idempotency_key,
                             trigger, schedule_slot)


def _start_script(script_id, chosen=None, approval=None, task_id=None, idempotency_key=None,
                  trigger=None, schedule_slot=None):
    script = find_script(script_id)
    if not script:
        return None, "unknown script: %s" % script_id
    why = blocked(script)
    if why:
        # Refused here rather than spawned and left to fail: a container has no
        # xcrun to not-find, and the useful sentence is this one, not bash's.
        return None, "%s runs on the Mac, not in the console container — %s. " \
                     "Run it from a terminal: cd %s && %s" % (
                         script_id, why, host_cwd(script), script["cmd"])
    from ..core import policy
    from ..work import workspace
    import hashlib
    request_digest = hashlib.sha256(json.dumps([script, chosen, task_id], sort_keys=True).encode()).hexdigest()
    if idempotency_key:
        with workspace.database() as conn:
            previous = workspace.get(conn, "run_request", str(idempotency_key))
        if previous:
            if previous['digest'] != request_digest:
                raise ValueError('Run request key already used for different options or command')
            with RUNS_LOCK:
                previous_run = RUNS.get(previous['run_id'])
            if previous_run:
                return previous_run, 'existing request'
            raise ValueError('This request already started run ' + previous['run_id'] + '; retrieve its durable record')
    existing = live_run_for(script_id)
    if existing:
        return existing, "already running"
    env_extra, options = resolve_options(script, chosen)
    scheduled = trigger == "schedule"
    if scheduled:
        review = policy.describe(script, chosen)
    else:
        policy.authorize(script, chosen, approval)
    run = Run(script, env_extra, options)
    if scheduled:
        run.trigger = "schedule"
        run.trigger_note = "started by its schedule" + (" for the %s slot" % schedule_slot if schedule_slot else "")
        if review["requires_approval"]:
            run.trigger_note += ("; it asks for confirmation when run by hand, and switching its "
                                 "schedule on is that consent")
    if task_id:
        workspace.task(task_id)
        run.task_id = task_id
        run.snapshot = workspace.snapshot()
    if idempotency_key:
        with workspace.database() as conn:
            workspace.put(conn, 'run_request', str(idempotency_key), {'digest': request_digest, 'run_id': run.id})
    with RUNS_LOCK:
        RUNS[run.id] = run
    run.start()
    return run, None


def beginner_role(script):
    """A discoverability label; execution still uses the registered approval policy."""
    if script.get('service'):
        return 'preview'
    if script.get('role') in {'check','operation'}:
        return script['role']
    words=(script.get('id','')+' '+script.get('name','')).lower()
    if re.search(r'\b(deploy|publish|release|install|delete|remove|down|backup|dump)\b',words):
        return 'operation'
    return 'check' if re.search(r'\b(tests?|lint|typecheck|verify|build|checks?|analy[sz]e)\b',words) else 'operation'


def state(include_runs=True):
    with RUNS_LOCK:
        all_runs = list(RUNS.values())
    latest = {}
    for run in all_runs:
        latest[run.script_id] = run
    persisted = {}
    history = []
    from pathlib import Path
    for path in sorted(Path(RUNS_DIR).glob('*/meta.json'), reverse=True)[:100]:
        if path.parent.name == 'latest' or path.is_symlink() or not path.resolve().is_relative_to(Path(RUNS_DIR).resolve()):
            continue
        try:
            if path.stat().st_size > 300000:
                continue
            value = json.loads(path.read_text())
            if not isinstance(value, dict) or not value.get('id') or not value.get('script_id'):
                continue
            if value.get('status') in {'running','starting'}:
                value = {**value, 'status':'disconnected', 'note':'Recorded owner is unavailable; process status is unconfirmed.'}
            value = presented_run(value)
            history.append(value)
            key = value['script_id']
            if key not in persisted or value.get('started',0) > persisted[key].get('started',0):
                persisted[key] = value
        except (OSError, ValueError):
            continue
    out = []
    declared_scripts = load_scripts()
    from ..work import schedule
    schedule_records = schedule.records()
    for script in declared_scripts:
        run = latest.get(script["id"])
        entry = {
            "id": script["id"],
            "name": script.get("name", script["id"]),
            # env is the tab (Local or Production); group is the section in it.
            "env": script.get("env", "Local"),
            "group": script.get("group", "Other"),
            "cmd": script["cmd"],
            "cwd": script.get("cwd", "."),
            "note": script.get("note", ""),
            "service": bool(script.get("service")),
            # A service with no port has nowhere for a link to go, but it may
            # still have a window worth bringing forward. It names the script
            # that reveals it; the console already knows how to run a script.
            "reveal": script.get("reveal", ""),
            "role": beginner_role(script),
            "confirm": bool(script.get("confirm")),
            "options": script.get("options", []),
            "run": run.meta() if run else persisted.get(script["id"]),
            # "" when it can run here. The page shows the reason instead of a
            # Run button, so the split is visible before it is discovered.
            "blocked": blocked(script),
        }
        if entry["blocked"]:
            # The line to paste, spelled for the Mac's filesystem rather than
            # for /repo, which exists only in here.
            entry["host_cmd"] = "cd %s && %s" % (host_cwd(script), script["cmd"])
        if script.get("port"):
            entry["port"] = script["port"]
            entry["port_open"] = port_open(script["port"])
            # Up, but not ours. Say whose it is rather than offering to start
            # a second copy of something that is already answering.
            #
            # Services only. A one-shot command may name a port purely to get a
            # health dot — db-info declares 5432 so the page can say whether
            # postgres is answering, and it is Docker that is listening there.
            # Offering to stop that would have killed com.docker.backend.
            if (entry["service"] and entry["port_open"]
                    and not (run and not run.done)):
                entry["foreign"] = listener_on(script["port"])
        if entry["service"]:
            entry["presentation"] = present_service(
                script, run if run and not run.done else None,
                entry.get("port_open"))
        schedule.annotate(entry, script, schedule_records)
        out.append(entry)
    declared_ids={script['id'] for script in declared_scripts}
    for run in all_runs:
        if run.script_id in declared_ids or run.done:
            continue
        out.append({'id':run.script_id,'name':run.script_name,'env':'Local','group':'Assistant sessions',
                    'cmd':run.cmd,'cwd':run.rel_cwd,'note':'Started from Settings. Stop ends the owned client process.',
                    'service':False,'reveal':'','role':'operation','confirm':True,'options':[],
                    'run':run.meta(),'blocked':'Start assistant sessions from Settings.'})
    merged = {r["id"]:r for r in history}
    merged.update({r.id:presented_run(r.meta()) for r in all_runs})
    recent = sorted(merged.values(),key=lambda r:r.get("started",0),reverse=True)[:25]
    return {"scripts": out, "runs": recent if include_runs else [], "repo": REPO_ROOT,
            "topology": topology_state(out),
            "host": "container" if IN_CONTAINER else "mac"}


def saved_log(run_id, max_lines=MAX_MEM_LINES):
    """The tail of a finished run's output.log, or None when there is no such run."""
    if not isinstance(run_id, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,200}", run_id) or ".." in run_id:
        return None
    root = os.path.realpath(RUNS_DIR)
    path = os.path.realpath(os.path.join(RUNS_DIR, run_id, "output.log"))
    if not path.startswith(root + os.sep) or not os.path.isfile(path):
        return None
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        lines = fh.read().splitlines()
    return "\n".join(lines[-max_lines:])


def pages():
    """Every page in pages/, newest first, with the title it gives itself."""
    try:
        names = [n for n in os.listdir(PAGES_DIR) if n.endswith(".html")]
    except OSError:
        return []
    out = []
    for name in names:
        path = os.path.join(PAGES_DIR, name)
        title = name[:-5]
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                match = re.search(r"<title>(.*?)</title>", fh.read(8192), re.S | re.I)
            if match:
                title = match.group(1).strip()
        except OSError:
            pass
        out.append({
            "file": name,
            "title": title,
            "url": "/pages/" + name,
            "modified": os.path.getmtime(path),
        })
    out.sort(key=lambda page: page["modified"], reverse=True)
    return out
