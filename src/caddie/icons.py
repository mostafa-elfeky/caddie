"""The console's shared inline-SVG vocabulary.

The navigation is injected into every console page, so it also carries this
small script. Pages get one drawing set without a dependency, another request,
or copy-pasted JavaScript.
"""

from __future__ import annotations

import json


GLYPHS = {
    "overview": '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    "architecture": '<rect x="8" y="3" width="8" height="5" rx="1"/><rect x="2" y="16" width="8" height="5" rx="1"/><rect x="14" y="16" width="8" height="5" rx="1"/><path d="M12 8v4M6 16v-4h12v4"/>',
    "work": '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 3h6v4H9zM9 12h6M9 16h4"/>',
    "skills": '<path d="M12 5c-3-2-6-2-9-1v15c3-1 6-1 9 1 3-2 6-2 9-1V4c-3-1-6-1-9 1v15"/>',
    "book": '<path d="M12 5c-3-2-6-2-9-1v15c3-1 6-1 9 1 3-2 6-2 9-1V4c-3-1-6-1-9 1v15"/>',
    "connect": '<path d="M4 4h16v12H9l-5 4V4zM8 9h8M8 12h5"/>',
    "recovery": '<path d="M3 10a9 9 0 1 1 2 8M3 4v6h6M12 7v5l3 2"/>',
    "publish": '<path d="M12 16V3m-5 5 5-5 5 5M4 15v6h16v-6"/>',
    "more": '<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
    "mic": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3M8 21h8"/>',
    "play": '<path d="m8 4 12 8-12 8V4z"/>',
    "check": '<path d="m4 12 5 5L20 6"/>',
    "search": '<circle cx="10" cy="10" r="6"/><path d="m15 15 6 6"/>',
    "copy": '<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M16 8V3H3v13h5"/>',
    "stop": '<rect x="5" y="5" width="14" height="14" rx="1"/>',
    "plus": '<path d="M12 4v16M4 12h16"/>',
    "external": '<path d="M14 3h7v7m0-7L10 14M11 4H4v16h16v-7"/>',
    "folder": '<path d="M3 5h6l2 3h10v12H3V5z"/>',
    "alert": '<path d="m12 3 10 18H2L12 3zM12 9v5m0 3v.1"/>',
    "code": '<path d="m8 6-6 6 6 6m8-12 6 6-6 6m-3-15-2 18"/>',
    "bell": '<path d="M6 9a6 6 0 0 1 12 0v7l2 2H4l2-2V9m3 12h6"/>',
    "trash": '<path d="M4 7h16M9 7V4h6v3m3 0-1 14H7L6 7m4 4v6m4-6v6"/>',
    "pause": '<path d="M8 5v14M16 5v14"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.8 2.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.6v.2h-4V21a1.7 1.7 0 0 0-1-1.6 1.7 1.7 0 0 0-1.9.3l-.1.1L4.2 17l.1-.1a1.7 1.7 0 0 0 .3-1.9A1.7 1.7 0 0 0 3 14H2.8v-4H3a1.7 1.7 0 0 0 1.6-1 1.7 1.7 0 0 0-.3-1.9L4.2 7 7 4.2l.1.1A1.7 1.7 0 0 0 9 4.6 1.7 1.7 0 0 0 10 3V2.8h4V3a1.7 1.7 0 0 0 1 1.6 1.7 1.7 0 0 0 1.9-.3l.1-.1L19.8 7l-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.6 1h.2v4H21a1.7 1.7 0 0 0-1.6 1Z"/>',
    "home": '<path d="m3 11 9-8 9 8v10h-6v-7H9v7H3V11z"/>',
    "docs": '<path d="M6 3h9l4 4v14H6V3zM14 3v5h5M9 12h7M9 16h7"/>',
    "logs": '<path d="M4 5h16M4 10h16M4 15h10M4 20h7"/>',
    "save": '<path d="M4 3h14l2 2v16H4V3zM8 3v6h8V3M8 21v-7h8v7"/>',
}

# ``window.ICONS`` preserves the existing studio/skills helpers after their
# local dictionaries are removed. New pages use ConsoleIcons.icon directly.
SCRIPT = """<script>
(function () {
  var glyphs=Object.freeze(%s);
  function icon(name,className) {
    var body=glyphs[name]; if (!body) return '';
    return '<svg class="'+(className||'console-icon')+'" viewBox="0 0 24 24" fill="none" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'+body+'</svg>';
  }
  window.ICONS=glyphs;
  window.ConsoleIcons=Object.freeze({glyphs:glyphs,icon:icon});
  document.addEventListener('DOMContentLoaded',function () {
    document.querySelectorAll('[data-console-icon]').forEach(function (node) {
      node.innerHTML=icon(node.getAttribute('data-console-icon'));
    });
  });
}());
</script>""" % json.dumps(GLYPHS, separators=(",", ":"))
