"""Share source inspection without serving stale results after repository edits."""
import copy
import os
from pathlib import Path
import threading

_LOCK = threading.Lock()
_CACHE = {'signature':None, 'value':None}


def signature(root, ignored):
    root = Path(root).resolve()
    entries = []
    for parent, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith('.') and d.lower() not in ignored)
        for name in sorted(files):
            path = Path(parent)/name
            try:
                info = path.stat()
                entries.append((str(path.relative_to(root)),info.st_mtime_ns,info.st_ctime_ns,info.st_size))
            except OSError:
                continue
    # Git enumeration and tracked/untracked ranking are inputs too, including worktrees.
    git = root/'.git'
    if git.is_file():
        try:
            pointer = git.read_text().strip()
            if pointer.startswith('gitdir:'): git = (root/pointer[7:].strip()).resolve()
        except OSError: pass
    for name in ('HEAD','index','packed-refs','info/exclude'):
        try:
            info = (git/name).stat()
            entries.append(('.git/'+name,info.st_mtime_ns,info.st_ctime_ns,info.st_size))
        except OSError: pass
    return (str(root),tuple(entries))


def read(root, ignored, inspect):
    with _LOCK:
        key = signature(root, ignored)
        if key != _CACHE['signature']:
            value = inspect()
            _CACHE.update(signature=key,value=value)
        return copy.deepcopy(_CACHE['value'])
