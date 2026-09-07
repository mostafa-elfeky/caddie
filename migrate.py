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

import project

HERE = Path(__file__).resolve().parent
DATA = project.DATA
ROOT = project.ROOT

# Lane directories hold authored cases; everything else loose in qa/ is a note
# somebody wrote about the QA effort, and reads better collected under docs/.
LANES = ("backoffice", "chat", "mobile", "platform", "search", "store-hub")

PLAN = []       # (what, source, destination)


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
    plan("board", HERE / "tasks" / "tasks.json", DATA / "board" / "tasks.json")
    plan("shots", HERE / "tasks" / "shots", DATA / "board" / "shots")

    # --- QA: lanes, verdicts, and the notes around them ----------------------
    for lane in LANES:
        plan("lane", HERE / "qa" / lane, DATA / "qa" / "lanes" / lane)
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


def split_board(apply: bool) -> None:
    """One tasks.json becomes meta.json + backlog.json + one file per round.

    The read path already prefers the split files and falls back to the single
    one, so this is a read followed by a write — the store does the splitting,
    and this only has to decide when and to retire what it came from.
    """
    import tasks
    if not tasks.STORE.exists() or (tasks.BOARD_DIR / "meta.json").exists():
        return
    board = tasks.read()
    print("  split  %d card(s), %d sprint(s) out of %s"
          % (len(board["tasks"]), len(board.get("sprints") or []),
             project.relative(tasks.STORE)))
    if not apply:
        return
    tasks.write(board)
    after = tasks.read()
    if len(after["tasks"]) != len(board["tasks"]):
        raise RuntimeError("split lost cards: %d in, %d out"
                           % (len(board["tasks"]), len(after["tasks"])))
    print("  retire %s — the split files are the board now"
          % project.relative(tasks.STORE))
    if tracked(tasks.STORE):
        subprocess.run(("git", "rm", "-q", str(tasks.STORE)), cwd=ROOT, check=True)
    else:
        tasks.STORE.unlink()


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
    split_board(apply)
    rewrite_registry(apply)
    write_gitignore(apply)
    write_config(apply)

    if not apply:
        print()
        print("dry run — nothing changed. Re-run with --apply.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
