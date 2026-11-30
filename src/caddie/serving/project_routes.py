"""Scope rendered pages to their project while the hub owns the only TCP port."""
import json
import re

from . import web_assets

# Read once and inlined into every scoped page below. It is never served as a
# file, which is why it has no URL in web_assets.ASSETS.
_ROUTING = web_assets.INLINE_ROUTING.read_text()
_ATTRIBUTE = re.compile(r"((?:href|src|action)\s*=\s*[\"'])(/(?!/|p/))", re.IGNORECASE)


def scope_html(body, prefix):
    if not prefix:
        return body
    body = _ATTRIBUTE.sub(lambda match: match[1] + prefix + '/', body)
    script = '<script>window.CADDIE_PROJECT_PREFIX=' + json.dumps(prefix) + ';' + _ROUTING + '</script>'
    return re.sub(r'(<head(?:\s[^>]*)?>)', lambda match: match[0] + script, body, count=1, flags=re.IGNORECASE)
