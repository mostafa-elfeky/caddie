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
/* One measure for the pages that are a column of panels — home and the board.
   They are the same tool seen from three angles; they should not be three
   widths. (The runner is edge-to-edge: a sidebar and an output pane.) */
:root{--console-page:1720px}
/* Every page's content sits in one of these, so the brand in the bar, the first
   panel on home, the first column of the board, the log toolbar and the
   runner's sidebar all begin on the same vertical line. Pages that fill the
   window vertically (logs, the runner) make theirs a full-height flex child;
   the measure is the only thing they all share. */
.cshell{box-sizing:border-box;width:100%;max-width:var(--console-page);
  margin-inline:auto;padding-inline:30px}
@media (max-width:720px){ .cshell{padding-inline:12px} }
/* The bar itself is full-bleed — its colour reaches both edges of the window —
   but what is written on it sits on the same measure as the page below, so the
   brand starts where the first panel starts. */
.cnav{position:sticky;top:0;z-index:60;height:58px;
  background:#15181f;border-bottom:1px solid #2c3242;
  box-shadow:0 1px 0 rgba(0,0,0,.35),0 6px 20px -18px rgba(0,0,0,.9);
  font:14px/1 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:#e6e8ee}
.cnav .cnav-in{box-sizing:border-box;display:flex;align-items:center;gap:20px;
  height:100%;width:100%;max-width:var(--console-page);margin:0 auto;padding:0 30px}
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
/* The environment switch — a segmented control on the right, where a site puts
   its language picker, and read the same way: not a place in the tool but which
   world the tool is showing. Local and Production are not two pages any more,
   they are one page seen twice. */
.cnav .envsw{display:flex;gap:2px;margin-left:auto;padding:3px;
  background:#0e1014;border:1px solid #2c3242;border-radius:11px}
.cnav .envsw a{display:flex;align-items:center;gap:7px;
  padding:7px 14px;border-radius:8px;font-size:13px;font-weight:500;
  color:#9aa2b6;text-decoration:none;white-space:nowrap;
  transition:background .12s ease,color .12s ease}
.cnav .envsw a:hover{background:#1b1f28;color:#e6e8ee;text-decoration:none}
.cnav .envsw a.on{color:#fff;font-weight:600}
/* Production is the one you can break, so it does not get the same colour as
   everything else that is merely selected. */
.cnav .envsw a.on[data-env=Local]{background:#8b5cf6;
  box-shadow:0 1px 8px -2px rgba(139,92,246,.7)}
.cnav .envsw a.on[data-env=Production]{background:#b45309;
  box-shadow:0 1px 8px -2px rgba(180,83,9,.8)}
.cnav .envsw a i{width:7px;height:7px;border-radius:50%;flex:none;
  background:currentColor;opacity:.55}
.cnav .envsw a.on i{opacity:1}
/* Something is still running over there. The dot is already in the switch, so
   the signal is that it moves — a dev server left up in the environment you
   are not looking at still says so, which is the whole reason the old tabs
   carried one. */
.cnav .envsw a.live i{background:#a78bfa;opacity:1;
  animation:cnav-pulse 1.1s ease-in-out infinite}
.cnav .envsw a.on.live i{background:#fff}
/* On a page the environment does not change, the switch still works — it is how
   you carry the choice to the next page — but it stops claiming to filter what
   you are looking at. */
.cnav .envsw.na{opacity:.42}
.cnav .envsw.na a.on{background:#242a36;box-shadow:none;color:#c3c9d8}
/* The repo path stops being the thing pushed to the right once the switch is
   there; it sits after it, and gives way first when the window is narrow. */
.cnav .repo{margin-left:0}
@media (max-width:1080px){ .cnav .repo{display:none} }
@media (max-width:720px){
  .cnav .cnav-in{gap:12px;padding:0 12px}
  .cnav .brand span{display:none}
  .cnav .tabs a{padding:8px 11px;font-size:13px}
  .cnav .repo{display:none}
  .cnav .envsw a{padding:7px 10px;font-size:12px}
  .cnav .envsw a span{display:none}
}
"""

# href, label, and the id the page knows the destination by.
#
# What you read comes first — home, then the boards — and the two
# environments you act in sit at the end, where the runner is.
#
# Two of these are one page each showing one half of itself: QA cases and Tasks
# are the two boards, Local and Production are the script runner in one
# environment or the other. Both pages used to carry their own strip of tabs
# under this bar, which meant two rows of tabs saying the same thing at two
# sizes. The strip is gone; this bar is the only switch. The board flips its three
# client-side, the runner reloads (it is a static page and a single fetch).
ITEMS = [
    ("/", "Home", "home"),
    ("/qa", "QA cases", "qa"),
    ("/tasks", "Tasks", "tasks"),
    ("/logs", "Logs", "logs"),
    ("/scripts", "Scripts", "scripts"),
]

# The pages the switch actually changes. Home shows one environment's services
# or one environment's smoke checks; Scripts lists that environment's scripts;
# Logs reads that environment's log estate. The board is neither: a QA case and
# a task card are the same card whichever server you are pointed at, and a
# switch that silently did nothing there would be the console lying about its
# own filter. So on the board it is drawn dimmed, and says why.
ENV_SCOPED = {"home", "logs", "scripts"}

# The two environments the whole console can be pointed at. They used to be two
# tabs in the row above — which said they were two places, when they are the
# same six places seen against a different world. Every page reads this now:
# Scripts lists that environment's scripts, Logs reads that environment's logs.
ENVS = ["Local", "Production"]
DEFAULT_ENV = "Local"


def normalise(value: str) -> str:
    """Whatever arrived in ?env= as one of ENVS, defaulting to Local."""
    want = (value or "").strip().lower()
    for env in ENVS:
        if env.lower() == want:
            return env
    return DEFAULT_ENV


def bar(active: str, repo: str = "", env: str = DEFAULT_ENV) -> str:
    """The bar as one block of HTML, with `active` and `env` highlighted.

    Every link carries the environment. That is what makes the switch global
    rather than per-page: you cannot click from Logs to Scripts and quietly
    land in the other world, and a link you paste to somebody opens on the
    environment you were looking at when you copied it.
    """
    env = normalise(env)
    suffix = "?env=" + env.lower()
    links = "".join(
        '<a href="%s%s" data-nav="%s"%s>%s</a>' % (
            href, suffix, key, ' class="on"' if key == active else "", label)
        for href, label, key in ITEMS
    )
    # Each half points at this same page in the other environment; the page it
    # links to is filled in client-side, because the bar does not know the path.
    switch = "".join(
        '<a href="?env=%s" data-env="%s"%s><i></i><span>%s</span></a>' % (
            name.lower(), name, ' class="on"' if name == env else "", name)
        for name in ENVS
    )
    # On a board the switch is drawn dimmed and carries the reason as its title,
    # so it never claims to be filtering what is under it.
    if active in ENV_SCOPED:
        swclass, swtitle = "", ""
    else:
        swclass = " na"
        swtitle = (' title="This page reads the same in both environments \u2014 a '
                   "case and a card do not belong to a server. The choice still "
                   'travels with you to Home, Logs and Scripts."')
    return (
        '<header class="cnav"><div class="cnav-in">'
        '<a class="brand" href="/"><i></i><span>Rafeeqy console</span></a>'
        '<div class="tabs">%s</div>'
        '<span class="tick" id="tick"></span>'
        '<div class="envsw%s" id="envsw"%s>%s</div>'
        '<span class="repo" id="repo">%s</span>'
        "</div></header>%s" % (links, swclass, swtitle, switch, repo, SCRIPT)
    )


# Remembering the choice, and keeping the switch pointing at the page you are
# on. Inline and tiny because every page injects the bar and none of them
# should have to know the switch exists.
SCRIPT = """
<script>
(function () {
  var KEY = 'console.env';
  var url = new URL(location.href);
  var here = url.searchParams.get('env');
  if (here) {
    try { localStorage.setItem(KEY, here.toLowerCase()); } catch (e) {}
  } else {
    // Landed with no environment in the address — go to the remembered one,
    // once. Production is a deliberate choice and should survive a bookmark
    // to "/" that was made while looking at it.
    var saved = null;
    try { saved = localStorage.getItem(KEY); } catch (e) {}
    if (saved && saved !== 'local') {
      url.searchParams.set('env', saved);
      location.replace(url.toString());
      return;
    }
  }
  // The switch is rendered before the page's path is known to it: point each
  // half at THIS page, keeping every other query parameter the page is using.
  var sw = document.getElementById('envsw');
  if (!sw) return;
  sw.querySelectorAll('a[data-env]').forEach(function (a) {
    var to = new URL(location.href);
    to.searchParams.set('env', a.dataset.env.toLowerCase());
    a.href = to.toString();
  });
})();
</script>
"""
