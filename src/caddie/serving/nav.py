"""The one navigation bar, shared by every page of the console.

Home, Run and QA/Tasks were three pages with three different chromes when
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
[hidden]{display:none!important}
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
.cnav .brand-area{display:flex;align-items:center;align-self:center;flex:none;min-width:0;
  overflow:visible}
.cnav .brand b{max-width:200px;overflow:hidden;text-overflow:ellipsis}
.cnav .project-picker{position:relative;margin:0}
.cnav .project-picker>summary{box-sizing:border-box;display:flex;align-items:center;gap:6px;min-height:36px;padding:7px 10px;
  margin-inline-start:6px;border:1px solid var(--cnav-line);border-radius:6px;color:var(--cnav-ink);font-size:12px;font-weight:600;white-space:nowrap;cursor:pointer;list-style:none}
.cnav .project-picker>summary::-webkit-details-marker{display:none}
.cnav .project-picker>summary:hover,.cnav .project-picker[open]>summary{background:var(--cnav-raise);color:var(--cnav-ink)}
.cnav .project-picker>summary svg{width:15px;height:15px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.cnav .project-panel{position:absolute;inset-inline-start:0;top:calc(100% + 12px);z-index:75;width:min(390px,calc(100vw - 24px));
  padding:18px;border:1px solid var(--cnav-line);border-radius:12px;background:#181d26;
  box-shadow:0 18px 42px -20px rgba(0,0,0,.9);line-height:1.45}
.cnav .project-panel strong{display:block;margin-bottom:5px;color:var(--cnav-ink)}
.cnav .project-panel p{margin:0 0 14px;color:var(--cnav-dim);font-size:12.5px}
.cnav .project-panel button{min-height:38px;margin-top:10px;padding:8px 12px;border:1px solid var(--cnav-accent);border-radius:6px;background:var(--cnav-accent);color:#171025;font:600 13px/1 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;cursor:pointer}
.cnav .project-panel button:disabled{cursor:wait;opacity:.6}
.cnav .project-panel{max-height:calc(100vh - 100px);overflow:auto}
.cnav .project-panel .all-projects{display:block;color:#b7a1fb;margin:8px 0 14px}
.cnav .project-panel .saved-project{display:block;width:100%;text-align:start;background:transparent;border:0;border-top:1px solid var(--cnav-line);border-radius:0;padding:12px 0;margin:0;color:var(--cnav-ink)}
.cnav .project-panel .saved-project:hover{background:var(--cnav-raise)}
.cnav .project-panel .saved-project span{display:block;color:#a4adbf;font-size:12px;line-height:1.5;overflow-wrap:anywhere}
.cnav .project-panel .saved-project:disabled{cursor:default;opacity:1;color:#b7a1fb}
.cnav .project-panel .error{color:#ffb4a9}.cnav .project-panel :focus-visible{outline:2px solid #b7a1fb;outline-offset:3px}

/* --- where you are --- */
.cnav .tabs{display:flex;align-items:stretch;gap:2px;min-width:0}
/* If the tabs ever get less room than they need — a long project name in a
   band the steps below did not plan for — they scroll inside their own strip
   rather than painting over the clock or the controls, and the page itself
   never scrolls sideways. At the planned sizes they all fit and nothing scrolls. */
.cnav .tabs{overflow-x:auto;overflow-y:hidden;scrollbar-width:none;
  -webkit-overflow-scrolling:touch;overscroll-behavior-inline:contain}
.cnav .tabs::-webkit-scrollbar{display:none}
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
/* The clock gets only the space the tabs leave over (flex-basis 0), never the
   tabs' own: a tab is a place, the clock is confirmation. When that space is
   narrower than the text, the text wraps onto a second line the bar clips, so
   it disappears whole instead of overlapping the last tab or showing "upd…".
   The ::before is a full-height, zero-width first item that holds line one;
   the row gap keeps a tall glyph of the wrapped line from peeking over the edge. */
.cnav .tick{align-self:stretch;flex:1 1 0;min-width:0;height:100%;overflow:hidden;
  display:flex;flex-wrap:wrap;row-gap:24px;justify-content:flex-end;align-items:center;
  font:11px/1 ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--cnav-faint);
  white-space:nowrap;font-variant-numeric:tabular-nums}
.cnav .tick::before{content:"";width:0;height:100%}
.cnav .tick:empty{display:none}
.cnav .refresh{box-sizing:border-box;align-self:center;width:30px;min-width:30px;
  height:30px;min-height:30px;
  padding:6px;border:1px solid transparent;border-radius:7px;background:transparent;
  color:var(--cnav-dim);cursor:pointer;display:grid;place-items:center}
.cnav .settings{box-sizing:border-box;align-self:center;width:30px;min-width:30px;height:30px;min-height:30px;
  padding:6px;border:1px solid transparent;border-radius:7px;background:transparent;
  color:var(--cnav-dim);cursor:pointer;display:grid;place-items:center}
.cnav .refresh:hover,.cnav .settings:hover{background:var(--cnav-raise);color:var(--cnav-ink);transform:translateY(-1px)}
.cnav .refresh:disabled{cursor:default;opacity:.45}
.cnav .refresh[aria-busy=true] svg{animation:cnav-spin .7s linear infinite}
.cnav .refresh svg,.cnav .settings svg{width:16px;height:16px;fill:none;stroke:currentColor;
  stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.cnav .settings{transition:background .13s ease,color .13s ease,transform .13s ease;text-decoration:none}
.cnav .settings.on{background:var(--cnav-raise);color:#fff;box-shadow:inset 0 -2px 0 var(--cnav-accent)}
.console-icon{display:inline-block;width:18px;height:18px;flex:none;fill:none;stroke:currentColor;
  stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round;vertical-align:-.2em}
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

/* The bar held everything at full size down to 900px and then dropped six
   things at once — which is 140px after the wordmark had already started
   printing itself across the tabs. It sheds one thing at a time now, least
   important first, and nothing overlaps or overflows at any width.

   The steps are sized for eight tabs and a project name at its 200px cap
   (measured: the bar needs 1307px + the name at full size, counting the
   clock's gap, 1025px + the name after the second step, 833px + the name
   after the third, about 742px + the name after the fourth), so each step
   begins where the one above it would stop fitting. Below about 800px a long
   name leaves the tabs scrolling in their strip, as they do on a phone.

   First to go: the clock, on its own as soon as the tabs need its room (see
   `.tick`), and always below 1340px. The refresh control beside it stays, and
   that is the one you act on; the seconds are only ever confirmation. */
@media (max-width:1340px){
  .cnav .tick{display:none}
  .cnav .tick+.refresh{margin-inline-start:auto}
}
/* Then the two words that are not the name, and the assistant's label. */
@media (max-width:1510px){
  .cnav .cnav-in{gap:16px;padding:0 20px}
  .cnav .brand span{display:none}
  .cnav .tabs a{padding:0 10px}
  .cnav .assistant-toggle span{display:none}
  .cnav .assistant-toggle{width:30px;padding:6px}
}
/* Then the environment names. The switch keeps its two lit dots and its colour,
   which is what carries "you are pointed at production". */
@media (max-width:1224px){
  .cnav .cnav-in{gap:14px;padding:0 12px}
  .cnav .tabs a{padding:0 9px;font-size:13px}
  .cnav .envsw a{padding:6px 9px}
  .cnav .envsw a span{display:none}
}
/* Then the picker's words; its icon and accessible name stay. */
@media (max-width:1032px){
  .cnav .project-picker>summary>span{display:none}
  .cnav .brand b{max-width:110px}
}
@media (max-width:860px){
  .cnav .tabs a{padding:0 7px;font-size:12.5px}
  .cnav .brand b{max-width:90px}
}
@media (max-width:620px){
  .cnav .cnav-in{gap:6px}
  .cnav .brand b{max-width:70px;overflow:hidden;text-overflow:ellipsis}
  .cnav .project-picker>summary{margin-inline-start:0}
  .cnav .project-panel{position:fixed;inset-inline:12px;top:calc(var(--cnav-h) + 8px);width:auto}
  .cnav .tabs a{padding:0 7px;font-size:12.5px}
  .cnav .envsw a{padding:6px}
  /* Below this the eight tabs do not fit at any padding and scroll in their
     strip (the rule beside `.tabs` above). */
}
@media (max-width:520px){
  .cnav .brand b{display:none}
  .cnav .tabs a{padding:0 4px;font-size:11.5px}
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

CSS += """
/* The assistant is shared chrome, not a ninth destination. */
.cnav .assistant-toggle{box-sizing:border-box;align-self:center;display:flex;align-items:center;gap:7px;
  min-height:34px;padding:6px 9px;border:1px solid transparent;border-radius:7px;background:transparent;
  color:var(--cnav-dim);font:600 12px/1 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;cursor:pointer}
.cnav .assistant-toggle:hover,.cnav .assistant-toggle[aria-expanded=true]{background:var(--cnav-raise);color:var(--cnav-ink)}
.cnav .assistant-toggle svg{width:16px;height:16px}.assistant-dock{position:fixed;z-index:90;inset-inline-end:18px;bottom:18px;
  width:min(410px,calc(100vw - 24px));height:min(620px,calc(100vh - 92px));display:flex;flex-direction:column;
  border:1px solid #303847;border-radius:14px;background:#181d26;color:#edf0f6;
  box-shadow:0 22px 60px -24px rgba(0,0,0,.95);font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
.assistant-dock[hidden]{display:none}.assistant-dock-head{display:flex;align-items:center;gap:10px;padding:13px 14px;border-bottom:1px solid #303847}
.assistant-dock-identity{display:grid;min-width:0}.assistant-dock-head strong{font-size:14px}.assistant-dock-head small{max-width:285px;color:#abb5c7;font-size:10.5px;line-height:1.35}.assistant-dock-page{margin-inline-start:auto;color:#abb5c7;font-size:11px}.assistant-dock-close{padding:5px;border:0;background:transparent;color:#abb5c7;cursor:pointer}
.assistant-dock-messages{flex:1;overflow:auto;padding:15px}.assistant-message{max-width:92%;margin:0 0 14px;white-space:pre-wrap;overflow-wrap:anywhere}
.assistant-message.user{margin-inline-start:auto;padding:9px 11px;border-radius:12px 12px 3px 12px;background:#29243a}
.assistant-message.agent{color:#edf0f6}.assistant-message.error{color:#ffb2af}.assistant-empty{color:#abb5c7}
.assistant-action{margin:0 0 14px;padding:12px;border:1px solid #574a7d;border-radius:10px;background:#211e2d}
.assistant-action strong{display:block;margin-bottom:8px}.assistant-action-fields{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:5px 10px;margin:0 0 11px}
.assistant-action-fields dt{color:#abb5c7;font-size:11px}.assistant-action-fields dd{margin:0;overflow-wrap:anywhere;color:#edf0f6;font-size:12px;white-space:pre-wrap}
.assistant-action-fields dd.command{font-family:ui-monospace,SFMono-Regular,Consolas,monospace}
.assistant-action-controls{display:flex;gap:7px}.assistant-dock button,.assistant-dock textarea{font:inherit}.assistant-action button,.assistant-dock-cancel{
  min-height:34px;padding:6px 10px;border:1px solid #3a4252;border-radius:6px;background:transparent;color:#edf0f6;cursor:pointer}
.assistant-action button.approve{border-color:#a68aff;background:#a68aff;color:#171025;font-weight:650}
.assistant-action button:disabled{opacity:.55;cursor:wait}.assistant-doc{display:flex;align-items:center;gap:7px;margin:0 0 14px;color:#cbbcff}
.assistant-dock-state{min-height:25px;padding:0 14px;color:#abb5c7;font-size:11px}.assistant-dock-compose{padding:12px 14px 14px;border-top:1px solid #303847}
.assistant-dock-compose textarea{box-sizing:border-box;width:100%;min-height:54px;max-height:150px;resize:vertical;padding:9px 10px;
  border:1px solid #3a4252;border-radius:8px;background:#10151d;color:#edf0f6}.assistant-dock-compose textarea:focus-visible,
.assistant-dock button:focus-visible,.assistant-dock a:focus-visible,.cnav .assistant-toggle:focus-visible{outline:3px solid #c1adff;outline-offset:2px}
.assistant-compose-actions{display:flex;justify-content:flex-end;gap:8px;margin-top:8px}.assistant-send{min-height:34px;padding:6px 11px;border:1px solid #a68aff;
  border-radius:6px;background:#a68aff;color:#171025;font-weight:650;cursor:pointer}.assistant-unavailable{padding:24px;color:#cbd2df}.assistant-unavailable a{color:#cbbcff}
@media(max-width:980px){.assistant-dock{inset-inline-end:12px;bottom:12px}}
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
    ("/scripts", "Run", "scripts"),
    ("/skills", "Skills", "skills"),
    ("/qa", "QA cases", "qa"),
    ("/tasks", "Tasks", "tasks"),
    ("/notes", "Notes", "notes"),
    ("/docs", "Docs", "docs"),
    ("/logs", "Logs", "logs"),
]

def items() -> list:
    """The tabs this project shows."""
    return list(ITEMS)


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

from ..core import icons
from ..core import project
from . import web_assets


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
        for href, label, key in items()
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
                   'travels with you to Home, Logs and Run."')
    import os
    picker=(
        '<div class="brand-area"><a class="brand" href="/"><b>%s</b><span>console</span></a>'
        '<details class="project-picker" id="project-picker"><summary aria-label="Switch project" title="Switch project"><span>Switch project</span>'
        '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m8 10 4 4 4-4"/></svg></summary>'
        '<div class="project-panel"><strong>Projects</strong>'
        '<a class="all-projects" href="%s">Add project</a>'
        '<div id="project-picker-list" aria-label="Saved projects"></div>'
        '<p id="project-picker-status" role="status"></p>'
        '</div></details></div>' %
        (html.escape(project.NAME),html.escape(os.environ.get('CADDIE_HUB_URL','http://localhost:7777/').rstrip('/') + '/projects',quote=True)))
    dialog=''
    page_label=next((label for _,label,key in ITEMS if key==active),'Settings' if active=='settings' else active.title())
    dock=(
        '<aside class="assistant-dock" id="assistant-dock" hidden aria-label="Assistant">'
        '<div class="assistant-dock-head"><div class="assistant-dock-identity"><strong id="assistant-name">Assistant</strong>'
        '<small id="assistant-capability"></small></div>'
        '<span class="assistant-dock-page">%s</span><button class="assistant-dock-close" type="button">Close</button></div>'
        '<div class="assistant-dock-messages" id="assistant-messages" role="log" aria-live="polite"></div>'
        '<div class="assistant-dock-state" id="assistant-state"></div><div id="assistant-entry"></div></aside>' % html.escape(page_label))
    # Voice capture: a button fixed bottom-right on every project page. The
    # page key tells the router where the person was when they spoke.
    capture = (
        '<link rel="stylesheet" href="%s">' % web_assets.VOICE_CAPTURE_CSS
        + '<script src="%s" defer data-page="%s"></script>'
        % (web_assets.VOICE_CAPTURE_JS, html.escape(active, quote=True)))
    return (
        '<header class="cnav%s"><div class="cnav-in">'
        '%s'
        '<nav class="tabs" aria-label="Console sections">%s</nav>'
        '<span class="tick" id="tick" role="status" aria-live="polite"></span>'
        '<button class="refresh" id="console-refresh" type="button" '
        'aria-label="Refresh this page" title="Refresh this page" disabled>'
        '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 7a9 9 0 0 0-15-1L2 9"/>'
        '<path d="M2 3v6h6M4 17a9 9 0 0 0 15 1l3-3M22 21v-6h-6"/></svg></button>'
        '<div class="envsw%s" id="envsw"%s>%s</div>'
        '<button class="assistant-toggle" id="assistant-toggle" type="button" aria-expanded="false" aria-controls="assistant-dock">'
        '<svg viewBox="0 0 24 24" aria-hidden="true">%s</svg><span>Assistant</span></button>'
        '<a class="settings%s" href="/settings%s" aria-label="Settings" title="Settings">'
        '<svg viewBox="0 0 24 24" aria-hidden="true">%s</svg></a>'
        "</div></header>%s%s%s%s" % (
            " prod" if env == "Production" else "",
            picker, links, swclass, swtitle, switch, icons.GLYPHS["connect"],
            " on" if active == "settings" else "", suffix, icons.GLYPHS["settings"],
            dialog, dock, icons.SCRIPT + SCRIPT, capture)
    )


# Remembering the choice, and keeping the switch pointing at the page you are
# on. Inline and tiny because every page injects the bar and none of them
# should have to know the switch exists.
SCRIPT = """
<script>
(function () {
  var picker=document.getElementById('project-picker');
  if(!picker)return;
  var list=document.getElementById('project-picker-list'),status=document.getElementById('project-picker-status');
  function notice(text,error){status.textContent=text;status.classList.toggle('error',!!error)}
  async function json(url,body){var response=await fetch(url,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.assign({},window.CONSOLE_IDENTITY,body))}:{});var result=await response.json();if(!response.ok)throw new Error(result.error||'Could not load projects.');return result}
  async function load(){notice('Loading projects…');try{var result=await json('/api/v1/supervised/projects');list.replaceChildren();result.projects.forEach(function(item){var button=document.createElement('button'),name=document.createElement('strong'),path=document.createElement('span');button.type='button';button.className='saved-project';name.textContent=item.name+(item.current?' · Current':'');path.textContent=item.root;button.append(name,path);button.disabled=item.current||item.status==='missing';button.addEventListener('click',function(){openProject({root:item.root},button)});list.append(button)});notice('')}catch(error){notice(error.message,true)}}
  async function openProject(values,button){button.disabled=true;notice('Opening project…');try{var preview=await json('/api/v1/supervised/project.preview?'+new URLSearchParams(values));var result=await json('/api/v1/supervised/project.open',{root:preview.root,name:preview.name,digest:preview.digest,initialize:!preview.initialized});for(var attempt=0;attempt<40;attempt++){result=await json('/api/v1/supervised/project.status?id='+encodeURIComponent(result.id));if(result.status==='ready'){location.assign(result.url);return}if(result.status!=='starting')throw new Error('Could not open this project. Check its folder and try again.');await new Promise(function(resolve){setTimeout(resolve,300)})}throw new Error('This project is taking longer to start. Try again.')}catch(error){notice(error.message,true);button.disabled=false}}
  picker.addEventListener('toggle',function(){if(picker.open)load()});
  document.addEventListener('click',function(event){
    if(picker.open&&!picker.contains(event.target))picker.open=false;
  },true);
  document.addEventListener('keydown',function(event){
    if(event.key==='Escape'&&picker.open){
      picker.open=false;
      picker.querySelector('summary').focus();
      event.preventDefault();
      event.stopPropagation();
    }
  });
})();
(function () {
  var KEY = (window.CADDIE_PROJECT_PREFIX||'')+'console.env';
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
// When the tab strip has to scroll, start it with this page's tab in view.
(function () {
  var strip = document.querySelector('.cnav .tabs');
  var on = strip && strip.querySelector('a.on');
  if (!on || strip.scrollWidth <= strip.clientWidth) return;
  var a = on.getBoundingClientRect(), box = strip.getBoundingClientRect();
  strip.scrollLeft += (a.left + a.width / 2) - (box.left + box.width / 2);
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
    var pending = null;
    handler = function () {
      if (pending) return pending;
      pending = Promise.resolve().then(next).then(function (result) {
        if (result !== false) updated();
        return result;
      }).finally(function () { pending = null; });
      return pending;
    };
    button.disabled = false;
    return handler;
  }
  button.addEventListener('click', async function () {
    if (!handler || running) return;
    running = true;
    // Disabling the button while it works drops focus to the page; it is given
    // back below so a keyboard user (or a dialog the refresh asks) lands here.
    var hadFocus = document.activeElement === button;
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
      var active = document.activeElement;
      if (hadFocus && (!active || active === document.body)) button.focus({preventScroll: true});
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
(function () {
  var toggle=document.getElementById('assistant-toggle'),dock=document.getElementById('assistant-dock');
  if(!toggle||!dock)return;
  var messages=document.getElementById('assistant-messages'),state=document.getElementById('assistant-state'),entry=document.getElementById('assistant-entry');
  var call=null,source=null,started=0,timer=null,client='',session=null,history=[];
  var OPEN=((window.CADDIE_PROJECT_PREFIX||'')+'console.assistant.open'),SESSIONS=((window.CADDIE_PROJECT_PREFIX||'')+'console.assistant.sessions'),HISTORY=((window.CADDIE_PROJECT_PREFIX||'')+'console.assistant.history');
  function load(key,fallback){try{return JSON.parse(localStorage.getItem(key))||fallback}catch(e){return fallback}}
  function save(key,value){try{localStorage.setItem(key,JSON.stringify(value))}catch(e){}}
  function escapeText(value){var span=document.createElement('span');span.textContent=String(value);return span.innerHTML}
  function remember(role,text){history.push({role:role,text:String(text).slice(0,12000)});history=history.slice(-30);save(HISTORY,history)}
  function message(role,text,rememberIt){var node=document.createElement('div');node.className='assistant-message '+role;node.textContent=text;messages.appendChild(node);messages.scrollTop=messages.scrollHeight;if(rememberIt!==false)remember(role,text);return node}
  function renderHistory(){messages.replaceChildren();history=load(HISTORY,[]);history.forEach(function(item){message(item.role,item.text,false)});if(!history.length){var empty=document.createElement('div');empty.className='assistant-empty';empty.textContent='Ask about this page or tell me what to do.';messages.appendChild(empty)}}
  function setOpen(open){dock.hidden=!open;toggle.setAttribute('aria-expanded',String(open));save(OPEN,open);if(open)entry.querySelector('textarea')?.focus()}
  toggle.addEventListener('click',function(){setOpen(dock.hidden)});dock.querySelector('.assistant-dock-close').addEventListener('click',function(){setOpen(false)});
  function status(text){state.textContent=text||''}
  function finish(text){if(source)source.close();source=null;call=null;clearInterval(timer);timer=null;entry.querySelector('[data-send]')?.removeAttribute('disabled');var cancel=entry.querySelector('[data-cancel]');if(cancel)cancel.hidden=true;status(text||'')}
  function reviewFields(review){var fields=[];function add(label,value,kind){if(value===undefined||value===null||value===''||(Array.isArray(value)&&!value.length))return;fields.push({label:label,value:Array.isArray(value)?value.join(', '):String(value),kind:kind||''})}
    if(review.command){add('Command',review.command,'command');add('Working directory',review.cwd,'command');add('Environment',review.environment);return fields}
    if(review.card&&typeof review.card==='object'){add('Title',review.card.title);add('Notes',review.card.notes);add('Kind',review.card.kind);add('Priority',review.card.priority);add('Column',review.card.status);add('Cases',review.card.cases);add('Owner',review.card.owner);return fields}
    if(review.action==='card.move'){add('Card',review.card);add('From',review.from);add('To',review.to);return fields}
    if(review.action==='qa.record'){add('Case',review.case);add('Run',review.run);add('Environment',review.environment);add('Status',review.status);add('Note',review.note);return fields}
    Object.keys(review).forEach(function(key){if(!['digest','restore_notice','action','title'].includes(key))add(key.replaceAll('_',' '),review[key])});return fields}
  function reviewMarkup(review){return '<dl class="assistant-action-fields">'+reviewFields(review).map(function(field){return '<dt>'+escapeText(field.label)+'</dt><dd class="'+field.kind+'">'+escapeText(field.value)+'</dd>'}).join('')+'</dl>'}
  function actionCard(item){var box=document.createElement('section');box.className='assistant-action';box.dataset.action=item.action;
    box.innerHTML='<strong>'+escapeText(item.review.title)+'</strong>'+reviewMarkup(item.review)+'<div class="assistant-action-controls"><button class="approve">Approve</button><button>Refuse</button></div>';
    box.querySelectorAll('button').forEach(function(button,index){
      button.addEventListener('click',async function(){
        box.querySelectorAll('button').forEach(function(b){b.disabled=true});status(index?'Refusing…':'Running…');
        try{var response=await fetch('/api/agent/action/decision',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.assign({},window.CONSOLE_IDENTITY,{call:call,action:item.action,approved:index===0}))});var result=await response.json();if(!response.ok||result.error)throw Error(result.error||response.status);box.querySelector('.assistant-action-controls').textContent=index?'Refused':'Approved';status(index?'Refused':'Action running')}
        catch(error){box.querySelectorAll('button').forEach(function(b){b.disabled=false});message('error',error.message);status('Action failed')}
      });
    });
    messages.appendChild(box);messages.scrollTop=messages.scrollHeight;
  }
  function connect(answer){
    source=new EventSource('/api/agent/stream?call='+encodeURIComponent(call));
    source.addEventListener('session',function(event){var item=JSON.parse(event.data),sessions=load(SESSIONS,{});session=item.session_id;sessions[client]=session;save(SESSIONS,sessions)});
    source.addEventListener('text_delta',function(event){var text=JSON.parse(event.data).text;answer.textContent+=text;messages.scrollTop=messages.scrollHeight;status('Answering · '+Math.floor((Date.now()-started)/1000)+'s')});
    source.addEventListener('tool_activity',function(event){var item=JSON.parse(event.data),label=String(item.name||'Tool').replace(/^mcp__dock__/,'').replaceAll('_',' ');status(item.status==='started'?label+'…':'Answering…')});
    source.addEventListener('action_proposal',function(event){actionCard(JSON.parse(event.data));status('Waiting for you')});
    source.addEventListener('action_result',function(event){var item=JSON.parse(event.data),box=messages.querySelector('[data-action="'+CSS.escape(item.action)+'"]'),value=item.result&&item.result.result;if(box&&item.status==='approved'&&value){var target=value.run||value,link=document.createElement('a');if(target.id){link.className='assistant-doc';link.href=value.run?'/scripts?run='+encodeURIComponent(target.id):'/tasks#'+encodeURIComponent(target.id);link.textContent=(value.run?'Run ':'Card ')+target.id;box.appendChild(link)}}status(item.status==='approved'?'Action complete':item.status==='refused'?'Refused':'Action failed')});
    source.addEventListener('open_document',function(event){var item=JSON.parse(event.data),link=document.createElement('a');link.className='assistant-doc';link.href=item.href;link.innerHTML=ConsoleIcons.icon('docs')+'<span>Open '+escapeText(item.path)+'</span>';messages.appendChild(link)});
    source.addEventListener('finished',function(){remember('agent',answer.textContent);finish('Done · '+Math.floor((Date.now()-started)/1000)+'s')});
    source.addEventListener('error',function(event){if(!event.data){if(call)finish('Connection lost');return}var item=JSON.parse(event.data);message('error',item.message);finish('Could not finish')});
  }
  async function send(event){event.preventDefault();var textarea=entry.querySelector('textarea'),prompt=textarea.value.trim();if(!prompt||call)return;messages.querySelector('.assistant-empty')?.remove();message('user',prompt);textarea.value='';entry.querySelector('[data-send]').disabled=true;entry.querySelector('[data-cancel]').hidden=false;started=Date.now();status('Connecting · 0s');timer=setInterval(function(){status('Working · '+Math.floor((Date.now()-started)/1000)+'s')},1000);var answer=message('agent','',false);
    try{var response=await fetch('/api/agent/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.assign({},window.CONSOLE_IDENTITY,{dock:true,prompt:prompt,client:client,session_id:session,page:{name:document.title,path:location.pathname+location.search}}))});var result=await response.json();if(!response.ok||result.error)throw Error(result.error||response.status);call=result.call;connect(answer)}catch(error){answer.remove();message('error',error.message);finish('Could not start')}}
  async function cancel(){if(!call)return;var current=call;await fetch('/api/agent/cancel',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.assign({},window.CONSOLE_IDENTITY,{call:current}))});finish('Cancelled')}
  async function setup(){renderHistory();setOpen(load(OPEN,false)===true);try{var response=await fetch('/api/v1/project/settings?check_model=0'),data=await response.json();var capability=data.capability||{};client=data.client;document.getElementById('assistant-name').textContent=data.client_label||'Assistant';document.getElementById('assistant-capability').textContent='Reads console state and proposes listed actions. No file edits or arbitrary commands.';session=load(SESSIONS,{})[client]||null;if(!capability.available||!capability.authenticated){entry.innerHTML='<div class="assistant-unavailable">'+(capability.available?'Sign in to '+escapeText(data.client_label)+'.':'No assistant connected.')+' <a href="/settings">Settings</a></div>';messages.replaceChildren();status('');return}entry.innerHTML='<form class="assistant-dock-compose"><textarea maxlength="22000" required aria-label="Message '+escapeText(data.client_label)+'" placeholder="Ask or act…"></textarea><div class="assistant-compose-actions"><button class="assistant-dock-cancel" type="button" data-cancel hidden>Cancel</button><button class="assistant-send" data-send>Send</button></div></form>';entry.querySelector('form').addEventListener('submit',send);entry.querySelector('[data-cancel]').addEventListener('click',cancel)}catch(error){entry.innerHTML='<div class="assistant-unavailable">Assistant unavailable. <a href="/settings">Settings</a></div>';messages.replaceChildren()}}
  setup();
})();
</script>
"""
