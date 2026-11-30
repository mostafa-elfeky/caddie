"""Move a project's console data out of the tool and into `<project>/.console/`.

Run once per project, with `--apply`. Without it, prints what it would do.

The tool used to keep the project's data inside its own directory, which worked
exactly as long as there was one project. What moves here is everything that
belongs to the project rather than to the tool: the script registry and the
scripts themselves, the board and its screenshots, the QA cases and every
verdict ever recorded, and the standalone pages. What stays behind is code.

Nothing is deleted. Every move goes through `git mv` when the file is tracked,
so the history follows the file and a `git log --follow` on a case file still
reaches back to when it was authored.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from . import project

# The legacy layout kept its data beside the engine, in the checkout.
from .. import HOME as HERE  # noqa: E402
DATA = project.DATA
ROOT = project.ROOT

# Lane directories hold authored cases; everything else loose in qa/ is a note
# somebody wrote about the QA effort, and reads better collected under docs/.
# Lanes are whatever folders the project made, so no project's lane is left behind.
QA_RESERVED = ("runs", "templates")

PLAN = []       # (what, source, destination)


def _legacy_lanes(qa: Path) -> list:
    """Every folder under the legacy qa/ that is not one of its reserved folders."""
    if not qa.is_dir():
        return []
    return sorted(path for path in qa.iterdir() if path.is_dir() and path.name not in QA_RESERVED)


def plan(what: str, src: Path, dst: Path) -> None:
    if src.exists():
        PLAN.append((what, src, dst))


def tracked(path: Path) -> bool:
    out = subprocess.run(("git", "--no-optional-locks", "ls-files", "--error-unmatch",
                          str(path)), cwd=ROOT, capture_output=True)
    return out.returncode == 0


def move(src: Path, dst: Path, apply: bool) -> None:
    print("  %-46s → %s" % (project.relative(src), project.relative(dst)))
    if not apply:
        return
    if dst.exists():
        # `git mv a b` puts a *inside* b when b is a directory, which on a
        # second run buries qa/runs at qa/runs/runs. A destination that already
        # exists means this move was already made.
        raise SystemExit("refusing to move onto an existing %s — already migrated?"
                         % project.relative(dst))
    dst.parent.mkdir(parents=True, exist_ok=True)
    if tracked(src):
        subprocess.run(("git", "mv", str(src), str(dst)), cwd=ROOT, check=True)
    else:
        shutil.move(str(src), str(dst))


def build_plan() -> None:
    # --- scripts: the registry, and the scripts it names ---------------------
    plan("registry", HERE / "scripts" / "scripts.json", DATA / "scripts" / "scripts.json")
    for path in sorted((HERE / "scripts").glob("*")):
        if path.name != "scripts.json" and path.is_file():
            plan("script", path, DATA / "scripts" / "bin" / path.name)

    # --- board: cards and their evidence -------------------------------------
    # Moved as it stands, whatever shape it is in; cards_per_file() converts
    # the layout afterwards, once it is in the project.
    plan("board", HERE / "tasks" / "tasks.json", DATA / "board" / "tasks.json")
    plan("shots", HERE / "tasks" / "shots", DATA / "board" / "shots")

    # --- QA: lanes, verdicts, and the notes around them ----------------------
    for lane in _legacy_lanes(HERE / "qa"):
        plan("lane", lane, DATA / "qa" / "lanes" / lane.name)
    plan("verdicts", HERE / "qa" / "runs", DATA / "qa" / "runs")
    plan("templates", HERE / "qa" / "templates", DATA / "qa" / "templates")
    for path in sorted((HERE / "qa").glob("*.md")):
        plan("note", path, DATA / "qa" / "docs" / path.name)

    # --- pages an agent wrote for a person to open ---------------------------
    plan("pages", HERE / "pages", DATA / "pages")

    # --- generated: not moved, regenerated ------------------------------------
    # cases.json/cases.csv are compiled from the markdown and .ops-runs is
    # script output; both belong under var/, which is not committed.


def rewrite_registry(apply: bool) -> None:
    """Registry entries name their scripts by path. The scripts moved."""
    registry = DATA / "scripts" / "scripts.json"
    if not registry.exists():
        return
    before = registry.read_text(encoding="utf-8")
    after = before.replace("tools/console/scripts/", ".console/scripts/bin/")
    if after == before:
        return
    print("  registry: %d command path(s) repointed at .console/scripts/bin/"
          % before.count("tools/console/scripts/"))
    if apply:
        registry.write_text(after, encoding="utf-8")


def write_gitignore(apply: bool) -> None:
    """var/ is the one directory in here that is generated, and the only one
    that should never be committed."""
    path = DATA / "var" / ".gitignore"
    print("  write %s" % project.relative(path))
    if not apply:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "# Everything in here is generated: the compiled case catalogue, script\n"
        "# run logs, lock files. Safe to delete; never committed.\n"
        "*\n!.gitignore\n", encoding="utf-8")


# A starter config: every key the tool reads, with the values that mean "this
# project has not said". It is written once and then owned by the project.
TEMPLATE = {
    "//": "What this project is, and the things about it the console cannot guess.",
    "name": "",
    "prod": {
        "//": "Read-only HTTP checks the home page makes. kind is html or json; "
              "a json row is failed by an HTML answer, which is how a broken "
              "API route that falls through to the SPA gets caught.",
        "base_url": "",
        "checks": [],
    },
    "board": {
        "//": "Where the cards are kept. files is one JSON file per card, in "
              "the repository, so the board is reviewed in pull requests and "
              "travels with the commit that closes a card. sqlite is one "
              "database outside version control, for a team that wants a "
              "single shared board rather than one per branch — and gives up "
              "that the board is part of the diff.",
        "storage": "files",
    },
    "logs": {
        "//": "inbox is a directory of log files shipped in from elsewhere, "
              "relative to the project root. Containers are read through the "
              "docker daemon and need no configuration.",
        "inbox": "",
        "containers": True,
    },
    "verify": {
        "//": "Extra completeness checks this project supplies, as python "
              "modules under .console/checks/ exposing inventories().",
        "checks": [],
    },
}


def write_config(apply: bool) -> None:
    path = DATA / "config.json"
    if path.exists():
        print("  keep   %s (already written)" % project.relative(path))
        return
    print("  write  %s" % project.relative(path))
    if not apply:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    config = dict(TEMPLATE, name=ROOT.name)
    path.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")


def cards_per_file(apply: bool) -> None:
    """Turn a board kept in a few big files into one file per card.

    The old layout — a backlog file plus one per sprint — is fine for one
    person and hostile to two. Two branches that both add a card append to the
    end of the same array and both claim the same next id; two branches that
    touch the board at all collided on the `updated` line `meta.json` rewrote
    every time. One file per card removes both, and leaves conflicting only
    what genuinely conflicts: the same card, edited twice.

    Read through the store, which already understands every older layout, then
    write through the store, which only knows the new one.
    """
    from ..work import board_store
    from ..work import tasks
    board = tasks.BOARD_DIR
    if (board / "cards").is_dir():
        print("  cards: already one file per card")
        return
    existing = board_store.legacy_cards(board)
    if not existing:
        return
    meta = board_store.legacy_meta(board)
    print("  cards: %d card(s) → %s"
          % (len(existing), project.relative(board / "cards")))
    if not apply:
        return
    store = board_store.FileStore(board)
    store.write({"tasks": existing,
                 "sprints": meta.get("sprints") or [],
                 "sprint": meta.get("sprint") or ""})
    after = store.read()["tasks"]
    if len(after) != len(existing):
        raise RuntimeError("conversion lost cards: %d in, %d out"
                           % (len(existing), len(after)))
    # Only once the new files are on disk and read back correctly.
    for name in ("backlog.json", "unassigned.json"):
        stale = board / name
        if stale.exists():
            _drop(stale)
    sprints = board / "sprints"
    if sprints.is_dir():
        for path in sorted(sprints.glob("*.json")):
            _drop(path)
        if not any(sprints.iterdir()):
            sprints.rmdir()
    print("  retire the per-sprint files — cards/ is the board now")


def _drop(path: Path) -> None:
    """Retire a file whose contents have already been written somewhere else.

    `-f` because a board with uncommitted moves on it is the normal case, and
    plain `git rm` refuses a modified file. Losing those edits would be a real
    risk if this ran first — it runs after the new files are on disk and have
    been read back and counted, so what is being discarded is a copy."""
    if tracked(path):
        subprocess.run(("git", "rm", "-q", "-f", str(path)), cwd=ROOT, check=True)
    else:
        path.unlink()


def main() -> int:
    apply = "--apply" in sys.argv
    print("project  %s" % ROOT)
    print("data     %s" % DATA)
    print()

    build_plan()
    if not PLAN:
        print("nothing to move — this project is already migrated.")
    else:
        print("%d move(s):" % len(PLAN))
        for _, src, dst in PLAN:
            move(src, dst, apply)

    print()
    cards_per_file(apply)
    rewrite_registry(apply)
    write_gitignore(apply)
    write_config(apply)

    if not apply:
        print()
        print("dry run — nothing changed. Re-run with --apply.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
