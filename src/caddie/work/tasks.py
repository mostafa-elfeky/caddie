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

import json
import os
import re
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from ..core import project
from . import board_store as _store

BOARD_DIR = project.BOARD_DIR
SHOTS = project.SHOTS_DIR

# How the cards reach the disk — files by default, a database if this project
# asked for one. Everything below this line is the same either way: the rules
# about ids, sprints and moves are the board's, not the backend's.
STORAGE = _store.build()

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
COLUMN_SUMMARY_LABELS = {
    "backlog": ("in backlog", "in backlog"),
    "todo": ("to do", "to do"),
    "doing": ("in progress", "in progress"),
    "testing": ("in testing", "in testing"),
    "review": ("needs your review", "need your review"),
    "done": ("done", "done"),
}
PRIORITIES = ["P0", "P1", "P2", "P3", ""]

# What the card is. A bug is a claim that something shipped is wrong and can be
# reproduced; a task is work that was decided. They are read differently — a bug
# with no reproduction is incomplete, a task with none is normal — so the board
# says which it is rather than leaving the reader to guess from the title.
#
# A story is the outcome a person wants ("As a ... I want ... so that ..."),
# and tasks and bugs belong to one through their `story` field. The statement
# stays in the story's notes; what proves it is met is a short `acceptance`
# list. One level only: a story never belongs to another story, so "how far
# along is this" is always the done cards over the linked cards, nothing nested.
KINDS = ["task", "bug", "story"]
MAX_ACCEPTANCE = 20
MAX_ACCEPTANCE_CHARS = 300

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
    with STORAGE.lock(exclusive):
        yield


# --- storage ------------------------------------------------------------------
#
# There is one function here now, and it is a delegation. The board used to
# spread itself across a backlog file and one file per sprint, and that layout
# lived in this module beside the rules about what a card is — which meant the
# only way to keep a board somewhere else was to rewrite the half of this file
# that also decides how ids are allocated. `board_store.py` owns the bytes; this
# module owns the board.


def _read_unlocked() -> dict:
    return STORAGE.read()


def _write_unlocked(data: dict) -> dict:
    """Persist the board. Ordered by id, so a file diffs as a list of changes
    rather than a reshuffle."""
    # `shots` is computed from the directory; it must never be written back in,
    # or a hand-deleted file would live on in the JSON.
    for task in data.get("tasks", []):
        task.pop("shots", None)
    data["tasks"] = sorted(data.get("tasks", []), key=_sort_key)
    data["sprints"] = _sprints_of(data)
    STORAGE.write(data)
    # The board's timestamp is whatever its newest card says, never a value of
    # its own — a board-level `updated` rewritten on every write is a line two
    # branches collide on without disagreeing about anything.
    data["updated"] = _store.board_updated(data["tasks"])
    return data


def version() -> str:
    """A cheap fingerprint of the board, for polling.

    The board is most of a megabyte; asking for all of it every few seconds to
    find out whether anything moved is the most expensive way to learn "no".
    """
    return STORAGE.version()


def read() -> dict:
    """The whole board. Nothing stored yet means an empty board, not an error."""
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


def overview() -> dict:
    """Home needs counts and five in-progress titles, not card notes and screenshots."""
    data = read()
    cards = sorted((task for task in data['tasks'] if task.get('status') == 'doing' and not task.get('archived')),
                   key=lambda task: str(task.get('updated','')), reverse=True)[:5]
    return {'summary':summarize(data['tasks']),
            'tasks':[{key:card.get(key) for key in ('id','title','status','updated','archived')} for card in cards]}


def payload() -> dict:
    """The board's view: every task, each carrying the screenshots it has."""
    data = read()
    data["summary"] = summarize(data["tasks"])
    for task in data["tasks"]:
        task["shots"] = shots_for(task.get("id", ""))
    data["sprints"] = _sprints_of(data)
    data["sprint"] = _current_sprint(data)
    return data


def write(data: dict) -> dict:
    """Replace the board atomically while holding the cross-process lock."""
    with _locked(exclusive=True):
        return _write_unlocked(data)


def _sort_key(task: dict):
    match = _ID.match(task.get("id", ""))
    return (0, int(match.group(1))) if match else (1, task.get("id", ""))


def _next_id(tasks: list[dict], last: int = 0) -> str:
    """One past the highest card number this board has used — live, or kept as
    the store's `last_id` after its card was deleted — so a link to a deleted
    card can never come to mean a new one."""
    used = [int(m.group(1)) for m in (_ID.match(t.get("id", "")) for t in tasks) if m]
    return "T-%04d" % (max(used + [last]) + 1)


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


def _clean_acceptance(value) -> list[str]:
    """A story's acceptance criteria: short lines, blanks dropped, order kept."""
    if not isinstance(value, (list, tuple)):
        raise ValueError("acceptance must be a list of short criteria")
    # Only text: str() would quietly turn a null or a number into "None" or "1".
    if any(not isinstance(item, str) for item in value):
        raise ValueError("each acceptance criterion must be text")
    out = [item.strip() for item in value if item.strip()]
    if len(out) > MAX_ACCEPTANCE:
        raise ValueError(f"a story takes at most {MAX_ACCEPTANCE} acceptance criteria")
    if any(len(item) > MAX_ACCEPTANCE_CHARS for item in out):
        raise ValueError(f"an acceptance criterion must be under {MAX_ACCEPTANCE_CHARS} characters")
    return out


def _story_for(data: dict, kind: str, value) -> str:
    """The story a card of this kind may name: an existing story's id, or ""."""
    story = str(value or "").strip().upper()
    if not story:
        return ""
    if kind == "story":
        raise ValueError("a story cannot belong to another story")
    target = next((t for t in data["tasks"] if t.get("id") == story), None)
    if target is None:
        raise ValueError(f"no story named {story}")
    if target.get("kind") != "story":
        raise ValueError(f"{story} is not a story")
    return story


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
           sprint=None, story=None, acceptance=None) -> dict:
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
    criteria = _clean_acceptance(acceptance if acceptance is not None else [])
    if criteria and kind != "story":
        raise ValueError("only a story has acceptance criteria")

    with _locked(exclusive=True):
        data = _read_unlocked()
        now = _now()
        task = {
            "id": _next_id(data["tasks"], STORAGE.last_id()),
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
        # A task or bug names the story it belongs to (or none); a story carries
        # what proves it is met instead.
        linked = _story_for(data, kind, story)
        if kind == "story":
            task["acceptance"] = criteria
        else:
            task["story"] = linked
        data["tasks"].append(task)
        _write_unlocked(data)
        return task


def update(task_id: str, by: str = "", **fields) -> dict:
    """Patch semantics: a field absent from the call is a field left alone."""
    if str(fields.get("status", "")).strip().lower() == "done":
        from ..ai import team_workflow
        team_workflow.guard_done(task_id, fields)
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
            if task.get("kind") == "story" and kind != "story":
                # Its cards would be left naming something that is not a story.
                children = [t for t in data["tasks"] if t.get("story") == task_id]
                if children:
                    raise ValueError(
                        f"{task_id} has {len(children)} linked card"
                        f"{'' if len(children) == 1 else 's'}; unlink "
                        f"{'it' if len(children) == 1 else 'them'} before changing its kind")
            task["kind"] = kind
        kind = task.get("kind") or "task"
        if "story" in fields and fields["story"] is not None:
            task["story"] = _story_for(data, kind, fields["story"])
        if kind == "story":
            if task.get("story"):
                raise ValueError("a story cannot belong to another story")
            task.pop("story", None)
            task.setdefault("acceptance", [])
        else:
            # A card that stops being a story stops carrying what proved one met;
            # kept, it would come back if the card were ever made a story again.
            task.pop("acceptance", None)
        if "acceptance" in fields and fields["acceptance"] is not None:
            criteria = _clean_acceptance(fields["acceptance"])
            if kind == "story":
                task["acceptance"] = criteria
            elif criteria:
                raise ValueError("only a story has acceptance criteria")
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
        # A story's cards outlive it: they lose the link, in this same write,
        # and are never deleted with it.
        now = _now()
        for task in data["tasks"]:
            if task.get("story") == task_id:
                task["story"] = ""
                task["updated"] = now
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


# Columns that are not work in flight. Done is finished; the Backlog is the
# parking column — a card there was deliberately not started — so counting it
# as "open" made Home describe parked ideas as work in progress (T-0462).
NOT_OPEN = ("done", "backlog")


def summarize(all_tasks: list[dict]) -> dict:
    """One board-owned summary for the API and every page that reads it."""
    tasks = [task for task in all_tasks if not task.get("archived")]
    tally = {c: 0 for c in COLUMNS}
    for task in tasks:
        status = task.get("status", "todo")
        tally[status] = tally.get(status, 0) + 1
    stamps = [t.get("updated", "") for t in tasks if t.get("updated")]
    bugs = sum(1 for t in tasks if t.get("kind") == "bug")
    stories = sum(1 for t in tasks if t.get("kind") == "story")
    return {
        "total": len(tasks),
        "archived": len(all_tasks) - len(tasks),
        "columns": tally,
        "open_columns": [
            {"id": column, "title": COLUMN_TITLES[column],
             "one": COLUMN_SUMMARY_LABELS[column][0],
             "many": COLUMN_SUMMARY_LABELS[column][1],
             "count": tally[column]}
            for column in COLUMNS if column not in NOT_OPEN
        ],
        "kinds": {"bug": bugs, "task": len(tasks) - bugs - stories, "story": stories},
        "open": len(tasks) - sum(tally.get(column, 0) for column in NOT_OPEN),
        "parked": tally.get("backlog", 0),
        "last_update_at": max(stamps) if stamps else "",
    }


def state() -> dict:
    """The one-call answer, in the shape /api/state already speaks."""
    return summarize(read()["tasks"])
