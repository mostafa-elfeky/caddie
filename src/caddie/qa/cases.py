"""Read the repository's QA cases.

The markdown under `.console/qa/lanes/*/scenarios/` is the definition of every
case, and this module is the only thing that parses it. Nothing here caches:
the board re-reads on every request, so editing a case file and refreshing the
page is the whole edit loop.
"""

from __future__ import annotations

import hashlib
import os
import re
import threading
from dataclasses import dataclass, field, asdict
from pathlib import Path

from ..core import project

# The project under inspection, and the folder inside it that holds this
# project's console data. Both come from project.py — nothing here may be
# derived from where this file happens to live.
REPO = project.ROOT
HERE = project.DATA
FLOWS = project.QA_LANES

# Where a scenario written from Caddie itself lands (voice capture), for a
# project that has not arranged its cases into areas of its own. Always offered.
GENERAL = "general"

# The environments a case can be executed in when the project names none. A case
# names which apply in its own matrix line; selecting them all is how an unexecuted
# variant gets mistaken for a passing one, so the board never pre-selects.
DEFAULT_ENVIRONMENTS = ["Desktop", "Mobile"]


def _qa_config() -> dict:
    """The project's `qa` configuration block, or nothing when it is not a mapping."""
    qa = project.CONFIG.get("qa")
    return qa if isinstance(qa, dict) else {}


def _title(surface: str) -> str:
    """A lane's board title: the project's own, else read off the folder id."""
    configured = _qa_config().get("surfaces")
    if isinstance(configured, dict):
        value = configured.get(surface)
        if isinstance(value, str) and value.strip():
            return value.strip()
    words = [word for word in re.split(r"[-_]+", surface) if word]
    return " ".join(word[:1].upper() + word[1:] for word in words) or surface


def surfaces() -> dict:
    """Every lane folder the project has, titled for the board.

    Read per request, like the cases themselves: a lane added on disk shows up on
    the next refresh, and no case can name a surface this does not contain.
    """
    found = {GENERAL}
    if FLOWS.is_dir():
        found.update(path.name for path in FLOWS.iterdir() if path.is_dir())
    return {surface: _title(surface) for surface in sorted(found)}


def environments() -> list:
    """The environments the project executes cases in, or the neutral default."""
    configured = _qa_config().get("environments")
    if isinstance(configured, list):
        named = [value.strip() for value in configured if isinstance(value, str) and value.strip()]
        # An empty list would leave the board's environment picker unusable.
        if named:
            return named
    return list(DEFAULT_ENVIRONMENTS)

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
    # A heading of the form "<area> — <group>" repeats the surface name the board
    # already shows, so only the half that names the group is kept.
    return title.split("—")[-1].strip() if "—" in title else title


def load() -> list[Case]:
    cases: list[Case] = []
    for path in sorted(FLOWS.glob("*/scenarios/*.md")):
        # Every lane folder present is a surface, so no case is ever dropped.
        surface = path.parent.parent.name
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
                surface_name=_title(surface),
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


# --- writing one scenario ----------------------------------------------------

GENERAL = "general"
_GENERAL_ID = re.compile(r"^QA-GEN-(\d+)$")
_WRITE_LOCK = threading.Lock()
SCENARIO_LIMITS = {"title": 200, "text": 2000, "items": 20}
SCENARIO_PRIORITIES = ("P0", "P1", "P2", "P3")


def _line(value, limit: int) -> str:
    """One markdown-safe line: whitespace collapsed, and no leading mark that the
    parser would read as a heading, a table row or a quote."""
    return " ".join(str(value or "").split()).lstrip("#|> ")[:limit].strip()


def _cell(value, limit: int) -> str:
    """A table cell: one line, and no pipe to split the row on."""
    return _line(value, limit).replace("|", "/")


def _slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60] or "scenario"


def create_scenario(title, objective="", preconditions=None, steps=None, pass_criteria=None,
                    priority="P2") -> dict:
    """Write one executable case to `general/scenarios/<slug>.md` and return it as loaded.

    The id is the next free QA-GEN-### across every case in the project, and the
    file has every section REQUIRED asks for, so load() reports nothing missing."""
    title = _line(title, SCENARIO_LIMITS["title"])
    if not title:
        raise ValueError("a test scenario needs a title")
    objective = _line(objective, SCENARIO_LIMITS["text"])
    if not objective:
        raise ValueError("a test scenario needs an objective")
    if priority not in SCENARIO_PRIORITIES:
        raise ValueError("priority must be one of P0, P1, P2, P3")

    def listed(value, name):
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError(name + " must be a list")
        if len(value) > SCENARIO_LIMITS["items"]:
            raise ValueError("a test scenario takes at most %d %s" % (SCENARIO_LIMITS["items"], name))
        return value

    conditions = [_line(item, SCENARIO_LIMITS["text"]) for item in listed(preconditions, "preconditions")]
    conditions = [item for item in conditions if item] or ["None beyond a running copy of the project."]
    rows = []
    for item in listed(steps, "steps"):
        if not isinstance(item, dict):
            raise ValueError("each step needs an action and an expected result")
        action, expected = _cell(item.get("action"), SCENARIO_LIMITS["text"]), _cell(item.get("expected"), SCENARIO_LIMITS["text"])
        if action or expected:
            if not (action and expected):
                raise ValueError("each step needs an action and an expected result")
            rows.append((action, expected))
    if not rows:
        raise ValueError("a test scenario needs at least one step")
    criteria = [_line(item, SCENARIO_LIMITS["text"]) for item in listed(pass_criteria, "pass criteria")]
    criteria = [item for item in criteria if item]
    if not criteria:
        raise ValueError("a test scenario needs at least one pass criterion")

    folder = FLOWS / GENERAL / "scenarios"
    with _WRITE_LOCK:
        used = [int(m.group(1)) for case in load() for m in [_GENERAL_ID.match(case.id)] if m]
        case_id = "QA-GEN-%03d" % (max(used, default=0) + 1)
        body = "\n".join([
            "# General \u2014 Captured scenarios", "",
            "## `%s` \u2014 %s" % (case_id, title), "",
            "| Field | Value |", "|---|---|",
            "| Priority | `%s` |" % priority, "| Type | Manual |", "| Source | Voice capture |", "",
            "### Objective", "", objective, "",
            "### Preconditions and data", "", *("- " + item for item in conditions), "",
            "### Steps and expected results", "",
            "| Step | Action | Expected result |", "|---:|---|---|",
            *("| %d | %s | %s |" % (number, action, expected) for number, (action, expected) in enumerate(rows, 1)),
            "", "### Pass criteria", "", *("- " + item for item in criteria), "",
        ])
        folder.mkdir(parents=True, exist_ok=True)
        slug, number = _slug(title), 1
        while True:
            path = folder / ("%s.md" % slug if number == 1 else "%s-%d.md" % (slug, number))
            try:
                # O_EXCL: a scenario file is never overwritten, even by another process.
                handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
            except FileExistsError:
                number += 1
                continue
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                stream.write(body)
            break
    case = next(item for item in load() if item.id == case_id and item.source == str(path.relative_to(REPO)))
    return case.dict()
