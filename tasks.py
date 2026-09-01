"""Where the work items live, beside the cases that judge them.

The QA half of this board answers "what has been proved". This half answers
"what is being worked on" — one JSON file, `tools/console/tasks/tasks.json`, in the
repository, for the same reason verdicts are: a task is a claim about this
codebase at this commit, and it should travel in the same diff as the change
that closes it. No database, no login, stdlib only.

A task carries the case ids it relates to, so the two halves of the board can
answer each other: a FAIL on the QA tab becomes a task here, and that task says
which case it will be closed against.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from cases import HERE

STORE = HERE / "tasks" / "tasks.json"
SHOTS = HERE / "tasks" / "shots"

# The four columns, in the order work moves through them. "testing" is separate
# from "doing" on purpose: this repository's rule is that a change is not done
# because it compiles, so the board has a place to sit while it is being proved.
COLUMNS = ["todo", "doing", "testing", "done"]
COLUMN_TITLES = {
    "todo": "To do",
    "doing": "In progress",
    "testing": "In testing",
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
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read() -> dict:
    """The whole board. Missing file means an empty board, not an error."""
    if not STORE.exists():
        return {"tasks": []}
    try:
        data = json.loads(STORE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"tasks": []}
    if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
        return {"tasks": []}
    return data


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
    return data


def write(data: dict) -> dict:
    """Ordered by id so the file diffs as a list of changes, not a reshuffle."""
    # `shots` is computed from the directory; it must never be written back in,
    # or a hand-deleted file would live on in the JSON.
    for task in data.get("tasks", []):
        task.pop("shots", None)
    data["tasks"] = sorted(data.get("tasks", []), key=_sort_key)
    data["updated"] = _now()
    STORE.parent.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return data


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


def create(title: str, status: str = "todo", notes: str = "", owner: str = "",
           priority: str = "", cases=None, by: str = "", kind: str = "task") -> dict:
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

    data = read()
    now = _now()
    task = {
        "id": _next_id(data["tasks"]),
        "kind": kind,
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
    write(data)
    return task


def update(task_id: str, by: str = "", **fields) -> dict:
    """Patch semantics: a field absent from the call is a field left alone."""
    data = read()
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
        task["status"] = status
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
    for name in ("title", "notes", "owner"):
        if name in fields and fields[name] is not None:
            value = str(fields[name])
            if name == "title" and not value.strip():
                raise ValueError("a task needs a title")
            task[name] = value.strip() if name != "notes" else value

    task["updated"] = _now()
    write(data)
    return task


def delete(task_id: str) -> bool:
    data = read()
    before = len(data["tasks"])
    data["tasks"] = [t for t in data["tasks"] if t.get("id") != task_id]
    if len(data["tasks"]) == before:
        return False
    write(data)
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
    path.write_bytes(raw)
    update(task_id, by="", **{})   # bump `updated` so the card resurfaces
    return {"name": path.name, "bytes": len(raw),
            "url": f"/api/tasks/{task_id}/shots/{path.name}"}


def delete_shot(task_id: str, name: str) -> bool:
    path = shot_path(task_id, name)
    if not path:
        return False
    path.unlink()
    return True


def state() -> dict:
    """The one-call answer, in the shape /api/state already speaks."""
    tasks = read()["tasks"]
    tally = {c: 0 for c in COLUMNS}
    for task in tasks:
        status = task.get("status", "todo")
        tally[status] = tally.get(status, 0) + 1
    stamps = [t.get("updated", "") for t in tasks if t.get("updated")]
    bugs = sum(1 for t in tasks if t.get("kind") == "bug")
    return {
        "total": len(tasks),
        "columns": tally,
        "kinds": {"bug": bugs, "task": len(tasks) - bugs},
        "open": len(tasks) - tally.get("done", 0),
        "last_update_at": max(stamps) if stamps else "",
    }
