"""The one navigation bar, shared by every page of the console.

Home, Scripts and QA/Tasks were three pages with three different chromes when
they were two tools. They are one tool now, so the bar across the top is
written once, here, and injected into all three: the static pages get it at the
`<!--NAV-->` marker in serve.py, and the board page asks for it directly.

It carries its colours literally rather than through each page's tokens: the
pages name the same dark palette differently (--panel here, --surface there),
and the bar has to be the one thing that cannot drift between them.
"""

CSS = """
.cnav{position:sticky;top:0;z-index:60;display:flex;align-items:center;gap:20px;
  height:58px;padding:0 20px;background:#15181f;border-bottom:1px solid #2c3242;
  box-shadow:0 1px 0 rgba(0,0,0,.35),0 6px 20px -18px rgba(0,0,0,.9);
  font:14px/1 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:#e6e8ee}
.cnav .brand{display:flex;align-items:center;gap:9px;font-size:16px;font-weight:650;
  letter-spacing:-.1px;color:#e6e8ee;text-decoration:none;white-space:nowrap}
.cnav .brand:hover{color:#fff;text-decoration:none}
/* A mark rather than a logo: enough to make the bar read as a product's, not a
   page's, at the size the eye actually gives it. */
.cnav .brand i{width:22px;height:22px;border-radius:7px;flex:none;
  background:linear-gradient(140deg,#a78bfa,#7c3aed);box-shadow:0 0 0 1px #6d3ff0 inset}
.cnav .tabs{display:flex;gap:3px;padding:3px;background:#0e1014;
  border:1px solid #2c3242;border-radius:11px}
.cnav .tabs a{padding:8px 16px;border-radius:8px;font-size:14px;font-weight:500;
  color:#9aa2b6;text-decoration:none;white-space:nowrap;
  transition:background .12s ease,color .12s ease}
.cnav .tabs a:hover{background:#1b1f28;color:#e6e8ee;text-decoration:none}
.cnav .tabs a.on{background:#8b5cf6;color:#fff;font-weight:600;
  box-shadow:0 1px 8px -2px rgba(139,92,246,.7)}
/* A live dot the scripts page hangs on the environment you are not looking at,
   so a dev server left running in the other one still says so. */
.cnav .tabs a i{display:inline-block;width:6px;height:6px;border-radius:50%;
  background:#a78bfa;margin-inline-start:7px;vertical-align:1px;
  animation:cnav-pulse 1.1s ease-in-out infinite}
.cnav .tabs a.on i{background:#fff}
@keyframes cnav-pulse{0%,100%{opacity:1}50%{opacity:.25}}
.cnav .tick{font:11.5px/1 ui-monospace,SFMono-Regular,Menlo,monospace;color:#6b7387}
.cnav .repo{margin-left:auto;font:11px/1 ui-monospace,SFMono-Regular,Menlo,monospace;
  color:#6b7387;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
@media (max-width:720px){
  .cnav{gap:12px;padding:0 12px}
  .cnav .brand span{display:none}
  .cnav .tabs a{padding:8px 11px;font-size:13px}
  .cnav .repo{display:none}
}
"""

# href, label, and the id the page knows the destination by.
#
# Two of these are one page each showing one half of itself: Local and
# Production are the script runner in one environment or the other, QA cases and
# Tasks are the two boards. Both pages used to carry their own strip of tabs
# under this bar, which meant two rows of tabs saying the same thing at two
# sizes. The strip is gone; this bar is the only switch. The board flips its two
# client-side, the runner reloads (it is a static page and a single fetch).
ITEMS = [
    ("/", "Home", "home"),
    ("/scripts/local", "Local", "local"),
    ("/scripts/production", "Production", "production"),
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
        '<a class="brand" href="/"><i></i><span>Rafeeqy console</span></a>'
        '<div class="tabs">%s</div>'
        '<span class="tick" id="tick"></span>'
        '<span class="repo" id="repo">%s</span>'
        "</header>" % (links, repo)
    )
