"""The one navigation bar, shared by every page of the console.

Home, Scripts and QA/Tasks were three pages with three different chromes when
they were two tools. They are one tool now, so the bar across the top is
written once, here, and injected into all three: the static pages get it at the
`<!--NAV-->` marker in serve.py, and the board page asks for it directly.

It carries its own colours rather than the page's tokens. The board follows the
viewer's light/dark scheme and the other two are dark-only, so a bar built from
each page's palette would be a different bar on each page — which is the thing
this exists to stop. Application chrome, same everywhere, over whatever the page
below it happens to be.
"""

CSS = """
.cnav{position:sticky;top:0;z-index:60;display:flex;align-items:center;gap:14px;
  height:44px;padding:0 16px;background:#15181f;border-bottom:1px solid #262b36;
  font:13px/1 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:#e6e8ee}
.cnav .brand{font-size:13px;font-weight:600;letter-spacing:.2px;color:#e6e8ee;
  text-decoration:none;white-space:nowrap}
.cnav .brand:hover{color:#8b5cf6;text-decoration:none}
.cnav .tabs{display:flex;gap:2px;padding:2px;background:#0e1014;
  border:1px solid #262b36;border-radius:8px}
.cnav .tabs a{padding:4px 12px;border-radius:6px;font-size:12.5px;color:#8b93a7;
  text-decoration:none;white-space:nowrap}
.cnav .tabs a:hover{color:#e6e8ee;text-decoration:none}
.cnav .tabs a.on{background:#8b5cf6;color:#fff}
.cnav .tick{font:11px/1 ui-monospace,SFMono-Regular,Menlo,monospace;color:#5c6478}
.cnav .repo{margin-left:auto;font:10.5px/1 ui-monospace,SFMono-Regular,Menlo,monospace;
  color:#5c6478;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
"""

# href, label, and the id the page knows the destination by. QA and Tasks are
# two tabs of one page, so the board also flips `on` between them client-side.
ITEMS = [
    ("/", "Home", "home"),
    ("/scripts", "Scripts", "scripts"),
    ("/qa", "QA cases", "qa"),
    ("/tasks", "Tasks", "tasks"),
]


def bar(active: str, repo: str = "") -> str:
    """The bar as one block of HTML, with `active` highlighted."""
    links = "".join(
        '<a href="%s" data-nav="%s"%s>%s</a>' % (
            href, key, ' class="on"' if key == active else "", label)
        for href, label, key in ITEMS
    )
    return (
        '<header class="cnav">'
        '<a class="brand" href="/">Rafeeqy console</a>'
        '<div class="tabs">%s</div>'
        '<span class="tick" id="tick"></span>'
        '<span class="repo" id="repo">%s</span>'
        "</header>" % (links, repo)
    )
