"""Is the other side up? — the two questions home asks that are not local ports.

The Scripts tab already answers "is the local backend listening" with a TCP
check per declared port. This module answers the two things that need more than
a socket:

  prod()  the project's declared read-only HTTP checks. They must be safe to
          repeat. This is still somebody else's server, so the answer is cached
          and only ever refreshed in one thread at a time.

  repo()  branch, last commit, and how much is uncommitted. Cheap, but shelling
          out to git on every 5s poll is not, so it is cached too.

Neither ever raises: a probe that cannot answer says so in its own row, because
the page's job is to show the state, including "we do not know".
"""

import json
import os
import subprocess
import threading
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
from ..core import project

REPO_ROOT = str(project.ROOT)

_prod = project.CONFIG.get("prod") or {}
# The environment variable still wins, so a probe can be pointed at staging for
# one run without editing the project's config.
PROD_BASE = (os.environ.get("PROD_BASE_URL") or _prod.get("base_url") or "").rstrip("/")

# label, path, what a healthy answer looks like.
#
# Caddy falls back to index.html for anything it does not route, so a broken API
# route answers 200 text/html and passes a status-code-only check. Every JSON
# row here is gated on the content type for that reason — the same gate
# smoke.sh uses, and the same reason.
# The project's own list, from `.console/config.json`. A project that names
# none gets an empty panel that says so, which is the honest answer — the
# alternative is a green tick earned by probing nothing.
CHECKS = [
    (c.get("label", c.get("path", "check")), c.get("path", "/"),
     c.get("kind", "html"), c.get("needle", ""), c.get("why", ""))
    for c in (_prod.get("checks") or [])
]

PROD_TTL = 120.0        # seconds a reading stays good for
REPO_TTL = 10.0
TIMEOUT = 12.0

_prod_lock = threading.Lock()
_prod_cache = {"checked": None, "base": PROD_BASE, "checks": [], "ok": None}
_prod_busy = False

_repo_lock = threading.Lock()
_repo_cache = {"read": 0.0, "value": None}


def reload_config():
    global _prod, PROD_BASE, CHECKS, _prod_cache
    _prod = project.CONFIG.get("prod") or {}
    PROD_BASE = (os.environ.get("PROD_BASE_URL") or _prod.get("base_url") or "").rstrip("/")
    CHECKS = [(c.get("label", c.get("path", "check")), c.get("path", "/"),
               c.get("kind", "html"), c.get("needle", ""), c.get("why", ""))
              for c in (_prod.get("checks") or [])]
    with _prod_lock:
        _prod_cache = {"checked": None, "base": PROD_BASE, "checks": [], "ok": None}


# --- production ----------------------------------------------------------------

def _one(label, path, kind, needle, why):
    """One GET, reported the way the page wants to read it."""
    row = {"label": label, "path": path, "why": why, "ok": False,
           "code": None, "ms": None, "detail": ""}
    started = time.time()
    request = urllib.request.Request(PROD_BASE + path, method="GET",
                                     headers={"User-Agent": "cockpit-console"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            body = response.read(200000).decode("utf-8", "replace")
            row["code"] = response.status
            ctype = (response.headers.get("Content-Type") or "").lower()
    except urllib.error.HTTPError as exc:
        row["code"] = exc.code
        row["ms"] = int((time.time() - started) * 1000)
        row["detail"] = "HTTP %s" % exc.code
        return row
    except Exception as exc:                                  # DNS, TLS, timeout
        row["ms"] = int((time.time() - started) * 1000)
        # URLError wraps the thing that actually went wrong; the wrapper's name
        # ("url error") says nothing you can act on, its reason does.
        reason = str(getattr(exc, "reason", "") or exc) or "The check failed"
        row["detail"] = reason[:80]
        return row

    row["ms"] = int((time.time() - started) * 1000)
    if kind == "json" and not ctype.startswith("application/json"):
        # The give-away that the API is not routed: the SPA answered instead.
        row["detail"] = ("fell through to the SPA" if ctype.startswith("text/html")
                         else "answered %s" % (ctype.split(";")[0] or "nothing"))
        return row
    if needle not in body:
        row["detail"] = "200, but not what it should say"
        return row
    row["ok"] = True
    return row


def _probe():
    if not PROD_BASE or not CHECKS:
        # Nothing configured is not a failure. `ok: None` is the third state the
        # page already understands: not proved, not broken, not asked.
        return {"checked": time.time(), "base": PROD_BASE, "checks": [],
                "ok": None}
    rows = [None] * len(CHECKS)

    def run(i, spec):
        rows[i] = _one(*spec)

    threads = [threading.Thread(target=run, args=(i, spec), daemon=True)
               for i, spec in enumerate(CHECKS)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(TIMEOUT + 3)
    rows = [r for r in rows if r]
    return {"checked": time.time(), "base": PROD_BASE, "checks": rows,
            "ok": bool(rows) and all(r["ok"] for r in rows)}


def prod(force=False):
    """The last reading, refreshed if it is stale — never two refreshes at once."""
    global _prod_busy
    with _prod_lock:
        cache = dict(_prod_cache)
        fresh = cache["checked"] and (time.time() - cache["checked"]) < PROD_TTL
        if (fresh and not force) or _prod_busy:
            return dict(cache, stale=not fresh, checking=_prod_busy)
        _prod_busy = True

    reading = None
    try:
        reading = _probe()
    finally:
        with _prod_lock:
            _prod_busy = False
            if reading:
                _prod_cache.update(reading)
    return dict(reading, stale=False, checking=False)


def prod_cached():
    """What we already know, without touching the network. May be empty."""
    with _prod_lock:
        cache = dict(_prod_cache)
    fresh = cache["checked"] and (time.time() - cache["checked"]) < PROD_TTL
    return dict(cache, stale=not fresh, checking=_prod_busy)


# --- this working copy -----------------------------------------------------------

def _git(*args):
    # --no-optional-locks: `git status` refreshes the index and takes
    # .git/index.lock to do it. This runs every few seconds against a working
    # copy somebody is committing in, and the collision surfaces over there as
    # "Unable to create .git/index.lock", not here. Reading is never worth
    # taking a write lock for.
    out = subprocess.run(("git", "--no-optional-locks") + args, cwd=REPO_ROOT,
                         capture_output=True, text=True, timeout=10)
    return out.stdout.strip() if out.returncode == 0 else ""


# A count of changed files says how much moved; it never says where. These two
# answer "what have I been doing" without anyone opening a terminal: the last
# few commits, and which parts of the tree the uncommitted work is sitting in.
RECENT_COMMITS = 5
TOP_AREAS = 4


def _recent_commits(limit=RECENT_COMMITS):
    raw = _git("log", "-%d" % limit, "--format=%h\x1f%s\x1f%cr")
    out = []
    for line in raw.split("\n"):
        if not line.strip():
            continue
        parts = line.split("\x1f")
        out.append({
            "commit": parts[0],
            "subject": parts[1] if len(parts) > 1 else "",
            "when": parts[2] if len(parts) > 2 else "",
        })
    return out


def _changed_areas(porcelain_lines, limit=TOP_AREAS):
    """Group uncommitted paths by the directory a person would name.

    Two segments, because one is too coarse to mean anything in a monorepo
    ("apps" is not an answer) and three is already implementation detail.
    """
    counts = {}
    for line in porcelain_lines:
        path = line[3:].strip().strip('"')
        if " -> " in path:                       # a rename reports both sides
            path = path.split(" -> ", 1)[1]
        if not path:
            continue
        parts = [p for p in path.split("/") if p]
        area = "/".join(parts[:2]) if len(parts) > 2 else (
            parts[0] if len(parts) > 1 else "repository root")
        counts[area] = counts.get(area, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    # How many areas did not fit, so the page can say the chips are a top
    # four rather than letting them read as the whole distribution.
    return ([{"path": name, "files": n} for name, n in ranked[:limit]],
            max(0, len(ranked) - limit))


def repo():
    with _repo_lock:
        if _repo_cache["value"] and time.time() - _repo_cache["read"] < REPO_TTL:
            return _repo_cache["value"]
    try:
        dirty = [l for l in _git("status", "--porcelain").split("\n") if l.strip()]
        areas, areas_more = _changed_areas(dirty)
        tracked = [l for l in dirty if not l.startswith("??")]
        subject = _git("log", "-1", "--format=%h\x1f%s\x1f%cr").split("\x1f")
        value = {
            "branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
            "dirty": len(tracked),
            "untracked": len(dirty) - len(tracked),
            "commit": subject[0] if subject else "",
            "subject": subject[1] if len(subject) > 1 else "",
            "when": subject[2] if len(subject) > 2 else "",
            "recent": _recent_commits(),
            "areas": areas,
            "areas_more": areas_more,
        }
    except Exception:
        value = {"error": "Repository status is unavailable"}
    with _repo_lock:
        _repo_cache.update({"read": time.time(), "value": value})
    return value


if __name__ == "__main__":                                    # a quick look
    print(json.dumps({"repo": repo(), "prod": prod()}, indent=2))


# --- the code behind a card ------------------------------------------------------
# A card says what was decided and shows what it looked like; the one thing it
# could never do was show the change itself. Rather than have agents paste
# commit ids into notes — text that cannot be clicked and goes stale the moment
# a branch is rebased — the convention is a trailer on the commit message,
#
#     Task: T-0284
#
# and this reads git for it. Git is the source of truth either way; a copy of a
# sha on a card is a second one that can disagree.

TRAILER = "Task:"
_remote_cache: dict = {}


def remote_web_url() -> str:
    """The project's remote as a browsable base, or "" when there is none.

    A project served by Cockpit need not have a GitHub remote at all, and one
    with no remote should still list its commits — just without links.
    """
    if "url" in _remote_cache:
        return _remote_cache["url"]
    raw = _git("remote", "get-url", "origin")
    url = ""
    if raw.startswith("git@") and ":" in raw:
        host, _, path = raw[4:].partition(":")
        url = "https://%s/%s" % (host, path)
    elif raw.startswith(("https://", "http://")):
        url = raw
    if url.endswith(".git"):
        url = url[: -len(".git")]
    _remote_cache["url"] = url
    return url


def commits_for(card_id: str, limit: int = 30) -> dict:
    """Commits that claim this card, and commits that merely name it.

    The trailer is the claim. A loose mention is reported separately and never
    silently merged in, because a message can name a card without being its
    work — this repo already has commits that discuss a card id in passing.
    """
    if not card_id or not card_id.replace("-", "").isalnum():
        return {"commits": [], "base": "", "trailer": TRAILER}
    fmt = "%H\x1f%h\x1f%s\x1f%an\x1f%cI"

    def log(*grep):
        raw = _git("log", "--no-merges", "-%d" % limit, "--format=" + fmt, *grep)
        rows = []
        for line in raw.split("\n"):
            if not line.strip():
                continue
            parts = line.split("\x1f")
            if len(parts) == 5:
                rows.append(dict(zip(("sha", "short", "subject", "author", "at"), parts)))
        return rows

    claimed = log("--grep=^%s.*%s" % (TRAILER, card_id), "--extended-regexp")
    seen = {c["sha"] for c in claimed}
    mentions = [c for c in log("--grep=%s" % card_id) if c["sha"] not in seen]
    for c in claimed:
        c["claimed"] = True
    for c in mentions:
        c["claimed"] = False
    return {"commits": claimed + mentions, "base": remote_web_url(), "trailer": TRAILER}
