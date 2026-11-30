"""Compile the markdown case files into the one file everything else reads.

Markdown stays the thing a person authors and reviews in a diff. Nothing at
runtime parses it: the board, the CLI and any agent read `cases.json`, which is
rebuilt whenever a scenario file is newer than it.

JSON is canonical because a case is not flat: it carries a step table and a list
of pass criteria. In CSV those either become one row per step, which loses the
case as a unit, or a newline-stuffed cell, which no spreadsheet round-trips
safely. A flat CSV is still useful for a spreadsheet, so `console build` writes
one beside the JSON and `/api/qa/cases.csv` renders the same projection.
"""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from ..core import project
from .cases import FLOWS, REPO, environments, load, surfaces

CASES_JSON = project.CASES_JSON
CASES_CSV = project.CASES_CSV


def sources() -> list[Path]:
    return sorted(FLOWS.glob("*/scenarios/*.md"))


def stale() -> bool:
    if not CASES_JSON.exists():
        return True
    built = CASES_JSON.stat().st_mtime
    return any(p.stat().st_mtime > built for p in sources())


def build() -> dict:
    catalogue = load()
    payload = {
        "generated_from": project.relative(FLOWS) + "/*/scenarios/*.md",
        "surfaces": surfaces(),
        "environments": environments(),
        "count": len(catalogue),
        "cases": [c.dict() for c in catalogue],
    }
    CASES_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    CASES_CSV.write_bytes(csv_bytes(payload))
    return payload


def csv_bytes(catalogue: dict) -> bytes:
    """The catalogue flattened for a spreadsheet — one row per case, no nesting."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow([
        "id", "surface", "group", "title", "lane", "priority", "type",
        "requirement", "matrix", "steps", "objective", "source",
    ])
    for c in catalogue["cases"]:
        writer.writerow([
            c["id"], c["surface_name"], c["group"], c["title"], c["lane"] or "unlaned",
            c["priority"], c["type"], c["requirement"], c["matrix"], len(c["steps"]),
            c["objective"], c["source"],
        ])
    return out.getvalue().encode("utf-8")


def read() -> dict:
    """The catalogue, rebuilt first if any case file has moved on."""
    if stale():
        return build()
    return json.loads(CASES_JSON.read_text(encoding="utf-8"))
