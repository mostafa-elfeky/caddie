"""Where a board's cards are kept — and the choice of that being files or a database.

Everything above this module works on one shape: a dict of `tasks`, `sprints`
and the current `sprint`. Reading it, mutating it and writing it back is what
`tasks.py` does, and none of that changes with the backend. What changes here
is only how those bytes reach the disk, which is why the whole seam is four
operations:

    lock()      hold the board still while a read-modify-write runs
    read()      the board, in the one shape
    write()     persist it, writing only what actually changed
    version()   a cheap fingerprint, for "has anything moved?" polling

Two implementations, and the choice belongs to the project, not the tool:

    files       one JSON file per card, under `board/cards/`. The board is
                reviewed in pull requests, merged by git, and travels in the
                same diff as the change that closes a card. This is the default
                and the right answer for a board that lives in a repository.

    sqlite      one database file, outside version control. For a team that
                wants a single shared board rather than one per branch — and a
                deliberate trade, because a database file cannot be merged, so
                the board stops being part of the commit that closes it.

Chosen in `.console/config.json`:

    "board": {"storage": "files"}
    "board": {"storage": "sqlite", "path": "var/board.db"}

### Why one file per card

The board used to be three big JSON files — a backlog and one per sprint —
which is fine until two people have it. Then two guaranteed conflicts appear
that have nothing to do with the work disagreeing: `meta.json` rewrote an
`updated` timestamp on every single write, so any two branches that touched the
board at all collided on that one line; and two branches adding a card both
appended to the end of the same array *and* both claimed the same next id.

One file per card removes both. Two people adding cards write two different new
files. Two people moving different cards touch two different files. What still
conflicts is two people editing the same card, which is a real disagreement and
should. The one manufactured conflict left is same-id creation across branches,
and git reports that legibly — `both added cards/T-0286.json` — instead of
interleaving two card objects into one broken array.

### Ids are never handed out twice

A deleted card's id is not given to the next card: a note, a story link or a
commit message that named it would otherwise quietly point at different work.
The highest card number ever written is kept as `last_id` — in `meta.json` for
files, so it travels with the board in the same commits, and in the `meta`
table for sqlite. `write()` only ever raises it (to cover the cards it writes
and the cards it removes), and only rewrites it when it moves, which is on a
create; two branches that both create already collide on the same new card
file, so this adds no conflict of its own. A board without the mark falls back
to its highest live id, as before.

`updated` is no longer stored at board level at all. It was a value that
changed on every write and was derivable from the cards the whole time, which
is the definition of a field that only exists to cause conflicts.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import tempfile
from contextlib import contextmanager
from pathlib import Path

import fcntl

from ..core import project

# The board's shape, for anything that needs to build an empty one.
EMPTY: dict = {"tasks": [], "sprints": [], "sprint": "", "updated": ""}

_CARD_NUMBER = re.compile(r"^T-(\d+)$")


def card_number(card_id) -> int:
    """The number in `T-0012`, or 0 for anything that is not a card id."""
    match = _CARD_NUMBER.match(str(card_id or ""))
    return int(match.group(1)) if match else 0


def _mark(value) -> int:
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError):
        return 0


def board_updated(tasks: list[dict]) -> str:
    """The board's timestamp, derived rather than stored — see the module note."""
    stamps = [t.get("updated") or "" for t in tasks]
    return max(stamps) if stamps else ""


@contextmanager
def _lock_for(key: str, exclusive: bool):
    """A cross-process lock on one board.

    Named from a digest of the board's path, never from `hash()`: string
    hashing is salted per interpreter, so `hash(path)` gives a different answer
    in every process. A lock file named that way is a lock each process holds
    alone — it looks like it works, because the failure is two writers both
    succeeding, and the only symptom is a card that quietly disappears.

    One lock per board, so two consoles on two projects never wait on each
    other. Kept in the temp dir because it is coordination, not data.
    """
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
    path = Path(tempfile.gettempdir()) / ("cockpit-board-%s.lock" % digest)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


class Store:
    """The four operations every backend has to answer."""

    @contextmanager
    def lock(self, exclusive: bool = False):
        raise NotImplementedError

    def read(self) -> dict:
        raise NotImplementedError

    def write(self, data: dict) -> None:
        raise NotImplementedError

    def version(self) -> str:
        raise NotImplementedError

    def last_id(self) -> int:
        """The highest card number this board has ever written; 0 if unknown."""
        return 0


# --- files --------------------------------------------------------------------

class FileStore(Store):
    """One JSON file per card, plus a `meta.json` holding only the rounds.

    Paths are read off `project` at call time rather than bound in `__init__`,
    so a test that points the board at a temporary directory has one thing to
    override and cannot half-redirect writes into somebody's real board.
    """

    def __init__(self, board_dir: Path | None = None):
        self._dir = board_dir

    # -- layout
    @property
    def dir(self) -> Path:
        return self._dir if self._dir is not None else project.BOARD_DIR

    @property
    def cards(self) -> Path:
        return self.dir / "cards"

    @property
    def meta(self) -> Path:
        return self.dir / "meta.json"

    # -- lock
    @contextmanager
    def lock(self, exclusive: bool = False):
        with _lock_for(str(self.dir), exclusive):
            yield

    # -- read
    def read(self) -> dict:
        meta = _load(self.meta)
        tasks = []
        if self.cards.is_dir():
            for path in sorted(self.cards.glob("*.json")):
                card = _load(path)
                if card.get("id"):
                    tasks.append(card)
        else:
            # A board that has not been converted yet. Read it where it was,
            # so pointing a newer console at an older project still works and
            # the conversion stays a migration rather than a flag day.
            tasks = legacy_cards(self.dir)
        tasks.sort(key=sort_key)
        return {"tasks": tasks,
                "sprints": meta.get("sprints") or [],
                "sprint": meta.get("sprint") or "",
                "updated": board_updated(tasks)}

    # -- write
    def write(self, data: dict) -> None:
        tasks = data.get("tasks") or []
        self.cards.mkdir(parents=True, exist_ok=True)

        wanted = {}
        for task in tasks:
            card_id = task.get("id")
            if card_id:
                wanted[safe_id(card_id)] = task
        numbers = [self.last_id()] + [card_number(t.get("id")) for t in wanted.values()]
        for name, task in wanted.items():
            _atomic(self.cards / ("%s.json" % name), task)
        # A card that left the board leaves its file with it. Anything not
        # named `T-….json` is somebody else's and is not ours to delete.
        for path in self.cards.glob("*.json"):
            if path.stem not in wanted:
                numbers.append(card_number(_load(path).get("id") or path.stem))
                path.unlink()

        meta = {"sprints": data.get("sprints") or [], "sprint": data.get("sprint") or ""}
        if max(numbers):
            meta["last_id"] = max(numbers)
        _atomic(self.meta, meta)

    def last_id(self) -> int:
        return _mark(_load(self.meta).get("last_id"))

    # -- version
    def version(self) -> str:
        """Stat, not read. The board is most of a megabyte of JSON; asking for
        all of it every few seconds to learn that nothing moved is the most
        expensive possible way to hear "no"."""
        marks = []
        for path in sorted(list(self.cards.glob("*.json")) + [self.meta]):
            try:
                st = path.stat()
            except OSError:
                continue
            marks.append("%s:%s:%s" % (path.name, st.st_mtime_ns, st.st_size))
        if not marks and not self.cards.is_dir():
            marks = [str(len(legacy_cards(self.dir)))]
        return hashlib.sha1("|".join(marks).encode()).hexdigest()[:16] if marks else "empty"


# --- sqlite -------------------------------------------------------------------

class SqliteStore(Store):
    """The whole board in one database file, for a team sharing one board.

    The card is stored as its JSON document in a `body` column, with the few
    fields worth querying lifted out beside it. That is deliberate: the card's
    shape belongs to `tasks.py`, and a schema that mirrored every field would
    have to be migrated every time a card grows one. Lifting `status`, `sprint`,
    `kind` and `updated` covers what a board query actually filters on, and
    anything else is one `json_extract` away.

    Choosing this backend means the board is no longer in the repository, so it
    no longer arrives with the commit that closes a card and no longer branches
    with the work. That is the trade, and it is why `files` is the default.
    """

    SCHEMA = """
    CREATE TABLE IF NOT EXISTS cards (
        id       TEXT PRIMARY KEY,
        status   TEXT,
        sprint   TEXT,
        kind     TEXT,
        updated  TEXT,
        body     TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS cards_status ON cards(status);
    CREATE INDEX IF NOT EXISTS cards_sprint ON cards(sprint);
    CREATE TABLE IF NOT EXISTS meta (
        key   TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );
    """

    def __init__(self, path: Path):
        self.path = Path(path)

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.path), timeout=10)
        # WAL is what makes a reader and a writer coexist, which for a shared
        # board is the normal case rather than the exception.
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(self.SCHEMA)
        return conn

    @contextmanager
    def lock(self, exclusive: bool = False):
        # SQLite has its own transactions, but the caller's read-modify-write
        # spans several of them. Serialised by the same lock the file store
        # uses, so the two backends have identical concurrency semantics
        # rather than subtly different ones.
        with _lock_for(str(self.path), exclusive):
            yield

    def read(self) -> dict:
        conn = self._connect()
        try:
            tasks = []
            for (body,) in conn.execute("SELECT body FROM cards"):
                try:
                    tasks.append(json.loads(body))
                except ValueError:
                    continue
            meta = {k: v for k, v in conn.execute("SELECT key, value FROM meta")}
        finally:
            conn.close()
        tasks.sort(key=sort_key)
        try:
            sprints = json.loads(meta.get("sprints") or "[]")
        except ValueError:
            sprints = []
        return {"tasks": tasks,
                "sprints": sprints if isinstance(sprints, list) else [],
                "sprint": meta.get("sprint") or "",
                "updated": board_updated(tasks)}

    def write(self, data: dict) -> None:
        tasks = [t for t in (data.get("tasks") or []) if t.get("id")]
        conn = self._connect()
        try:
            with conn:
                keep = [t.get("id") for t in tasks]
                # Raised past every card written and every card about to be
                # removed, so a deleted id is never handed out again.
                numbers = [self._last_id(conn)] + [card_number(i) for i in keep]
                numbers += [card_number(i) for (i,) in conn.execute("SELECT id FROM cards")]
                conn.executemany(
                    "INSERT INTO cards (id, status, sprint, kind, updated, body) "
                    "VALUES (?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                    "status=excluded.status, sprint=excluded.sprint, "
                    "kind=excluded.kind, updated=excluded.updated, body=excluded.body",
                    [(t["id"], t.get("status", ""), t.get("sprint", ""),
                      t.get("kind", ""), t.get("updated", ""),
                      json.dumps(t, ensure_ascii=False)) for t in tasks])
                if keep:
                    conn.execute(
                        "DELETE FROM cards WHERE id NOT IN (%s)"
                        % ",".join("?" * len(keep)), keep)
                else:
                    conn.execute("DELETE FROM cards")
                conn.executemany(
                    "INSERT INTO meta (key, value) VALUES (?,?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    [("sprints", json.dumps(data.get("sprints") or [], ensure_ascii=False)),
                     ("sprint", data.get("sprint") or "")]
                    + ([("last_id", str(max(numbers)))] if max(numbers) else []))
        finally:
            conn.close()

    @staticmethod
    def _last_id(conn: sqlite3.Connection) -> int:
        row = conn.execute("SELECT value FROM meta WHERE key='last_id'").fetchone()
        return _mark(row[0] if row else 0)

    def last_id(self) -> int:
        if not self.path.exists():
            return 0
        conn = self._connect()
        try:
            return self._last_id(conn)
        finally:
            conn.close()

    def version(self) -> str:
        try:
            st = self.path.stat()
        except OSError:
            return "empty"
        # A WAL database's main file does not change on every commit, so the
        # -wal sidecar has to be counted too or the board would look still
        # while it was moving.
        marks = ["%s:%s" % (st.st_mtime_ns, st.st_size)]
        wal = self.path.with_name(self.path.name + "-wal")
        try:
            wst = wal.stat()
            marks.append("%s:%s" % (wst.st_mtime_ns, wst.st_size))
        except OSError:
            pass
        return hashlib.sha1("|".join(marks).encode()).hexdigest()[:16]


# --- shared helpers -----------------------------------------------------------

def _load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _atomic(path: Path, payload) -> None:
    """Write one file, or leave the old one exactly as it was."""
    encoded = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    try:
        if path.read_text(encoding="utf-8") == encoded:
            return                  # unchanged: no write, no mtime, no diff
    except OSError:
        pass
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


def safe_id(card_id: str) -> str:
    """A card id as a file name. Ids are `T-0286`, but the board should not be
    corruptible by a hand-edited one."""
    return "".join(c for c in str(card_id) if c.isalnum() or c in "-_")[:64]


def sort_key(task: dict):
    """By number, so a directory listing and a board read agree on order."""
    card_id = task.get("id", "")
    if card_id.startswith("T-") and card_id[2:].isdigit():
        return (0, int(card_id[2:]))
    return (1, card_id)


def legacy_cards(board_dir: Path) -> list[dict]:
    """The cards of a board that has not been converted to one-file-per-card.

    Three shapes have existed: a single `tasks.json`, then a `meta.json` with a
    `backlog.json` and one file per sprint, now `cards/`. This reads the first
    two so an older project keeps working, and so `migrate.py` has something to
    convert from.
    """
    tasks: list[dict] = []
    meta = _load(board_dir / "meta.json")
    if meta:
        for name in ("backlog.json", "unassigned.json"):
            tasks.extend(_load(board_dir / name).get("tasks") or [])
        folder = board_dir / "sprints"
        if folder.is_dir():
            for path in sorted(folder.glob("*.json")):
                tasks.extend(_load(path).get("tasks") or [])
        return tasks
    single = _load(board_dir / "tasks.json")
    value = single.get("tasks")
    return value if isinstance(value, list) else []


def legacy_meta(board_dir: Path) -> dict:
    return _load(board_dir / "meta.json")


# --- choosing -----------------------------------------------------------------

def build(config: dict | None = None) -> Store:
    """The store this project asked for. Anything unrecognised falls back to
    files with a word on stderr rather than refusing to start: a board that
    will not open is a worse answer than a board in the default place."""
    settings = (config if config is not None else project.CONFIG).get("board") or {}
    kind = str(settings.get("storage") or "files").strip().lower()
    if kind in ("", "files", "file", "json"):
        return FileStore()
    if kind in ("sqlite", "sqlite3", "db"):
        path = settings.get("path") or "var/board.db"
        return SqliteStore(project.in_project(project.DATA_DIRNAME, path)
                           if not str(path).startswith(("/", "~"))
                           else Path(path).expanduser())
    print("console: unknown board storage %r — using files" % kind)
    return FileStore()
