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
/* One measure, shared by every page: home, the two boards, the log reader and
   the runner. They are one tool seen from five angles and should not be five
   widths. */
:root{--console-page:1720px;
  /* Every console page is dark. Without this the browser hands them the OS's
     light scrollbars — a white bar down the right of a black page — and light
     form controls to go with them. */
  color-scheme:dark;
  --cnav-h:64px; --console-top:22px;
  --cnav-ink:#e8eaf0;      /* what you read */
  --cnav-dim:#8b93a7;      /* what you read second */
  --cnav-faint:#636b7f;    /* what you read only when you look for it */
  --cnav-bg:#14171d;
  --cnav-line:#272d3a;
  --cnav-sunk:#0d0f14;     /* the recess the switch sits in */
  --cnav-raise:#242b38;    /* a selected thing that is not a warning */
  --cnav-accent:#8b5cf6;
  --cnav-warn:#e08c26}
/* Every page's content sits in one of these, so the wordmark, the first panel
   on home, the first column of the board, the log toolbar and the runner's
   sidebar all begin on the same vertical line. Pages that fill the window
   vertically make theirs a full-height flex child; the measure is the only
   thing they all share. */
.cshell{box-sizing:border-box;width:100%;max-width:var(--console-page);
  margin-inline:auto;padding-inline:30px}
@media (max-width:720px){ .cshell{padding-inline:12px} }

/* ---------------------------------------------------------------------------
   The bar. Three jobs, three shapes, so they stop competing:

     what this is   — the wordmark, quiet, left
     where you are  — text with an underline on the header's own bottom edge
     which world    — the one segmented control, right, and it colours the
                      header's bottom edge when it is pointed at production

   Both halves used to be pill groups of identical weight, which made "the page
   I am on" and "the server I am pointed at" look like the same kind of choice.
   They are not: one is a place, the other is a mode you can do damage in.
   --------------------------------------------------------------------------- */
.cnav{position:sticky;top:0;z-index:60;height:var(--cnav-h);
  background:var(--cnav-bg);
  box-shadow:inset 0 -1px 0 var(--cnav-line),0 10px 24px -22px rgba(0,0,0,.95);
  font:14px/1 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
  color:var(--cnav-ink)}
/* Production is the world you can break, so the bar carries it along its whole
   length rather than only in the control you have to look at: a warm ground and
   a warm rail under the tabs. The rail is dim on purpose — the active tab's
   underline is the lit segment of it, and a full-strength amber rule would
   swallow that.  */
.cnav.prod{background:#191510;
  box-shadow:inset 0 -2px 0 #4b3a1a,0 10px 24px -22px rgba(0,0,0,.95)}
.cnav.prod .tabs a:hover::after{background:#6a5324}
.cnav .cnav-in{box-sizing:border-box;display:flex;align-items:stretch;gap:26px;
  height:100%;width:100%;max-width:var(--console-page);margin:0 auto;padding:0 30px}

/* --- what this is --- */
.cnav .brand{display:flex;align-items:center;gap:6px;align-self:center;
  font-size:15.5px;letter-spacing:-.006em;color:var(--cnav-ink);
  text-decoration:none;white-space:nowrap}
.cnav .brand b{font-weight:640}
.cnav .brand span{font-weight:400;color:var(--cnav-faint)}
.cnav .brand:hover{text-decoration:none}
.cnav .brand:hover span{color:var(--cnav-dim)}

/* --- where you are --- */
.cnav .tabs{display:flex;align-items:stretch;gap:2px}
.cnav .tabs a{position:relative;display:flex;align-items:center;padding:0 13px;
  font-size:14px;font-weight:500;color:var(--cnav-dim);text-decoration:none;
  white-space:nowrap;transition:color .13s ease}
.cnav .tabs a:hover{color:var(--cnav-ink);text-decoration:none}
/* The underline sits on the header's own bottom edge rather than under the
   word, so the bar reads as a set of tabs on one rule instead of five
   independently underlined links. */
.cnav .tabs a::after{content:"";position:absolute;inset-inline:8px;bottom:0;
  height:2px;border-radius:2px 2px 0 0;background:transparent;
  transition:background .13s ease}
.cnav .tabs a:hover::after{background:var(--cnav-line)}
.cnav .tabs a.on{color:#fff;font-weight:600}
.cnav .tabs a.on::after{background:var(--cnav-accent)}
.cnav.prod .tabs a.on::after{background:var(--cnav-warn);
  box-shadow:0 0 12px -2px rgba(224,140,38,.75)}
/* Something is still running on a page you are not looking at. */
.cnav .tabs a i{display:inline-block;width:5px;height:5px;border-radius:50%;
  background:var(--cnav-accent);margin-inline-start:7px;vertical-align:2px;
  animation:cnav-pulse 1.2s ease-in-out infinite}
.cnav .tabs a.on i{background:#fff}
@keyframes cnav-pulse{0%,100%{opacity:1}50%{opacity:.22}}

/* --- the seam between the two halves --- */
.cnav .tick{align-self:center;margin-inline-start:auto;
  font:11px/1 ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--cnav-faint);
  white-space:nowrap;font-variant-numeric:tabular-nums}
.cnav .tick:empty{display:none}
.cnav .refresh{box-sizing:border-box;align-self:center;width:30px;min-width:30px;
  height:30px;min-height:30px;
  padding:6px;border:1px solid transparent;border-radius:7px;background:transparent;
  color:var(--cnav-dim);cursor:pointer;display:grid;place-items:center}
.cnav .refresh:hover{background:var(--cnav-raise);color:var(--cnav-ink)}
.cnav .refresh:disabled{cursor:default;opacity:.45}
.cnav .refresh[aria-busy=true] svg{animation:cnav-spin .7s linear infinite}
.cnav .refresh svg{width:16px;height:16px;fill:none;stroke:currentColor;
  stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.cnav .tick:empty+.refresh{margin-inline-start:auto}
@keyframes cnav-spin{to{transform:rotate(360deg)}}

/* --- which world --- */
.cnav .envsw{display:flex;align-self:center;gap:2px;padding:3px;
  background:var(--cnav-sunk);border:1px solid var(--cnav-line);border-radius:9px;
  transition:opacity .13s ease}
.cnav .tick:empty+.envsw{margin-inline-start:auto}
.cnav .envsw a{display:flex;align-items:center;gap:7px;padding:6px 13px;
  border-radius:6px;font-size:12.5px;font-weight:500;letter-spacing:.005em;
  color:var(--cnav-dim);text-decoration:none;white-space:nowrap;
  transition:background .13s ease,color .13s ease}
.cnav .envsw a:hover{background:#191e28;color:var(--cnav-ink);text-decoration:none}
.cnav.prod .envsw{background:#0f0c07;border-color:#3a2e15}
.cnav.prod .envsw a:hover{background:#241c0e}
/* Selected local is merely selected; selected production is a warning. The two
   used to be the same violet and the same weight, which said they carried the
   same consequence. */
.cnav .envsw a.on[data-env=Local]{background:var(--cnav-raise);color:#fff;font-weight:600}
.cnav .envsw a.on[data-env=Production]{background:var(--cnav-warn);color:#1a1206;
  font-weight:650}
.cnav .envsw a i{width:6px;height:6px;border-radius:50%;flex:none;
  background:currentColor;opacity:.4}
.cnav .envsw a.on[data-env=Local] i{background:var(--cnav-accent);opacity:1}
.cnav .envsw a.on[data-env=Production] i{background:#1a1206;opacity:.75}
/* A dev server left up in the world you are not looking at still says so. */
.cnav .envsw a.live i{background:var(--cnav-accent);opacity:1;
  animation:cnav-pulse 1.2s ease-in-out infinite}
.cnav .envsw a.on[data-env=Production].live i{background:#1a1206}
/* On a page the environment does not change, the switch still works — it is how
   you carry the choice to the next page — but it stops claiming to filter what
   is under it. */
.cnav .envsw.na{opacity:.4}
.cnav .envsw.na:hover{opacity:.8}
.cnav .envsw.na a.on[data-env=Production]{background:#4a3a1c;color:#e8dcc4}

.cnav a:focus-visible,.cnav button:focus-visible{outline:2px solid var(--cnav-accent);outline-offset:-3px;
  border-radius:5px}

@media (max-width:900px){
  .cnav .cnav-in{gap:14px;padding:0 12px}
  .cnav .brand span{display:none}
  .cnav .tabs a{padding:0 9px;font-size:13px}
  .cnav .tick{display:none}
  .cnav .envsw a{padding:6px 9px}
  .cnav .envsw a span{display:none}
}

/* ---------------------------------------------------------------------------
   Moving between pages. Every page here is a real document — the console is a
   stdlib http server and the board is generated server-side — so a click used
   to mean a white-out and a repaint. A cross-document view transition keeps the
   bar in place and cross-fades only what changed underneath it, and naming the
   active tab's underline separately makes it slide from the old tab to the new
   one, which is the one thing the eye should follow.
   --------------------------------------------------------------------------- */
@view-transition{navigation:auto}
.cnav{view-transition-name:console-bar}
.cnav .tabs a.on::after{view-transition-name:console-tab}
::view-transition-old(root),::view-transition-new(root){
  animation-duration:.17s;animation-timing-function:cubic-bezier(.22,1,.36,1)}
::view-transition-group(console-tab){
  animation-duration:.26s;animation-timing-function:cubic-bezier(.22,1,.36,1)}
::view-transition-old(console-bar),::view-transition-new(console-bar){
  animation:none;mix-blend-mode:normal}
@media (prefers-reduced-motion:reduce){
  .cnav .refresh[aria-busy=true] svg{animation:none}
  ::view-transition-group(*),::view-transition-old(*),::view-transition-new(*){
    animation:none!important}
}

/* A browser without cross-document transitions still gets the same reading of
   the move: the bar is painted first and stays put, and only the page under it
   arrives, a breath late and a few pixels low. `color-scheme:dark` above is
   what keeps the gap between the two documents from flashing white. When a
   real transition did run, `.vt` is set from `pagereveal` and this stands
   down - one animation, never two. */
/* Every page starts the same distance below the bar. The pages are written by
   four different hands - a static file, a generated board, a grid with a
   sidebar - and each had its own idea of how close it could sit to the header,
   which read as the bar moving between tabs. The gap is the bar's to give. */
.cnav{margin-block-end:var(--console-top)}

@keyframes console-arrive{from{opacity:0;transform:translateY(4px)}
                          to{opacity:1;transform:none}}
body>:not(.cnav){animation:console-arrive .18s cubic-bezier(.22,1,.36,1) both}
html.vt body>:not(.cnav){animation:none}
@media (prefers-reduced-motion:reduce){
  body>:not(.cnav){animation:none}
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
    ("/studio", "Workspace", "studio"),
    ("/qa", "QA cases", "qa"),
    ("/tasks", "Tasks", "tasks"),
    ("/docs", "Docs", "docs"),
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


import html

import project


def bar(active: str, repo: str = "", env: str = DEFAULT_ENV) -> str:
    """The bar as one block of HTML, with `active` and `env` highlighted.

    Every link carries the environment. That is what makes the switch global
    rather than per-page: you cannot click from Logs to Scripts and quietly
    land in the other world, and a link you paste to somebody opens on the
    environment you were looking at when you copied it.

    `repo` is still accepted so callers do not have to change: the bar stopped
    printing it. On a machine with one checkout the path answered a question
    nobody was asking, and it was taking the width the tabs needed.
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
        '<header class="cnav%s"><div class="cnav-in">'
        '<a class="brand" href="/"><b>%s</b><span>console</span></a>'
        '<nav class="tabs" aria-label="Console sections">%s</nav>'
        '<span class="tick" id="tick" role="status" aria-live="polite"></span>'
        '<button class="refresh" id="console-refresh" type="button" '
        'aria-label="Refresh this page" title="Refresh this page" disabled>'
        '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 7a9 9 0 0 0-15-1L2 9"/>'
        '<path d="M2 3v6h6M4 17a9 9 0 0 0 15 1l3-3M22 21v-6h-6"/></svg></button>'
        '<div class="envsw%s" id="envsw"%s>%s</div>'
        "</div></header>%s" % (
            " prod" if env == "Production" else "",
            html.escape(project.NAME),
            links, swclass, swtitle, switch, SCRIPT)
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
(function () {
  var button = document.getElementById('console-refresh');
  var tick = document.getElementById('tick');
  var handler = null;
  var running = false;
  function updated() {
    tick.textContent = 'updated ' + new Date().toLocaleTimeString();
  }
  function status(message) {
    tick.textContent = message || '';
  }
  function registerRefresh(next) {
    if (typeof next !== 'function') throw new TypeError('Refresh handler must be a function');
    handler = async function () {
      var result = await next();
      if (result !== false) updated();
      return result;
    };
    button.disabled = false;
    return handler;
  }
  button.addEventListener('click', async function () {
    if (!handler || running) return;
    running = true;
    button.disabled = true;
    button.setAttribute('aria-busy', 'true');
    try {
      await handler();
    } catch (error) {
      tick.textContent = 'refresh failed';
    } finally {
      running = false;
      button.disabled = false;
      button.removeAttribute('aria-busy');
    }
  });
  window.ConsoleNav = Object.freeze({registerRefresh: registerRefresh, status: status});
})();
(function () {
  // A real view transition ran, so the page has already been animated for us.
  addEventListener('pagereveal', function (e) {
    if (e.viewTransition) document.documentElement.classList.add('vt');
  });
  // Warm the next document while the pointer is still travelling to the tab.
  // The server is local and the pages are small, but the fetch still costs a
  // frame or two, and that is exactly the gap that reads as a reload.
  var warmed = {};
  function warm(href) {
    if (!href || warmed[href]) return;
    warmed[href] = 1;
    var l = document.createElement('link');
    l.rel = 'prefetch';
    l.href = href;
    document.head.appendChild(l);
  }
  var bar = document.querySelector('.cnav');
  if (!bar) return;
  ['pointerover', 'focusin', 'touchstart'].forEach(function (ev) {
    bar.addEventListener(ev, function (e) {
      var a = e.target.closest ? e.target.closest('a[href]') : null;
      if (a && !a.classList.contains('on')) warm(a.href);
    }, {capture: true, passive: true});
  });
})();
</script>
"""
