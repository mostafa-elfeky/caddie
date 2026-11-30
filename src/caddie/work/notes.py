"""Notes: things worth writing down that are not work items.

A card is a claim that something will be done; a note is only something
somebody wanted kept — a decision, a finding, a half-formed idea, what was
said in a call. Some of them are about a piece of work, so a note can name the
cards (tasks, bugs or stories) it belongs with, and it then shows up inside
those cards. Most are about nothing on the board yet, and that is fine.

Kept like the board: one JSON file per note under the project's
`.console/notes/`, `N-0001.json`, committed, so a note travels with the
repository and two people adding notes write two different files. Stdlib only.

    id       N-0001
    title    one line, required
    body     the text
    cards    T-ids it is linked to, in the order they were linked
    source   "typed" or "voice" — how it arrived
    created  UTC, ISO 8601
    updated  UTC, ISO 8601

A link is checked when it is made: the card has to exist then. A card deleted
later leaves the link in place, and every reader shows it as removed rather
than the delete reaching into notes — the note is still what was written about
that card, and the card id is the only part of the record that says so.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from . import board_store as _store
from ..core import project
from . import tasks

# Read at call time, so a test that points these somewhere temporary has two
# names to override and nothing else half-bound to the real project.
NOTES_DIR: Path = project.NOTES_DIR
# The highest id ever handed out. Generated, so it lives in var/: losing it only
# means the newest deleted id could be handed out again.
SEQUENCE_FILE: Path = project.VAR_DIR / "notes-last-id"

SOURCES = ("typed", "voice")
MAX_TITLE = 200
MAX_BODY = 20000
MAX_CARDS = 20

_ID = re.compile(r"^N-(\d{1,9})$")
_CARD_ID = re.compile(r"^T-\d{1,9}$")
_FIELDS = ("id", "title", "body", "cards", "source", "created", "updated")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _lock(exclusive: bool = False):
    """The same cross-process lock the board uses, on this project's notes."""
    return _store._lock_for(str(NOTES_DIR), exclusive)


def _number(note_id) -> int | None:
    match = _ID.match(str(note_id or ""))
    return int(match.group(1)) if match else None


def _path(note_id: str) -> Path:
    return NOTES_DIR / ("%s.json" % note_id)


def _shape(note: dict) -> dict:
    """Stable key order, so a file diffs as the change that was made."""
    return {key: note.get(key) for key in _FIELDS}


def _read_all() -> list[dict]:
    out = []
    if NOTES_DIR.is_dir():
        for path in NOTES_DIR.glob("N-*.json"):
            note = _store._load(path)
            # A file named for one note and holding another is somebody's hand
            # edit; trusting either half would let two notes claim one id.
            if note.get("id") == path.stem and _number(path.stem) is not None:
                out.append(_shape(note))
    out.sort(key=lambda n: _number(n["id"]))
    return out


def _read_sequence() -> int:
    try:
        return int(SEQUENCE_FILE.read_text(encoding="utf-8").strip() or 0)
    except (OSError, ValueError):
        return 0


def _write_sequence(value: int) -> None:
    if value <= _read_sequence():
        return
    SEQUENCE_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = SEQUENCE_FILE.with_name(SEQUENCE_FILE.name + ".tmp")
    temporary.write_text("%d\n" % value, encoding="utf-8")
    temporary.replace(SEQUENCE_FILE)


def _next_id(existing: list[dict]) -> str:
    """One past the highest id ever used here, so a deleted note's id is not
    handed to a different note while something may still point at it."""
    used = [_number(n["id"]) for n in existing]
    return "N-%04d" % (max(used + [_read_sequence()]) + 1)


def _text(value, name: str, limit: int, required: bool = False) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ValueError(f"{name} must be text")
    if required:
        value = value.strip()
        if not value:
            raise ValueError("a note needs a title")
    if len(value) > limit:
        raise ValueError(f"a note's {name} must be at most {limit} characters")
    return value


def _card_ids(value) -> list[str]:
    """Card ids, trimmed and upper-cased, duplicates dropped, order kept."""
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, (list, tuple)):
        raise ValueError("cards must be a list of card ids")
    out: list[str] = []
    for item in value:
        if not isinstance(item, str) or not _CARD_ID.match(item.strip().upper()):
            raise ValueError("each linked card must be a card id such as T-0012")
        item = item.strip().upper()
        if item not in out:
            out.append(item)
    return out


def _board_ids() -> set[str]:
    return {t.get("id") for t in tasks.read().get("tasks", []) if t.get("id")}


def _checked_links(current: list[str], wanted: list[str]) -> list[str]:
    """`wanted`, refusing a new link to a card that does not exist. A link the
    note already had is kept even if its card has since been deleted."""
    if len(wanted) > MAX_CARDS:
        raise ValueError(f"a note links to at most {MAX_CARDS} cards")
    new = [card for card in wanted if card not in current]
    if new:
        known = _board_ids()
        for card in new:
            if card not in known:
                raise ValueError(f"no card named {card}")
    return wanted


def _find(note_id) -> dict:
    note_id = str(note_id or "").strip().upper()
    if _number(note_id) is None:
        raise ValueError(f"no note named {note_id or '(empty)'}")
    note = _store._load(_path(note_id))
    if note.get("id") != note_id:
        raise ValueError(f"no note named {note_id}")
    return _shape(note)


# --- reading ------------------------------------------------------------------

def list_notes(card: str | None = None) -> dict:
    """Every note, most recently changed first; only one card's when `card` is given."""
    with _lock():
        notes = _read_all()
    if card:
        card = str(card).strip().upper()
        notes = [n for n in notes if card in (n.get("cards") or [])]
    notes.sort(key=lambda n: (n.get("updated") or "", _number(n["id"])), reverse=True)
    return {"notes": notes, "count": len(notes)}


def get(note_id: str) -> dict:
    with _lock():
        return _find(note_id)


def for_card(card: str, limit: int = 10, text_limit: int = 600) -> dict:
    """A bounded view of one card's notes, for an assistant reading that card."""
    notes = list_notes(card)["notes"]
    return {"notes": [{"id": n["id"], "title": n["title"], "body": n["body"][:text_limit],
                       "updated": n["updated"]} for n in notes[:limit]],
            "total": len(notes), "returned": min(limit, len(notes)),
            "has_more": len(notes) > limit, "text_limit": text_limit}


# --- writing ------------------------------------------------------------------

def create(title, body="", cards=None, source="typed") -> dict:
    title = _text(title, "title", MAX_TITLE, required=True)
    body = _text(body, "body", MAX_BODY)
    wanted = _card_ids(cards if cards is not None else [])
    source = str(source or "typed").strip().lower()
    if source not in SOURCES:
        raise ValueError("source must be typed or voice")
    with _lock(exclusive=True):
        linked = _checked_links([], wanted)
        existing = _read_all()
        now = _now()
        note = _shape({"id": _next_id(existing), "title": title, "body": body,
                       "cards": linked, "source": source, "created": now, "updated": now})
        _store._atomic(_path(note["id"]), note)
        _write_sequence(_number(note["id"]))
        return note


def update(note_id, title=None, body=None, cards=None, link=None, unlink=None) -> dict:
    """Patch semantics: a field left as None is left alone.

    `cards` replaces the whole list; `link` and `unlink` add or remove ids
    without the caller having to send the list back, so two pages linking two
    different cards at once cannot undo each other.
    """
    with _lock(exclusive=True):
        note = _find(note_id)
        if title is not None:
            note["title"] = _text(title, "title", MAX_TITLE, required=True)
        if body is not None:
            note["body"] = _text(body, "body", MAX_BODY)
        current = list(note.get("cards") or [])
        wanted = _card_ids(cards) if cards is not None else list(current)
        for card in _card_ids(link) if link is not None else []:
            if card not in wanted:
                wanted.append(card)
        if unlink is not None:
            gone = _card_ids(unlink)
            wanted = [card for card in wanted if card not in gone]
        note["cards"] = _checked_links(current, wanted)
        note["updated"] = _now()
        _store._atomic(_path(note["id"]), note)
        return note


def to_task(note_id, by: str = "notes") -> dict:
    """A task made from the note — its title, and the note's text as the task's
    notes — linked back to it in the same step."""
    with _lock(exclusive=True):
        note = _find(note_id)
        if len(note.get("cards") or []) >= MAX_CARDS:
            raise ValueError(f"a note links to at most {MAX_CARDS} cards; unlink one first")
        task = tasks.create(note["title"], notes=note["body"], by=by)
        note["cards"] = list(note.get("cards") or []) + [task["id"]]
        note["updated"] = _now()
        _store._atomic(_path(note["id"]), note)
        return {"note": note, "task": task}


def delete(note_id) -> bool:
    with _lock(exclusive=True):
        try:
            note = _find(note_id)
        except ValueError:
            return False
        _write_sequence(_number(note["id"]))
        _path(note["id"]).unlink()
        return True
