"""Automatic scripts: a script in the registry that runs on a clock.

A script is manual unless its registry entry says otherwise:

    {"id": "nightly", "cmd": "...", "mode": "automatic", "enabled": true,
     "schedule": {"at": ["13:00", "21:00"], "days": ["mon", "tue"], "tz": "Africa/Cairo"}}
    {"id": "poll", "cmd": "...", "mode": "automatic",
     "schedule": {"every": "30m"}}

`days` is optional (every day), `tz` is optional (the Mac's own time), and
`enabled` is optional (true): false is a paused schedule. A long-running
service cannot be automatic. A bad entry is reported on the script, never
raised out of a registry read, and the scheduler leaves it alone.

The definition lives in scripts.json, where a person edits it; what the
scheduler decided lives in `.console/var/schedule.json` (gitignored): per script
the time up to which its slots were handled and the last decisions.

Rules, the point of the module:
  - one run per script at a time: a slot that comes due while the script is
    still running is recorded "skipped", not queued;
  - a slot that passed while the console was not running (or asleep) is
    recorded "missed" and never back-filled; only the newest slot of a gap can
    run, and only while it is fresh;
  - a paused schedule records nothing and catches nothing up when resumed;
  - a script that asks for confirmation when run by hand still runs on its
    schedule (switching the schedule on is the consent), and its run says so.

Stdlib only.
"""
from __future__ import annotations

import datetime as _dt
import json
import re
import threading
import time
from pathlib import Path

from ..projects import bootstrap
from ..core import project
from ..run import runner

TICK_SECONDS = 20
# A due slot runs only while it is this fresh; older ones were slept through.
LATE_SECONDS = 300
HISTORY_LIMIT = 50
MIN_EVERY = 5 * 60
MAX_EVERY = 24 * 3600
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
DAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
FULL_DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
SCHEDULE_KEYS = {"at", "every", "days", "tz"}
_TIME = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
_EVERY = re.compile(r"^(\d{1,4})\s*(m|min|mins|minutes?|h|hr|hrs|hours?)$")

STATE_LOCK = threading.RLock()
# When this process's scheduler first ticked: a slot before it passed while no
# scheduler was running.
_STARTED_AT = None
_THREAD = None


class ScheduleError(ValueError):
    pass


# --- the definition ---------------------------------------------------------

def _zone(name):
    """A tzinfo for `name`, or None for the Mac's own time."""
    if name in (None, "", "local"):
        return None
    if not isinstance(name, str):
        raise ScheduleError("tz must be a time zone name such as Africa/Cairo")
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:
        raise ScheduleError("Unknown time zone %r; use a name such as Africa/Cairo or UTC" % name)


def _every_seconds(value):
    match = _EVERY.match(str(value).strip().lower()) if isinstance(value, str) else None
    if not match:
        raise ScheduleError('every must look like "30m" or "2h"')
    amount = int(match.group(1)) * (3600 if match.group(2).startswith("h") else 60)
    if amount < MIN_EVERY or amount > MAX_EVERY:
        raise ScheduleError("every must be between 5m and 24h")
    return amount


def normalise(schedule):
    """The schedule as {"at": [...]} or {"every": "30m", "seconds": n}, plus days and tz.

    Raises ScheduleError with a sentence a person can act on.
    """
    if not isinstance(schedule, dict):
        raise ScheduleError('An automatic script needs a "schedule": {"at": ["13:00"]} or {"every": "30m"}')
    unknown = sorted(k for k in schedule if k not in SCHEDULE_KEYS and not str(k).startswith("//"))
    if unknown:
        raise ScheduleError("Unknown schedule field %s; use at, every, days and tz" % ", ".join(unknown))
    has_at, has_every = "at" in schedule, "every" in schedule
    if has_at == has_every:
        raise ScheduleError('A schedule needs exactly one of "at" (times of day) or "every" (an interval)')
    out = {}
    if has_at:
        times = schedule["at"]
        if isinstance(times, str):
            times = [times]
        if not isinstance(times, list) or not times or len(times) > 48:
            raise ScheduleError('"at" must list between 1 and 48 times such as "13:00"')
        clean = set()
        for value in times:
            match = _TIME.match(value.strip()) if isinstance(value, str) else None
            if not match:
                raise ScheduleError('%r is not a time of day; write it as "13:00"' % (value,))
            clean.add("%02d:%s" % (int(match.group(1)), match.group(2)))
        out["at"] = sorted(clean)
    else:
        out["seconds"] = _every_seconds(schedule["every"])
        out["every"] = _short_interval(out["seconds"])
    days = schedule.get("days")
    if days is None:
        out["days"] = list(DAYS)
    else:
        if isinstance(days, str):
            days = [days]
        if not isinstance(days, list) or not days:
            raise ScheduleError('"days" must list days such as ["mon", "fri"]')
        picked = set()
        for value in days:
            key = str(value).strip().lower()[:3] if isinstance(value, str) else ""
            if key not in DAYS:
                raise ScheduleError("%r is not a day; use mon, tue, wed, thu, fri, sat or sun" % (value,))
            picked.add(key)
        out["days"] = [d for d in DAYS if d in picked]
    tz = schedule.get("tz") or "local"
    _zone(tz)
    out["tz"] = tz
    return out


def _short_interval(seconds):
    return "%dh" % (seconds // 3600) if seconds % 3600 == 0 else "%dm" % (seconds // 60)


def parse(script):
    """What a registry entry says about its own clock. Never raises.

    {"mode", "enabled", "schedule" (normalised or None), "error"}
    """
    mode = script.get("mode") or "manual"
    info = {"mode": mode, "enabled": True, "schedule": None, "error": ""}
    if mode not in ("manual", "automatic"):
        info.update(mode="manual", error='mode must be "manual" or "automatic"')
        return info
    if mode == "manual":
        info["enabled"] = False
        return info
    enabled = script.get("enabled", True)
    if not isinstance(enabled, bool):
        info["error"] = '"enabled" must be true or false'
        enabled = False
    info["enabled"] = enabled
    if script.get("service"):
        info["error"] = "A service runs until it is stopped, so it cannot be automatic"
        return info
    try:
        info["schedule"] = normalise(script.get("schedule"))
    except ScheduleError as error:
        info["error"] = str(error)
    return info


# --- reading it out ----------------------------------------------------------

def _join(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _days_words(days):
    if list(days) == list(DAYS):
        return "every day"
    if list(days) == list(DAYS[:5]):
        return "weekdays"
    if list(days) == ["sat", "sun"]:
        return "weekends"
    return _join(DAY_NAMES[DAYS.index(d)] for d in days)


def _zone_words(tz):
    if tz in ("local", "", None):
        return ""
    return tz.rsplit("/", 1)[-1].replace("_", " ")


def describe(schedule):
    """"13:00 and 21:00 Cairo, every day" — the schedule in words."""
    if not schedule:
        return ""
    zone = _zone_words(schedule.get("tz"))
    days = _days_words(schedule["days"])
    if "at" in schedule:
        head = _join(schedule["at"]) + (" " + zone if zone else "")
        return head + ", " + days
    seconds = schedule["seconds"]
    if seconds % 3600 == 0:
        amount = seconds // 3600
        head = "every hour" if amount == 1 else "every %d hours" % amount
    else:
        amount = seconds // 60
        head = "every %d minutes" % amount
    if zone:
        head += " (%s time)" % zone
    return head if days == "every day" else head + ", " + days


def to_text(script):
    """The one-line form the page's Edit dialog shows and parse_text reads back."""
    info = parse(script)
    if info["mode"] != "automatic" or not info["schedule"]:
        raw = script.get("schedule") if info["mode"] == "automatic" else None
        if isinstance(raw, dict):
            bits = [", ".join(raw["at"]) if isinstance(raw.get("at"), list) else
                    ("every " + str(raw["every"]) if raw.get("every") else "")]
            if isinstance(raw.get("tz"), str):
                bits.append(raw["tz"])
            return " ".join(b for b in bits if b)
        return ""
    sched = info["schedule"]
    bits = [", ".join(sched["at"]) if "at" in sched else "every " + sched["every"]]
    if sched["days"] != list(DAYS):
        words = _days_words(sched["days"])
        bits.append(words if words in ("weekdays", "weekends") else ", ".join(sched["days"]))
    if sched["tz"] != "local":
        bits.append(sched["tz"])
    return " ".join(bits)


def parse_text(text):
    """Read the Edit dialog's line: "13:00, 21:00 weekdays Africa/Cairo", "every 30m", "manual".

    Returns {"mode": "manual"} or {"mode": "automatic", "schedule": {...}}
    with the schedule in registry form. Raises ScheduleError.
    """
    if not isinstance(text, str) or not text.strip():
        raise ScheduleError('Write the times, such as "13:00, 21:00", or "every 30m", or "manual"')
    if len(text) > 300:
        raise ScheduleError("That schedule is too long")
    raw = text.strip()
    if raw.lower() in ("manual", "manually", "off"):
        return {"mode": "manual"}
    tokens = [t for t in re.split(r"[\s,;·]+|\band\b", raw) if t]
    times, days, zone, every = [], [], None, None
    index = 0
    while index < len(tokens):
        token = tokens[index]
        low = token.lower()
        if low == "every":
            if index + 1 >= len(tokens):
                raise ScheduleError('Say how often after "every", such as "every 30m"')
            following = tokens[index + 1].lower()
            if index + 2 < len(tokens) and re.fullmatch(r"\d+", following):
                following += tokens[index + 2].lower()
                index += 1
            if following in ("day", "daily"):
                days = list(DAYS)
            else:
                every = following
            index += 2
            continue
        if _TIME.match(token):
            times.append(token)
        elif low in ("daily", "day", "days"):
            days.extend(DAYS)
        elif low in ("weekdays", "weekday"):
            days.extend(DAYS[:5])
        elif low in ("weekends", "weekend"):
            days.extend(("sat", "sun"))
        elif re.fullmatch(r"[a-z]{3,9}-[a-z]{3,9}", low) and low[:3] in DAYS and low.split("-")[1][:3] in DAYS:
            first, last = DAYS.index(low[:3]), DAYS.index(low.split("-")[1][:3])
            span = range(first, last + 1) if first <= last else list(range(first, 7)) + list(range(0, last + 1))
            days.extend(DAYS[i] for i in span)
        elif low in DAYS or any(name.startswith(low) and len(low) >= 3 for name in FULL_DAYS):
            days.append(low[:3])
        elif "/" in token or low in ("utc", "local", "gmt"):
            if zone is not None:
                raise ScheduleError("Give one time zone")
            zone = "UTC" if low in ("utc", "gmt") else ("local" if low == "local" else token)
        elif re.fullmatch(r"\d+\s*[a-z]+", low) and every is None and not times:
            every = low
        else:
            raise ScheduleError("%r is not a time, a day, an interval or a time zone" % token)
        index += 1
    if times and every:
        raise ScheduleError("Use times of day or an interval, not both")
    if not times and not every:
        raise ScheduleError('Say when: times such as "13:00", or an interval such as "every 30m"')
    schedule = {"at": times} if times else {"every": every}
    if days and set(days) != set(DAYS):
        schedule["days"] = [d for d in DAYS if d in set(days)]
    if zone and zone != "local":
        schedule["tz"] = zone
    clean = normalise(schedule)
    out = {"at": clean["at"]} if "at" in clean else {"every": clean["every"]}
    if clean["days"] != list(DAYS):
        out["days"] = clean["days"]
    if clean["tz"] != "local":
        out["tz"] = clean["tz"]
    return {"mode": "automatic", "schedule": out}


# --- the clock ----------------------------------------------------------------

def _day_start(day, tz):
    """The timestamp of midnight starting `day` (a date) in tz (None = local)."""
    if tz is None:
        return time.mktime((day.year, day.month, day.day, 0, 0, 0, 0, 0, -1))
    return _dt.datetime(day.year, day.month, day.day, tzinfo=tz).timestamp()


def _at(day, hhmm, tz):
    hour, minute = (int(part) for part in hhmm.split(":"))
    if tz is None:
        return time.mktime((day.year, day.month, day.day, hour, minute, 0, 0, 0, -1))
    return _dt.datetime(day.year, day.month, day.day, hour, minute, tzinfo=tz).timestamp()


def _date(ts, tz):
    if tz is None:
        return _dt.datetime.fromtimestamp(ts).date()
    return _dt.datetime.fromtimestamp(ts, tz).date()


def slots(schedule, after, upto):
    """Every slot in (after, upto], oldest first. Looks back at most 400 days."""
    if upto <= after:
        return []
    after = max(after, upto - 400 * 86400)
    tz = _zone(schedule.get("tz"))
    day = _date(after, tz) - _dt.timedelta(days=1)
    last = _date(upto, tz) + _dt.timedelta(days=1)
    found = []
    while day <= last:
        if DAYS[day.weekday()] in schedule["days"]:
            if "at" in schedule:
                candidates = [_at(day, hhmm, tz) for hhmm in schedule["at"]]
            else:
                start = _day_start(day, tz)
                end = _day_start(day + _dt.timedelta(days=1), tz)
                candidates = [start + k * schedule["seconds"]
                              for k in range(int((end - start) // schedule["seconds"]) + 1)
                              if start + k * schedule["seconds"] < end]
            found.extend(ts for ts in candidates if after < ts <= upto)
        day += _dt.timedelta(days=1)
    return sorted(set(found))


def next_slot(schedule, after):
    """The first slot strictly after `after`, or None."""
    found = slots(schedule, after, after + 8 * 86400)
    return found[0] if found else None


def slot_words(ts, schedule):
    """"13:00" (in the schedule's zone) — how a slot is named in a log line."""
    tz = _zone(schedule.get("tz")) if schedule else None
    moment = _dt.datetime.fromtimestamp(ts, tz) if tz else _dt.datetime.fromtimestamp(ts)
    return moment.strftime("%Y-%m-%d %H:%M") + ((" " + schedule["tz"]) if tz else "")


# --- state ----------------------------------------------------------------------

def _state_path():
    return Path(project.DATA) / "var" / "schedule.json"


def _load():
    try:
        value = json.loads(_state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"scripts": {}}
    if not isinstance(value, dict) or not isinstance(value.get("scripts"), dict):
        return {"scripts": {}}
    return value


def _save(value):
    bootstrap.write_json(_state_path(), value)


def _record(rec, entry):
    history = rec.setdefault("history", [])
    history.append(entry)
    del history[:-HISTORY_LIMIT]


def _run_meta(run_id):
    if not run_id:
        return None
    with runner.RUNS_LOCK:
        run = runner.RUNS.get(run_id)
    if run:
        return run.meta()
    path = Path(runner.RUNS_DIR) / run_id / "meta.json"
    try:
        if "/" in run_id or ".." in run_id:
            return None
        value = json.loads(path.read_text(encoding="utf-8"))
        if value.get("status") in ("running", "starting"):
            value["status"] = "disconnected"
        return value
    except (OSError, ValueError):
        return None


# --- the scheduler ---------------------------------------------------------------

def tick(now=None, started_at=None):
    """Handle every slot that came due since the last tick. Returns the decisions made."""
    global _STARTED_AT
    now = time.time() if now is None else now
    if started_at is None:
        if _STARTED_AT is None:
            _STARTED_AT = now
        started_at = _STARTED_AT
    try:
        scripts = runner.load_scripts()
    except (OSError, ValueError):
        return []
    decisions = []
    with STATE_LOCK:
        state = _load()
        records = state["scripts"]
        for script in scripts:
            info = parse(script)
            sid = script["id"]
            if info["mode"] != "automatic":
                continue
            rec = records.setdefault(sid, {})
            checked = rec.get("checked")
            rec["checked"] = now
            if info["error"] or not info["enabled"] or checked is None:
                # New, paused or broken: nothing is owed for the time until now.
                continue
            due = slots(info["schedule"], checked, now)
            if not due:
                continue
            fresh = [ts for ts in due if ts >= started_at and now - ts <= LATE_SECONDS]
            runnable = fresh[-1] if fresh else None
            missed = [ts for ts in due if ts != runnable]
            if missed:
                note = ("the console was not running" if missed[-1] < started_at else
                        "the console was asleep or busy" if runnable is None else
                        "a newer slot came due before it ran")
                entry = {"outcome": "missed", "slot": missed[-1], "at": now,
                         "count": len(missed), "note": note}
                if len(missed) > 1:
                    entry["first_slot"] = missed[0]
                _record(rec, entry)
                decisions.append(dict(entry, script=sid))
            if runnable is None:
                continue
            entry = _fire(script, info, runnable, now)
            _record(rec, entry)
            decisions.append(dict(entry, script=sid))
        _save(state)
    return decisions


def _fire(script, info, slot, now):
    sid = script["id"]
    entry = {"slot": slot, "at": now}
    with runner.START_LOCK:
        live = runner.live_run_for(sid)
        if live:
            return dict(entry, outcome="skipped", run_id=live.id, note="still running")
        try:
            run, note = runner.start_script(sid, trigger="schedule",
                                            schedule_slot=slot_words(slot, info["schedule"]))
        except Exception as error:  # a broken cwd, a refused policy: recorded, never raised
            return dict(entry, outcome="error", note=str(error)[:300])
    if not run:
        return dict(entry, outcome="error", note=str(note)[:300])
    if note == "already running":
        return dict(entry, outcome="skipped", run_id=run.id, note="still running")
    return dict(entry, outcome="ran", run_id=run.id)


def _loop():
    while True:
        try:
            tick()
        except Exception as error:  # the clock must outlive one bad tick
            try:
                print("schedule: tick failed: %s" % error, flush=True)
            except Exception:
                pass
        time.sleep(TICK_SECONDS)


def start():
    """Start this console process's scheduler thread, once."""
    global _THREAD
    if _THREAD is None:
        _THREAD = threading.Thread(target=_loop, name="caddie-schedule", daemon=True)
        _THREAD.start()
    return _THREAD


# --- what the page and the tools read ------------------------------------------

def annotate(entry, script, records=None, now=None):
    """Add the schedule fields to one /api/scripts/state entry."""
    now = time.time() if now is None else now
    info = parse(script)
    entry["mode"] = info["mode"]
    entry["schedule_error"] = info["error"]
    entry["schedule_text"] = to_text(script)
    entry["enabled"] = info["enabled"] if info["mode"] == "automatic" else False
    entry["schedule"] = None
    entry["schedule_words"] = ""
    entry["next_run"] = None
    entry["last_scheduled"] = None
    entry["schedule_history"] = []
    if info["schedule"]:
        sched = info["schedule"]
        entry["schedule"] = {k: v for k, v in sched.items() if k != "seconds"}
        entry["schedule_words"] = describe(sched)
        if info["enabled"] and not info["error"]:
            entry["next_run"] = next_slot(sched, now)
    rec = (records if records is not None else _load()["scripts"]).get(script["id"]) or {}
    history = []
    for item in reversed(rec.get("history") or []):
        item = dict(item)
        run = _run_meta(item.get("run_id")) if item.get("outcome") in ("ran", "skipped") else None
        if run:
            item["run_status"] = run.get("status")
            item["exit_code"] = run.get("exit_code")
            item["log"] = run.get("log")
        history.append(item)
        if len(history) >= 10:
            break
    entry["schedule_history"] = history
    entry["last_scheduled"] = history[0] if history else None
    return entry


def records():
    with STATE_LOCK:
        return _load()["scripts"]


# --- changing it ------------------------------------------------------------------

def _write_registry(script_id, change):
    """Apply `change(entry)` to one script in scripts.json, atomically, under the registry lock."""
    from ..ai import suggestions
    path = suggestions._registry_path()
    with suggestions.REGISTRY_LOCK:
        raw = json.loads(path.read_text(encoding="utf-8"))
        items = raw if isinstance(raw, list) else raw.get("scripts")
        if not isinstance(items, list):
            raise ValueError("scripts.json must contain a scripts list")
        target = next((s for s in items if isinstance(s, dict) and s.get("id") == script_id), None)
        if target is None:
            raise ValueError("unknown script: %s" % script_id)
        change(target)
        bootstrap.write_json(path, raw)
        return dict(target)


def set_enabled(script_id, enabled, actor="user"):
    """Pause or resume. An assistant may pause anything, but resume only what needs no approval."""
    script = runner.find_script(script_id)
    if not script:
        raise ValueError("unknown script: %s" % script_id)
    info = parse(script)
    if info["mode"] != "automatic":
        raise ValueError("%s is a manual script; it has no schedule to %s" % (
            script_id, "resume" if enabled else "pause"))
    if enabled:
        if info["error"]:
            raise ValueError("Fix the schedule first: " + info["error"])
        if actor != "user":
            from ..core import policy
            if policy.describe(script)["requires_approval"]:
                raise ValueError("Resuming %s lets it run without a confirmation each time; "
                                 "only the person can resume it, on the Scripts page." % script_id)

    def change(entry):
        entry["enabled"] = bool(enabled)
    with STATE_LOCK:
        updated = _write_registry(script_id, change)
        state = _load()
        # Resuming owes nothing for the paused time.
        state["scripts"].setdefault(script_id, {})["checked"] = time.time()
        _save(state)
    return updated


def edit(script_id, text, actor="user"):
    """Change a script's mode and schedule from the Edit dialog's line. Person only."""
    if actor != "user":
        raise ValueError("Only the person can change a schedule, on the Scripts page")
    script = runner.find_script(script_id)
    if not script:
        raise ValueError("unknown script: %s" % script_id)
    wanted = parse_text(text)
    if wanted["mode"] == "automatic" and script.get("service"):
        raise ScheduleError("A service runs until it is stopped, so it cannot be automatic")
    was_automatic = parse(script)["mode"] == "automatic"

    def change(entry):
        if wanted["mode"] == "manual":
            entry.pop("mode", None)
            entry.pop("schedule", None)
            entry.pop("enabled", None)
            return
        entry["mode"] = "automatic"
        entry["schedule"] = wanted["schedule"]
        if not was_automatic:
            # A script that becomes automatic starts paused: Resume is the consent.
            entry["enabled"] = False
    with STATE_LOCK:
        updated = _write_registry(script_id, change)
        state = _load()
        state["scripts"].setdefault(script_id, {})["checked"] = time.time()
        _save(state)
    return updated
