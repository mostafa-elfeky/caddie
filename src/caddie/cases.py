"""Read the repository's QA cases.

The markdown under `.console/qa/lanes/*/scenarios/` is the definition of every
case, and this module is the only thing that parses it. Nothing here caches:
the board re-reads on every request, so editing a case file and refreshing the
page is the whole edit loop.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field, asdict
from pathlib import Path

from . import project

# The project under inspection, and the folder inside it that holds this
# project's console data. Both come from project.py — nothing here may be
# derived from where this file happens to live.
REPO = project.ROOT
HERE = project.DATA
FLOWS = project.QA_LANES

SURFACES = {
    "chat": "Chat",
    "search": "Search",
    "platform": "Platform and Storefront",
    "mobile": "Mobile",
    "backoffice": "Backoffice",
    "store-hub": "Store Hub",
}

# The eight environments a case can be executed in. A case names which apply in
# its own matrix line; selecting them all is how an unexecuted variant gets
# mistaken for a passing one, so the board never pre-selects.
ENVIRONMENTS = [
    "Web EN — Desktop",
    "Web AR — Desktop",
    "Web EN — Mobile viewport",
    "Web AR — Mobile viewport",
    "Mobile EN — iOS",
    "Mobile AR — iOS",
    "Mobile EN — Android",
    "Mobile AR — Android",
]

STATUSES = ["IDLE", "PASS", "FAIL", "BLOCKED"]

HEADING = re.compile(r"^## `(?P<id>QA-[A-Z0-9-]+)`\s+[—-]\s+(?P<title>.+?)\s*$", re.M)
FIELD = re.compile(r"^\|\s*(?P<name>[^|]+?)\s*\|\s*(?P<value>.+?)\s*\|\s*$", re.M)
STEPS = re.compile(
    r"\|\s*Step\s*\|\s*Action\s*\|\s*Expected result\s*\|\s*\n\|[-:\s|]+\|\s*\n(?P<rows>(?:\|.*\n)+)",
    re.I,
)
REQUIRED = {
    "Objective": re.compile(r"^### Objective\s*$", re.M),
    "Preconditions/data": re.compile(r"^### (?:Preconditions(?: and data)?|Test data)\s*$", re.M),
    "Steps and expected results": re.compile(r"^### Steps and expected results\s*$", re.M),
    "Pass criteria": re.compile(r"^### Pass criteria\s*$", re.M),
}


@dataclass
class Case:
    id: str
    title: str
    surface: str
    surface_name: str
    group: str
    source: str
    lane: str = ""
    priority: str = "P2"
    type: str = ""
    requirement: str = ""
    matrix: str = ""
    # A digest of the case's own text. A verdict stores the fingerprint it was
    # recorded against, so the board can say that a PASS judged an older
    # wording of the case rather than the one on screen now.
    fingerprint: str = ""
    objective: str = ""
    steps: list = field(default_factory=list)
    pass_criteria: list = field(default_factory=list)
    missing: list = field(default_factory=list)

    def dict(self) -> dict:
        return asdict(self)


def fingerprint(block: str) -> str:
    return hashlib.sha1(" ".join(block.split()).encode("utf-8")).hexdigest()[:12]


def _untick(value: str) -> str:
    return value.replace("`", "").strip()


def _field(block: str, name: str) -> str:
    for m in FIELD.finditer(block):
        if m.group("name").strip().lower() == name.lower():
            return m.group("value").strip()
    return ""


def _group_title(text: str, fallback: str) -> str:
    m = re.search(r"^#\s+(.+?)\s*$", text, re.M)
    if not m:
        return fallback
    title = m.group(1)
    # "Store Hub — Merchant Portal and Design Editor" reads better on the board
    # as just the half that is not already the surface name.
    return title.split("—")[-1].strip() if "—" in title else title


def load() -> list[Case]:
    cases: list[Case] = []
    for path in sorted(FLOWS.glob("*/scenarios/*.md")):
        surface = path.parent.parent.name
        if surface not in SURFACES:
            continue
        text = path.read_text(encoding="utf-8")
        group = _group_title(text, path.stem.replace("-", " "))
        marks = list(HEADING.finditer(text))
        for i, m in enumerate(marks):
            end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
            block = text[m.start():end]
            case = Case(
                id=m.group("id"),
                title=m.group("title"),
                surface=surface,
                surface_name=SURFACES[surface],
                group=group,
                source=str(path.relative_to(REPO)),
                # Cases authored before lanes existed carry none. Saying so is
                # more useful than defaulting them into a lane nobody chose.
                lane=_untick(_field(block, "Lane")),
                priority=_untick(_field(block, "Priority")) or "P2",
                type=_field(block, "Type"),
                requirement=_field(block, "Requirement/scenario"),
                matrix=_field(block, "Locale/device matrix"),
                fingerprint=fingerprint(block),
                missing=[name for name, rx in REQUIRED.items() if not rx.search(block)],
            )
            obj = re.search(r"### Objective\s*\n+(.+?)(?=\n###|\n\|)", block, re.S)
            if obj:
                case.objective = " ".join(obj.group(1).split())
            steps = STEPS.search(block)
            if steps:
                for row in steps.group("rows").strip().splitlines():
                    cells = [c.strip() for c in row.strip().strip("|").split("|")]
                    if len(cells) >= 3:
                        case.steps.append(cells[:3])
            elif "Steps and expected results" not in case.missing:
                case.missing.append("Step/Action/Expected-result table")
            crit = re.search(r"### Pass criteria\s*\n+(.*?)(?=\n#{2,3} |\Z)", block, re.S)
            if crit:
                # A criterion may wrap across lines. Reading only the lines that
                # start with "- " silently truncates it, and the board and every
                # agent then execute against half an expectation.
                for line in crit.group(1).strip().splitlines():
                    item = line.strip()
                    if not item:
                        continue
                    if item.startswith("- "):
                        case.pass_criteria.append(item[2:].strip())
                    elif case.pass_criteria:
                        case.pass_criteria[-1] += " " + item
            cases.append(case)
    return cases


def duplicates(cases: list[Case]) -> list[str]:
    seen, dupes = set(), []
    for c in cases:
        if c.id in seen:
            dupes.append(c.id)
        seen.add(c.id)
    return dupes
