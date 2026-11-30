"""Which project the console is looking at, and what that project says about itself.

Everything else in this tool asks here for a path. That is the whole point of
the module: the console used to work out where things were from where its own
source file sat — `parents[2]`, `../..` — which quietly made it a tool that can
only ever run inside one repository. A tool you point at a project cannot know
anything from its own location, so the location has to come in from outside and
the project has to describe itself.

Two things are resolved here, in this order:

    the project root      $CADDIE_PROJECT, or a `.console/` found by walking
                          up from the working directory, or — for a legacy
                          embedded install — the repository containing it.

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
import re
import sys
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlsplit

# The folder a project keeps its console data in. Dotted because it is tooling
# rather than source, committed because the board, the verdicts and the
# registry are that project's record and have to travel with it. Only var/
# inside it is ignored.
DATA_DIRNAME = ".console"
ENV_VAR = "CADDIE_PROJECT"
LEGACY_ENV_VAR = "COCKPIT_" "PROJECT"

# Where this Caddie lives (its checkout, or the installed package folder). A legacy
# install without a .console/ kept its data in folders beside the engine, here.
from .. import HOME as HERE  # noqa: E402


def _repository_root(start: Path) -> Path:
    """Find the checkout containing the engine, wherever the engine lives."""
    for candidate in (start, *start.parents):
        if (candidate / ".git").exists():
            return candidate
    return start


_EMBEDDED_PROJECT_ROOT = _repository_root(HERE)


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
    return _EMBEDDED_PROJECT_ROOT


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
    # Voice capture's optional speech endpoint: an OpenAI-compatible server
    # (OpenAI, Groq, a self-hosted faster-whisper) that turns a recording into
    # text. Blank means the browser transcribes on its own. Its API key is never
    # kept here: this file is committed, so the key comes only from the
    # CADDIE_STT_API_KEY environment variable of the process serving the page.
    "voice": {"endpoint_url": "", "endpoint_model": ""},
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
_CONFIG_LOCK = threading.Lock()


def assistant_client() -> str:
    """The one assistant choice shared by every console surface."""
    return CONFIG.get("assistant_client") if CONFIG.get("assistant_client") in {"codex", "claude"} else "codex"


def assistant_model() -> str:
    """The optional model for the currently selected assistant client."""
    value = CONFIG.get("assistant_model")
    return value.strip() if isinstance(value, str) else ""


ENDPOINT_MODEL = re.compile(r"[A-Za-z0-9._:/-]+")


def check_endpoint_url(value: str) -> str:
    """An http(s) base URL for a speech endpoint, without credentials, query or fragment.

    A path is allowed, because providers mount the OpenAI-compatible API under
    one (Groq's is /openai). The trailing slash is dropped so joining is exact."""
    value = str(value or "").strip()
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
    except ValueError:
        hostname = None
    if (not hostname or parsed.scheme not in {"http", "https"} or parsed.username or parsed.password
            or "?" in value or "#" in value or any(char.isspace() or ord(char) < 32 for char in value)
            or len(value) > 500):
        raise ValueError("Speech endpoint must be an http(s) URL without credentials, a query, or a fragment")
    return value.rstrip("/")


# The speech endpoint's key is read from this environment variable only: it is
# never written to .console, never returned to a page, never sent anywhere but
# the configured endpoint.
STT_KEY_ENV = "CADDIE_STT_API_KEY"


def voice_settings() -> dict:
    """The saved speech endpoint, as plain strings (blank when unset or malformed)."""
    voice = CONFIG.get("voice") if isinstance(CONFIG.get("voice"), dict) else {}
    url, model = voice.get("endpoint_url"), voice.get("endpoint_model")
    return {"endpoint_url": url.strip() if isinstance(url, str) else "",
            "endpoint_model": model.strip() if isinstance(model, str) else ""}


def reload_config() -> dict:
    """Re-read project settings in place so existing module references stay live."""
    global NAME
    CONFIG.clear()
    CONFIG.update(_load_config())
    NAME = CONFIG.get("name") or ROOT.name
    return CONFIG


def _json_layout(text: str):
    """Return exact value and object spans without rewriting hand-authored JSON."""
    decoder = json.JSONDecoder()
    values, objects = {}, {}

    def space(index):
        while index < len(text) and text[index].isspace():
            index += 1
        return index

    def value(index, path):
        index = space(index)
        start = index
        if text[index] == "{":
            index += 1
            objects[path] = [start, None]
            index = space(index)
            while text[index] != "}":
                key, end = decoder.raw_decode(text, index)
                if not isinstance(key, str):
                    raise ValueError("config.json object keys must be strings")
                index = space(end)
                if text[index] != ":":
                    raise ValueError("config.json has an invalid object entry")
                index = value(index + 1, path + (key,))
                index = space(index)
                if text[index] == ",":
                    index = space(index + 1)
                elif text[index] != "}":
                    raise ValueError("config.json has an invalid object separator")
            objects[path][1] = index + 1
            end = index + 1
        elif text[index] == "[":
            _, end = decoder.raw_decode(text, index)
        else:
            _, end = decoder.raw_decode(text, index)
        values[path] = (start, end)
        return end

    end = space(value(0, ()))
    if end != len(text):
        raise ValueError("config.json contains trailing data")
    return values, {path: tuple(span) for path, span in objects.items()}


def _replace_json_value(text: str, path: tuple[str, ...], value) -> str:
    values, objects = _json_layout(text)
    encoded = json.dumps(value, ensure_ascii=False)
    if path in values:
        start, end = values[path]
        return text[:start] + encoded + text[end:]
    parent = path[:-1]
    if parent not in objects:
        if len(parent) != 1:
            raise ValueError("Cannot add this setting because its parent section is missing")
        text = _replace_json_value(text, parent, {})
        values, objects = _json_layout(text)
    start, end = objects[parent]
    close = end - 1
    existing = [key for key in values if len(key) == len(parent) + 1 and key[:-1] == parent]
    before = text[:close]
    whitespace = re.search(r"\s*$", before).group()
    content = before[:-len(whitespace)] if whitespace else before
    parent_line = text[text.rfind("\n", 0, close) + 1:close]
    parent_indent = re.match(r"[ \t]*", parent_line).group()
    previous_line = content[content.rfind("\n") + 1:]
    indent = re.match(r"[ \t]*", previous_line).group() if existing else parent_indent + "  "
    separator = "," if existing else ""
    return content + separator + (whitespace or "\n") + indent + json.dumps(path[-1]) + ": " + encoded + "\n" + parent_indent + text[close:]


def _save_settings(changes: dict) -> dict:
    """Validate and patch only named scalar values in the project's config file."""
    allowed = {
        "assistant_client": ("assistant_client",),
        "assistant_model": ("assistant_model",),
        "name": ("name",),
        "prod_base_url": ("prod", "base_url"),
        "logs_inbox": ("logs", "inbox"),
        "docs_root": ("docs", "root"),
        "voice_endpoint_url": ("voice", "endpoint_url"),
        "voice_endpoint_model": ("voice", "endpoint_model"),
    }
    if not changes or any(key not in allowed for key in changes):
        raise ValueError("Choose one or more editable settings")
    cleaned = {}
    for key, value in changes.items():
        if not isinstance(value, str) or any(ord(char) < 32 for char in value):
            raise ValueError("Settings must be plain text without control characters")
        value = value.strip()
        if key == "assistant_client" and value not in {"codex", "claude"}:
            raise ValueError("Choose Codex or Claude Code")
        if key == "assistant_model" and len(value) > 200:
            raise ValueError("Assistant model must be at most 200 characters")
        if key == "name" and not (1 <= len(value) <= 100):
            raise ValueError("Project name must be between 1 and 100 characters")
        if key == "prod_base_url" and value:
            parsed = urlsplit(value)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password or parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
                raise ValueError("Production base URL must be an http(s) origin without credentials, a path, query, or fragment")
            value = value.rstrip("/")
        if key == "voice_endpoint_url" and value:
            value = check_endpoint_url(value)
        if key == "voice_endpoint_model" and (len(value) > 200 or (value and not ENDPOINT_MODEL.fullmatch(value))):
            raise ValueError("Speech model name must be at most 200 letters, digits or . _ - : / characters")
        if key in {"logs_inbox", "docs_root"}:
            candidate = Path(value)
            if not value or value in {".", ".."} or candidate.is_absolute() or "\\" in value or any(part in {"", ".", ".."} for part in candidate.parts):
                raise ValueError("Project paths must be non-empty relative paths inside the project")
        cleaned[key] = value

    # Model identifiers are client-specific. Do not carry one into another CLI.
    if cleaned.get("assistant_client", assistant_client()) != assistant_client():
        cleaned["assistant_model"] = ""

    if CONFIG_FILE.is_symlink() or not CONFIG_FILE.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError("Project config must be a regular file inside the project")
    text = CONFIG_FILE.read_text(encoding="utf-8") if CONFIG_FILE.exists() else "{}\n"
    if not isinstance(json.loads(text), dict):
        raise ValueError("config.json must contain an object before settings can be saved")
    changed = []
    for key, value in cleaned.items():
        current = {
            "assistant_client": assistant_client(),
            "assistant_model": assistant_model(),
            "name": NAME,
            "prod_base_url": (CONFIG.get("prod") or {}).get("base_url", ""),
            "logs_inbox": (CONFIG.get("logs") or {}).get("inbox", ""),
            "docs_root": (CONFIG.get("docs") or {}).get("root", "docs"),
            "voice_endpoint_url": voice_settings()["endpoint_url"],
            "voice_endpoint_model": voice_settings()["endpoint_model"],
        }[key]
        if value != current:
            text = _replace_json_value(text, allowed[key], value)
            changed.append(key)
    if changed:
        CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        mode = CONFIG_FILE.stat().st_mode if CONFIG_FILE.exists() else 0o644
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=CONFIG_FILE.parent, delete=False) as stream:
            stream.write(text)
            temporary = Path(stream.name)
        temporary.chmod(mode)
        os.replace(temporary, CONFIG_FILE)
        reload_config()
    return {"changed": changed, "applied": True, "restart_required": False}


def save_settings(changes: dict) -> dict:
    with _CONFIG_LOCK:
        return _save_settings(changes)


# A project that has a .console/ at all is a migrated project, and every path
# inside it is the new one whether or not it has been created yet. Deciding
# directory by directory looked more careful and was wrong: a project with a
# .console/ but no board/ yet fell back to the *tool's* directory, so the first
# card written for a second project landed inside the console's own source.
_MIGRATED = DATA.is_dir() or bool(os.environ.get(ENV_VAR) or os.environ.get(LEGACY_ENV_VAR))


def _pick(new: Path, legacy: Path) -> Path:
    """`new` for a project that keeps a `.console/`, `legacy` for one that
    does not — a legacy embedded install reading the data where it has always
    been."""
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

# Notes: one JSON file each, committed like the cards they can link to. New,
# so there is no legacy place to fall back to.
NOTES_DIR = DATA / "notes"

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
