"""Where the work items live, beside the cases that judge them.

The QA half of this board answers "what has been proved". This half answers
"what is being worked on" — JSON files under the project's `.console/board/`, in the
repository, for the same reason verdicts are: a task is a claim about this
codebase at this commit, and it should travel in the same diff as the change
that closes it. No database, no login, stdlib only.

A task carries the case ids it relates to, so the two halves of the board can
answer each other: a FAIL on the QA tab becomes a task here, and that task says
which case it will be closed against.

A sprint is the round the work belongs to. Creating one carries every card that
is neither done nor in the backlog into it, which is what "starting the next
sprint" means in practice; done cards keep the sprint they were finished in, so
a closed sprint still says what it closed. The backlog belongs to no sprint by
definition — it is the pile you pull the next round from, not part of one.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import fcntl

import project

BOARD_DIR = project.BOARD_DIR
STORE = project.LEGACY_BOARD_FILE
SHOTS = project.SHOTS_DIR
# One lock per project, so two consoles on two projects never wait on each other.
LOCK = Path(tempfile.gettempdir()) / (
    "cockpit-board-%s.lock" % abs(hash(str(project.ROOT))))

# Backlog is a separate parking view. The remaining values are the work columns.
# "review" is reserved for a decision or approval from Mostafa;
# technical review, implementation and QA continue in the normal work columns.
# "testing" is separate
# from "doing" on purpose: this repository's rule is that a change is not done
# because it compiles, so the board has a place to sit while it is being proved.
COLUMNS = ["backlog", "todo", "doing", "testing", "review", "done"]
COLUMN_TITLES = {
    "backlog": "Backlog",
    "todo": "To do",
    "doing": "In progress",
    "testing": "In testing",
    "review": "Needs your review",
    "done": "Done",
}
PRIORITIES = ["P0", "P1", "P2", "P3", ""]

# What the card is. A bug is a claim that something shipped is wrong and can be
# reproduced; a task is work that was decided. They are read differently — a bug
# with no reproduction is incomplete, a task with none is normal — so the board
# says which it is rather than leaving the reader to guess from the title.
KINDS = ["task", "bug"]

# Screenshots are evidence, and evidence a board cannot show is evidence nobody
# looks at. Kept as files beside the task, not base64 inside the JSON, so the
# store stays readable in a diff.
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
               ".gif": "image/gif", ".webp": "image/webp"}
MAX_SHOT_BYTES = 8 * 1024 * 1024

_ID = re.compile(r"^T-(\d+)$")
_SPRINT_ID = re.compile(r"^S-(\d+)$")
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def _locked(exclusive: bool = False):
    """Coordinate browser and CLI read-modify-write cycles across processes."""
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    with LOCK.open("a+") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


# --- storage ------------------------------------------------------------------
#
# The board is several files rather than one, and the split follows the way the
# work actually moves: everything in a sprint lives in that sprint's file, the
# backlog lives in its own, and the rounds themselves are listed in meta.json.
#
# One file meant every write rewrote all 275 cards — a diff nobody can read, a
# merge conflict whenever two branches both touched the board, and a rewrite of
# a closed round's history every time a new card was added. A finished sprint's
# file now never changes again.
#
# Reading merges them back into the single shape the rest of the tool expects,
# so nothing above this line knows there is more than one file.

# Every file is derived from BOARD_DIR at the moment it is used, never bound at
# import. A test that points the board at a temporary directory has one thing to
# override, and cannot half-redirect the store into somebody's real board — which
# is exactly what a first cut of this split did.
def _meta() -> Path:
    return BOARD_DIR / "meta.json"


def _backlog() -> Path:
    return BOARD_DIR / "backlog.json"


def _sprints_dir() -> Path:
    return BOARD_DIR / "sprints"


def _unassigned() -> Path:
    # Cards that are neither in the backlog nor in any round. The board makes
    # this hard to reach, but a hand-edited file can, and dropping them
    # silently would be the worst possible answer.
    return BOARD_DIR / "unassigned.json"


def _load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _slug(text: str) -> str:
    out = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return out[:40]


def _sprint_file(sprint: dict) -> Path:
    """`S-01-sprint-1.json` — the id is what identifies it, the name is there so
    the directory reads like a list of rounds instead of a list of ids."""
    name = _slug(sprint.get("name", ""))
    return _sprints_dir() / ("%s-%s.json" % (sprint["id"], name) if name
                             else "%s.json" % sprint["id"])


def _existing_file(sprint_id: str) -> Path | None:
    folder = _sprints_dir()
    if not folder.is_dir():
        return None
    for path in sorted(folder.glob("%s*.json" % sprint_id)):
        stem = path.stem
        if stem == sprint_id or stem.startswith(sprint_id + "-"):
            return path
    return None


def _read_split() -> dict | None:
    """The board as several files, or None if this project has none yet."""
    if not _meta().exists():
        return None
    meta = _load(_meta())
    tasks: list[dict] = []
    for path in (_backlog(), _unassigned()):
        tasks.extend(_load(path).get("tasks") or [])
    for sprint in meta.get("sprints") or []:
        path = _existing_file(sprint)  if isinstance(sprint, str) else _existing_file(sprint.get("id", ""))
        if path:
            tasks.extend(_load(path).get("tasks") or [])
    return {"tasks": tasks,
            "sprints": meta.get("sprints") or [],
            "sprint": meta.get("sprint") or "",
            "updated": meta.get("updated") or ""}


def _read_unlocked() -> dict:
    split = _read_split()
    if split is not None:
        return split
    # The single file the board used to be. Read until it is split, which is
    # what makes the split a migration rather than a flag day.
    if not STORE.exists():
        return {"tasks": []}
    try:
        data = json.loads(STORE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"tasks": []}
    if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
        return {"tasks": []}
    return data


def version() -> str:
    """A cheap fingerprint of the board on disk, for polling.

    The board is 744 KB of JSON; asking for all of it every few seconds to find
    out whether anything moved is the most expensive way to learn "no". Stat is
    free by comparison, and the split into one file per sprint means a closed
    round's file does not even change its mtime, so this is stable exactly when
    the board is.
    """
    marks = []
    for path in sorted(BOARD_DIR.rglob("*.json")):
        try:
            st = path.stat()
        except OSError:
            continue
        marks.append("%s:%s:%s" % (path.name, st.st_mtime_ns, st.st_size))
    return hashlib.sha1("|".join(marks).encode()).hexdigest()[:16] if marks else "empty"


def read() -> dict:
    """The whole board. Missing file means an empty board, not an error."""
    with _locked():
        return _read_unlocked()


def shots_for(task_id: str) -> list[dict]:
    """The screenshots on disk for one task, newest last.

    The directory is the truth rather than a list inside the JSON: a file that
    was deleted by hand should disappear from the board, not linger as a broken
    thumbnail nobody can explain.
    """
    folder = SHOTS / task_id
    if not folder.is_dir():
        return []
    out = []
    for path in sorted(folder.iterdir()):
        if path.is_file() and path.suffix.lower() in IMAGE_TYPES:
            out.append({
                "name": path.name,
                "bytes": path.stat().st_size,
                "type": IMAGE_TYPES[path.suffix.lower()],
                "url": f"/api/tasks/{task_id}/shots/{path.name}",
            })
    return out


def payload() -> dict:
    """The board's view: every task, each carrying the screenshots it has."""
    data = read()
    for task in data["tasks"]:
        task["shots"] = shots_for(task.get("id", ""))
    data["sprints"] = _sprints_of(data)
    data["sprint"] = _current_sprint(data)
    return data


def _atomic(path: Path, payload: dict) -> None:
    """Write one file, or leave the old one exactly as it was."""
    encoded = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if path.exists() and path.read_text(encoding="utf-8") == encoded:
        return                      # unchanged: no write, no mtime, no diff
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".board-", suffix=".json", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def _write_unlocked(data: dict) -> dict:
    """The board, spread across its files. Ordered by id inside each one, so a
    file diffs as a list of changes rather than a reshuffle."""
    # `shots` is computed from the directory; it must never be written back in,
    # or a hand-deleted file would live on in the JSON.
    for task in data.get("tasks", []):
        task.pop("shots", None)
    data["tasks"] = sorted(data.get("tasks", []), key=_sort_key)
    data["updated"] = _now()

    sprints = _sprints_of(data)
    known = {s.get("id") for s in sprints}

    # Partition. A card in the backlog belongs to no round by definition, which
    # is why status is read before sprint.
    buckets: dict[str, list[dict]] = {"": [], "backlog": []}
    for sprint in sprints:
        buckets[sprint["id"]] = []
    for task in data["tasks"]:
        if task.get("status") == "backlog":
            buckets["backlog"].append(task)
            continue
        sid = task.get("sprint") or ""
        buckets[sid if sid in known else ""].append(task)

    _atomic(_meta(), {"sprints": sprints, "sprint": data.get("sprint") or "",
                      "updated": data["updated"]})
    _atomic(_backlog(), {"tasks": buckets["backlog"]})
    if buckets[""]:
        _atomic(_unassigned(), {"tasks": buckets[""]})
    elif _unassigned().exists():
        _unassigned().unlink()

    for sprint in sprints:
        wanted = _sprint_file(sprint)
        found = _existing_file(sprint["id"])
        if found and found != wanted:
            found.rename(wanted)                       # the round was renamed
        _atomic(wanted, {"sprint": sprint, "tasks": buckets[sprint["id"]]})

    # The single file is not deleted here: `migrate.py` owns that, so a board
    # that has just been split can still be compared against what it came from.
    return data


def write(data: dict) -> dict:
    """Replace the board atomically while holding the cross-process lock."""
    with _locked(exclusive=True):
        return _write_unlocked(data)


def _sort_key(task: dict):
    match = _ID.match(task.get("id", ""))
    return (0, int(match.group(1))) if match else (1, task.get("id", ""))


def _next_id(tasks: list[dict]) -> str:
    used = [int(m.group(1)) for m in (_ID.match(t.get("id", "")) for t in tasks) if m]
    return "T-%04d" % ((max(used) + 1) if used else 1)


def _clean_cases(value) -> list[str]:
    """Case ids, upper-cased and de-duplicated, order kept."""
    if isinstance(value, str):
        value = re.split(r"[\s,]+", value)
    out: list[str] = []
    for item in value or []:
        item = str(item).strip().upper()
        if item and item not in out:
            out.append(item)
    return out


def _sprints_of(data: dict) -> list[dict]:
    value = data.get("sprints")
    return value if isinstance(value, list) else []


def _current_sprint(data: dict) -> str:
    """The sprint new work joins. The last one created, unless one is named."""
    named = data.get("sprint")
    known = [s.get("id") for s in _sprints_of(data)]
    if named in known:
        return named
    return known[-1] if known else ""


def _next_sprint_id(sprints: list[dict]) -> str:
    used = [int(m.group(1)) for m in
            (_SPRINT_ID.match(s.get("id", "")) for s in sprints) if m]
    return "S-%02d" % ((max(used) + 1) if used else 1)


def _sprint_for(data: dict, status: str, asked=None) -> str:
    """Which sprint a card in this column belongs to.

    Backlog is the one column with an answer of its own: nothing parked there
    is in a round, so a card moved into it leaves whatever sprint it was in and
    a card moved out of it joins the current one.
    """
    if status == "backlog":
        return ""
    if asked is not None:
        asked = str(asked).strip().upper()
        if not asked:
            return ""
        if asked not in [s.get("id") for s in _sprints_of(data)]:
            raise ValueError(f"no sprint named {asked}")
        return asked
    return _current_sprint(data)


def sprints() -> dict:
    """Every sprint, with what it is carrying, newest last."""
    data = read()
    counts = {}
    for task in data["tasks"]:
        if task.get("archived"):
            continue
        key = task.get("sprint", "")
        row = counts.setdefault(key, {"total": 0, "open": 0})
        row["total"] += 1
        if task.get("status") != "done":
            row["open"] += 1
    out = []
    for sprint in _sprints_of(data):
        row = counts.get(sprint.get("id"), {"total": 0, "open": 0})
        out.append(dict(sprint, total=row["total"], open=row["open"]))
    loose = counts.get("", {"total": 0, "open": 0})
    return {"sprints": out, "current": _current_sprint(data),
            "unassigned": loose}


def create_sprint(name: str, by: str = "", adopt: bool = False) -> dict:
    """Open the next round and pull the unfinished work into it.

    Everything that is not done and not parked in the backlog comes along —
    that is the whole point of the gesture, and doing it card by card is how a
    board stops being trusted. Done cards keep the sprint they were closed in.

    `adopt` is the other gesture, used once: give the work that was finished
    before there were sprints a round to belong to. It claims every card with
    no sprint at all, the backlog excepted, and does not become the current
    round — a sprint holding only finished work is not the one you are in.
    """
    name = (name or "").strip()
    if not name:
        raise ValueError("a sprint needs a name")
    with _locked(exclusive=True):
        data = _read_unlocked()
        existing = _sprints_of(data)
        if any(s.get("name", "").lower() == name.lower() for s in existing):
            raise ValueError(f"there is already a sprint called {name}")
        sprint = {"id": _next_sprint_id(existing), "name": name,
                  "created": _now(), "by": by or ""}
        existing.append(sprint)
        data["sprints"] = existing
        if not adopt:
            data["sprint"] = sprint["id"]
        moved = []
        for task in data["tasks"]:
            status = task.get("status", "todo")
            if status == "backlog":
                continue
            if adopt:
                if task.get("sprint"):
                    continue
            else:
                if task.get("archived") or status == "done":
                    continue
                if task.get("sprint") == sprint["id"]:
                    continue
            task["sprint"] = sprint["id"]
            moved.append(task.get("id", ""))
        _write_unlocked(data)
        return dict(sprint, moved=moved)


def create(title: str, status: str = "todo", notes: str = "", owner: str = "",
           priority: str = "", cases=None, by: str = "", kind: str = "task",
           sprint=None) -> dict:
    title = (title or "").strip()
    if not title:
        raise ValueError("a task needs a title")
    status = (status or "todo").strip().lower()
    if status not in COLUMNS:
        raise ValueError(f"status must be one of {', '.join(COLUMNS)}")
    priority = (priority or "").strip().upper()
    if priority not in PRIORITIES:
        raise ValueError(f"priority must be one of {', '.join(p for p in PRIORITIES if p)} or empty")
    kind = (kind or "task").strip().lower()
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")

    with _locked(exclusive=True):
        data = _read_unlocked()
        now = _now()
        task = {
            "id": _next_id(data["tasks"]),
            "kind": kind,
            # Which round this belongs to. Empty for the backlog, and for a
            # board that has never opened a sprint.
            "sprint": _sprint_for(data, status, sprint),
            "title": title,
            "status": status,
            "notes": notes or "",
            "owner": owner or "",
            "priority": priority,
            "cases": _clean_cases(cases),
            "created": now,
            "updated": now,
            # Every column change, kept. A card that reached Done matters less than
            # when it got there and who moved it, which is the part a card alone
            # cannot tell you a week later.
            "moves": [{"to": status, "at": now, "by": by or ""}],
        }
        data["tasks"].append(task)
        _write_unlocked(data)
        return task


def update(task_id: str, by: str = "", **fields) -> dict:
    """Patch semantics: a field absent from the call is a field left alone."""
    with _locked(exclusive=True):
        data = _read_unlocked()
        for task in data["tasks"]:
            if task.get("id") == task_id:
                break
        else:
            raise ValueError(f"no task named {task_id}")

        if "status" in fields and fields["status"] is not None:
            status = str(fields["status"]).strip().lower()
            if status not in COLUMNS:
                raise ValueError(f"status must be one of {', '.join(COLUMNS)}")
            if status != task.get("status"):
                task.setdefault("moves", []).append({"to": status, "at": _now(), "by": by or ""})
                # Into the backlog is out of the round; out of it is into the
                # current one. Any other move leaves the sprint alone.
                if status == "backlog":
                    task["sprint"] = ""
                elif task.get("status") == "backlog" and not task.get("sprint"):
                    task["sprint"] = _current_sprint(data)
            task["status"] = status
        if "sprint" in fields and fields["sprint"] is not None:
            task["sprint"] = _sprint_for(
                data, task.get("status", "todo"), fields["sprint"])
        if "kind" in fields and fields["kind"] is not None:
            kind = str(fields["kind"]).strip().lower()
            if kind not in KINDS:
                raise ValueError(f"kind must be one of {', '.join(KINDS)}")
            task["kind"] = kind
        if "priority" in fields and fields["priority"] is not None:
            priority = str(fields["priority"]).strip().upper()
            if priority not in PRIORITIES:
                raise ValueError("priority must be P0, P1, P2, P3 or empty")
            task["priority"] = priority
        if "cases" in fields and fields["cases"] is not None:
            task["cases"] = _clean_cases(fields["cases"])
        if "archived" in fields and fields["archived"] is not None:
            archived = fields["archived"]
            if not isinstance(archived, bool):
                raise ValueError("archived must be true or false")
            if archived and task.get("status") != "done":
                raise ValueError("only a done task can be archived")
            task["archived"] = archived
            task["archived_at"] = _now() if archived else ""
            task["archived_by"] = (by or "") if archived else ""
        for name in ("title", "notes", "owner"):
            if name in fields and fields[name] is not None:
                value = str(fields[name])
                if name == "title" and not value.strip():
                    raise ValueError("a task needs a title")
                task[name] = value.strip() if name != "notes" else value

        task["updated"] = _now()
        _write_unlocked(data)
        return task


def delete(task_id: str) -> bool:
    with _locked(exclusive=True):
        data = _read_unlocked()
        before = len(data["tasks"])
        data["tasks"] = [t for t in data["tasks"] if t.get("id") != task_id]
        if len(data["tasks"]) == before:
            return False
        _write_unlocked(data)
    folder = SHOTS / task_id
    if folder.is_dir():
        for path in folder.iterdir():
            path.unlink()
        folder.rmdir()
    return True


def safe_name(name: str, default: str = "shot.png") -> str:
    """A file name that cannot climb out of the task's own folder."""
    name = _SAFE_NAME.sub("-", (name or "").strip()).strip("-.")
    if not name or Path(name).suffix.lower() not in IMAGE_TYPES:
        return default
    return name[:80]


def shot_path(task_id: str, name: str) -> Path | None:
    """Resolve a screenshot, refusing anything outside this task's folder."""
    folder = (SHOTS / task_id).resolve()
    path = (folder / safe_name(name)).resolve()
    if folder not in path.parents or not path.is_file():
        return None
    return path


# Evidence is committed, and committed images are what make a repository heavy:
# 128 screenshots on this board are 31 MB. A phone screenshot arrives at
# 1170x2532 with an alpha channel it never uses, and shrinks by 40% without
# losing a readable pixel.
#
# Two rules keep this from damaging evidence. The long edge is capped at a size
# that still shows text crisply, never at a "small" one. And the result is only
# kept if it is actually smaller — resampling a sharp desktop screenshot down to
# 1600px measured *larger* than the original, because a resized screenshot is a
# blurrier image that PNG compresses worse. An image that would not benefit is
# stored exactly as it arrived.
SHOT_MAX_EDGE = 2000


def compact(raw: bytes, suffix: str) -> bytes:
    """`raw`, smaller, or `raw` unchanged if it cannot be improved."""
    if suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
        return raw
    try:
        from PIL import Image                       # optional, not a dependency
    except ImportError:
        return raw
    try:
        import io
        image = Image.open(io.BytesIO(raw))
        image.load()
        fmt = image.format or "PNG"
        if image.mode in ("RGBA", "LA", "P"):
            # A screenshot's alpha is an artefact of how it was captured, not
            # information. Flattening onto white is what a viewer already sees.
            image = image.convert("RGBA")
            flat = Image.new("RGB", image.size, (255, 255, 255))
            flat.paste(image, mask=image.split()[-1])
            image = flat
        width, height = image.size
        if max(width, height) > SHOT_MAX_EDGE:
            scale = SHOT_MAX_EDGE / max(width, height)
            image = image.resize((round(width * scale), round(height * scale)),
                                 Image.LANCZOS)
        out = io.BytesIO()
        if fmt in ("JPEG", "WEBP"):
            image.save(out, fmt, quality=88, optimize=True)
        else:
            image.save(out, "PNG", optimize=True)
        smaller = out.getvalue()
    except Exception:
        # A file this cannot read is still evidence. Store it.
        return raw
    return smaller if len(smaller) < len(raw) else raw


def add_shot(task_id: str, name: str, raw: bytes) -> dict:
    """One screenshot, stored beside the task it is evidence for."""
    if not any(t.get("id") == task_id for t in read()["tasks"]):
        raise ValueError(f"no task named {task_id}")
    if not raw:
        raise ValueError("that file is empty")
    if len(raw) > MAX_SHOT_BYTES:
        raise ValueError(f"a screenshot must be under {MAX_SHOT_BYTES // (1024 * 1024)} MB")
    name = safe_name(name)
    folder = SHOTS / task_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    # Never silently replace a shot that is already evidence for something.
    stem, suffix, n = path.stem, path.suffix, 2
    while path.exists():
        path = folder / f"{stem}-{n}{suffix}"
        n += 1
    stored = compact(raw, path.suffix)
    path.write_bytes(stored)
    update(task_id, by="", **{})   # bump `updated` so the card resurfaces
    return {"name": path.name, "bytes": len(stored), "was": len(raw),
            "url": f"/api/tasks/{task_id}/shots/{path.name}"}


def delete_shot(task_id: str, name: str) -> bool:
    path = shot_path(task_id, name)
    if not path:
        return False
    path.unlink()
    return True


def state() -> dict:
    """The one-call answer, in the shape /api/state already speaks."""
    all_tasks = read()["tasks"]
    tasks = [task for task in all_tasks if not task.get("archived")]
    tally = {c: 0 for c in COLUMNS}
    for task in tasks:
        status = task.get("status", "todo")
        tally[status] = tally.get(status, 0) + 1
    stamps = [t.get("updated", "") for t in tasks if t.get("updated")]
    bugs = sum(1 for t in tasks if t.get("kind") == "bug")
    return {
        "total": len(tasks),
        "archived": len(all_tasks) - len(tasks),
        "columns": tally,
        "kinds": {"bug": bugs, "task": len(tasks) - bugs},
        "open": len(tasks) - tally.get("done", 0),
        "last_update_at": max(stamps) if stamps else "",
    }
