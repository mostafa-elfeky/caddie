"""Scope rendered pages to their project while the hub owns the only TCP port."""
import json
from pathlib import Path
import re

_ROUTING = Path(__file__).with_name('project-routing.js').read_text()
_ATTRIBUTE = re.compile(r"((?:href|src|action)\s*=\s*[\"'])(/(?!/|p/))", re.IGNORECASE)


def scope_html(body, prefix):
    if not prefix:
        return body
    body = _ATTRIBUTE.sub(lambda match: match[1] + prefix + '/', body)
    script = '<script>window.CADDIE_PROJECT_PREFIX=' + json.dumps(prefix) + ';' + _ROUTING + '</script>'
    return re.sub(r'(<head(?:\s[^>]*)?>)', lambda match: match[0] + script, body, count=1, flags=re.IGNORECASE)
