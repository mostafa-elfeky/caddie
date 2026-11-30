"""The logs, read where they already are — what Kibana used to be for.

The ELK stack existed to answer one question: *what did the server say?* It
answered it well and cost three containers, 8GB of volume and a JVM to do it,
for a log corpus that arrives as a handful of files an rsync puts on this disk.
Elasticsearch, Logstash and Kibana are gone; this module reads the same bytes
they read and the console renders them.

Two places logs actually live:

  the inbox   `infra/monitoring/logs-inbox/**` — production, pulled down by
              `infra/monitoring/fetch-logs.sh` (the `prod-logs` script). This is
              exactly the path Logstash tailed, so nothing about the fetch side
              changes; only the reader on this end does.
  the daemon  `docker logs` for whatever is running locally. Docker Desktop's
              own log pane shows one container at a time with no level filter
              and no search worth the name; this shows them the same way as
              prod, through the same filters.

Three line shapes, because that is what the pipeline had to handle and the
files did not change when it went away:

  (a) flat-dotted ECS   {"@timestamp":…, "log.level":"info", "service.name":…}
      — what the Python services emit.
  (b) nested ECS        {"@timestamp":…, "log":{"level":"info"}, "service":{"name":…}}
      — what logback emits on the Java side.
  (c) the Docker wrap   {"log":"{…inner ecs…}\n","stream":"stdout","time":…}
      — a json-file driver's envelope around either of the above, or around a
      line that was never JSON at all.

Anything that parses as none of those is still a line somebody wrote, so it is
kept as raw text rather than dropped. A log reader that hides what it cannot
classify is worse than no log reader: the line you most need is usually the
malformed one.

Stdlib only, like the rest of the console.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
from datetime import datetime, timedelta, timezone

from . import project

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = str(project.ROOT)
# A directory of log files shipped in from elsewhere. Configured per project;
# absent means this project has no inbox and only its containers are readable.
_inbox = (project.CONFIG.get("logs") or {}).get("inbox") or ""
INBOX = str(project.in_project(_inbox)) if _inbox else ""


def reload_config():
    global _inbox, INBOX
    _inbox = (project.CONFIG.get("logs") or {}).get("inbox") or ""
    INBOX = str(project.in_project(_inbox)) if _inbox else ""

# How much of each file's tail to even look at. Filtering happens over this
# window, so a search reaches further back than the rows it returns — but not
# so far that one call reads a gigabyte off a spinning inbox.
SCAN_BYTES = 4 * 1024 * 1024
DOCKER_SCAN_LINES = 4000
DEFAULT_LIMIT = 300
MAX_LIMIT = 5000

LEVELS = ["error", "warn", "info", "debug", "trace"]
# What the level below counts as, for a filter that says "warn and worse".
RANK = {"error": 0, "fatal": 0, "critical": 0, "severe": 0,
        "warn": 1, "warning": 1,
        "info": 2, "notice": 2,
        "debug": 3, "trace": 4, "": 5}

# `docker logs --timestamps` prefixes an RFC3339Nano stamp and a space.
_DOCKER_TS = re.compile(r"^(\d{4}-\d\d-\d\dT[\d:.]+Z?)\s(.*)$", re.S)
_SINCE = re.compile(r"^(\d+)\s*([smhd])$")

# A level out of a line that was never JSON. Local containers mostly log plain
# text — uvicorn's "INFO:     …", postgres's "[27] LOG:  …", nginx's "[error] …"
# — and without this the level filter is dead for exactly the containers the
# Docker Desktop pane was being used to read. The token has to be delimited by
# ":" or wrapped in brackets and sit near the front of the line, so a message
# that merely contains the word "error" is not promoted to one.
_TEXT_LEVEL = re.compile(
    r"(?:^|[\s\[|])(TRACE|DEBUG|INFO|NOTICE|WARN|WARNING|ERR|ERROR|FATAL|"
    r"CRITICAL|SEVERE|PANIC|LOG)(?=[\]:]|\s{2,})", re.I)
# Postgres calls an ordinary line LOG and a crash PANIC; neither means what the
# word means anywhere else.
_TEXT_ALIAS = {"log": "info", "notice": "info", "panic": "error", "err": "error"}


# ------------------------------------------------------------------ parsing

def _dig(obj, *path):
    """`obj["log"]["level"]`, but None instead of an exception at any step."""
    for key in path:
        if not isinstance(obj, dict):
            return None
        obj = obj.get(key)
    return obj


def _first(obj, *keys):
    """The first of these keys that carries a scalar, flat or dotted-nested.

    "log.level" is looked up both as a literal key (Python's flat-dotted shape)
    and as a walk (logback's nested one), because both shapes describe the same
    ECS field and the reader should not care which service wrote the line.
    """
    for key in keys:
        val = obj.get(key)
        if val is None and "." in key:
            val = _dig(obj, *key.split("."))
        if isinstance(val, (str, int, float)) and str(val) != "":
            return str(val)
    return ""


def _norm_level(raw: str) -> str:
    low = (raw or "").strip().lower()
    if low in ("warning",):
        return "warn"
    if low in ("fatal", "critical", "severe"):
        return "error"
    return low


def _sniff_level(text: str) -> str:
    """The level a plain-text line is wearing, or "" if it is not wearing one."""
    match = _TEXT_LEVEL.search(text[:160])
    if not match:
        return ""
    word = match.group(1).lower()
    return _norm_level(_TEXT_ALIAS.get(word, word))


def parse(line: str) -> dict:
    """One line of a log file as a row the page can render.

    Always returns a row. `parsed` says whether the fields were read out of
    JSON or guessed at, so the page can be honest about which it is showing.
    """
    text = line.rstrip("\n").rstrip("\r")
    if not text.strip():
        return {}

    row = {"ts": "", "level": "", "message": text, "logger": "", "service": "",
           "stream": "", "parsed": False, "raw": None}

    doc = None
    if text.lstrip().startswith("{"):
        try:
            doc = json.loads(text)
        except (json.JSONDecodeError, ValueError):
            doc = None
    if not isinstance(doc, dict):
        row["level"] = _sniff_level(text)
        return row

    # (c) the Docker json-file envelope: the real event is a JSON string under
    # "log". Unwrap it and carry the envelope's stream/time forward, because on
    # a line that was never JSON inside, they are the only fields there are.
    outer_time, stream = "", ""
    inner = doc.get("log")
    if isinstance(inner, str) and ("stream" in doc or "time" in doc):
        outer_time = str(doc.get("time") or "")
        stream = str(doc.get("stream") or "")
        candidate = inner.strip()
        unwrapped = None
        if candidate.startswith("{"):
            try:
                got = json.loads(candidate)
                unwrapped = got if isinstance(got, dict) else None
            except (json.JSONDecodeError, ValueError):
                unwrapped = None
        if unwrapped is not None:
            doc = unwrapped
        else:
            # A plain line wearing a Docker envelope. Keep the text; never
            # promote the string `log` into the level/logger fields.
            row.update({"ts": outer_time, "stream": stream,
                        "message": candidate, "parsed": True, "raw": doc,
                        "level": _sniff_level(candidate)})
            return row

    row["raw"] = doc
    row["parsed"] = True
    row["ts"] = _first(doc, "@timestamp", "timestamp", "time") or outer_time
    row["level"] = _norm_level(_first(doc, "log.level", "level", "severity"))
    row["logger"] = _first(doc, "log.logger", "logger_name", "logger")
    row["service"] = _first(doc, "service.name", "service", "container")
    row["stream"] = _first(doc, "stream") or stream
    row["message"] = _first(doc, "message", "msg", "log") or text
    if not row["level"]:
        row["level"] = _sniff_level(row["message"])

    # A stack trace is the half of an error line that says what happened.
    trace = _first(doc, "error.stack_trace", "stack_trace", "exception")
    if trace:
        row["trace"] = trace
    return row


# ------------------------------------------------------------------ reading

def _tail_bytes(path: str, budget: int) -> str:
    """The last `budget` bytes of a file, cut back to a line boundary."""
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as fh:
            if size > budget:
                fh.seek(size - budget)
                fh.readline()          # drop the partial first line
            return fh.read().decode("utf-8", "replace")
    except (OSError, ValueError):
        return ""


def _walk_inbox() -> list[str]:
    """Every log file in the inbox, newest first.

    The same globs the pipeline used: `.log`, `.json`, and the rotated logback
    segments (`api-service.log.2026-07-09.0`). `.gz` is skipped — the
    fetcher already leaves a decompressed copy beside it, so reading both would
    show every rotated line twice.
    """
    found = []
    if not os.path.isdir(INBOX):
        return found
    for root, _dirs, files in os.walk(INBOX):
        for name in files:
            if name.endswith(".gz") or name.startswith("."):
                continue
            if not (".log" in name or name.endswith(".json")):
                continue
            full = os.path.join(root, name)
            try:
                found.append((os.path.getmtime(full), full))
            except OSError:
                continue
    found.sort(reverse=True)
    return [path for _mtime, path in found]


def _rel(path: str) -> str:
    return os.path.relpath(path, INBOX)


def _containers() -> list[dict]:
    """Local containers, running or not — `docker ps -a`, cheaply."""
    try:
        out = subprocess.run(
            ["docker", "ps", "-a", "--format", "{{.Names}}\t{{.Status}}\t{{.Image}}"],
            capture_output=True, text=True, timeout=6, cwd=REPO_ROOT)
    except (OSError, subprocess.SubprocessError):
        return []
    if out.returncode != 0:
        return []
    rows = []
    for line in out.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) >= 3 and parts[0].strip():
            rows.append({"name": parts[0].strip(), "status": parts[1].strip(),
                         "image": parts[2].strip(),
                         "up": parts[1].strip().lower().startswith("up")})
    return rows


def _docker_lines(name: str, tail: int) -> list[str]:
    """`docker logs`, stdout and stderr together, newest-last.

    `--timestamps` because a container that logs plain text has no other clock,
    and the row needs one to sort against the rest.
    """
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name or ""):
        return []
    try:
        out = subprocess.run(
            ["docker", "logs", "--timestamps", "--tail", str(tail), name],
            capture_output=True, text=True, timeout=20, cwd=REPO_ROOT)
    except (OSError, subprocess.SubprocessError):
        return []
    merged = (out.stdout or "") + (out.stderr or "")
    return merged.splitlines()


def _from_docker_line(line: str, name: str) -> dict:
    """A `docker logs --timestamps` line, whose stamp sits outside the JSON."""
    stamp = ""
    body = line
    match = _DOCKER_TS.match(line)
    if match:
        stamp, body = match.group(1), match.group(2)
    row = parse(body)
    if not row:
        return {}
    if not row.get("ts"):
        row["ts"] = stamp
    if not row.get("service"):
        row["service"] = name
    row["source"] = name
    return row


# ------------------------------------------------------------------ filters

def _since_cutoff(since: str) -> str:
    """"30m" / "24h" / "7d" as an ISO instant, or "" for no lower bound."""
    match = _SINCE.match((since or "").strip())
    if not match:
        return ""
    amount, unit = int(match.group(1)), match.group(2)
    delta = {"s": timedelta(seconds=amount), "m": timedelta(minutes=amount),
             "h": timedelta(hours=amount), "d": timedelta(days=amount)}[unit]
    return (datetime.now(timezone.utc) - delta).isoformat().replace("+00:00", "Z")


def _keep(row, want_level, needle, cutoff, service) -> bool:
    if want_level:
        # "warn" means warn and worse, the way a log level always has.
        if RANK.get(row.get("level", ""), 5) > RANK.get(want_level, 5):
            return False
    if service and service.lower() not in (
            (row.get("service", "") + " " + row.get("source", "")).lower()):
        return False
    if cutoff and row.get("ts") and row["ts"] < cutoff:
        return False
    if needle:
        hay = "\t".join((row.get("message", ""), row.get("logger", ""),
                         row.get("service", ""), row.get("trace", "")))
        if needle not in hay.lower():
            return False
    return True


# ------------------------------------------------------------------- public

def sources() -> dict:
    """What there is to read: inbox files and local containers."""
    files = []
    for path in _walk_inbox():
        try:
            stat = os.stat(path)
        except OSError:
            continue
        files.append({"id": "file:" + _rel(path), "name": _rel(path),
                      "bytes": stat.st_size, "mtime": stat.st_mtime})
    containers = [{"id": "docker:" + c["name"], "name": c["name"],
                   "status": c["status"], "image": c["image"], "up": c["up"]}
                  for c in _containers()]
    total = sum(f["bytes"] for f in files)
    return {
        "inbox": INBOX,
        "inbox_exists": os.path.isdir(INBOX),
        "files": files,
        "containers": containers,
        "bytes": total,
        # The fetch is a script, not something this module does: reading must
        # never quietly ssh to production.
        "fetch_script": "prod-logs",
        "levels": LEVELS,
    }


def read(source: str = "prod", limit: int = DEFAULT_LIMIT, level: str = "",
         q: str = "", since: str = "", order: str = "desc") -> dict:
    """Rows from one source, filtered, newest first by default.

    `source` is "prod" (every inbox file merged, which is what Kibana showed),
    "file:<relative path>" for one of them, or "docker:<container>".
    """
    limit = max(1, min(int(limit or DEFAULT_LIMIT), MAX_LIMIT))
    want_level = _norm_level(level)
    needle = (q or "").strip().lower()
    cutoff = _since_cutoff(since)
    started = time.time()

    rows, scanned, read_from = [], 0, []

    if source.startswith("docker:"):
        name = source[len("docker:"):]
        for line in _docker_lines(name, DOCKER_SCAN_LINES):
            scanned += 1
            row = _from_docker_line(line, name)
            if row and _keep(row, want_level, needle, cutoff, ""):
                rows.append(row)
        read_from.append(name)
    else:
        if source.startswith("file:"):
            wanted = os.path.normpath(os.path.join(INBOX, source[len("file:"):]))
            # Never let a source name walk out of the inbox.
            paths = [wanted] if (
                os.path.commonpath([os.path.realpath(INBOX),
                                    os.path.realpath(wanted)])
                == os.path.realpath(INBOX) and os.path.isfile(wanted)) else []
        else:
            paths = _walk_inbox()
        for path in paths:
            chunk = _tail_bytes(path, SCAN_BYTES)
            if not chunk:
                continue
            label = _rel(path)
            read_from.append(label)
            for line in chunk.splitlines():
                scanned += 1
                row = parse(line)
                if not row:
                    continue
                row["source"] = label
                if not row.get("service"):
                    # The fetcher names files after what wrote them, so the
                    # filename is a better guess at the service than nothing.
                    row["service"] = os.path.basename(label).split("-")[0]
                if _keep(row, want_level, needle, cutoff, ""):
                    rows.append(row)

    # An unparsed line has no clock of its own; sorting on "" would bury every
    # one of them at the bottom regardless of where it actually sat. They keep
    # file order among themselves by being stable-sorted on a shared key.
    rows.sort(key=lambda r: r.get("ts") or "", reverse=(order != "asc"))
    total = len(rows)

    # Counted over everything that matched, not over the page being returned:
    # "300 of 1201 · 5 warn" would otherwise be five warnings out of the 300
    # shown, which reads as five in the whole window and is the wrong number to
    # act on. The point of the tally is to say whether there is anything bad in
    # there at all.
    counts = {}
    for row in rows:
        key = row.get("level") or "other"
        counts[key] = counts.get(key, 0) + 1

    rows = rows[:limit]

    return {
        "source": source,
        "rows": rows,
        "matched": total,
        "returned": len(rows),
        "scanned": scanned,
        "truncated": total > len(rows),
        "files": read_from,
        "counts": counts,
        "took_ms": int((time.time() - started) * 1000),
        "filters": {"level": want_level, "q": q, "since": since, "limit": limit},
    }
