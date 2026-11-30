#!/usr/bin/env python3
"""Add, move and remove tasks from a shell — the board without the browser.

An agent working on this machine has no browser half the time, and a task it
raises mid-change is worth exactly as much as one typed into the page. Same
file, same validation.

    ./console task add "Stop retrying a failed search POST" --bug --prio P1 \
        --case QA-WEB-015 --note "429/500/409 all retried once, ~1s later"
    ./console task shot T-0001 ~/shots/retry.png
    ./console task add "Checkout works offline" --kind story \
        --accept "The cart survives a reload"
    ./console task add "Cache the cart" --story T-0002
    ./console task move T-0001 testing
    ./console task rm T-0001
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import tasks  # noqa: E402


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="qa task", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    add = sub.add_parser("add", help="add a task")
    add.add_argument("title")
    add.add_argument("--col", "--status", dest="status", default="todo",
                     choices=tasks.COLUMNS, help="which column it starts in")
    add.add_argument("--prio", "--priority", dest="priority", default="",
                     help="P0, P1, P2, P3 or empty")
    add.add_argument("--owner", default="")
    add.add_argument("--case", dest="cases", action="append", default=[],
                     help="a case id this task will be closed against; repeatable")
    add.add_argument("--note", "--notes", dest="notes", default="")
    add.add_argument("--kind", default="task", choices=tasks.KINDS)
    add.add_argument("--bug", dest="kind", action="store_const", const="bug",
                     help="shorthand for --kind bug")
    add.add_argument("--shot", action="append", default=[],
                     help="a screenshot to attach; repeatable")
    add.add_argument("--sprint", default=None,
                     help="the sprint it belongs to; the current one by default, "
                          "and none at all in the backlog")
    add.add_argument("--story", default=None,
                     help="the story a task or bug belongs to, by id")
    add.add_argument("--accept", dest="acceptance", action="append", default=None,
                     help="an acceptance criterion of a story; repeatable")
    add.add_argument("--by", default="cli")

    move = sub.add_parser("move", help="move a task to another column")
    move.add_argument("id")
    move.add_argument("status", choices=tasks.COLUMNS)
    move.add_argument("--by", default="cli")

    edit = sub.add_parser("edit", help="change a field on a task")
    edit.add_argument("id")
    edit.add_argument("--title")
    edit.add_argument("--prio", "--priority", dest="priority")
    edit.add_argument("--owner")
    edit.add_argument("--note", "--notes", dest="notes")
    edit.add_argument("--case", dest="cases", action="append",
                      help="replaces the whole list; repeatable")
    edit.add_argument("--sprint", help="the round it belongs to; empty for none")
    edit.add_argument("--kind", choices=tasks.KINDS)
    edit.add_argument("--bug", dest="kind", action="store_const", const="bug")
    edit.add_argument("--story", help="the story it belongs to; empty to unlink")
    edit.add_argument("--accept", dest="acceptance", action="append",
                      help="a story's acceptance criteria; replaces the whole list; "
                           "repeatable")
    edit.add_argument("--by", default="cli")

    archive = sub.add_parser("archive", help="hide a finished task without deleting it")
    archive.add_argument("id")
    archive.add_argument("--by", default="cli")

    restore = sub.add_parser("restore", help="return an archived task to the board")
    restore.add_argument("id")
    restore.add_argument("--by", default="cli")

    shot = sub.add_parser("shot", help="attach a screenshot to a task")
    shot.add_argument("id")
    shot.add_argument("file", nargs="+", help="image file(s) to attach")

    unshot = sub.add_parser("unshot", help="remove a screenshot from a task")
    unshot.add_argument("id")
    unshot.add_argument("name")

    rm = sub.add_parser("rm", help="delete a task")
    rm.add_argument("id")

    sprint = sub.add_parser("sprint", help="the rounds: list them, or open the next one")
    sprint.add_argument("name", nargs="?",
                        help="open a sprint with this name and carry the "
                             "unfinished work into it; omit to list")
    sprint.add_argument("--adopt", action="store_true",
                        help="claim the cards that belong to no sprint at all, "
                             "finished ones included, and stay out of the way "
                             "of the current round")
    sprint.add_argument("--by", default="cli")

    args = parser.parse_args(argv)

    try:
        if args.cmd == "sprint":
            return _sprint(args)
        if args.cmd == "add":
            task = tasks.create(args.title, args.status, args.notes, args.owner,
                                args.priority, args.cases, args.by, args.kind,
                                args.sprint, args.story, args.acceptance)
            for name in args.shot:
                _attach(task["id"], name)
        elif args.cmd == "move":
            task = tasks.update(args.id, args.by, status=args.status)
        elif args.cmd == "edit":
            task = tasks.update(args.id, args.by, title=args.title, priority=args.priority,
                                owner=args.owner, notes=args.notes, cases=args.cases,
                                kind=args.kind, sprint=args.sprint, story=args.story,
                                acceptance=args.acceptance)
        elif args.cmd == "archive":
            task = tasks.update(args.id, args.by, archived=True)
        elif args.cmd == "restore":
            task = tasks.update(args.id, args.by, archived=False)
        elif args.cmd == "shot":
            for name in args.file:
                _attach(args.id, name)
            return 0
        elif args.cmd == "unshot":
            if not tasks.delete_shot(args.id, args.name):
                print(f"{args.id} has no screenshot named {args.name}", file=sys.stderr)
                return 1
            print(f"removed {args.name} from {args.id}")
            return 0
        else:
            if not tasks.delete(args.id):
                print(f"no task named {args.id}", file=sys.stderr)
                return 1
            print(f"deleted {args.id}")
            return 0
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1

    story = f"  (story {task['story']})" if task.get("story") else ""
    print(f"{task['id']}  {task.get('kind', 'task').upper():<4}  "
          f"{tasks.COLUMN_TITLES[task['status']]}  {task['title']}{story}")
    return 0


def _sprint(args) -> int:
    if not args.name:
        state = tasks.sprints()
        if not state["sprints"]:
            print("no sprints yet — open one with: console task sprint \"Sprint 1\"")
        for row in state["sprints"]:
            mark = "*" if row["id"] == state["current"] else " "
            print("%s %-6s %-28s %3d open / %3d" % (
                mark, row["id"], row["name"][:28], row["open"], row["total"]))
        loose = state["unassigned"]
        if loose["total"]:
            print("  %-6s %-28s %3d open / %3d" % (
                "—", "no sprint (backlog and before)", loose["open"], loose["total"]))
        return 0
    made = tasks.create_sprint(args.name, args.by, args.adopt)
    print("%s  %s  carried %d card(s) over" % (made["id"], made["name"], len(made["moved"])))
    return 0


def _attach(task_id: str, filename: str) -> None:
    path = Path(filename).expanduser()
    if not path.is_file():
        raise ValueError(f"no such file: {filename}")
    added = tasks.add_shot(task_id, path.name, path.read_bytes())
    saved = added.get("was", added["bytes"]) - added["bytes"]
    note = f", {saved // 1024} KB smaller" if saved > 1024 else ""
    print(f"{task_id}  + {added['name']}  ({added['bytes'] // 1024} KB{note})")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
