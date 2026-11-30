"""Where run results live, and what every run together says about a case.

One JSON file per run, under the project's `.console/qa/runs/`. That is
the whole storage layer, and it is deliberate: a verdict is evidence about a
commit, so it belongs beside the commit and travels in the same diff as the case
it judges. Nothing here needs a database or a login.

`history()` is the other half: a run answers "what did this round prove", the
history answers "has this case ever been executed, when, and did it pass then".
Those are different questions and a board that only shows the current run cannot
answer the second one.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from ..core import project
from .cases import STATUSES

RUNS = project.QA_RUNS
SLUG = re.compile(r"[^a-z0-9-]+")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def slug(text: str) -> str:
    value = SLUG.sub("-", text.strip().lower()).strip("-")
    return value or "run"


def path_for(run_id: str) -> Path:
    return RUNS / f"{slug(run_id)}.json"


def list_runs() -> list[dict]:
    RUNS.mkdir(parents=True, exist_ok=True)
    out = []
    for path in sorted(RUNS.glob("*.json"), reverse=True):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        results = data.get("results", {})
        stamps = [r.get("at", "") for per in results.values() for r in per.values()]
        out.append({
            "id": data.get("id", path.stem),
            "title": data.get("title", path.stem),
            "created": data.get("created", ""),
            "verdicts": sum(len(v) for v in results.values()),
            "cases": len(results),
            "last_at": max(stamps) if stamps else "",
        })
    out.sort(key=lambda r: (r["last_at"] or r["created"]), reverse=True)
    return out


def read(run_id: str) -> dict | None:
    path = path_for(run_id)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def write(run: dict) -> dict:
    RUNS.mkdir(parents=True, exist_ok=True)
    path = path_for(run["id"])
    path.write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return run


def create(run_id: str, title: str) -> dict:
    existing = read(run_id)
    if existing:
        return existing
    return write({
        "id": slug(run_id),
        "title": title or run_id,
        "created": _now(),
        "results": {},
    })


def record(run_id: str, case_id: str, environment: str, status: str, note: str, by: str,
           fingerprint: str = "") -> dict:
    """One verdict, for one case, in one environment.

    A status outside the four is refused rather than stored: a board that will
    accept `"probably fine"` is a board nobody can read a release off.
    """
    status = status.upper()
    if status not in STATUSES:
        raise ValueError(f"status must be one of {', '.join(STATUSES)}")
    run = read(run_id) or create(run_id, run_id)
    results = run.setdefault("results", {})
    per_case = results.setdefault(case_id, {})
    if status == "IDLE":
        per_case.pop(environment, None)
        if not per_case:
            results.pop(case_id, None)
    else:
        per_case[environment] = {
            "status": status,
            "note": note or "",
            "by": by or "",
            "at": _now(),
            "fingerprint": fingerprint or "",
        }
    return write(run)


def history() -> dict:
    """Every verdict ever recorded, per case, newest first.

    Runs are files, so this is the only place that has to know they are more
    than one. Callers get a per-case block they can render without touching the
    filesystem again.
    """
    entries: dict[str, list[dict]] = {}
    for meta in list_runs():
        run = read(meta["id"])
        if not run:
            continue
        for case_id, per_env in run.get("results", {}).items():
            for environment, result in per_env.items():
                entries.setdefault(case_id, []).append({
                    "run": run["id"],
                    "run_title": run.get("title", run["id"]),
                    "environment": environment,
                    "status": result["status"],
                    "note": result.get("note", ""),
                    "by": result.get("by", ""),
                    "at": result.get("at", ""),
                    "fingerprint": result.get("fingerprint", ""),
                })

    out: dict[str, dict] = {}
    for case_id, rows in entries.items():
        rows.sort(key=lambda r: r["at"], reverse=True)
        last = rows[0]
        out[case_id] = {
            "executions": len(rows),
            "runs": sorted({r["run"] for r in rows}),
            "first_at": rows[-1]["at"],
            "last_at": last["at"],
            "last_status": last["status"],
            "last_run": last["run"],
            "last_run_title": last["run_title"],
            "last_environment": last["environment"],
            "last_by": last["by"],
            "entries": rows,
        }
    return out


def was_executed(block: dict | None) -> bool:
    """Whether a case's history shows it was ever actually exercised.

    BLOCKED means the case could not be run, so a history of nothing but
    BLOCKED verdicts is not "ever run" — counting it overstates what QA proved.
    """
    return bool(block) and any(e["status"] != "BLOCKED" for e in block["entries"])
