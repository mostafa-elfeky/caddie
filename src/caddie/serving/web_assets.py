"""The one table that says which served URL comes from which file under `web/`.

Every page and asset the browser can ask for is named here, mapped to the file
that answers it. The served URLs are a published contract — a page links to
`/team.js`, and people have those addresses open — so the layout under `web/`
is free to change and this table absorbs it. Moving a file means editing one
entry here and nothing else.

Resolution is a dictionary lookup, never path arithmetic on the request. A
request path is not joined onto a folder and not searched for, so no address
can be walked out of `web/`, and a file that nobody listed is not reachable at
all. That is a security property, not tidiness: it is why there is a table.
"""
from __future__ import annotations

from pathlib import Path

from .. import WEB_DIR

_PAGES = WEB_DIR / 'pages'
_COMPONENTS = WEB_DIR / 'components'
_LIB = WEB_DIR / 'lib'


def _component(name: str, file: str) -> Path:
    return _COMPONENTS / name / file


# Page name -> file. The name is what nav.py marks as the active tab. The URLs
# that reach a page stay in serve.py, which routes several of them to one page
# (/scripts, /scripts/local and /console all open the scripts page), so a page
# has one file here and as many addresses as history has given it.
PAGES = {
    'home': _PAGES / 'home.html',
    'projects': _PAGES / 'projects.html',
    'scripts': _PAGES / 'scripts.html',
    'settings': _PAGES / 'settings.html',
    'skills': _PAGES / 'skills.html',
    'docs': _PAGES / 'docs.html',
    'notes': _PAGES / 'notes.html',
    'logs': _PAGES / 'logs.html',
}

# Served URL -> file, for everything a page pulls in by address.
ASSETS = {
    '/confirm-dialog.js': _component('confirm-dialog', 'confirm-dialog.js'),
    '/confirm-dialog.css': _component('confirm-dialog', 'confirm-dialog.css'),
    '/diagram-viewer.js': _component('diagram-viewer', 'diagram-viewer.js'),
    '/diagram-viewer.css': _component('diagram-viewer', 'diagram-viewer.css'),
    '/folder-picker.js': _component('folder-picker', 'folder-picker.js'),
    '/folder-picker.css': _component('folder-picker', 'folder-picker.css'),
    '/question-asker.js': _component('question-asker', 'question-asker.js'),
    '/team.js': _component('team', 'team.js'),
    '/team.css': _component('team', 'team.css'),
    '/voice-capture.js': _component('voice', 'voice-capture.js'),
    '/voice-capture.css': _component('voice', 'voice-capture.css'),
    '/voice-worker.js': _component('voice', 'voice-worker.js'),
}

# The two servers answer different addresses, and that distinction is enforced
# here rather than left to whichever handler is being read. The hub owns only
# its projects page, which uses the folder picker; everything else is a project
# worker's. A worker serves the folder picker too, since its settings page
# picks folders as well.
HUB_ASSETS = frozenset({'/folder-picker.js', '/folder-picker.css'})
WORKER_ASSETS = frozenset(ASSETS)

# Read into the <head> of every scoped page by project_routes.py at import
# time. It is deliberately absent from ASSETS: it is inlined, never fetched, so
# /project-routing.js is a 404 and must stay one.
INLINE_ROUTING = _LIB / 'project-routing.js'

# The URLs nav.py writes into a page for the voice capture button. They are
# named here so that the markup cannot drift from what the server routes.
VOICE_CAPTURE_CSS = '/voice-capture.css'
VOICE_CAPTURE_JS = '/voice-capture.js'

_TYPES = {'.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript'}


def content_type(file) -> str:
    """The Content-Type for a file in these tables, from its suffix alone."""
    suffix = Path(file).suffix
    if suffix not in _TYPES:
        raise KeyError('no content type for %r' % suffix)
    return _TYPES[suffix] + '; charset=utf-8'


def files():
    """Every file under `web/` that this table accounts for."""
    return sorted({*PAGES.values(), *ASSETS.values(), INLINE_ROUTING})
