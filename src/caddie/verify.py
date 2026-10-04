"""Completeness checks over the case catalogue.

Two questions, both answerable without a network: is every case executable, and
does every shipped entry point have one. Ported from the Kiwi installation's
`verify_traceability.py`, which this tool replaces.
"""

from __future__ import annotations

import importlib.util

from . import project
from .cases import load, duplicates

# The table a project keeps its coverage argument in. Under `.console/qa/docs/`
# since the migration; the old place is still read so an unmigrated project
# verifies the same.
TRACE = next((p for p in (project.QA_DOCS / "coverage-traceability.md",
                          project.QA_DIR / "coverage-traceability.md")
              if p.exists()), project.QA_DOCS / "coverage-traceability.md")

def _covered(trace: str, token: str) -> bool:
    escaped = token.replace("|", "\\|")
    needles = (f"`{token}`", f"`{escaped}`")
    return any(
        line.startswith("|") and any(n in line for n in needles) and "CASE" in line
        for line in trace.splitlines()
    )



def _project_checks() -> dict:
    """Inventories the project supplies, as {label: {token, ...}}.

    Which files declare a route, and how a route reads once declared, is
    project shaped in a way no configuration flattens — a React switch, a Dart
    router and a Spring controller are three different parsing problems. So the
    tool does not guess: a project drops a module in `.console/checks/`
    exposing `inventories()`, names it in config, and everything it returns is
    held to the same traceability rule. A project that names none still gets
    the checks that need no project knowledge.
    """
    found: dict = {}
    for name in (project.CONFIG.get("verify") or {}).get("checks") or []:
        path = project.DATA / "checks" / (name + ".py")
        if not path.exists():
            raise RuntimeError("config names check %r, but %s does not exist"
                               % (name, project.relative(path)))
        spec = importlib.util.spec_from_file_location("cockpit_check_" + name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        found.update(module.inventories(project.ROOT))
    return found


def run() -> dict:
    """Every check, as data. The CLI prints it; the board renders it."""
    report: dict = {"ok": True, "counts": {}, "problems": []}

    def fail(message: str) -> None:
        report["ok"] = False
        report["problems"].append(message)

    catalogue = load()
    report["counts"]["cases"] = len(catalogue)
    for dupe in duplicates(catalogue):
        fail(f"Duplicate case id: {dupe}")
    for case in catalogue:
        if case.missing:
            fail(f"{case.id} is not executable — missing {', '.join(case.missing)}")
    report["counts"]["unlaned"] = sum(1 for c in catalogue if not c.lane)

    inventories = _project_checks()
    if not inventories:
        # Nothing to trace is not a pass and not a failure: it is a project
        # that has not asked for route coverage.
        report["counts"]["traced inventories"] = 0
        return report

    trace = TRACE.read_text(encoding="utf-8")
    for label, tokens in sorted(inventories.items()):
        report["counts"][label] = len(tokens)
        for token in sorted(tokens):
            if not _covered(trace, token):
                fail(f"{label} missing a CASE row: {token}")

    return report
