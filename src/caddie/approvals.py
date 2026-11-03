"""Approvals: things an assistant drafted that a person must approve before they go out.

A project declares what can be approved in `.console/approvals/config.json`:
kinds of item, the languages each one is written in, the channels it can go
to, and three registered scripts from `.console/scripts/scripts.json` that do
the project-specific work. The engine knows nothing about what an item is
for; it keeps the queue, enforces who may move it, runs the scripts and
records what they reported.

    {"kinds": {"<kind>": {
        "label": "...",                    # what the page calls one
        "languages": ["ar", "en"],         # one editor per language; "ar", "fa", "he", "ur" are RTL
        "prepare": {"script": "<id>", "label": "...", "input_label": "...", "input_placeholder": "..."},
        "revise":  {"script": "<id>", "label": "..."},
        "verify":  {"script": "<id>", "label": "..."},   # optional: re-checked before every publish
        "publish": {"script": "<id>"},
        "require_assets": true,            # optional: an item with no image cannot be approved
        "env_file": "var/<file>.env",      # relative to .console/; only key PRESENCE is read, except:
        "dry_run_key": "KEY",              # optional: KEY=1/true/yes in env_file means publish is a dry run
        "channels": [
            {"id": "a", "label": "...", "requires": ["KEY", ...]},   # published by the script
            {"id": "b", "label": "...", "manual": true}              # copy text + download image
        ]}}}

Storage, like notes and the board: one JSON file per item under the project's
`.console/approvals/` (`A-0001.json`), its images in `assets/<id>/`. Jobs (a
prepare, revise or publish in flight) and staging folders are in
`.console/var/approvals/`.

Status rules — the point of the module:

    DRAFT     edit, revise, approve, reject
    APPROVED  publish ran or is running; nothing was actually published yet
    PUBLISHED at least one channel published, none failed
    FAILED    at least one channel failed, or may already be posted (unknown)
    REJECTED  final

Only the person in the console (actor "user") prepares, edits, revises,
approves, rejects or retries; an assistant may list, read and create drafts.
Approve is the only way an item reaches its publish script: the script runs
for an APPROVED item only, and only for the selected channels whose required
keys are present (the rest are recorded as skipped, "not connected"). A retry
re-runs the publish script for one channel that was selected at approve.

When the kind has a verify script, Approve and Retry first run it against the
item exactly as it stands; only when it exits 0 does the item move on (and if
the item was edited meanwhile, it does not). A failed check leaves the DRAFT
as it was, with the script's reason in the item's history and on the job.
Every job keeps its run id, so its log stays readable after it ends, and a
failed job carries the last meaningful error line of that log as its reason.
A running job is failed as "Caddie restarted" only when nothing can finish it
any more: not while this worker is starting or finishing it, not while its run
is registered here, its worker process lives, or its script process lives.

One run per script at a time: a job whose script is already running (another
item's publish or check, or a run from the Scripts tab) is saved "queued" and
starts by itself when that run ends. Checking that an item may take a job and
saving the job is one step, so simultaneous clicks start exactly one job.

A publish that started and then died without reporting a channel (a crash, a
stop, a worker restart) leaves that channel "unknown" -- "may already be
posted, check the channel before retrying" -- never "failed": the post may be
out there. Whatever the script did report is kept, so a publish script should
write its answer after every channel, not only at the end.

Script contract (environment of every run):
    CADDIE_APPROVAL_ACTION  prepare | revise | verify | publish
    CADDIE_APPROVAL_KIND    the kind
    CADDIE_APPROVAL_INPUT   the focus line (prepare) or the comment (revise)
    CADDIE_APPROVAL_OUT     where the script writes its JSON answer
    CADDIE_APPROVAL_ASSETS  an empty folder for new images (prepare, revise)
    CADDIE_APPROVAL_ID, CADDIE_APPROVAL_ITEM (a JSON snapshot), CADDIE_APPROVAL_DIR (revise, verify, publish)
    CADDIE_APPROVAL_CHANNELS (verify, publish), CADDIE_APPROVAL_ENV_FILE (publish)

prepare/revise write {"title", "variants": {lang: text}, "assets": [{"file", "label",
"width", "height"}], "notes", "meta"}; the item is created (or replaced) only
when the script exits 0 and the answer is valid, so a failure leaves no half
item. They may add "copy_text": {channel: text}, what the page's Copy text
gives for that channel instead of the variants joined (e.g. the text with the
links a hand-posted channel needs). It describes the variants it was made
from, so an edit that changes the text drops it (the page falls back to the
variants), and a revision replaces it. Any of them may add "checked_at" (ISO time the facts in the item were
last verified); the page shows its age. verify writes {"ok": true,
"checked_at"} and exits 0, or exits non-zero with its reason on a line that
starts "FAILED:" or "ERROR:". publish writes {"results": {channel: {"status":
"published" | "failed" | "dry_run" | "skipped", "link", "error", "detail"}}},
rewritten (atomically) as each channel finishes.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from . import board_store as _store
from . import project

APPROVALS_DIR: Path = project.DATA / "approvals"
VAR_DIR: Path = project.VAR_DIR / "approvals"

STATUSES = ("DRAFT", "APPROVED", "PUBLISHED", "FAILED", "REJECTED")
DELIVERY = ("published", "failed", "unknown", "dry_run", "skipped", "manual", "pending")
# A publish that died after it started: the channel may already carry the post.
UNKNOWN_ERROR = "may already be posted \u2014 check the channel before retrying"
RTL = {"ar", "fa", "he", "ur"}
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
MAX_TEXT = 8000
MAX_COPY_TEXT = 20000   # one channel's copy text: every variant plus whatever the project adds
MAX_TITLE = 200
MAX_ASSETS = 8
MAX_ASSET_BYTES = 15 * 1024 * 1024
MAX_INPUT = 2000
MAX_JOBS = 60

_ID = re.compile(r"^A-(\d{1,9})$")
_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,80}$")
_SLUG = re.compile(r"^[a-z0-9][a-z0-9_-]{0,40}$")
_FIELDS = ("id", "kind", "title", "status", "variants", "copy_text", "assets", "channels", "deliveries", "notes",
           "meta", "created_by", "created", "updated", "checked_at", "approved_at", "approved_by",
           "rejected_at", "published_at", "history")
_TIME = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$")
_RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")
_REASON = re.compile(r"^\s*(?:FAILED|ERROR|Error|error|fatal|Fatal)\b\s*:?\s*(.*)$")
_JOBS_LOCK = threading.RLock()
# Jobs this process started and has not finished. A job in here is never
# reconciled away: between its first save and its run being registered it has
# no run id yet, and a page poll in that window must not take it for an orphan.
_LIVE: set = set()
_FINISHING: set = set()   # jobs being turned into their effect right now (one finisher each)
# Admission: checking that an item may take a job and saving that job happen
# under this lock, so eight simultaneous Approve clicks start exactly one check;
# it also serialises starting a queued job. Lock order is always _ADMIT, then
# the item file lock -- never the other way round.
_ADMIT = threading.RLock()


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _lock(exclusive: bool = False):
    return _store._lock_for(str(APPROVALS_DIR), exclusive)


# --- configuration ------------------------------------------------------------

def config_path() -> Path:
    return APPROVALS_DIR / "config.json"


def configured() -> bool:
    return config_path().is_file()


def load_config() -> dict:
    """The project's kinds, validated. An absent file is an empty configuration."""
    path = config_path()
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError("approvals/config.json is not valid JSON: %s" % exc)
    kinds = raw.get("kinds") if isinstance(raw, dict) else None
    if not isinstance(kinds, dict):
        raise ValueError("approvals/config.json needs a kinds object")
    out = {}
    for kind, spec in kinds.items():
        if not _SLUG.match(str(kind)) or not isinstance(spec, dict):
            raise ValueError("approvals kind %r must be a lower-case id with a settings object" % kind)
        languages = spec.get("languages") or ["en"]
        if not isinstance(languages, list) or not all(isinstance(x, str) and _SLUG.match(x) for x in languages):
            raise ValueError("approvals kind %s: languages must be language codes" % kind)
        channels = []
        for channel in spec.get("channels") or []:
            if not isinstance(channel, dict) or not _SLUG.match(str(channel.get("id", ""))):
                raise ValueError("approvals kind %s: every channel needs an id" % kind)
            requires = channel.get("requires") or []
            if not isinstance(requires, list) or not all(isinstance(k, str) and _KEY.match(k) for k in requires):
                raise ValueError("approvals channel %s: requires must be a list of key names" % channel["id"])
            channels.append({"id": channel["id"], "label": str(channel.get("label") or channel["id"]),
                             "manual": bool(channel.get("manual")), "requires": requires})
        actions = {}
        for action in ("prepare", "revise", "verify", "publish"):
            value = spec.get(action)
            if value is None:
                continue
            if not isinstance(value, dict) or not isinstance(value.get("script"), str):
                raise ValueError("approvals kind %s: %s needs a script id" % (kind, action))
            actions[action] = {k: str(v) for k, v in value.items() if isinstance(v, (str, int, float))}
        dry_key = spec.get("dry_run_key")
        if dry_key is not None and not (isinstance(dry_key, str) and _KEY.match(dry_key)):
            raise ValueError("approvals kind %s: dry_run_key must be a key name" % kind)
        out[kind] = {"id": kind, "label": str(spec.get("label") or kind), "languages": languages,
                     "env_file": spec.get("env_file") if isinstance(spec.get("env_file"), str) else None,
                     "require_assets": bool(spec.get("require_assets")), "dry_run_key": dry_key,
                     "channels": channels, **actions}
    return out


def _kind(kind: str) -> dict:
    spec = load_config().get(kind)
    if not spec:
        raise ValueError("no approvals kind named %r in approvals/config.json" % kind)
    return spec


def env_file(spec: dict) -> Path | None:
    """The file whose keys say which channels are connected (override: CADDIE_APPROVALS_ENV_FILE)."""
    override = os.environ.get("CADDIE_APPROVALS_ENV_FILE")
    if override:
        return Path(override)
    if not spec.get("env_file"):
        return None
    path = (project.DATA / spec["env_file"]).resolve()
    if not path.is_relative_to(project.DATA.resolve()):
        raise ValueError("approvals env_file must stay inside .console/")
    return path


def _present_keys(path: Path | None) -> set:
    """Names of the keys that have a value. Values are read only to test emptiness and never kept."""
    if not path or not path.is_file():
        return set()
    keys = set()
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        if name.startswith("export "):
            name = name[len("export "):].strip()
        if _KEY.match(name) and value.strip().strip("'\""):
            keys.add(name)
    return keys


def dry_run(spec: dict) -> bool:
    """Whether publishing is a rehearsal: the kind's dry_run_key is set to 1/true/yes in its env file.

    That one value is read (it is a switch, not a secret); every other value only for emptiness.
    """
    key, path = spec.get("dry_run_key"), env_file(spec)
    if not key or not path or not path.is_file():
        return False
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        name, _, value = line.strip().partition("=")
        name = name.strip()
        if name.startswith("export "):
            name = name[len("export "):].strip()
        if name == key:
            return value.strip().strip("'\"").lower() in ("1", "true", "yes", "on")
    return False


def channel_state(spec: dict) -> list[dict]:
    keys = _present_keys(env_file(spec))
    out = []
    for channel in spec["channels"]:
        missing = [k for k in channel["requires"] if k not in keys]
        out.append({"id": channel["id"], "label": channel["label"], "manual": channel["manual"],
                    "connected": (not channel["manual"]) and not missing,
                    "missing": missing if not channel["manual"] else []})
    return out


def kinds_view() -> list[dict]:
    view = []
    for spec in load_config().values():
        view.append({"id": spec["id"], "label": spec["label"],
                     "languages": [{"code": code, "rtl": code in RTL} for code in spec["languages"]],
                     "prepare": spec.get("prepare"), "revise": spec.get("revise") or None,
                     "verify": spec.get("verify") or None, "publish": bool(spec.get("publish")),
                     "require_assets": spec["require_assets"], "dry_run": dry_run(spec),
                     "channels": channel_state(spec)})
    return view


# --- items --------------------------------------------------------------------

def _number(item_id) -> int | None:
    match = _ID.match(str(item_id or "").upper())
    return int(match.group(1)) if match else None


def _canonical(item_id) -> str:
    number = _number(item_id)
    if number is None:
        raise ValueError("no approval item named %r" % item_id)
    return "A-%04d" % number


def _path(item_id: str) -> Path:
    return APPROVALS_DIR / ("%s.json" % item_id)


def _shape(item: dict) -> dict:
    return {key: item.get(key) for key in _FIELDS}


def _read_all() -> list[dict]:
    out = []
    if APPROVALS_DIR.is_dir():
        for path in APPROVALS_DIR.glob("A-*.json"):
            item = _store._load(path)
            if item.get("id") == path.stem and _number(path.stem) is not None:
                out.append(_shape(item))
    out.sort(key=lambda i: _number(i["id"]))
    return out


def _sequence_file() -> Path:
    return VAR_DIR / "last-id"


def _next_id(existing: list[dict]) -> str:
    try:
        last = int(_sequence_file().read_text().strip() or 0)
    except (OSError, ValueError):
        last = 0
    number = max([_number(i["id"]) for i in existing] + [last]) + 1
    _sequence_file().parent.mkdir(parents=True, exist_ok=True)
    _sequence_file().write_text("%d\n" % number)
    return "A-%04d" % number


def _write(item: dict) -> dict:
    item = _shape(item)
    _store._atomic(_path(item["id"]), item)
    return item


def get(item_id) -> dict:
    item_id = _canonical(item_id)
    item = _store._load(_path(item_id))
    if item.get("id") != item_id:
        raise ValueError("no approval item named %s" % item_id)
    return _shape(item)


def list_items(status: str | None = None) -> list[dict]:
    items = _read_all()
    if status:
        items = [i for i in items if i["status"] == status.upper()]
    # Newest first: today's drafts lead the page.
    return sorted(items, key=lambda i: (i["status"] != "DRAFT", -(_number(i["id"]) or 0)))


def _text(value, name, limit, required=False) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ValueError("%s must be text" % name)
    value = value.replace("\r\n", "\n").strip()
    if required and not value:
        raise ValueError("%s is required" % name)
    if len(value) > limit:
        raise ValueError("%s exceeds %d characters" % (name, limit))
    return value


def _variants(spec: dict, value, partial=False) -> dict:
    if not isinstance(value, dict):
        raise ValueError("variants must be an object of language: text")
    out = {}
    for code, text in value.items():
        if code not in spec["languages"]:
            raise ValueError("%s is not one of this kind's languages (%s)" % (code, ", ".join(spec["languages"])))
        out[code] = _text(text, "the %s text" % code, MAX_TEXT, required=True)
    if not partial:
        missing = [code for code in spec["languages"] if code not in out]
        if missing:
            raise ValueError("missing text for " + ", ".join(missing))
    return out


def _copy_text(spec: dict, value) -> dict:
    """{channel id: text} for the page's Copy text; absent or empty is {} (the page joins the variants)."""
    if value in (None, {}):
        return {}
    if not isinstance(value, dict):
        raise ValueError("copy_text must be an object of channel: text")
    known = [c["id"] for c in spec["channels"]]
    out = {}
    for channel, text in value.items():
        if channel not in known:
            raise ValueError("copy_text names unknown channel %s" % channel)
        text = _text(text, "the %s copy text" % channel, MAX_COPY_TEXT)
        if text:
            out[channel] = text
    return out


def _channels(spec: dict, value) -> list[str]:
    known = [c["id"] for c in spec["channels"]]
    if value is None:
        return known
    if not isinstance(value, list) or not all(isinstance(c, str) for c in value):
        raise ValueError("channels must be a list of channel ids")
    unknown = [c for c in value if c not in known]
    if unknown:
        raise ValueError("unknown channel " + unknown[0])
    return [c for c in known if c in value]


def _event(item: dict, what: str, by: str, detail: str = "") -> None:
    item.setdefault("history", []).append({"at": _now(), "event": what, "by": by,
                                           **({"detail": detail[:500]} if detail else {})})


def _copy_assets(item_id: str, files: list[dict]) -> list[dict]:
    """Copy validated image files into assets/<id>/ and describe them."""
    if len(files) > MAX_ASSETS:
        raise ValueError("at most %d images per item" % MAX_ASSETS)
    target = APPROVALS_DIR / "assets" / item_id
    out, names = [], set()
    for entry in files:
        source = Path(entry["source"])
        name = re.sub(r"[^A-Za-z0-9._-]", "-", source.name)[:80]
        if name in names:
            raise ValueError("two images are both named %s" % name)
        names.add(name)
        target.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target / name)
        out.append({"file": "assets/%s/%s" % (item_id, name), "label": entry.get("label") or name,
                    "width": entry.get("width"), "height": entry.get("height")})
    return out


def _check_asset(path: Path, root: Path) -> Path:
    if path.is_symlink() or not path.is_file():
        raise ValueError("image %s is not a file" % path.name)
    resolved = path.resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ValueError("image %s is outside the allowed folder" % path.name)
    if resolved.suffix.lower() not in IMAGE_TYPES:
        raise ValueError("image %s must be png, jpg or webp" % path.name)
    if resolved.stat().st_size > MAX_ASSET_BYTES:
        raise ValueError("image %s is larger than 15 MB" % path.name)
    return resolved


def _asset_entries(value, root: Path) -> list[dict]:
    if value in (None, []):
        return []
    if not isinstance(value, list):
        raise ValueError("assets must be a list")
    entries = []
    for asset in value:
        if isinstance(asset, str):
            asset = {"file": asset}
        if not isinstance(asset, dict) or not isinstance(asset.get("file"), str):
            raise ValueError("every asset needs a file")
        candidate = Path(asset["file"])
        if not candidate.is_absolute():
            candidate = root / candidate
        entries.append({"source": str(_check_asset(candidate, root)),
                        "label": _text(asset.get("label"), "asset label", 80),
                        "width": asset.get("width") if isinstance(asset.get("width"), int) else None,
                        "height": asset.get("height") if isinstance(asset.get("height"), int) else None})
    return entries


def _checked_at(value) -> str | None:
    return value if isinstance(value, str) and _TIME.match(value) else None


def create(kind, variants, title="", assets=None, channels=None, notes="", meta=None,
           created_by="agent", asset_root: Path | None = None, checked_at=None, copy_text=None) -> dict:
    """A new DRAFT. Assets are files under `asset_root` (default: the project root)."""
    spec = _kind(kind)
    variants = _variants(spec, variants)
    copy_text = _copy_text(spec, copy_text)
    title = _text(title, "title", MAX_TITLE) or next(iter(variants.values())).split("\n", 1)[0][:80]
    entries = _asset_entries(assets, asset_root or project.ROOT)
    if meta is not None and not isinstance(meta, dict):
        raise ValueError("meta must be an object")
    if meta is not None and len(json.dumps(meta, ensure_ascii=False)) > 60000:
        raise ValueError("meta is larger than 60 KB")
    with _lock(exclusive=True):
        item_id = _next_id(_read_all())
        stamp = _now()
        item = {"id": item_id, "kind": kind, "title": title, "status": "DRAFT", "variants": variants,
                "copy_text": copy_text, "assets": _copy_assets(item_id, entries), "channels": _channels(spec, channels),
                "deliveries": {}, "notes": _text(notes, "notes", MAX_TEXT), "meta": meta or {},
                "created_by": _text(created_by, "created_by", 60) or "agent", "created": stamp,
                "updated": stamp, "checked_at": _checked_at(checked_at), "approved_at": None, "approved_by": None, "rejected_at": None,
                "published_at": None, "history": []}
        _event(item, "created", item["created_by"])
        return _write(item)


def _require_user(actor: str, what: str) -> None:
    if actor != "user":
        raise PermissionError("Only the person in the console may %s" % what)


def edit(item_id, actor, title=None, variants=None, channels=None) -> dict:
    """Change a DRAFT's text, title or channels. Anything past DRAFT is fixed."""
    _require_user(actor, "edit an approval")
    with _lock(exclusive=True):
        item = get(item_id)
        if item["status"] != "DRAFT":
            raise ValueError("%s is %s; only a DRAFT can be edited" % (item["id"], item["status"]))
        spec = _kind(item["kind"])
        if title is not None:
            item["title"] = _text(title, "title", MAX_TITLE, required=True)
        if variants is not None:
            changed = {**item["variants"], **_variants(spec, variants, partial=True)}
            if changed != item["variants"]:
                # Copy text was made from the old text: the page falls back to the edited variants.
                item["copy_text"] = {}
            item["variants"] = changed
        if channels is not None:
            item["channels"] = _channels(spec, channels)
        item["updated"] = _now()
        _event(item, "edited", actor)
        return _write(item)


def reject(item_id, actor, reason="") -> dict:
    _require_user(actor, "reject an approval")
    with _lock(exclusive=True):
        item = get(item_id)
        if item["status"] != "DRAFT":
            raise ValueError("%s is %s; only a DRAFT can be rejected" % (item["id"], item["status"]))
        item["status"] = "REJECTED"
        item["rejected_at"] = item["updated"] = _now()
        _event(item, "rejected", actor, _text(reason, "reason", 500))
        return _write(item)


def _final_status(item: dict, spec: dict) -> str:
    publishable = {c["id"] for c in spec["channels"] if not c["manual"]}
    states = [d.get("status") for c, d in (item.get("deliveries") or {}).items() if c in publishable]
    if "failed" in states or "unknown" in states:
        return "FAILED"
    if "published" in states:
        return "PUBLISHED"
    return "APPROVED"


def _approvable(item: dict, spec: dict, channels, exclude_job=None) -> list[str]:
    """The checks an Approve must pass, before its verify step and again after it."""
    if item["status"] != "DRAFT":
        raise ValueError("%s is %s; only a DRAFT can be approved" % (item["id"], item["status"]))
    chosen = _channels(spec, channels) if channels is not None else list(item["channels"])
    if not chosen:
        raise ValueError("choose at least one channel")
    if spec.get("require_assets") and not item.get("assets"):
        raise ValueError("%s has no image; ask for a change that adds one before approving" % item["id"])
    if _running_job(item["id"], exclude=exclude_job):
        raise ValueError("%s is being checked or changed right now; wait for it to finish" % item["id"])
    return chosen


def approve(item_id, actor, channels=None) -> dict:
    """DRAFT -> APPROVED, then publish to the connected channels among `channels`.

    With a verify script the item is checked first and stays a DRAFT until that passes.
    """
    _require_user(actor, "approve")
    with _ADMIT:   # check and start as one step: a second click sees this job and is refused
        with _lock(exclusive=True):
            item = get(item_id)
            spec = _kind(item["kind"])
            chosen = _approvable(item, spec, channels)
        if spec.get("verify"):
            _start_job("verify", spec, item_id=item["id"], text="approve", channels=chosen,
                       extra={"actor": actor, "fingerprint": _fingerprint(item)})
            return get(item["id"])
        return _approve_now(item["id"], actor, chosen)


def _fingerprint(item: dict) -> str:
    """What a check vouches for: the text, title, images and facts that would be published."""
    import hashlib
    body = json.dumps([item.get(k) for k in ("title", "variants", "assets", "meta")], sort_keys=True,
                      ensure_ascii=False)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def _approve_now(item_id, actor, chosen, checked_at=None, fingerprint=None, exclude_job=None) -> dict:
    with _lock(exclusive=True):
        item = get(item_id)
        spec = _kind(item["kind"])
        if fingerprint and _fingerprint(item) != fingerprint:
            raise ValueError("%s changed while it was being checked; nothing was published, approve it again"
                             % item["id"])
        chosen = _approvable(item, spec, chosen, exclude_job=exclude_job)
        item["channels"] = chosen
        state = {c["id"]: c for c in channel_state(spec)}
        stamp = _now()
        targets = []
        for channel in item["channels"]:
            info = state[channel]
            if info["manual"]:
                item["deliveries"][channel] = {"status": "manual", "at": stamp,
                                               "detail": "copy the text and download the image"}
            elif not info["connected"]:
                item["deliveries"][channel] = {"status": "skipped", "at": stamp, "error": "not connected",
                                               "detail": "missing " + ", ".join(info["missing"])}
            else:
                item["deliveries"][channel] = {"status": "pending", "at": stamp}
                targets.append(channel)
        if checked_at:
            item["checked_at"] = checked_at
        item["status"] = "APPROVED"
        item["approved_at"] = item["updated"] = stamp
        item["approved_by"] = actor
        _event(item, "approved", actor, "publishing to " + (", ".join(targets) or "no connected channel"))
        _write(item)
    if targets:
        if not spec.get("publish"):
            return _publish_failed(item["id"], targets, "this kind has no publish script")
        try:
            _start_job("publish", spec, item_id=item["id"], channels=targets)
        except Exception as exc:  # the click must leave a readable state, never a pending forever
            return _settle(item["id"], targets, str(exc))
    return get(item["id"])


def _retryable(item: dict, spec: dict, channel, exclude_job=None) -> dict:
    if item["status"] not in ("APPROVED", "FAILED", "PUBLISHED"):
        raise ValueError("%s is %s; approve it first" % (item["id"], item["status"]))
    info = next((c for c in channel_state(spec) if c["id"] == channel), None)
    if not info:
        raise ValueError("unknown channel %s" % channel)
    if info["manual"]:
        raise ValueError("%s is posted by hand: copy the text and download the image" % info["label"])
    if channel not in item["channels"]:
        # A retry repeats the person's Approve; it never widens it to a channel they did not pick.
        raise ValueError("%s was not selected when %s was approved" % (info["label"], item["id"]))
    current = (item["deliveries"].get(channel) or {}).get("status")
    if current == "published":
        raise ValueError("%s is already published on %s" % (item["id"], info["label"]))
    if current == "pending" or _running_job(item["id"], exclude=exclude_job):
        raise ValueError("%s is publishing or being checked right now" % item["id"])
    if not info["connected"]:
        raise ValueError("%s is not connected (missing %s)" % (info["label"], ", ".join(info["missing"])))
    return info


def retry_channel(item_id, actor, channel) -> dict:
    """Publish one channel of an approved item again (or for the first time)."""
    _require_user(actor, "retry a channel")
    with _ADMIT:
        with _lock(exclusive=True):
            item = get(item_id)
            spec = _kind(item["kind"])
            _retryable(item, spec, channel)
        if spec.get("verify"):
            _start_job("verify", spec, item_id=item["id"], text="retry", channels=[channel], extra={"actor": actor})
            return get(item["id"])
        return _retry_now(item["id"], actor, channel)


def _retry_now(item_id, actor, channel, checked_at=None, exclude_job=None) -> dict:
    with _lock(exclusive=True):
        item = get(item_id)
        spec = _kind(item["kind"])
        _retryable(item, spec, channel, exclude_job=exclude_job)
        item["deliveries"][channel] = {"status": "pending", "at": _now()}
        if checked_at:
            item["checked_at"] = checked_at
        item["updated"] = _now()
        _event(item, "retry", actor, channel)
        _write(item)
    try:
        _start_job("publish", spec, item_id=item["id"], channels=[channel])
    except Exception as exc:
        return _settle(item["id"], [channel], str(exc))
    return get(item["id"])


def _settle(item_id, channels, error) -> dict:
    """After a publish could not start: fail whichever of its channels are still pending."""
    item = get(item_id)
    pending = [c for c in channels if (item["deliveries"].get(c) or {}).get("status") == "pending"]
    return _publish_failed(item_id, pending, error) if pending else item


def _publish_failed(item_id, channels, error) -> dict:
    return apply_publish_results(item_id, {c: {"status": "failed", "error": error} for c in channels},
                                 channels)


def apply_publish_results(item_id, results, channels) -> dict:
    """Merge a publish run's per-channel results; only the channels that run was given."""
    with _lock(exclusive=True):
        item = get(item_id)
        if item["status"] not in ("APPROVED", "FAILED", "PUBLISHED"):
            raise ValueError("%s is %s; only an approved item is published" % (item["id"], item["status"]))
        spec = _kind(item["kind"])
        stamp = _now()
        results = results if isinstance(results, dict) else {}
        for channel in channels:
            result = results.get(channel)
            if not isinstance(result, dict):
                result = {"status": "failed", "error": "the publisher wrote no result for this channel"}
            status = result.get("status") if result.get("status") in DELIVERY else "failed"
            entry = {"status": status, "at": stamp}
            for key in ("link", "error", "detail"):
                if isinstance(result.get(key), str) and result[key]:
                    entry[key] = result[key][:1000]
            if status == "failed" and "error" not in entry:
                entry["error"] = "failed without a message"
            item["deliveries"][channel] = entry
        item["status"] = _final_status(item, spec)
        if item["status"] == "PUBLISHED" and not item.get("published_at"):
            item["published_at"] = stamp
        item["updated"] = stamp
        summary = ", ".join("%s %s" % (c, item["deliveries"][c]["status"]) for c in channels)
        _event(item, "publish", "script", summary)
        return _write(item)


def _apply_draft(item_id, spec, answer, staging: Path, actor, comment) -> dict:
    """Replace a DRAFT's text and images with a revise run's answer."""
    with _lock(exclusive=True):
        item = get(item_id)
        if item["status"] != "DRAFT":
            raise ValueError("%s is %s now; the revision was not applied" % (item["id"], item["status"]))
        variants = _variants(spec, answer.get("variants"))
        copy_text = _copy_text(spec, answer.get("copy_text"))
        entries = _asset_entries(answer.get("assets"), staging)
        if entries:
            old = APPROVALS_DIR / "assets" / item["id"]
            if old.is_dir():
                shutil.rmtree(old)
            item["assets"] = _copy_assets(item["id"], entries)
        item["variants"] = variants
        item["copy_text"] = copy_text   # replaced with the new text's, or dropped when the answer has none
        if answer.get("title"):
            item["title"] = _text(answer["title"], "title", MAX_TITLE)
        if "notes" in answer:
            item["notes"] = _text(answer.get("notes"), "notes", MAX_TEXT)
        if isinstance(answer.get("meta"), dict):
            item["meta"] = answer["meta"]
        item["checked_at"] = _checked_at(answer.get("checked_at"))
        item["updated"] = _now()
        _event(item, "revised", actor, comment)
        return _write(item)


# --- jobs: prepare / revise / publish runs ------------------------------------

def _jobs_file() -> Path:
    return VAR_DIR / "jobs.json"


def _read_jobs() -> list[dict]:
    data = _store._load(_jobs_file())
    jobs = data.get("jobs") if isinstance(data.get("jobs"), list) else []
    return [j for j in jobs if isinstance(j, dict)]


def _save_job(job: dict) -> dict:
    with _JOBS_LOCK:
        jobs = [j for j in _read_jobs() if j.get("id") != job["id"]] + [job]
        _store._atomic(_jobs_file(), {"jobs": jobs[-MAX_JOBS:]})
    return job


ACTIVE = ("running", "queued")


def _running_job(item_id, exclude=None) -> dict | None:
    """A job in flight for the item: running, or queued behind another item's run of the same script."""
    return next((j for j in _read_jobs() if j.get("item_id") == item_id and j.get("status") in ACTIVE
                 and j.get("id") != exclude), None)


def _pid_alive(pid) -> bool:
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _owner_alive(pid) -> bool:
    """Whether ANOTHER worker that started a job is still running. This process answers from _LIVE instead."""
    if pid == os.getpid():
        return False
    return _pid_alive(pid)


def _orphaned(job: dict) -> bool:
    """A running job nobody will ever finish: its worker is gone and so is its script.

    Anything still able to finish it keeps it running — this process's own
    start/finish (_LIVE), its run in this worker, another live worker, or the
    script process itself (which can outlive a restarted worker). A publish
    reconciled away while its script still runs could be retried and posted
    twice, so every one of those keeps it.
    """
    from . import runner
    with _JOBS_LOCK:
        if job.get("id") in _LIVE or job.get("id") in _FINISHING:
            return False
    with runner.RUNS_LOCK:
        if job.get("run_id") is not None and runner.RUNS.get(job.get("run_id")) is not None:
            return False
    return not _owner_alive(job.get("owner_pid")) and not _pid_alive(job.get("run_pid"))


def jobs(reconcile=True) -> list[dict]:
    """Recent jobs, newest first. A job nothing can finish any more (see _orphaned) is failed."""
    out = []
    for job in _read_jobs():
        if reconcile and job.get("status") in ACTIVE and _orphaned(job):
            why = ("Caddie restarted while this was running" if job.get("status") == "running"
                   else "Caddie restarted before this started; nothing was run")
            job = finish_job(job["id"], None, error=why) or job
        out.append(job)
    if reconcile and any(j.get("status") == "queued" for j in out):
        _pump()   # a queue held up by a run started elsewhere (the Scripts tab) moves on when it ends
        out = [next((k for k in _read_jobs() if k.get("id") == j.get("id")), j) for j in out]
    return sorted(out, key=lambda j: j.get("queued") or j.get("started") or "", reverse=True)


def _update_job(job_id, **fields) -> None:
    """Set fields on a stored job without overwriting what others wrote to it."""
    with _JOBS_LOCK:
        job = next((j for j in _read_jobs() if j.get("id") == job_id), None)
        if job is not None:
            job.update(fields)
            _save_job(job)


# Indirection so tests can replace the process start without touching runner.
def _start_run(script_id: str, env: dict):
    from . import policy
    from . import runner
    script = runner.find_script(script_id)
    if not script:
        raise ValueError("approvals: no registered script %s in scripts.json" % script_id)
    why = runner.blocked(script)
    if why:
        raise ValueError("%s cannot run here: %s" % (script_id, why))
    if runner.live_run_for(script_id):
        raise ValueError("%s is already running; wait for it to finish" % script.get("name", script_id))
    view = policy.describe(script, None)
    approval = None
    if view["requires_approval"]:
        # The person's Approve click (or retry) is the approval of this exact registered command.
        approval = policy.approve(script, None, view["digest"], "user")["approval"]
    policy.authorize(script, None, approval)
    run = runner.Run(script, env, [])
    with runner.RUNS_LOCK:
        runner.RUNS[run.id] = run
    run.start()
    return run


def _start_job(action, spec, item_id=None, text="", channels=None, extra=None) -> dict:
    """Save a job and start its run, or queue it while another run of the same script is going."""
    script_id = spec[action]["script"]
    job_id = "J-" + secrets.token_hex(5)
    folder = VAR_DIR / "jobs" / job_id
    (folder / "assets").mkdir(parents=True, exist_ok=True)
    env = {"CADDIE_APPROVAL_ACTION": action, "CADDIE_APPROVAL_KIND": spec["id"],
           "CADDIE_APPROVAL_INPUT": text, "CADDIE_APPROVAL_OUT": str(folder / "answer.json")}
    if action in ("prepare", "revise"):
        env["CADDIE_APPROVAL_ASSETS"] = str(folder / "assets")
    if item_id:
        get(item_id)   # it exists; its snapshot is written when the run starts
        env.update({"CADDIE_APPROVAL_ID": item_id, "CADDIE_APPROVAL_ITEM": str(folder / "item.json"),
                    "CADDIE_APPROVAL_DIR": str(APPROVALS_DIR)})
    if action in ("verify", "publish"):
        env["CADDIE_APPROVAL_CHANNELS"] = ",".join(channels or [])
    if action == "publish":
        target = env_file(spec)
        if target:
            env["CADDIE_APPROVAL_ENV_FILE"] = str(target)
    stamp = _now()
    job = {"id": job_id, "action": action, "kind": spec["id"], "item_id": item_id, "run_id": None,
           "status": "running", "error": None, "input": text, "channels": channels or [],
           "started": stamp, "queued": stamp, "finished": None, "owner_pid": os.getpid(),
           "script": script_id, "env": env, **(extra or {})}
    with _ADMIT:
        waiting = _script_busy(script_id)
        if waiting:
            job["status"] = "queued"
            job["error"] = None
        with _JOBS_LOCK:
            _LIVE.add(job_id)   # before the first save: from here until finish_job, never an orphan
            _save_job(job)
        if waiting:
            return job
        return _launch(job)


def _script_busy(script_id) -> bool:
    """Another run of this script is going (a job of this worker, or a run from the Scripts tab)."""
    from . import runner
    if runner.live_run_for(script_id):
        return True
    with _JOBS_LOCK:
        live = set(_LIVE)
    return any(j.get("script") == script_id and j.get("status") == "running" and j.get("id") in live
               for j in _read_jobs())


def _launch(job: dict) -> dict:
    """Start a saved job's run. The item snapshot is taken now, so a queued job sees the item as it is."""
    job_id = job["id"]
    folder = VAR_DIR / "jobs" / job_id
    try:
        if job.get("item_id"):
            (folder / "item.json").write_text(json.dumps(get(job["item_id"]), ensure_ascii=False, indent=2),
                                              encoding="utf-8")
        run = _start_run(job["script"], job["env"])
    except Exception as exc:
        finish_job(job_id, None, error=str(exc))
        shutil.rmtree(folder, ignore_errors=True)
        raise
    job.update(run_id=run.id, status="running")
    _update_job(job_id, run_id=run.id, status="running", started=_now())
    threading.Thread(target=_watch, args=(job_id, run), daemon=True).start()
    return job


def _pump() -> None:
    """Start the oldest queued job of every script that is free now."""
    with _ADMIT:
        with _JOBS_LOCK:
            live = set(_LIVE)
        queued = sorted((j for j in _read_jobs() if j.get("status") == "queued" and j.get("id") in live),
                        key=lambda j: j.get("queued") or "")
        started = set()
        for job in queued:
            if job.get("script") in started or _script_busy(job.get("script")):
                continue
            started.add(job.get("script"))
            try:
                _launch(job)
            except Exception:  # _launch already failed the job with its reason; the next one may still go
                started.discard(job.get("script"))


def _watch(job_id, run):
    recorded = False
    while not run.done:
        proc = getattr(run, "proc", None)
        if not recorded and proc is not None:
            # The script's own pid: if this worker restarts while it still runs, the job is not an orphan.
            _update_job(job_id, run_pid=proc.pid)
            recorded = True
        time.sleep(0.4)
    try:
        finish_job(job_id, run.exit_code if not run.stopped_by_user else None,
                   error="stopped" if run.stopped_by_user else None)
    except Exception:  # finish_job records its own failures; a watcher must not raise
        pass


def _read_answer(folder: Path) -> dict:
    try:
        answer = json.loads((folder / "answer.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError("the script wrote no answer")
    except ValueError as exc:
        raise ValueError("the script's answer is not valid JSON: %s" % exc)
    if not isinstance(answer, dict):
        raise ValueError("the script's answer must be a JSON object")
    return answer


def _log_file(run_id) -> Path | None:
    from . import runner
    if not run_id or not _RUN_ID.match(str(run_id)):
        return None
    root = Path(runner.RUNS_DIR).resolve()
    path = (root / str(run_id) / "output.log").resolve()
    return path if path.is_relative_to(root) and path.is_file() else None


def job_log(job_id) -> str:
    """A job's full run log, read from disk: available after the job ends and after a restart."""
    job = next((j for j in _read_jobs() if j.get("id") == job_id), None)
    if not job:
        raise ValueError("no approvals job named %s" % job_id)
    path = _log_file(job.get("run_id"))
    if not path:
        raise ValueError("job %s has no run log (it never started, or its log was cleaned up)" % job_id)
    return path.read_text(encoding="utf-8", errors="replace")


def reason_from_log(run_id) -> str | None:
    """The line a person needs from a failed run: its last FAILED:/ERROR: line and the
    indented lines under it, else the last line that is not the command echo."""
    path = _log_file(run_id)
    if not path:
        return None
    with open(path, "rb") as handle:
        handle.seek(max(0, path.stat().st_size - 65536))
        lines = handle.read().decode("utf-8", "replace").splitlines()
    lines = [line.rstrip() for line in lines]
    for index in range(len(lines) - 1, -1, -1):
        match = _REASON.match(lines[index])
        if match and match.group(1).strip():
            block = [match.group(1).strip()]
            for follow in lines[index + 1:]:
                if not follow.startswith((" ", "\t")) or not follow.strip():
                    break
                block.append(follow.strip())
            return "\n".join(block)[:1000]
    meaningful = [line.strip() for line in lines if line.strip() and not line.startswith("$ ")]
    return meaningful[-1][:1000] if meaningful else None


def _failure(job, exit_code, error):
    """Why a run failed, in the run's own words when it said any."""
    if error:
        return error
    reason = reason_from_log(job.get("run_id"))
    return reason or "the %s script exited %s" % (job["action"], exit_code)


def finish_job(job_id, exit_code, error=None) -> dict:
    """Turn a finished run into its effect: a new draft, a revised draft, a passed check, or delivery results."""
    with _JOBS_LOCK:
        job = next((j for j in _read_jobs() if j.get("id") == job_id), None)
        if not job or job.get("status") not in ACTIVE or job_id in _FINISHING:
            return job or {}
        _FINISHING.add(job_id)   # one finisher: the watcher and a reconcile can never both apply a result
    try:
        return _finish(job, exit_code, error)
    finally:
        with _JOBS_LOCK:
            _FINISHING.discard(job_id)
            _LIVE.discard(job_id)
        try:
            _pump()   # the next queued job of this script, if any
        except Exception:
            pass


def _finish(job, exit_code, error) -> dict:
    job_id = job["id"]
    folder = VAR_DIR / "jobs" / job_id
    outcome = {"status": "done", "error": None}
    try:
        spec = _kind(job["kind"])
        if job["action"] == "publish":
            results = {}
            try:
                results = _read_answer(folder).get("results") or {}
            except ValueError as exc:
                if error is None and exit_code == 0:
                    error = str(exc)
            results = {c: r for c, r in results.items() if isinstance(r, dict)} if isinstance(results, dict) else {}
            clean = exit_code == 0 and error is None
            reason = None if clean else _failure(job, exit_code, error)
            for channel in job["channels"]:
                if channel in results:
                    continue   # the script reported it (as it went, so this survives a crash): keep it
                if job.get("run_id") is None:
                    results[channel] = {"status": "failed", "error": reason or "the publish never started"}
                elif clean:
                    results[channel] = {"status": "failed", "error": "the publisher wrote no result for this channel"}
                else:
                    # It ran and died before saying: the post may be out there. Never call that "failed".
                    results[channel] = {"status": "unknown", "error": UNKNOWN_ERROR, "detail": reason}
            apply_publish_results(job["item_id"], results, job["channels"])
            bad = [c for c in job["channels"] if (results.get(c) or {}).get("status") in ("failed", "unknown")]
            if bad:
                outcome = {"status": "failed",
                           "error": reason or "; ".join("%s: %s" % (c, (results.get(c) or {}).get("error") or "failed")
                                                        for c in bad)[:1000]}
        elif job["action"] == "verify":
            try:
                if error or exit_code != 0:
                    raise ValueError(_failure(job, exit_code, error))
                answer = _read_answer(folder)
                if answer.get("ok") is not True:
                    raise ValueError(str(answer.get("error") or "the check did not pass"))
            except ValueError as exc:
                with _lock(exclusive=True):
                    item = get(job["item_id"])
                    _event(item, "check failed", "script", "%s blocked: %s" % (job.get("input"), exc))
                    _write(item)
                raise
            checked = _checked_at(answer.get("checked_at")) or _now()
            if job.get("input") == "retry":
                _retry_now(job["item_id"], job.get("actor") or "user", (job.get("channels") or [None])[0],
                           checked_at=checked, exclude_job=job_id)
            else:
                _approve_now(job["item_id"], job.get("actor") or "user", job.get("channels") or [],
                             checked_at=checked, fingerprint=job.get("fingerprint"), exclude_job=job_id)
        else:
            if error or exit_code != 0:
                raise ValueError(_failure(job, exit_code, error))
            answer = _read_answer(folder)
            if job["action"] == "prepare":
                item = create(job["kind"], answer.get("variants"), title=answer.get("title") or "",
                              assets=answer.get("assets"), notes=answer.get("notes") or "",
                              meta=answer.get("meta") if isinstance(answer.get("meta"), dict) else None,
                              created_by="assistant", asset_root=folder / "assets",
                              checked_at=answer.get("checked_at"), copy_text=answer.get("copy_text"))
                if job.get("input"):
                    with _lock(exclusive=True):
                        item = get(item["id"])
                        _event(item, "prepared", "assistant", "focus: " + job["input"])
                        _write(item)
                outcome["item_id"] = item["id"]
            else:
                _apply_draft(job["item_id"], spec, answer, folder / "assets", "assistant", job.get("input", ""))
    except Exception as exc:
        outcome = {"status": "failed", "error": str(exc)[:1000]}
    with _JOBS_LOCK:
        stored = next((j for j in _read_jobs() if j.get("id") == job_id), job)
        stored.update(outcome, finished=_now())
        _save_job(stored)
    shutil.rmtree(folder, ignore_errors=True)
    return stored


def prepare(kind, actor, focus="") -> dict:
    _require_user(actor, "ask for a new draft")
    spec = _kind(kind)
    if not spec.get("prepare"):
        raise ValueError("%s has no prepare script" % spec["label"])
    focus = _text(focus, "focus", MAX_INPUT)
    with _ADMIT:
        if any(j.get("status") in ("running", "queued") and j.get("action") == "prepare" and j.get("kind") == kind
               for j in jobs()):
            raise ValueError("a draft is already being prepared")
        return _start_job("prepare", spec, text=focus)


def revise(item_id, actor, comment) -> dict:
    _require_user(actor, "ask for a change")
    item = get(item_id)
    if item["status"] != "DRAFT":
        raise ValueError("%s is %s; only a DRAFT can be revised" % (item["id"], item["status"]))
    spec = _kind(item["kind"])
    if not spec.get("revise"):
        raise ValueError("%s has no revise script" % spec["label"])
    comment = _text(comment, "comment", MAX_INPUT, required=True)
    with _ADMIT:
        if _running_job(item["id"]):
            raise ValueError("%s already has a change in progress" % item["id"])
        return _start_job("revise", spec, item_id=item["id"], text=comment)


def state() -> dict:
    """Everything the page needs in one call."""
    try:
        kinds = kinds_view()
        problem = None
    except ValueError as exc:
        kinds, problem = [], str(exc)
    recent = jobs()   # first: a reconcile changes items, and the items below must already show it
    items = list_items()
    present = {item["id"] for item in items}
    # A finished job about an item that no longer exists has nothing to point at: no banner for it.
    recent = [j for j in recent if not j.get("item_id") or j["item_id"] in present or j.get("status") in ACTIVE]
    return {"configured": configured(), "config_error": problem, "kinds": kinds,
            "items": items, "jobs": recent[:20]}


def asset_path(item_id, name) -> Path:
    item_id = _canonical(item_id)
    name = os.path.basename(name)
    path = APPROVALS_DIR / "assets" / item_id / name
    if path.suffix.lower() not in IMAGE_TYPES or path.is_symlink() or not path.is_file():
        raise ValueError("no image %s on %s" % (name, item_id))
    return path


# --- command line: ./console approvals ...  -------------------------------------

def _cli(argv) -> int:
    import argparse
    import sys
    import urllib.error
    from . import cli_client
    parser = argparse.ArgumentParser(prog="console approvals")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("list")
    show = sub.add_parser("show"); show.add_argument("id")
    prep = sub.add_parser("prepare"); prep.add_argument("kind"); prep.add_argument("focus", nargs="?", default="")
    rev = sub.add_parser("revise"); rev.add_argument("id"); rev.add_argument("comment")
    app = sub.add_parser("approve"); app.add_argument("id"); app.add_argument("--channel", action="append")
    rej = sub.add_parser("reject"); rej.add_argument("id"); rej.add_argument("reason", nargs="?", default="")
    ret = sub.add_parser("retry"); ret.add_argument("id"); ret.add_argument("channel")
    args = parser.parse_args(argv)
    try:
        if args.command in (None, "list"):
            data = cli_client.request("/api/approvals")
            for item in data["items"]:
                print("%-7s %-10s %-12s %s" % (item["id"], item["status"], item["kind"], item["title"][:70]))
            for job in data["jobs"][:5]:
                print("  job %s %s %s %s" % (job["id"], job["action"], job["status"], job.get("error") or ""))
            return 0
        if args.command == "show":
            print(json.dumps(cli_client.request("/api/approvals/" + args.id), ensure_ascii=False, indent=2))
            return 0
        if args.command in ("approve", "retry"):
            # Publishing is the person's decision, made where they can see the item:
            # a script or an assistant running this command has no terminal to answer.
            item = cli_client.request("/api/approvals/" + args.id)
            for code, text in item["variants"].items():
                print("--- %s ---\n%s\n" % (code, text))
            if not sys.stdin.isatty():
                raise ValueError("Approving needs a person: run this in a terminal, or use the Approvals page.")
            if input("Publish %s%s? [y/N] " % (args.id, " to " + args.channel if args.command == "retry" else "")
                     ).strip().lower() != "y":
                return 1
            if args.command == "approve":
                body = {"channels": args.channel} if args.channel else {}
                result = cli_client.request("/api/approvals/%s/approve" % args.id, body)
            else:
                result = cli_client.request("/api/approvals/%s/retry" % args.id, {"channel": args.channel})
        elif args.command in ("prepare", "revise"):
            # These spend money on the drafting model: a person asks, from a terminal or the page.
            if not sys.stdin.isatty():
                raise ValueError("Asking for a draft needs a person: run this in a terminal, or use the "
                                 "Approvals page.")
            if args.command == "prepare":
                result = cli_client.request("/api/approvals/prepare", {"kind": args.kind, "focus": args.focus})
            else:
                result = cli_client.request("/api/approvals/%s/revise" % args.id, {"comment": args.comment})
        else:
            result = cli_client.request("/api/approvals/%s/reject" % args.id, {"reason": args.reason})
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except urllib.error.HTTPError as exc:
        try:
            message = json.load(exc).get("error", str(exc))
        except ValueError:
            message = str(exc)
        print(message, file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    import sys
    sys.exit(_cli(sys.argv[1:]))
