"""Caddie: one local console for a project's scripts, QA cases, tasks and AI team.

The application modules are grouped into the subpackages beside this file (``core``,
``serving``, ``projects``, ``work``, ``ai``, ``clients``, ``qa``, ``run`` and
``reference``); the pages, styles and scripts served to the browser are in ``web/``;
the skills Caddie offers to install are in ``bundled_skills/``.
"""
from __future__ import annotations

import sys
from pathlib import Path

__version__ = '0.1.0.dev0'

PACKAGE_DIR = Path(__file__).resolve().parent
WEB_DIR = PACKAGE_DIR / 'web'


def _checkout() -> Path | None:
    root = PACKAGE_DIR.parent.parent
    if PACKAGE_DIR.parent.name == 'src' and (root / 'pyproject.toml').is_file():
        return root
    return None


# The source checkout this package runs from (the folder holding ./console,
# ./update-local and pyproject.toml), or None for an installed copy.
CHECKOUT = _checkout()
# Where this Caddie lives: the checkout, or the package folder of an installed copy.
HOME = CHECKOUT or PACKAGE_DIR


def command(program: str, *args) -> list[str]:
    """The argv that starts ``caddie.<program>`` in a new interpreter.

    It runs this package folder by absolute path (see ``__main__.py``), so the
    process list shows which Caddie a process belongs to and the child needs no
    PYTHONPATH and does not depend on its working directory.
    """
    return [sys.executable, str(PACKAGE_DIR), program, *(str(arg) for arg in args)]


def launched(process_command: str, program: str) -> bool:
    """True when a process command line is ``program`` started from this Caddie.

    Recognizes the current launcher and, for a checkout, the pre-src layout
    (``<checkout>/<program>.py``) so processes started before an upgrade are
    still identified as this checkout's own.
    """
    if f'{PACKAGE_DIR} {program} ' in process_command + ' ':
        return True
    return CHECKOUT is not None and f'{CHECKOUT}/{program}.py ' in process_command + ' '
