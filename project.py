"""Which project the console is looking at, and what that project says about itself.

Everything else in this tool asks here for a path. That is the whole point of
the module: the console used to work out where things were from where its own
source file sat — `parents[2]`, `../..` — which quietly made it a tool that can
only ever run inside one repository. A tool you point at a project cannot know
anything from its own location, so the location has to come in from outside and
the project has to describe itself.

Two things are resolved here, in this order:

    the project root      $CADDIE_PROJECT, or a `.console/` found by walking
                          up from the working directory, or — for an install
                          that still lives at <project>/tools/console — the
                          repository the tool sits in.

    the project's config  `.console/config.json`, merged over the defaults
                          below. Absent is fine and means "all defaults": a
                          project with no config still gets a board, scripts,
                          QA and logs. What the config buys is the part that
                          cannot be guessed — the production URL to probe, the
                          health checks worth making, where the log inbox is.

Every path is also given a legacy fallback, so a project whose data has not
been moved into `.console/` yet keeps working exactly as it did.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# The folder a project keeps its console data in. Dotted because it is tooling
# rather than source, committed because the board, the verdicts and the
# registry are that project's record and have to travel with it. Only var/
# inside it is ignored.
DATA_DIRNAME = ".console"
ENV_VAR = "CADDIE_PROJECT"
LEGACY_ENV_VAR = "COCKPIT_" "PROJECT"

HERE = Path(__file__).resolve().parent
_TOOL_PARENT_REPO = HERE.parents[1]     # <project>/tools/console → <project>


def _walk_up(start: Path) -> Path | None:
    """The nearest ancestor of `start` that holds a `.console/` — the same way
    git finds its own root, and for the same reason: you should be able to run
    the tool from anywhere inside the project."""
    for candidate in (start, *start.parents):
        if (candidate / DATA_DIRNAME).is_dir():
            return candidate
    return None


def _resolve_root() -> Path:
    named = (os.environ.get(ENV_VAR) or os.environ.get(LEGACY_ENV_VAR) or "").strip()
    if named:
        return Path(named).expanduser().resolve()
    found = _walk_up(Path.cwd().resolve())
    if found:
        return found
    # An install that still lives inside the project it serves. This is the
    # branch that will go away once the tool is its own repository; until then
    # it is what keeps a checkout with no .console/ working.
    return _TOOL_PARENT_REPO


ROOT = _resolve_root()
DATA = ROOT / DATA_DIRNAME

# What a project gets when it says nothing. Anything here that names a path is
# relative to the project root, never to the tool.
DEFAULTS: dict = {
    # Shown in the header and the page title. The directory name is a decent
    # guess and a bad label, so a project that cares sets this.
    "name": ROOT.name,
    # Long-running things the runner should treat as services rather than
    # commands live in the registry, not here.
    "prod": {
        # Absent means the console does not claim to know about a production:
        # the health panel says so instead of probing a URL nobody configured.
        "base_url": "",
        # label, path, kind (html|json), needle, what it proves.
        "checks": [],
    },
    # Where the board keeps its cards. "files" is one JSON file per card, in
    # the project's repository; "sqlite" is one database outside it. The
    # default is files because a board that merges and travels in the diff is
    # what most projects want, and it is the only one that needs no decision.
    "board": {"storage": "files", "path": "var/board.db"},
    "logs": {
        # A directory of log files shipped in from somewhere else. Docker
        # containers are read through the daemon and need no configuration.
        "inbox": "",
        "containers": True,
    },
    # Documentation lives in the project, not in the console's own data
    # directory. Projects can point at another relative folder and explicitly
    # include root-level markdown files that belong beside it.
    "docs": {"root": "docs", "pinned": []},
    # Route-coverage checking is entirely project shaped — which files declare
    # routes, and how a route id appears in them — so it is off unless asked
    # for. `console verify` reports "not configured" rather than failing.
    "verify": {"routes": []},
    # A project may declare a service map. The engine only supplies layout-
    # neutral observations for it; names and relationships stay with the
    # project that knows them.
    "topology": {"tiers": [], "nodes": [], "groups": [], "edges": []},
}


def _merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for key, value in (over or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


CONFIG_FILE = DATA / "config.json"


def _load_config() -> dict:
    try:
        raw = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return dict(DEFAULTS)
    except (OSError, ValueError) as exc:
        # A malformed config should not take the tool down: say so once, on
        # stderr, and carry on with what can be guessed.
        print("console: ignoring %s — %s" % (CONFIG_FILE, exc), file=sys.stderr)
        return dict(DEFAULTS)
    if not isinstance(raw, dict):
        print("console: config.json must contain an object", file=sys.stderr)
        return dict(DEFAULTS)
    # Comment keys, so a config can explain itself the way the registry does.
    raw = {k: v for k, v in raw.items() if not k.startswith("//")}
    for key, default in DEFAULTS.items():
        if isinstance(default, dict) and key in raw and not isinstance(raw[key], dict):
            print(f"console: config section {key} must be an object; using defaults", file=sys.stderr)
            del raw[key]
    return _merge(DEFAULTS, raw)


CONFIG = _load_config()
NAME = CONFIG.get("name") or ROOT.name


# A project that has a .console/ at all is a migrated project, and every path
# inside it is the new one whether or not it has been created yet. Deciding
# directory by directory looked more careful and was wrong: a project with a
# .console/ but no board/ yet fell back to the *tool's* directory, so the first
# card written for a second project landed inside the console's own source.
_MIGRATED = DATA.is_dir() or bool(os.environ.get(ENV_VAR) or os.environ.get(LEGACY_ENV_VAR))


def _pick(new: Path, legacy: Path) -> Path:
    """`new` for a project that keeps a `.console/`, `legacy` for one that
    does not — an install still living at <project>/tools/console, reading the
    data where it has always been."""
    return new if _MIGRATED else legacy


# --- what the project holds -------------------------------------------------

SCRIPTS_DIR = _pick(DATA / "scripts", HERE / "scripts")
SCRIPTS_FILE = SCRIPTS_DIR / "scripts.json"
# Where the shell scripts themselves live. Registry entries name them relative
# to the project root, so this is only the default place `cockpit` puts one.
SCRIPTS_BIN = SCRIPTS_DIR / "bin"

PAGES_DIR = _pick(DATA / "pages", HERE / "pages")

BOARD_DIR = _pick(DATA / "board", HERE / "tasks")
SHOTS_DIR = BOARD_DIR / "shots"
# How the cards are laid out inside BOARD_DIR — a file each, or a database —
# belongs to board_store, not here. This module answers where, not how.

QA_DIR = _pick(DATA / "qa", HERE / "qa")
# Authored cases, one directory per lane. The legacy tree keeps its lanes at
# the top of qa/, mixed in with loose notes; the new one puts them under lanes/.
QA_LANES = (QA_DIR / "lanes") if _MIGRATED else QA_DIR
QA_RUNS = QA_DIR / "runs"
QA_DOCS = QA_DIR / "docs"

# Everything generated. Safe to delete, never committed, and the one directory
# a project's .gitignore has to know about.
VAR_DIR = DATA / "var"
# Generated paths take no fallback once the project has a .console/: there is
# nothing to lose by writing them in the new place, because everything here is
# rebuilt from something else. A project with no .console/ at all keeps writing
# where it always did, so an unmigrated checkout is untouched.
_GENERATED_HERE = _MIGRATED


def _generated(name: str, legacy: Path) -> Path:
    return (VAR_DIR / name) if _GENERATED_HERE else legacy


CASES_JSON = _generated("cases.json", QA_DIR / "cases.json")
CASES_CSV = _generated("cases.csv", QA_DIR / "cases.csv")
# Script output. Was `.ops-runs/` at the project root, which put a tool's
# scratch directory in the same listing as the project's own source.
RUN_LOGS = _generated("runs", ROOT / ".ops-runs")


def relative(path) -> str:
    """A path as it should be printed: relative to the project when it is
    inside it, absolute when it is not."""
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except (ValueError, OSError):
        return str(path)


def in_project(*parts) -> Path:
    """A path a project's config named, resolved against the project root."""
    joined = Path(*parts)
    return joined if joined.is_absolute() else ROOT / joined


def summary() -> dict:
    """What the tool would say it is looking at — for the CLI banner, the API
    and any agent asking which project it is talking to."""
    return {
        "name": NAME,
        "root": str(ROOT),
        "data": str(DATA),
        "configured": CONFIG_FILE.exists(),
        "migrated": (DATA / "board").exists(),
    }
