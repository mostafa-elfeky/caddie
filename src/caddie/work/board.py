"""The board's page.

Server-rendered so that opening the port is the whole setup — no build step, no
node, no bundle. The catalogue, the selected run and the execution history are
embedded as JSON and the page filters and records against them.

Two different questions are on this page and they are kept visually apart. The
*run* answers "what did this round prove". The *history* answers "has this case
ever been executed, when, by whom, and did it pass then" — across every run in
`.console/qa/runs/`. A board that only knows the current run will call a
case that has passed in every round for a year "not run", which is how a green
release gets built on nothing.
"""

from __future__ import annotations

import html
import json

from ..core import project
from ..serving import nav
from . import tasks

CSS = """
/* One palette for the whole console. The Scripts and Home pages are this dark
   set of neutrals with a violet accent, and this page used to be a light green
   one that followed the viewer's scheme — two tabs of one tool that looked like
   two different products. These are the same tokens now, named the way this
   page names them, so switching tab changes the content and nothing else.

   Status and lane colours stay distinct because they carry meaning: a PASS must
   not read like a FAIL. They are tuned for this ground rather than inherited
   from the old light theme. */
:root{
  color-scheme:dark;
  --ground:#0e1014;--surface:#15181f;--surface-2:#1b1f28;
  --ink:#e6e8ee;--ink-2:#b3bacb;--muted:#8b93a7;
  --line:#262b36;--line-2:#333a48;
  --accent:#8b5cf6;--accent-soft:#241d3b;
  --business:#f0a3c4;--business-bg:#2e1b26;
  --ux:#e5b160;--ux-bg:#2f2415;
  --functional:#9ec4e0;--functional-bg:#1b2833;
  --unlaned:#8b93a7;--unlaned-bg:#20242e;
  --pass:#34d399;--pass-bg:#12291f;
  --fail:#f87171;--fail-bg:#2c1a1c;
  --blocked:#fbbf24;--blocked-bg:#2b2313;
  --shadow:0 1px 2px rgba(0,0,0,.4),0 10px 30px -18px rgba(0,0,0,.85);
}
*{box-sizing:border-box}
body{margin:0;background:var(--ground);color:var(--ink);
  font-family:"IBM Plex Sans",system-ui,-apple-system,"Segoe UI",sans-serif;
  font-size:15px;line-height:1.6;-webkit-font-smoothing:antialiased}
/* Wide on purpose: the content here is step tables and evidence notes, which
   are read across, not down. Prose keeps its own ch-based caps so the lede and
   objectives never stretch past a comfortable measure. */
.wrap{max-width:var(--console-page);margin:0 auto;padding:0 30px 96px}

header.top{border-bottom:1px solid var(--line);background:var(--surface)}
.top .wrap{padding-top:34px;padding-bottom:26px}
/* The summary is two panels because there are two questions, and each gets one
   meter over the same 168 cases. A figure is a button: the number you are
   worried about is the filter for the cases behind it. */
/* -- what to pick up next --------------------------------------------------
   A numbered list, because the order is the point: the thing to do first is
   the thing at the top. */
.next{margin:0;padding:0 0 0 26px;display:flex;flex-direction:column;gap:9px}
.next li{padding-left:4px}
.next li::marker{font-family:"IBM Plex Mono",monospace;font-size:11px;color:var(--muted)}
.next li>*{vertical-align:middle}
.nid{font-family:"IBM Plex Mono",monospace;font-size:11.5px;font-weight:600;color:var(--accent);
  text-decoration:none;margin-right:8px}
.nid:hover{text-decoration:underline}
.np{font-style:normal;font-family:"IBM Plex Mono",monospace;font-size:9.5px;letter-spacing:.1em;
  color:var(--muted);border:1px solid var(--line-2);border-radius:2px;padding:1px 4px;
  margin-right:8px}
.nt{font-size:14px;color:var(--ink)}
.nh{font-family:"IBM Plex Mono",monospace;font-size:10px;letter-spacing:.08em;
  text-transform:uppercase;color:var(--muted);margin-left:8px;white-space:nowrap}
.dfoot code{font-family:"IBM Plex Mono",monospace;font-size:10.5px;color:var(--ink-2);
  background:var(--surface);border:1px solid var(--line);border-radius:2px;padding:1px 4px}
/* The case the dialog sent you to, so you can see which one it meant. */
.case.hit{outline:2px solid var(--accent);outline-offset:3px}
.addbtn.ghost{color:var(--muted)}
.addbtn.ghost span{color:var(--muted);font-size:10px}
.addbtn.ghost:hover{border-color:var(--accent);color:var(--accent)}
.addbtn.ghost:hover span{color:var(--accent)}
.act{display:flex;align-items:center;gap:7px}

/* The header's right column is where each board's create action lives: a run
   on the QA side, a card on the task side. Same slot, same weight. */
.addbtn{display:inline-flex;align-items:center;gap:8px;padding:9px 16px;
  font-family:"IBM Plex Mono",monospace;font-size:11.5px;letter-spacing:.1em;
  text-transform:uppercase;border:1px solid var(--line);border-radius:3px;
  background:var(--surface-2);color:var(--ink)}
.addbtn span{font-size:15px;line-height:1;color:var(--accent)}
.addbtn:hover{border-color:var(--accent);color:var(--accent)}
/* Both boards make one checkable claim about themselves. It is a line, not a box. */
.headnote{margin:14px 0 0;font-family:"IBM Plex Mono",monospace;font-size:11px;
  letter-spacing:.02em;line-height:1.6}
.headnote{color:var(--fail)}
.panels{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:24px}
@media (max-width:760px){.panels{grid-template-columns:1fr}}
.panel{border:1px solid var(--line);border-radius:3px;background:var(--surface-2);
  padding:13px 15px 12px}
.ptitle{margin:0 0 10px;font-family:"IBM Plex Mono",monospace;font-size:10px;letter-spacing:.12em;
  text-transform:uppercase;font-weight:600;color:var(--ink);display:flex;gap:8px;
  align-items:baseline;flex-wrap:wrap}
.ptitle span{font-weight:400;letter-spacing:.03em;text-transform:none;color:var(--muted);
  font-family:"IBM Plex Sans",sans-serif;font-size:11.5px}
.meter{display:flex;height:7px;border-radius:99px;overflow:hidden;background:var(--line)}
.meter i{display:block;min-width:2px}
.meter i.PASS{background:var(--pass)}
.meter i.FAIL{background:var(--fail)}
.meter i.BLOCKED{background:var(--blocked)}
.meter i.none{background:var(--line-2)}
.meter i.todo{background:var(--line-2)}
.meter i.backlog{background:var(--muted)}
.meter i.doing{background:var(--functional)}
.meter i.testing{background:var(--ux)}
.meter i.review{background:var(--blocked)}
.meter i.done{background:var(--pass)}
.figs .f-bug b{color:var(--fail)}
.figs .f-doing b{color:var(--functional)}
.figs .f-testing b{color:var(--ux)}
.figs .f-review b{color:var(--blocked)}
.figs .f-backlog b{color:var(--muted)}
.figs .f-done b{color:var(--pass)}
.figs{display:flex;flex-wrap:wrap;gap:5px;margin:11px 0 0;padding:0;list-style:none}
.figs button{display:flex;align-items:baseline;gap:6px;padding:4px 9px;text-transform:none;
  letter-spacing:.01em;font-family:"IBM Plex Sans",sans-serif;font-size:12px;
  background:var(--surface);color:var(--muted)}
.figs button b{font-family:Archivo,sans-serif;font-size:16px;font-weight:700;letter-spacing:-.02em;
  font-variant-numeric:tabular-nums;color:var(--ink)}
.figs .f-PASS b{color:var(--pass)}
.figs .f-FAIL b{color:var(--fail)}
.figs .f-BLOCKED b{color:var(--blocked)}
.figs button[aria-pressed="true"]{background:var(--ink);border-color:var(--ink);color:var(--ground)}
.figs button[aria-pressed="true"] b{color:var(--ground)}
.figs button.zero{opacity:.5}
.pnote{margin:10px 0 0;font-family:"IBM Plex Mono",monospace;font-size:10.5px;letter-spacing:.03em;
  color:var(--muted)}
/* -- the filter bar --------------------------------------------------------
   Twelve chips in two rows were a permanent price paid for a control most
   visits never touch. The bar now shows only what is actually filtering — as
   chips you can take off one at a time — and keeps the rest a click away. */
.bar{position:sticky;top:0;z-index:20;background:var(--ground);
  border-bottom:1px solid var(--line)}
.bar .wrap{padding-bottom:0;display:flex;flex-direction:column}
.row{display:flex;flex-wrap:wrap;gap:7px;align-items:center}
.row.lead{padding:9px 0;gap:9px}
.fbtn{display:inline-flex;align-items:center;gap:7px;padding:6px 11px 6px 9px}
.fbtn .chev{width:0;height:0;border-left:4px solid currentColor;
  border-top:3.5px solid transparent;border-bottom:3.5px solid transparent;
  transition:transform .12s ease;transform-origin:35% 50%}
.fbtn[aria-expanded="true"]{border-color:var(--accent);color:var(--accent)}
.fbtn[aria-expanded="true"] .chev{transform:rotate(90deg)}
.fbtn b{font-family:Archivo,sans-serif;font-size:11px;font-weight:700;letter-spacing:0;
  color:var(--ground);background:var(--accent);border-radius:9px;padding:1px 6px}
/* An active filter is worth seeing without opening the panel that set it. */
.chips{display:flex;flex-wrap:wrap;gap:5px;align-items:center}
.chip{display:inline-flex;align-items:center;gap:6px;padding:5px 7px 5px 9px;
  border:1px solid var(--accent);border-radius:2px;color:var(--accent);
  background:transparent;font-family:"IBM Plex Mono",monospace;font-size:11px;
  letter-spacing:.05em;text-transform:uppercase}
.chip i{font-style:normal;color:var(--muted);letter-spacing:.1em;font-size:9.5px}
.chip span{font-size:13px;line-height:1;opacity:.75;margin-top:-1px}
.chip:hover{border-color:var(--fail);color:var(--fail)}
.chip.clear{border-style:dashed;border-color:var(--line-2);color:var(--muted)}
.chip.clear:hover{border-color:var(--fail);color:var(--fail)}
.fpanel{display:flex;flex-direction:column;gap:9px;padding:14px 0 16px;
  border-top:1px solid var(--line)}
.fpanel .grp{align-items:flex-start}
/* The labels line up in their own column, so the eye reads the facets down
   the left and the values across. */
.fpanel .grp>i{font-style:normal;font-family:"IBM Plex Mono",monospace;font-size:9.5px;
  letter-spacing:.12em;text-transform:uppercase;color:var(--muted);
  flex:0 0 72px;padding-top:7px}
.grp.runs{margin-left:auto;gap:6px}
.grp.runs select{max-width:290px}
.grp{display:flex;gap:5px;flex-wrap:wrap;align-items:center}
button,select,input{font-family:"IBM Plex Mono",monospace;font-size:11.5px;font-weight:500;
  letter-spacing:.05em;color:var(--ink-2);background:var(--surface);
  border:1px solid var(--line-2);border-radius:2px;padding:6px 10px}
button{text-transform:uppercase;cursor:pointer}
button:hover{border-color:var(--accent);color:var(--accent)}
button[aria-pressed="true"]{background:var(--ink);border-color:var(--ink);color:var(--ground)}
button:focus-visible,select:focus-visible,input:focus-visible,a:focus-visible{
  outline:2px solid var(--accent);outline-offset:2px}
.shown{margin-left:auto;font-family:"IBM Plex Mono",monospace;font-size:11.5px;
  color:var(--muted);font-variant-numeric:tabular-nums}
.group{margin-top:36px}
.ghead{display:flex;align-items:baseline;gap:10px;padding-bottom:9px;
  border-bottom:2px solid var(--ink);margin-bottom:14px}
.ghead h2{font-family:Archivo,sans-serif;font-size:18px;font-weight:600;
  letter-spacing:-.01em;margin:0}
.slash{color:var(--muted);font-weight:500}
.gcount{margin-left:auto;font-family:"IBM Plex Mono",monospace;font-size:12px;color:var(--muted)}
.case{display:flex;background:var(--surface);border:1px solid var(--line);border-radius:3px;
  margin-bottom:9px;box-shadow:var(--shadow);overflow:hidden;scroll-margin-top:66px}
.stripe{width:4px;flex:0 0 4px;background:var(--unlaned)}
.stripe.lane-Business{background:var(--business)}
.stripe.lane-UX{background:var(--ux)}
.stripe.lane-Functional{background:var(--functional)}
.case .body{padding:14px 20px 12px;flex:1 1 auto;min-width:0}
.meta{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px}
.cid{font-family:"IBM Plex Mono",monospace;font-size:11.5px;font-weight:600;
  letter-spacing:.03em;color:var(--accent);text-decoration:none}
.cid:hover{text-decoration:underline}
.pill{font-family:"IBM Plex Mono",monospace;font-size:10px;font-weight:600;letter-spacing:.09em;
  text-transform:uppercase;padding:3px 7px;border-radius:2px;
  background:var(--unlaned-bg);color:var(--unlaned)}
.pill.lane-Business{background:var(--business-bg);color:var(--business)}
.pill.lane-UX{background:var(--ux-bg);color:var(--ux)}
.pill.lane-Functional{background:var(--functional-bg);color:var(--functional)}
.prio{font-family:"IBM Plex Mono",monospace;font-size:10px;font-weight:600;letter-spacing:.08em;
  color:var(--muted);border:1px solid var(--line-2);padding:2px 6px;border-radius:2px}
.prio.p-P0{color:var(--fail);border-color:var(--fail)}
.verdicts{margin-left:auto;display:flex;gap:4px;flex-wrap:wrap;justify-content:flex-end;
  align-items:center}
.verdicts em{font-style:normal;font-family:"IBM Plex Mono",monospace;font-size:9.5px;
  letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.v{font-family:"IBM Plex Mono",monospace;font-size:10px;font-weight:600;letter-spacing:.06em;
  padding:3px 7px;border-radius:2px}
.v.PASS{background:var(--pass-bg);color:var(--pass)}
.v.FAIL{background:var(--fail-bg);color:var(--fail)}
.v.BLOCKED{background:var(--blocked-bg);color:var(--blocked)}
.case h3{font-family:Archivo,sans-serif;font-size:16.5px;font-weight:600;letter-spacing:-.012em;
  line-height:1.3;margin:0 0 5px;text-wrap:balance}
.obj{margin:0;color:var(--ink-2);font-size:14.5px;max-width:88ch}
/* "Has this ever run" — the line that makes the board a record and not a list. */
.ran{margin:9px 0 0;font-family:"IBM Plex Mono",monospace;font-size:11.5px;
  color:var(--ink-2);display:flex;align-items:center;gap:7px;flex-wrap:wrap}
.ran .dot{width:6px;height:6px;border-radius:50%;background:var(--muted);flex:0 0 6px}
.ran.s-PASS .dot{background:var(--pass)}
.ran.s-FAIL .dot{background:var(--fail)}
.ran.s-BLOCKED .dot{background:var(--blocked)}
.ran b{font-weight:600}
.ran.s-PASS b{color:var(--pass)}.ran.s-FAIL b{color:var(--fail)}
.ran.s-BLOCKED b{color:var(--blocked)}
.ran.never{color:var(--muted)}
.ran .sub{color:var(--muted)}
.stale{font-size:9.5px;font-weight:600;letter-spacing:.09em;text-transform:uppercase;
  padding:2px 6px;border-radius:2px;background:var(--blocked-bg);color:var(--blocked)}
/* A case's steps fold out under a rule. Scoped to the case, because it is not
   the only <details> on the page any more — the columns dropdown in the task
   bar is one too, and this rule was drawing a border across it and pushing it
   9px below every other control in the bar. */
.case details{margin-top:11px;border-top:1px solid var(--line);padding-top:9px}
.case summary{cursor:pointer;list-style:none;font-family:"IBM Plex Mono",monospace;
  font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}
.case summary::-webkit-details-marker{display:none}
.case summary span::before{content:"+ ";color:var(--accent);font-weight:600}
.case details[open] summary span::before{content:"- "}
.case summary:hover{color:var(--accent)}
.tablewrap{width:100%;max-width:100%;overflow-x:auto;margin:11px 0 0;border:1px solid var(--line);border-radius:2px}
table{border-collapse:collapse;width:100%;font-size:13.5px;min-width:520px}
th{text-align:left;font-family:"IBM Plex Mono",monospace;font-size:10px;letter-spacing:.09em;
  text-transform:uppercase;color:var(--muted);font-weight:500;background:var(--surface-2);
  padding:8px 12px;border-bottom:1px solid var(--line)}
td{padding:9px 12px;border-bottom:1px solid var(--line);vertical-align:top;color:var(--ink-2)}
tr:last-child td{border-bottom:0}
td.n,th.n{width:34px;text-align:right;font-family:"IBM Plex Mono",monospace;
  font-variant-numeric:tabular-nums;color:var(--muted)}
table.hist{min-width:640px;font-size:12.5px}
table.hist td{font-family:"IBM Plex Mono",monospace;font-size:11.5px;white-space:nowrap}
table.hist td.note{font-family:"IBM Plex Sans",sans-serif;font-size:13px;white-space:normal;
  min-width:220px}
h4{font-family:"IBM Plex Mono",monospace;font-size:10px;letter-spacing:.1em;
  text-transform:uppercase;color:var(--muted);font-weight:500;margin:15px 0 6px}
ul.pass{margin:0;padding-left:18px;font-size:13.5px;color:var(--ink-2)}
.record{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:12px;
  padding-top:12px;border-top:1px dashed var(--line)}
.record input{flex:1 1 220px;text-transform:none;letter-spacing:0;
  font-family:"IBM Plex Sans",sans-serif;font-size:13px}
.record .b-PASS:hover{border-color:var(--pass);color:var(--pass)}
.record .b-FAIL:hover{border-color:var(--fail);color:var(--fail)}
.record .b-BLOCKED:hover{border-color:var(--blocked);color:var(--blocked)}
.matrix{margin:13px 0 2px;font-size:12px;color:var(--muted);font-family:"IBM Plex Mono",monospace}
.matrix span{text-transform:uppercase;letter-spacing:.08em;font-size:10px;color:var(--line-2)}
code{font-family:"IBM Plex Mono",monospace;font-size:.9em;background:var(--surface-2);
  padding:1px 4px;border-radius:2px}
.empty{display:none;padding:40px 0;text-align:center;color:var(--muted)}
.loading{padding:64px 0;text-align:center;color:var(--muted);font-size:14px}

/* -- the header's actions ---------------------------------------------------
   Two boards, one port. This row used to carry a strip of tabs saying QA cases
   and Tasks, under a bar already saying QA cases and Tasks; the bar is the only
   switch now and what is left here is the create action for whichever board is
   showing. */
.acts{display:flex;align-items:center;justify-content:flex-end;margin:0;
  min-height:38px}
[hidden]{display:none!important}

/* -- the task board --------------------------------------------------------
   Work is not finished when it compiles: this
   repository's rule is that it is verified in the running app, so "in testing"
   is a place work sits, not a footnote on "in progress". */
.kan{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:14px;margin-top:26px;
  align-items:start}
/* Below the wide measure the column count JS wrote is a lie the layout cannot
   keep, so the media queries win it back. */
@media (max-width:1080px){.kan{grid-template-columns:repeat(2,minmax(0,1fr))!important}}
@media (max-width:640px){.kan{grid-template-columns:1fr!important}}
.col{background:var(--surface-2);border:1px solid var(--line);border-radius:3px;
  min-height:120px;display:flex;flex-direction:column}
.col>header{display:flex;align-items:baseline;gap:8px;padding:11px 13px 9px;
  border-bottom:1px solid var(--line);border-top:3px solid var(--muted);
  border-radius:2px 2px 0 0}
.col[data-col="doing"]>header{border-top-color:var(--functional)}
.col[data-col="testing"]>header{border-top-color:var(--ux)}
.col[data-col="review"]>header{border-top-color:var(--blocked)}
.col[data-col="done"]>header{border-top-color:var(--pass)}
.col>header h2{margin:0;font-family:"IBM Plex Mono",monospace;font-size:10.5px;font-weight:600;
  letter-spacing:.12em;text-transform:uppercase;color:var(--ink)}
.col>header .n{margin-left:auto;font-family:Archivo,sans-serif;font-size:15px;font-weight:700;
  font-variant-numeric:tabular-nums;color:var(--muted)}
.col .drop{padding:10px;display:flex;flex-direction:column;gap:9px;flex:1 1 auto}
.col.over{outline:2px dashed var(--accent);outline-offset:-3px}
.col .hint{margin:0;padding:14px 4px;text-align:center;color:var(--muted);font-size:12.5px}

.task{background:var(--surface);border:1px solid var(--line);border-radius:3px;
  box-shadow:var(--shadow);padding:11px 12px 10px;cursor:grab;scroll-margin-top:66px}
.task:active{cursor:grabbing}
.task.dragging{opacity:.45}
.task .tmeta{display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin-bottom:5px}
.task h3{font-family:Archivo,sans-serif;font-size:14.5px;font-weight:600;letter-spacing:-.01em;
  line-height:1.32;margin:0;text-wrap:balance;overflow-wrap:anywhere;color:var(--ink)}
.task .tnotes{margin:6px 0 0;font-size:13px;color:var(--ink-2);white-space:pre-wrap;
  overflow-wrap:anywhere}
.task .tfoot{display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin-top:9px;
  padding-top:8px;border-top:1px solid var(--line);font-family:"IBM Plex Mono",monospace;
  font-size:10.5px;color:var(--muted)}
.task .tfoot .grow{margin-left:auto}
.task .owner{font-family:"IBM Plex Mono",monospace;font-size:10px;font-weight:600;
  letter-spacing:.07em;text-transform:uppercase;padding:2px 6px;border-radius:2px;
  background:var(--accent-soft);color:var(--accent)}
/* A linked case is a link: the task says which case closes it, and the case is
   one click away on the other tab. */
a.caseref{font-family:"IBM Plex Mono",monospace;font-size:10px;font-weight:600;letter-spacing:.05em;
  padding:2px 6px;border-radius:2px;border:1px solid var(--line-2);color:var(--ink-2);
  text-decoration:none}
a.caseref:hover{border-color:var(--accent);color:var(--accent)}
a.caseref .v{padding:0;margin-left:4px;background:none}
a.caseref.s-PASS{border-color:var(--pass);color:var(--pass)}
a.caseref.s-FAIL{border-color:var(--fail);color:var(--fail)}
a.caseref.s-BLOCKED{border-color:var(--blocked);color:var(--blocked)}
.task .move{display:flex;gap:4px}
.task .move button{padding:3px 7px;font-size:10px;letter-spacing:.06em}
/* The id is a button because the thing you want from it is the six characters
   themselves — in a commit message, in a curl. It still has to read as a label,
   so it borrows nothing from button styling until you point at it. COPIED is
   the same six characters as T-0282, which is why the swap does not reflow. */
.tid{font-family:"IBM Plex Mono",monospace;font-size:10.5px;font-weight:600;letter-spacing:.04em;
  color:var(--muted);background:none;border:0;padding:1px 3px;margin:-1px -3px;border-radius:4px;
  cursor:pointer;text-transform:none}
.tid:hover{color:var(--text);background:var(--panel-2)}
.tid:focus-visible{outline:1px solid var(--accent);outline-offset:0}
.tid.copied{color:var(--ok,#7ee2a8);background:transparent}

/* The composer is a form, not a modal: adding a task should cost one field and
   the Enter key, and editing one should not hide the board behind it. */
#compose .fields{display:flex;gap:7px;flex-wrap:wrap;align-items:flex-start}
#compose input,#compose textarea,#compose select{text-transform:none;letter-spacing:0;
  font-family:"IBM Plex Sans",sans-serif;font-size:13.5px}
/* A select sizes to its longest option; a long story title must not widen the form. */
#compose select{min-width:0;max-width:100%}
#compose input.title{flex:1 1 340px}
#compose textarea{flex:1 1 100%;min-height:64px;resize:vertical;line-height:1.55}
#compose input.small{flex:0 1 150px}
#compose .go{font-family:"IBM Plex Mono",monospace;text-transform:uppercase;font-size:11.5px}
#compose .go:hover{border-color:var(--accent);color:var(--accent)}
.task-compose-mode{display:flex;align-items:center;flex-wrap:wrap;gap:8px 14px;margin-bottom:15px}
.task-compose-mode label{display:inline-flex;align-items:center;gap:9px;color:var(--ink);cursor:pointer}
.task-compose-mode input{accent-color:var(--accent)}
.task-compose-mode label:has(input:disabled){color:var(--muted);cursor:not-allowed}
.task-compose-mode .hint{margin:0}.task-compose-mode a{color:var(--accent)}
.task-describe textarea{width:100%;min-height:126px;resize:vertical;font:14px/1.55 "IBM Plex Sans",sans-serif}
.task-draft-actions{display:flex;align-items:center;justify-content:flex-end;gap:10px;margin-top:10px}
.task-draft-progress{margin-right:auto;color:var(--muted);font:11px "IBM Plex Mono",monospace}
.task-draft-error{color:var(--fail)}
.question-asker{max-width:720px;margin:0 auto}.question-progress{margin:0 0 8px;color:var(--muted);font:11px "IBM Plex Mono",monospace}
.question-prompt{max-width:28ch;margin:0 0 20px;font:600 clamp(22px,3vw,32px)/1.2 "Archivo",sans-serif}
.question-suggestions{display:flex;flex-wrap:wrap;gap:8px}.question-suggestions button{min-height:40px}
.question-suggestions button[aria-pressed=true]{border-color:var(--accent);background:var(--accent-soft);color:var(--ink)}
.question-other{display:grid;gap:6px;margin-top:16px;color:var(--muted);font-size:12px}
.question-other textarea{width:100%;min-height:80px;resize:vertical}
.question-actions{display:flex;justify-content:flex-end;gap:7px;margin-top:15px}.question-actions .primary{border-color:var(--accent);color:var(--ink)}
.tasknote{margin:12px 0 0;font-family:"IBM Plex Mono",monospace;font-size:11px;color:var(--muted)}
/* Which columns are showing — a dropdown in the filter bar, next to All, since
   it is a filter like the others: it changes what the board and every figure
   over it are counting. Folded columns are named on the button so the state is
   readable without opening it. */
/* A flex box, not a block with an inline-flex summary inside it: an inline
   summary sits in a line box, and the font's leading made the button 42px tall
   where every other control in this bar is 29 — so it hung below the bar and
   the bar's own bottom rule cut across it. */
.colsw{position:relative;display:flex;align-items:center}
/* The sprint picker and Add task are one row: a <details> is block-level, and
   inside the inline span that holds the create action it pushed the button on
   to a line of its own. */
#verify-tasks{display:flex;align-items:center;gap:8px}
.colsw>summary{list-style:none;display:flex;align-items:center;gap:7px;
  font-family:"IBM Plex Mono",monospace;font-size:11.5px;font-weight:500;
  letter-spacing:.05em;text-transform:uppercase;color:var(--ink-2);
  background:var(--surface);border:1px solid var(--line-2);border-radius:2px;
  padding:6px 10px;cursor:pointer}
.colsw>summary::-webkit-details-marker{display:none}
.colsw>summary:hover{border-color:var(--accent);color:var(--accent)}
.colsw[open]>summary{border-color:var(--accent);color:var(--accent)}
.colsw>summary em{font-style:normal;color:var(--muted);text-transform:none;
  letter-spacing:0}
.colsw>summary .chev{width:0;height:0;border-left:4px solid currentColor;
  border-top:3.5px solid transparent;border-bottom:3.5px solid transparent;
  transition:transform .12s ease;transform-origin:35% 50%}
.colsw[open]>summary .chev{transform:rotate(90deg)}
/* The button is the last thing in the bar, hard against the right edge, so the
   menu hangs from that edge rather than off the side of the window. */
.colmenu{position:absolute;z-index:40;top:calc(100% + 5px);inset-inline-end:0;
  min-width:230px;padding:7px;background:var(--surface);border:1px solid var(--line-2);
  border-radius:3px;box-shadow:var(--shadow);display:flex;flex-direction:column;gap:2px}
.colmenu label{display:flex;align-items:center;gap:9px;padding:6px 8px;cursor:pointer;
  font-family:"IBM Plex Mono",monospace;font-size:11.5px;letter-spacing:.05em;
  text-transform:uppercase;color:var(--ink-2);border-radius:2px}
.colmenu label:hover{background:var(--ground)}
/* The tick, sized. Scoped to the checkbox because this menu also holds a text
   field now, and a 13px-square text field is how the last one looked. */
.colmenu input[type=checkbox]{width:13px;height:13px;padding:0;accent-color:var(--accent)}
.colmenu label span{margin-inline-start:auto;color:var(--muted);letter-spacing:0;
  text-transform:none;font-variant-numeric:tabular-nums}
.colmenu label.locked{opacity:.5;cursor:not-allowed}
.colmenu button{margin-top:4px;width:100%}
.colmenu hr{border:0;border-top:1px solid var(--line);margin:5px 0}
.colmenu .pick{display:flex;align-items:center;gap:8px;margin:0;padding:6px 8px;
  width:100%;text-align:start;background:none;border:0;border-radius:4px;
  color:var(--ink);font:inherit;cursor:pointer}
.colmenu .pick:hover{background:var(--ground)}
.colmenu .pick.on{color:var(--accent)}
.colmenu .pick em{font-style:normal;color:var(--muted);font-size:10.5px;
  text-transform:uppercase;letter-spacing:.06em}
.colmenu .pick span{margin-inline-start:auto;color:var(--muted);
  font-variant-numeric:tabular-nums}
.colmenu .pick span i{font-style:normal;color:var(--line-2);font-size:10px;
  text-transform:uppercase;letter-spacing:.06em}
.colmenu .newsprint{display:flex;gap:6px;margin-top:7px;padding-top:7px;
  border-top:1px solid var(--line)}
.colmenu .newsprint input{flex:1;min-width:0;background:var(--ground);
  border:1px solid var(--line);border-radius:4px;color:var(--ink);
  font-family:"IBM Plex Mono",monospace;font-size:11.5px;letter-spacing:.03em;
  line-height:1.5;padding:6px 8px}
.colmenu .newsprint input:focus{outline:none;border-color:var(--accent)}
.colmenu .newsprint button{margin:0;width:auto;flex:none}
.colmenu .hint{margin:7px 0 0;font-size:11px;line-height:1.45;color:var(--muted);
  text-transform:none;letter-spacing:0}
/* The sprint is a scope, so it reads as a label with a menu rather than as a
   second Add-task button sitting next to the first. */
.sprintsw{margin-inline-end:8px}
.sprintsw .colmenu{min-width:270px}
#taskbar input[type="search"]{min-width:260px;flex:1 1 320px;text-transform:none}
#taskbar select{max-width:180px;text-transform:none}
.task.archived{opacity:.68;border-style:dashed}
.task .settle{border-color:var(--pass);color:var(--pass)}

/* -- kind ------------------------------------------------------------------
   A bug is a claim that something shipped is wrong; a task is work that was
   decided. They are read differently, so the card says which it is instead of
   leaving it to be guessed from the title. */
.kind{font-family:"IBM Plex Mono",monospace;font-size:9.5px;font-weight:600;letter-spacing:.1em;
  text-transform:uppercase;padding:2px 6px;border-radius:2px;
  background:var(--accent-soft);color:var(--accent)}
.kind.k-bug{background:var(--fail-bg);color:var(--fail)}
.task[data-kind="bug"]{border-left:3px solid var(--fail)}
/* A story is the outcome tasks and bugs serve. Its card says how far along it
   is, counted from the cards linked to it; a linked card names its story and
   opens it in one click. */
.kind.k-story{background:var(--business-bg);color:var(--business)}
.task[data-kind="story"]{border-left:3px solid var(--business)}
.meter i.story{background:var(--business)}
.figs .f-story b{color:var(--business)}
.sprog{display:flex;align-items:center;gap:8px;margin:8px 0 0;font-family:"IBM Plex Mono",monospace;
  font-size:10.5px;color:var(--muted)}
.sprog-meter{flex:0 0 72px;height:5px;border-radius:99px;background:var(--line);overflow:hidden}
.sprog-meter i{display:block;height:100%;background:var(--pass)}
/* Zero width plus a full-width minimum: a long story title is cut with an
   ellipsis instead of widening the one-column phone board. */
.storyref{display:block;width:0;min-width:100%;margin:6px 0 0;padding:2px 6px;background:none;
  border:1px solid var(--line-2);border-radius:2px;color:var(--business);text-align:start;
  font-family:"IBM Plex Mono",monospace;font-size:10.5px;letter-spacing:.02em;text-transform:none;
  overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.storyref b{font-weight:600;margin-inline-end:6px}
.storyref:hover{border-color:var(--business);color:var(--business)}
.storyref.gone{color:var(--muted)}
/* The story's own detail: what proves it, and the cards that deliver it. */
.accept{margin:0;padding:0;list-style:none;display:flex;flex-direction:column;gap:6px}
.accept li{display:flex;gap:6px;align-items:center}
.accept li input{flex:1 1 auto;min-width:0}
.accept li button{flex:none;padding:6px 9px}
.accept-empty,.scards-empty{margin:0 0 6px;font-size:12.5px;color:var(--muted)}
.scards{margin:0 0 8px;padding:0;list-style:none;display:flex;flex-direction:column;gap:5px}
.scards li{display:flex;gap:6px;align-items:stretch}
.scard-open{flex:1 1 auto;min-width:0;display:flex;align-items:center;gap:7px;padding:6px 8px;
  text-align:start;text-transform:none;letter-spacing:0;background:var(--surface-2);
  border:1px solid var(--line);border-radius:3px;font-family:"IBM Plex Sans",sans-serif;
  font-size:13px;color:var(--ink)}
.scard-open code{flex:none;background:none;padding:0;color:var(--muted);font-size:10.5px}
.scard-open .st{margin-inline-start:auto;flex:none;font-family:"IBM Plex Mono",monospace;
  font-size:10px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em}
.scard-open .tt{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.scard-open.done .tt{color:var(--muted);text-decoration:line-through}
.scards li>button:last-child{flex:none;padding:4px 9px;font-size:10px}
.slink{margin-top:4px}
.drow.spaced{margin-top:8px}
.dfield .slink select{flex:1 1 200px;min-width:0;max-width:100%;width:auto}
a.scard-open{text-decoration:none}
a.scard-open:hover{border-color:var(--accent)}
#taskbar select#task-story{max-width:220px}
.shots-n{font-family:"IBM Plex Mono",monospace;font-size:10px;color:var(--muted)}
.task h3{cursor:pointer}
.task h3:hover{color:var(--accent)}

/* -- the detail dialog -----------------------------------------------------
   A native <dialog>: Escape, the backdrop and focus containment are the
   platform's job, and doing them by hand is how a board ends up with a modal
   a keyboard cannot leave. */
/* The dialog must not scroll: .dbody inside it does. Both were capped at 90vh,
   and the dialog's own 1px border put its content box 2px short of its child —
   enough for a second, nearly full-height scrollbar to appear beside the real
   one. The wrap measures against the dialog now, not the viewport. */
dialog#detail,dialog#add{border:1px solid var(--line);border-radius:4px;background:var(--surface);
  color:var(--ink);padding:0;width:min(920px,94vw);max-height:90vh;box-shadow:var(--shadow);
  overflow:hidden}
dialog#detail::backdrop,dialog#add::backdrop{background:rgba(8,12,11,.55)}
/* 90vh minus the dialog's own 1px top and bottom border. A percentage will
   not do: it resolves against a parent's height, and the dialog has only a
   max-height, so .dwrap would have no cap at all and be clipped instead. */
.dwrap{display:flex;flex-direction:column;max-height:calc(90vh - 2px)}
.dhead{display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding:15px 20px 13px;
  border-bottom:1px solid var(--line);background:var(--surface-2)}
.dhead .x{margin-left:auto}
.dcommits{display:flex;flex-direction:column;gap:5px}
.dcommits a,.dcommits span.c{display:flex;gap:8px;align-items:baseline;text-decoration:none;
  color:var(--text);padding:4px 6px;margin:0 -6px;border-radius:5px;font-size:12px;line-height:1.35}
.dcommits a:hover{background:var(--ground)}
.dcommits code{font-family:"IBM Plex Mono",monospace;font-size:11px;color:var(--accent);flex:none}
.dcommits .sub{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.dcommits .loose code{color:var(--muted)}
.dcommits .why{font-size:11px;color:var(--muted);line-height:1.45;margin:2px 0 0}
.dbody{padding:18px 20px 20px;overflow-y:auto;display:grid;
  grid-template-columns:minmax(0,1fr) 260px;gap:22px}
.dbody.one{grid-template-columns:minmax(0,1fr)}
/* minmax(0,…), not 1fr: a bare 1fr track grows to its widest content, and a
   <select> is as wide as its longest option — one long story or card title
   would push every field in the dialog off a phone screen. */
@media (max-width:760px){.dbody{grid-template-columns:minmax(0,1fr)}}
.dbody h2{font-family:Archivo,sans-serif;font-size:20px;font-weight:600;letter-spacing:-.015em;
  line-height:1.25;margin:0 0 4px;text-wrap:balance}
.dfield{margin:0 0 14px}
.dfield>label{display:block;font-family:"IBM Plex Mono",monospace;font-size:9.5px;
  letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin-bottom:5px}
.dfield input,.dfield textarea,.dfield select{width:100%;text-transform:none;letter-spacing:0;
  font-family:"IBM Plex Sans",sans-serif;font-size:14px;padding:8px 10px}
/* The notes field grows to fit what is in it and then stops. Sized to a long
   card rather than to the longest — the tail of an 18,000-character note is
   worth a scroll of its own, but every other field on the card being pushed
   thousands of pixels down to reach it is not. */
.dfield textarea{min-height:150px;max-height:400px;resize:vertical;line-height:1.6;
  overflow-y:auto}
.dside .dfield input,.dside .dfield select{font-size:13px}
.drow{display:flex;gap:7px;flex-wrap:wrap;align-items:center}
.dfoot{display:flex;gap:7px;align-items:center;flex-wrap:wrap;padding:13px 20px;
  border-top:1px solid var(--line);background:var(--surface-2)}
.dfoot .right{margin-left:auto;display:flex;gap:7px}
.dfoot .hint{font-family:"IBM Plex Sans",sans-serif;font-size:12px;color:var(--muted);
  max-width:420px;line-height:1.45}
.dfoot .danger:hover{border-color:var(--fail);color:var(--fail)}
.dsaved{font-family:"IBM Plex Mono",monospace;font-size:11px;color:var(--pass)}

/* Screenshots are the point of opening the card, so they get room rather than
   a paperclip icon. */
.shots{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:9px;
  margin-top:6px}
.shot{position:relative;border:1px solid var(--line);border-radius:3px;overflow:hidden;
  background:var(--surface-2)}
.shot img{display:block;width:100%;height:110px;object-fit:cover;cursor:zoom-in}
.shot .rm{position:absolute;top:4px;inset-inline-end:4px;padding:2px 6px;font-size:10px;
  background:var(--surface);opacity:.9}
.shot .rm:hover{border-color:var(--fail);color:var(--fail)}
.shot figcaption{font-family:"IBM Plex Mono",monospace;font-size:9.5px;color:var(--muted);
  padding:4px 6px;border-top:1px solid var(--line);overflow:hidden;text-overflow:ellipsis;
  white-space:nowrap}
.drop-shot{margin-top:9px;border:1px dashed var(--line-2);border-radius:3px;padding:12px;
  text-align:center;color:var(--muted);font-size:12.5px}
.drop-shot.over{border-color:var(--accent);color:var(--accent)}
.drop-shot input{display:none}
.drop-shot label{cursor:pointer;color:var(--accent);text-decoration:underline}
.board-notice{position:fixed;left:16px;bottom:16px;z-index:60;display:flex;align-items:center;gap:12px;max-width:min(560px,calc(100vw - 32px));
  padding:10px 12px;border:1px solid var(--fail);border-radius:3px;background:var(--fail-bg);color:var(--ink);
  font-family:"IBM Plex Mono",monospace;font-size:12px;line-height:1.5;overflow-wrap:anywhere}
.board-notice[hidden]{display:none}.board-notice span{min-width:0}.board-notice button{flex:none}
.lightbox{border:0;padding:0;background:transparent;max-width:96vw;max-height:96vh}
.lightbox::backdrop{background:rgba(8,12,11,.85)}
.lightbox img{display:block;max-width:96vw;max-height:96vh;cursor:zoom-out}
.dmoves{margin:0;padding:0;list-style:none;font-family:"IBM Plex Mono",monospace;font-size:11px;
  color:var(--muted)}
.dmoves li{display:flex;gap:7px;padding:3px 0;border-bottom:1px solid var(--line)}
.dmoves li:last-child{border-bottom:0}
.dmoves b{color:var(--ink-2);font-weight:600}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
"""

JS = r"""
const state = { surface:"all", lane:"all", prio:"all", verdict:"all", ever:"all" };
try { Object.assign(state, JSON.parse(localStorage.getItem("qa-board") || "{}")); } catch (e) {}

const esc = s => String(s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
// A failure is said on the page rather than in a browser popup: a toast that
// stays for a while and can be dismissed, or, when a modal dialog is open (the
// page behind it is inert), a one-button Caddie dialog the person acknowledges.
let boardNoticeTimer = 0;
function boardNotice(summary, reason) {
  const modal = document.querySelector("dialog:modal");
  if (modal) { CaddieConfirm.notify({ title: summary, message: reason || "", buttonLabel: "OK" }); return; }
  document.getElementById("board-notice-text").textContent = reason ? summary + ": " + reason : summary;
  const box = document.getElementById("board-notice");
  box.hidden = false;
  clearTimeout(boardNoticeTimer);
  boardNoticeTimer = setTimeout(() => { box.hidden = true; }, 12000);
}
document.getElementById("board-notice-dismiss").addEventListener("click", () => {
  document.getElementById("board-notice").hidden = true;
});

const inline = s => esc(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
                          .replace(/`([^`]+)`/g, "<code>$1</code>");

function verdictsFor(id) { return RUN.results[id] || {}; }
function histFor(id) { return HISTORY[id] || null; }

// A case can be run in several environments in one run. Its standing is the
// worst of them: a pass somewhere never cancels a failure elsewhere.
function runStatus(id) {
  const v = Object.values(verdictsFor(id)).map(r => r.status);
  if (!v.length) return "none";
  return v.indexOf("FAIL") >= 0 ? "FAIL" : v.indexOf("BLOCKED") >= 0 ? "BLOCKED" : "PASS";
}

// Absolute stamps are the record; the relative one is what a person reads.
function ago(iso) {
  if (!iso) return "";
  const t = Date.parse(iso);
  if (isNaN(t)) return iso;
  const s = Math.floor((Date.now() - t) / 1000);
  if (s < 90) return "just now";
  if (s < 3600) return Math.floor(s / 60) + " min ago";
  if (s < 86400) return Math.floor(s / 3600) + " h ago";
  if (s < 86400 * 60) return Math.floor(s / 86400) + " d ago";
  return iso.slice(0, 10);
}
function stamp(iso) { return iso ? iso.replace("T", " ").replace("Z", " UTC") : ""; }

function summaryChips(id) {
  const tally = {};
  Object.values(verdictsFor(id)).forEach(r => { tally[r.status] = (tally[r.status] || 0) + 1; });
  const chips = Object.entries(tally)
    .map(([s, n]) => '<span class="v ' + s + '">' + s + (n > 1 ? " x" + n : "") + "</span>").join("");
  return chips ? "<em>this run</em>" + chips : "";
}

// "Has it run before, and when" — stated in words, not inferred from a chip.
function ranLine(c) {
  const h = histFor(c.id);
  if (!h) return '<p class="ran never"><span class="dot"></span>Never executed &mdash; ' +
    'authored, not yet proved</p>';
  const stale = h.entries[0].fingerprint && h.entries[0].fingerprint !== c.fingerprint
    ? '<span class="stale" title="This case was edited after that verdict">case edited since</span>'
    : "";
  const runs = h.runs.length;
  return '<p class="ran s-' + h.last_status + '"><span class="dot"></span>' +
    "<b>" + h.last_status + "</b>" +
    '<span title="' + esc(stamp(h.last_at)) + '">' + ago(h.last_at) + "</span>" +
    '<span class="sub">&middot; ' + esc(h.last_environment) + " &middot; " +
    esc(h.last_run_title) + (h.last_by ? " &middot; by " + esc(h.last_by) : "") + "</span>" +
    '<span class="sub">&middot; ' + h.executions + " execution" + (h.executions > 1 ? "s" : "") +
    " across " + runs + " run" + (runs > 1 ? "s" : "") + "</span>" + stale + "</p>";
}

function historyTable(c) {
  const h = histFor(c.id);
  if (!h) return '<h4>Execution history</h4><p class="obj">No verdict has ever been recorded ' +
    "against this case, in any run.</p>";
  const rows = h.entries.map(e =>
    "<tr><td><span class=\"v " + e.status + '">' + e.status + "</span></td>" +
    "<td>" + esc(stamp(e.at)) + "</td><td>" + esc(e.run_title) + "</td><td>" +
    esc(e.environment) + "</td><td>" + esc(e.by || "&mdash;") + "</td>" +
    '<td class="note">' + esc(e.note || "") +
    (e.fingerprint && e.fingerprint !== c.fingerprint
      ? ' <span class="stale">case edited since</span>' : "") +
    "</td></tr>").join("");
  return "<h4>Execution history &mdash; " + h.executions + " across every run</h4>" +
    '<div class="tablewrap"><table class="hist"><thead><tr><th>Status</th><th>When</th>' +
    "<th>Run</th><th>Environment</th><th>By</th><th>Evidence</th></tr></thead><tbody>" +
    rows + "</tbody></table></div>";
}

function caseCard(c) {
  const lane = c.lane || "";
  const laneLabel = lane || "Unlaned";
  const h = histFor(c.id);
  const steps = c.steps.map(s =>
    '<tr><td class="n">' + esc(s[0]) + "</td><td>" + inline(s[1]) + "</td><td>" +
    inline(s[2]) + "</td></tr>").join("");
  const pass = c.pass_criteria.map(p => "<li>" + inline(p) + "</li>").join("");
  const envOpts = ENVIRONMENTS.map(e => "<option>" + esc(e) + "</option>").join("");
  return '<article class="case" data-id="' + c.id + '" data-surface="' + esc(c.surface_name) +
    '" data-lane="' + esc(lane) + '" data-prio="' + esc(c.priority) +
    '" data-ever="' + (h ? h.last_status : "never") +
    '" data-run="' + runStatus(c.id) + '" id="' + c.id + '">' +
    '<div class="stripe lane-' + esc(lane) + '"></div>' +
    '<div class="body">' +
      '<div class="meta">' +
        '<a class="cid" href="#' + c.id + '">' + c.id + "</a>" +
        '<span class="pill lane-' + esc(lane) + '">' + esc(laneLabel) + "</span>" +
        '<span class="prio p-' + esc(c.priority) + '">' + esc(c.priority) + "</span>" +
        '<span class="verdicts">' + summaryChips(c.id) + "</span>" +
      "</div>" +
      "<h3>" + esc(c.title) + "</h3>" +
      '<p class="obj">' + inline(c.objective) + "</p>" +
      ranLine(c) +
      "<details><summary><span>" + c.steps.length + " steps, pass criteria and " +
        (h ? h.executions + " past verdict" + (h.executions > 1 ? "s" : "") : "no history") +
        "</span></summary>" +
        '<div class="tablewrap"><table><thead><tr><th class="n">#</th><th>Action</th>' +
        "<th>Expected result</th></tr></thead><tbody>" + steps + "</tbody></table></div>" +
        "<h4>Pass criteria</h4><ul class=\"pass\">" + pass + "</ul>" +
        '<p class="matrix"><span>Matrix</span> ' + inline(c.matrix) +
        ' &middot; <span>Type</span> ' + inline(c.type) +
        ' &middot; <span>Source</span> ' + esc(c.source) +
        ' &middot; <span>Version</span> ' + esc(c.fingerprint) + "</p>" +
        '<div class="record">' +
          '<select class="env">' + envOpts + "</select>" +
          '<input class="note" placeholder="Evidence - what you saw, and where">' +
          '<button class="b-PASS" data-s="PASS">Pass</button>' +
          '<button class="b-FAIL" data-s="FAIL">Fail</button>' +
          '<button class="b-BLOCKED" data-s="BLOCKED">Blocked</button>' +
          '<button class="b-IDLE" data-s="IDLE">Clear</button>' +
        "</div>" +
        historyTable(c) +
      "</details>" +
    "</div></article>";
}

function render() {
  const groups = [];
  CATALOGUE.cases.forEach(c => {
    const key = c.surface_name + " " + c.group;
    let g = groups.find(x => x.key === key);
    if (!g) { g = { key: key, surface: c.surface_name, group: c.group, cases: [] }; groups.push(g); }
    g.cases.push(c);
  });
  document.getElementById("board").innerHTML = groups.map(g =>
    '<section class="group" data-surface="' + esc(g.surface) + '">' +
    '<header class="ghead"><h2>' + esc(g.surface) + ' <span class="slash">/</span> ' +
    esc(g.group) + '</h2><span class="gcount">' + g.cases.length + "</span></header>" +
    g.cases.map(caseCard).join("") + "</section>").join("");
  apply();
}

function meter(parts) {
  return '<div class="meter">' + parts.filter(p => p[1] > 0)
    .map(p => '<i class="' + p[0] + '" style="flex:' + p[1] + '"></i>').join("") + "</div>";
}

function fig(filter, value, label, count, cls) {
  return '<li><button data-f="' + filter + '" data-v="' + value + '" class="f-' + (cls || "") +
    (count ? "" : " zero") + '"><b>' + count + "</b>" + label + "</button></li>";
}

function stats() {
  headnote(VERIFY);
  // The record: where all 168 cases stand, whatever run proved it.
  const rec = { PASS: 0, FAIL: 0, BLOCKED: 0, none: 0 };
  let last = "";
  CATALOGUE.cases.forEach(c => {
    const h = histFor(c.id);
    rec[h ? h.last_status : "none"]++;
    if (h && h.last_at > last) last = h.last_at;
  });
  const ever = CATALOGUE.count - rec.none;

  // The run, counted the same way so the two meters are comparable.
  const cur = { PASS: 0, FAIL: 0, BLOCKED: 0, none: 0 };
  let recorded = 0;
  CATALOGUE.cases.forEach(c => {
    recorded += Object.keys(verdictsFor(c.id)).length;
    cur[runStatus(c.id)]++;
  });
  const touched = CATALOGUE.count - cur.none;

  document.getElementById("stats").innerHTML =
    '<section class="panel"><h2 class="ptitle">The record' +
      "<span>every run, all " + CATALOGUE.count + " cases</span></h2>" +
      meter([["PASS", rec.PASS], ["FAIL", rec.FAIL], ["BLOCKED", rec.BLOCKED],
             ["none", rec.none]]) +
      '<ul class="figs">' +
        fig("ever", "PASS", "last passed", rec.PASS, "PASS") +
        fig("ever", "FAIL", "last failed", rec.FAIL, "FAIL") +
        (rec.BLOCKED ? fig("ever", "BLOCKED", "blocked", rec.BLOCKED, "BLOCKED") : "") +
        fig("ever", "never", "never run", rec.none) +
      "</ul>" +
      '<p class="pnote">' + ever + " executed at least once" +
        (last ? " &middot; last verdict " + ago(last) : "") + "</p>" +
    "</section>" +
    '<section class="panel"><h2 class="ptitle">This run' +
      "<span>" + esc(RUN.title) + "</span></h2>" +
      meter([["PASS", cur.PASS], ["FAIL", cur.FAIL], ["BLOCKED", cur.BLOCKED],
             ["none", cur.none]]) +
      '<ul class="figs">' +
        fig("verdict", "PASS", "passed", cur.PASS, "PASS") +
        fig("verdict", "FAIL", "failed", cur.FAIL, "FAIL") +
        fig("verdict", "BLOCKED", "blocked", cur.BLOCKED, "BLOCKED") +
        fig("verdict", "none", "no verdict yet", cur.none) +
      "</ul>" +
      '<p class="pnote">' + (recorded
        ? recorded + " verdict" + (recorded > 1 ? "s" : "") + " across " + touched + " case" +
          (touched > 1 ? "s" : "")
        : "nothing recorded in this run yet") + "</p>" +
    "</section>";
}

function apply() {
  let n = 0;
  document.querySelectorAll(".case").forEach(el => {
    const verdictOk = state.verdict === "all" || el.dataset.run === state.verdict;
    const everOk = state.ever === "all"
      || (state.ever === "ran" ? el.dataset.ever !== "never" : el.dataset.ever === state.ever);
    const ok = (state.surface === "all" || el.dataset.surface === state.surface)
            && (state.lane === "all" || el.dataset.lane === state.lane)
            && (state.prio === "all" || el.dataset.prio === state.prio)
            && verdictOk && everOk;
    el.style.display = ok ? "" : "none";
    if (ok) n++;
  });
  document.querySelectorAll(".group").forEach(g => {
    const any = Array.prototype.slice.call(g.querySelectorAll(".case"))
      .some(c => c.style.display !== "none");
    g.style.display = any ? "" : "none";
  });
  document.getElementById("shown").textContent = n + " of " + CATALOGUE.count + " shown";
  document.getElementById("empty").style.display = n ? "none" : "block";
  renderChips();
  if (TAB === "qa") {
    stats();
    document.querySelectorAll("button[data-f]").forEach(b => {
      b.setAttribute("aria-pressed", state[b.dataset.f] === b.dataset.v ? "true" : "false");
    });
  }
  try { localStorage.setItem("qa-board", JSON.stringify(state)); } catch (e) {}
}

document.addEventListener("click", ev => {
  const b = ev.target.closest("button[data-f]");
  if (!b) return;
  const f = b.dataset.f, v = b.dataset.v;
  // Every task filter is a toggle: pressing the figure again clears it.
  if (Object.prototype.hasOwnProperty.call(tstate, f)) {
    tstate[f] = tstate[f] === v ? "all" : v;
    if (f === "col" && linkedTaskColumn) {
      linkedTaskColumn = null;
      history.replaceState(null, "", location.pathname + location.hash);
    }
    renderTasks();
    return;
  }
  // Toggles that are not "all" turn themselves off when pressed again.
  state[f] = (f === "prio" || f === "verdict" || f === "ever") ? (state[f] === v ? "all" : v) : v;
  apply();
});

document.addEventListener("click", async ev => {
  const btn = ev.target.closest(".record button");
  if (!btn) return;
  const card = btn.closest(".case");
  const row = btn.closest(".record");
  const body = {
    "case": card.dataset.id,
    environment: row.querySelector(".env").value,
    status: btn.dataset.s,
    note: row.querySelector(".note").value,
    by: "board"
  };
  btn.disabled = true;
  try {
    const res = await fetch("/api/qa/runs/" + encodeURIComponent(RUN.id) + "/result", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    });
    if (!res.ok) throw new Error(await res.text());
    RUN = await res.json();
    // The history is what other runs said; it moved too, so re-read it rather
    // than patching it locally and drifting from the files.
    HISTORY = await (await fetch("/api/qa/history")).json();
    const open = Array.prototype.slice.call(document.querySelectorAll("details[open]"))
      .map(d => d.closest(".case").dataset.id);
    render();
    open.forEach(id => {
      const d = document.querySelector("#" + CSS.escape(id) + " details");
      if (d) d.open = true;
    });
    document.getElementById(body["case"]).scrollIntoView({ block: "nearest" });
  } catch (e) {
    boardNotice("Could not record that verdict", e.message);
  } finally {
    btn.disabled = false;
  }
});

document.getElementById("run").addEventListener("change", ev => {
  location.search = "?run=" + encodeURIComponent(ev.target.value);
});


/* ---- what to pick up next ----------------------------------------------
   Both boards can answer "where was I". On the QA tab that is the cases this
   run has not judged yet; on the task tab it is the cards nobody has closed.
   Neither answer is a new record — it is a reading of the two files already
   open — so the dialog is a list you can click into, not a queue to manage. */

const PRIO_ORDER = {P0: 0, P1: 1, P2: 2, P3: 3, "": 4};

function pendingCases() {
  return CATALOGUE.cases
    .filter(c => runStatus(c.id) === "none")
    .sort((a, b) => (PRIO_ORDER[a.priority] ?? 9) - (PRIO_ORDER[b.priority] ?? 9)
                 || a.id.localeCompare(b.id));
}

function openCards() {
  const rank = {doing: 0, testing: 1, todo: 2};
  return TASKS.filter(t => t.status !== "done" && t.status !== "backlog")
    .sort((a, b) => (rank[a.status] ?? 9) - (rank[b.status] ?? 9)
                 || (PRIO_ORDER[a.priority] ?? 9) - (PRIO_ORDER[b.priority] ?? 9)
                 || a.id.localeCompare(b.id));
}

function nextRows(items) {
  return '<ol class="next">' + items.map(x => '<li>' + x + "</li>").join("") + "</ol>";
}

function openNext() {
  const body = document.getElementById("next-body");
  const hint = document.getElementById("next-hint");
  const title = document.getElementById("next-title");
  if (TAB === "qa") {
    const pend = pendingCases();
    title.textContent = "Cases this run has not judged";
    body.innerHTML = pend.length
      ? nextRows(pend.map(c => {
          const h = histFor(c.id);
          return '<a class="nid" href="#' + esc(c.id) + '" data-case="' + esc(c.id) + '">' +
            esc(c.id) + "</a>" +
            (c.priority ? '<em class="np">' + esc(c.priority) + "</em>" : "") +
            '<span class="nt">' + esc(c.title) + "</span>" +
            '<span class="nh">' + (h ? h.last_status + " &middot; " + ago(h.last_at)
                                     : "never run") + "</span>";
        }))
      : '<p class="hint">Every case in the catalogue has a verdict in this run.</p>';
    hint.innerHTML = pend.length
      ? pend.length + " of " + CATALOGUE.count + " cases have no verdict in " +
        esc(RUN.title) + ". Open a case below to record its verdict."
      : "";
  } else {
    const open = openCards();
    title.textContent = "Cards nobody has closed";
    body.innerHTML = open.length
      ? nextRows(open.map(t =>
          '<a class="nid" href="#" data-task="' + esc(t.id) + '">' + esc(t.id) + "</a>" +
          kindPill(t.kind) +
          (t.priority ? '<em class="np">' + esc(t.priority) + "</em>" : "") +
          '<span class="nt">' + esc(t.title) + "</span>" +
          '<span class="nh">' + esc(COL_TITLE[t.status] || t.status) +
          (t.owner ? " &middot; " + esc(t.owner) : "") + "</span>"))
      : '<p class="hint">Nothing open. Every card is done.</p>';
    hint.textContent = open.length
      ? open.length + " open, " + open.filter(t => t.status === "doing").length + " in progress"
      : "";
  }
  document.getElementById("next").showModal();
}

document.getElementById("nextbtn").addEventListener("click", openNext);

// Clicking a row leaves the dialog and lands on the thing it named.
document.addEventListener("click", ev => {
  const row = ev.target.closest("#next-body [data-case], #next-body [data-task]");
  if (!row) return;
  ev.preventDefault();
  document.getElementById("next").close();
  if (row.dataset.task) {
    const task = TASKS.find(t => t.id === row.dataset.task);
    if (task && task.status === "backlog") hidden.delete("backlog");
    tabTo("tasks");
    openDetail(row.dataset.task);
    return;
  }
  tabTo("qa");
  const el = document.getElementById(row.dataset.case);
  if (el) { el.scrollIntoView({block: "center"}); el.classList.add("hit");
            setTimeout(() => el.classList.remove("hit"), 1600); }
});

const addDialog = () => document.getElementById("add");
let taskDraftCall = null;
let taskDraftSource = null;
let taskDraftTimer = null;
let taskDraftStarted = 0;
let taskDraftResult = null;
let taskDraftQuestions = [];
let taskDraftAnswers = {};

function taskDraftElapsed() {
  const seconds = Math.max(0, Math.floor((Date.now() - taskDraftStarted) / 1000));
  return Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0");
}

function stopTaskDraft() {
  if (taskDraftSource) taskDraftSource.close();
  taskDraftSource = null;
  taskDraftCall = null;
  clearInterval(taskDraftTimer);
  taskDraftTimer = null;
  document.getElementById("task-draft-cancel").hidden = true;
  document.getElementById("task-draft-start").disabled = false;
}

function taskDraftNotes(answers) {
  const description = document.getElementById("t-description").value.trim();
  const questions = new Map(taskDraftQuestions.map(item => [item.id, item.question]));
  const details = Object.entries(answers || {}).map(([id, answer]) =>
    (questions.get(id) || id) + "\n" + answer).join("\n\n");
  return description + (details ? "\n\nDetails\n" + details : "");
}

function offerTaskRedraft(answers) {
  taskDraftAnswers = answers;
  const root = document.getElementById("task-followups");
  root.innerHTML = `<p class="hint">Use the first draft now, or spend one more assistant call to revise its title, type, priority, outcome, and QA cases.</p><div class="task-draft-actions"><button type="button" id="task-draft-original">Use first draft</button><button type="button" id="task-redraft-start">Redraft with my answers · uses your assistant subscription</button></div>`;
  document.getElementById("task-draft-original").addEventListener("click", () => fillTaskDraft(answers));
  document.getElementById("task-redraft-start").addEventListener("click", startTaskRedraft);
}

// A story carries acceptance criteria and belongs to no story; a task or bug
// may belong to one. The form shows the field that applies to the kind picked.
function applyComposeKind() {
  const story = document.getElementById("t-kind").value === "story";
  document.getElementById("t-story").hidden = story;
  document.getElementById("t-accept").hidden = !story;
}

function fillTaskDraft(answers) {
  document.getElementById("t-title").value = taskDraftResult.title;
  document.getElementById("t-kind").value = taskDraftResult.kind;
  // Only a story the board still has; the draft was made against a list that
  // may have changed while the person answered its questions.
  fillStorySelect(document.getElementById("t-story"), storyById(taskDraftResult.story_id || "")
    ? taskDraftResult.story_id : "");
  applyComposeKind();
  document.getElementById("t-prio").value = taskDraftResult.priority;
  document.getElementById("t-cases").value = taskDraftResult.case_ids.join(" ");
  document.getElementById("t-notes").value = taskDraftNotes(answers);
  document.getElementById("t-outcome").value = taskDraftResult.outcome;
  document.getElementById("task-assist-toggle").checked = false;
  document.getElementById("task-describe").hidden = true;
  document.getElementById("task-followups").hidden = true;
  document.getElementById("task-fields").hidden = false;
  document.querySelector("#add .dtitle").textContent = "Review task";
  document.getElementById("t-title").focus();
}

function showTaskFollowups() {
  const root = document.getElementById("task-followups");
  document.getElementById("task-describe").hidden = true;
  document.getElementById("task-fields").hidden = true;
  root.hidden = false;
  const answers = {};
  new ConsoleQuestionAsker({
    root, answers, questions: () => taskDraftResult.questions.map(question => ({
      id: question.id, question: question.question, suggestions: question.suggestions
    })),
    completeLabel: "Review draft", skipLabel: "Continue to form",
    onComplete: offerTaskRedraft, onSkip: fillTaskDraft,
  });
}

async function startTaskRedraft() {
  const description = document.getElementById("t-description").value.trim();
  const progress = document.getElementById("task-draft-progress");
  progress.className = "task-draft-progress"; progress.textContent = "Redrafting · 0:00";
  taskDraftStarted = Date.now(); taskDraftTimer = setInterval(() => { progress.textContent = "Redrafting · " + taskDraftElapsed(); }, 1000);
  try {
    const response = await fetch("/api/agent/start", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({...window.CONSOLE_IDENTITY,purpose:"task_redraft",description,answers:taskDraftAnswers})});
    const result=await response.json();if(!response.ok||result.error)throw new Error(result.error||String(response.status));
    taskDraftCall=result.call;document.getElementById("task-draft-cancel").hidden=false;
    taskDraftSource=new EventSource("/api/agent/stream?call="+encodeURIComponent(result.call));
    taskDraftSource.addEventListener("task_draft",event=>{taskDraftResult=JSON.parse(event.data).draft;stopTaskDraft();progress.textContent="";fillTaskDraft(taskDraftAnswers)});
    taskDraftSource.addEventListener("error",event=>{if(!event.data)return;stopTaskDraft();progress.className="task-draft-progress task-draft-error";progress.textContent=JSON.parse(event.data).message});
  } catch(error) { stopTaskDraft();progress.className="task-draft-progress task-draft-error";progress.textContent=error.message; }
}

async function startTaskDraft() {
  const description = document.getElementById("t-description").value.trim();
  if (!description || taskDraftCall) {
    if (!description) document.getElementById("t-description").focus();
    return;
  }
  const progress = document.getElementById("task-draft-progress");
  progress.className = "task-draft-progress";
  progress.textContent = "Drafting · 0:00";
  document.getElementById("task-draft-start").disabled = true;
  taskDraftStarted = Date.now();
  taskDraftTimer = setInterval(() => { progress.textContent = "Drafting · " + taskDraftElapsed(); }, 1000);
  try {
    const response = await fetch("/api/agent/start", {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({...window.CONSOLE_IDENTITY, purpose: "task_draft", description})});
    const result = await response.json();
    if (!response.ok || result.error) throw new Error(result.error || String(response.status));
    taskDraftCall = result.call;
    document.getElementById("task-draft-cancel").hidden = false;
    taskDraftSource = new EventSource("/api/agent/stream?call=" + encodeURIComponent(result.call));
    taskDraftSource.addEventListener("task_draft", event => {
      taskDraftResult = JSON.parse(event.data).draft;
      taskDraftQuestions = taskDraftResult.questions || [];
      stopTaskDraft();
      progress.textContent = "";
      if (taskDraftResult.status === "needs_questions" && taskDraftResult.questions.length) showTaskFollowups();
      else fillTaskDraft({});
    });
    taskDraftSource.addEventListener("error", event => {
      if (!event.data) return;
      stopTaskDraft();
      progress.className = "task-draft-progress task-draft-error";
      progress.textContent = JSON.parse(event.data).message;
    });
  } catch (error) {
    stopTaskDraft();
    progress.className = "task-draft-progress task-draft-error";
    progress.textContent = error.message;
  }
}

document.getElementById("addbtn").addEventListener("click", () => {
  // Looking at one story's cards, a new card most likely belongs to it.
  fillStorySelect(document.getElementById("t-story"), tstate.story !== "all" ? tstate.story : "");
  applyComposeKind();
  addDialog().showModal();
  (TASK_ASSISTANT.ready ? document.getElementById("task-assist-toggle") : document.getElementById("t-title")).focus();
});

document.getElementById("task-assist-toggle").addEventListener("change", event => {
  document.getElementById("task-describe").hidden = !event.target.checked;
  document.getElementById("task-fields").hidden = event.target.checked;
  document.querySelector("#add .dtitle").textContent = event.target.checked ? "Describe the task" : "Add a task";
  (event.target.checked ? document.getElementById("t-description") : document.getElementById("t-title")).focus();
});
document.getElementById("task-draft-start").addEventListener("click", startTaskDraft);
document.getElementById("task-draft-cancel").addEventListener("click", async () => {
  const call = taskDraftCall;
  if (call) await fetch("/api/agent/cancel", {method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({...window.CONSOLE_IDENTITY, call})});
  stopTaskDraft();
  document.getElementById("task-draft-progress").textContent = "Draft cancelled";
});

// Cancel, the header's Close, and a click on the backdrop all mean the same thing.
document.addEventListener("click", async ev => {
  const c = ev.target.closest("[data-close]");
  if (c) {
    if (c.dataset.close === "add" && taskDraftCall) {
      fetch("/api/agent/cancel", {method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({...window.CONSOLE_IDENTITY, call: taskDraftCall})});
      stopTaskDraft();
    }
    document.getElementById(c.dataset.close).close(); return;
  }
  if (ev.target.id === "add") addDialog().close();
});


/* ---- what is actually filtering ----------------------------------------
   The panel holds every facet; the bar holds only the ones switched on, so a
   board that is filtering never looks like a board that is not. */
const FACET = {
  surface: "Surface", lane: "Lane", prio: "Priority", verdict: "This run", ever: "Ever"
};
const VALUE_LABEL = {
  lane: {"": "Unlaned"},
  ever: {ran: "Ran before", never: "Never run", PASS: "Last passed",
         FAIL: "Last failed", BLOCKED: "Blocked"},
  verdict: {none: "No verdict yet", PASS: "Passed", FAIL: "Failed", BLOCKED: "Blocked"},
  prio: {P0: "P0 only"}
};

function activeFilters() {
  return Object.keys(FACET).filter(f => state[f] !== "all");
}

function renderChips() {
  const on = activeFilters();
  const count = document.getElementById("fcount");
  count.textContent = on.length;
  count.hidden = on.length === 0;
  const labels = VALUE_LABEL;
  document.getElementById("fchips").innerHTML = on.map(f => {
    const v = state[f];
    const shown = (labels[f] && labels[f][v] !== undefined) ? labels[f][v] : v;
    return '<button class="chip" data-off="' + f + '"><i>' + FACET[f] + "</i>" +
      esc(shown) + '<span aria-hidden="true">&times;</span></button>';
  }).join("") + (on.length > 1
    ? '<button class="chip clear" data-off="*">Clear all</button>' : "");
}

document.getElementById("ftoggle").addEventListener("click", () => {
  const btn = document.getElementById("ftoggle");
  const open = btn.getAttribute("aria-expanded") !== "true";
  btn.setAttribute("aria-expanded", open ? "true" : "false");
  document.getElementById("fpanel").hidden = !open;
  try { localStorage.setItem("qa-board-filters-open", open ? "1" : "0"); } catch (e) {}
});

// A chip is the filter it names, so taking it off is how you clear that one.
document.addEventListener("click", ev => {
  const chip = ev.target.closest(".chip[data-off]");
  if (!chip) return;
  if (chip.dataset.off === "*") activeFilters().forEach(f => { state[f] = "all"; });
  else state[chip.dataset.off] = "all";
  apply();
});

document.getElementById("newrun").addEventListener("click", async () => {
  const title = await CaddieConfirm.prompt({
    title: "Name this run", label: "Run name",
    value: new Date().toISOString().slice(0, 10) + " round",
    validate: value => value ? "" : "Give the run a name.",
    confirmLabel: "Create run", cancelLabel: "Cancel",
    returnFocus: () => document.getElementById("newrun"),
  });
  if (!title) return;
  const res = await fetch("/api/qa/runs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title: title })
  });
  const created = await res.json();
  location.search = "?run=" + encodeURIComponent(created.id);
});


/* ==========================================================================
   The tasks board.

   Same page, same files-in-the-repository idea as the QA half: every change
   here is a POST that rewrites the project's board files before the card moves, so
   what the board shows and what the repository holds cannot drift apart.
   ========================================================================== */

let TASKS = [];
// The rounds. `sprintView` is what this browser is looking at: a sprint id, or
// "all". The backlog is never in a sprint, so it is never filtered out by one —
// it is the pile you pull the next round from, not part of one.
let SPRINTS = [];
let CURRENT_SPRINT = "";
let sprintView = null;
try { sprintView = localStorage.getItem("qa-board-sprint"); } catch (e) {}

function sprintName(id) {
  const found = SPRINTS.find(s => s.id === id);
  return found ? found.name : id;
}

function activeSprint() {
  if (sprintView === "all") return "all";
  if (sprintView && SPRINTS.some(s => s.id === sprintView)) return sprintView;
  return CURRENT_SPRINT || "all";
}

function setSprintView(value) {
  sprintView = value;
  try { localStorage.setItem("qa-board-sprint", value); } catch (e) {}
  renderTasks();
}
// Both boards write their figures into the same #stats strip, so whichever is
// showing owns it — a background reload must not paint over the other one.
let TAB = "qa";
const COL_TITLE = {backlog: "Backlog", todo: "To do", doing: "In progress",
                   testing: "In testing", review: "Needs your review", done: "Done"};
// Backlog is the first column, not a separate page. It was a tab of its own
// while it was a different kind of thing — parked ideas rather than work — but
// it is the same card in the same file, and a card promoted out of it should
// move one column to the right like every other move, not change address.
const COLS = [["backlog", "Backlog"], ["todo", "To do"], ["doing", "In progress"],
              ["testing", "In testing"], ["review", "Needs your review"], ["done", "Done"]];
const ALL_COLS = COLS;
// Six columns is more than most days need — Done alone is two hundred cards —
// so any of them can be folded away. Kept per browser, not in tasks.json: it is
// how one person is reading the board today, not a fact about the work.
const COL_KEYS = COLS.map(c => c[0]);
let hidden = new Set();
try {
  const saved = JSON.parse(localStorage.getItem("qa-board-cols") || "[]");
  if (Array.isArray(saved)) hidden = new Set(saved.filter(k => COL_KEYS.includes(k)));
} catch (e) {}
// Never hide the lot: an empty board is indistinguishable from a broken one.
if (hidden.size >= COL_KEYS.length) hidden = new Set();
const shownCols = () => COLS.filter(([key]) => !hidden.has(key));

function toggleCol(key) {
  if (hidden.has(key)) hidden.delete(key);
  else if (hidden.size < COL_KEYS.length - 1) hidden.add(key);
  try { localStorage.setItem("qa-board-cols", JSON.stringify([...hidden])); } catch (e) {}
  renderTasks();
}

function tabTo(name) {
  // /backlog was the third tab; it is a column now, so the old address lands on
  // the board with everything but Backlog folded away — which is what that page
  // was.
  if (name === "backlog") {
    hidden = new Set(COL_KEYS.filter(k => k !== "backlog"));
    try { localStorage.setItem("qa-board-cols", JSON.stringify([...hidden])); } catch (e) {}
    name = "tasks";
    // The columns are already drawn by the time boot resolves the address, so
    // folding them is a redraw, not just a flag.
    if (TASKS.length) renderTasks();
  }
  const qa = name === "qa";
  const tasks = !qa;
  TAB = name;
  document.getElementById("view-qa").hidden = !qa;
  document.getElementById("view-tasks").hidden = !tasks;
  // The filter bar filters cases, so it leaves with them.
  document.getElementById("qabar").hidden = !qa;
  document.getElementById("taskbar").hidden = qa;
  // The bar names the board, so the header is its create action and its figures.
  document.getElementById("verify-qa").hidden = !qa;
  document.getElementById("verify-tasks").hidden = qa;
  if (qa) { stats(); renderChips(); } else taskStats();
  document.querySelectorAll('.cnav a[data-nav="qa"], .cnav a[data-nav="tasks"]').forEach(a => {
    a.classList.toggle("on", a.dataset.nav === name);
  });
  // The two boards are two addresses, so the URL follows the tab and a reload
  // (or a link pasted to someone) comes back to the same one.
  const deep = location.hash && location.hash !== "#tasks" ? location.hash : "";
  history.replaceState(null, "", (qa ? "/qa" : "/tasks") + deep);
  try { localStorage.setItem("qa-board-tab", name); } catch (e) {}
}

/* A linked case shows the verdict it last got, so a card that claims to be in
   testing can be read against what the case actually said. */
function caseRef(id) {
  const h = HISTORY ? HISTORY[id] : null;
  const cls = h ? " s-" + h.last_status : "";
  return '<a class="caseref' + cls + '" href="#' + esc(id) + '" data-case="' + esc(id) + '">' +
    esc(id) + (h ? '<span class="v">' + h.last_status + "</span>" : "") + "</a>";
}

const KIND_LABEL = {task: "Task", bug: "Bug", story: "Story"};
function kindOf(kind) { return KIND_LABEL[kind] ? kind : "task"; }
function kindPill(kind) {
  const k = kindOf(kind);
  return '<span class="kind k-' + k + '">' + KIND_LABEL[k] + "</span>";
}
function kindPillEl(kind) {
  const k = kindOf(kind);
  const pill = document.createElement("span");
  pill.className = "kind k-" + k;
  pill.textContent = KIND_LABEL[k];
  return pill;
}

/* ---- stories ------------------------------------------------------------
   A story is a card; a task or bug names the one it belongs to in `story`.
   Everything about a story's progress is read off the board as it stands, so
   it can never disagree with the columns. Text that comes from the project
   (titles, ids) is written with textContent, never assembled into markup. */
const storyById = id => TASKS.find(t => t.id === id && t.kind === "story") || null;
const storyCards = id => TASKS.filter(t => id && t.story === id && t.kind !== "story");
function storyProgress(id) {
  const cards = storyCards(id);
  return {done: cards.filter(t => t.status === "done").length, total: cards.length};
}
function progressLabel(p) {
  return p.total ? p.done + " of " + p.total + " done" : "No cards yet";
}
// The stories a card can be put in: every one not archived, plus the one it is
// already in (so an archived story still shows as the current choice).
function storyChoices(current) {
  return TASKS.filter(t => t.kind === "story" && (!t.archived || t.id === current))
    .sort((a, b) => String(a.id).localeCompare(String(b.id), undefined, {numeric: true}));
}
function fillStorySelect(select, current, noneLabel) {
  if (!select) return;
  select.textContent = "";
  const none = document.createElement("option");
  none.value = ""; none.textContent = noneLabel || "No story";
  select.append(none);
  storyChoices(current).forEach(s => {
    const opt = document.createElement("option");
    opt.value = s.id;
    opt.textContent = s.id + " · " + s.title;
    select.append(opt);
  });
  if (current && !storyById(current)) {
    const gone = document.createElement("option");
    gone.value = current; gone.textContent = current + " · story removed";
    select.append(gone);
  }
  select.value = current || "";
}
// Cards are drawn as markup; their story names are written in afterwards.
function fillStoryRefs(root) {
  root.querySelectorAll(".storyref[data-story]").forEach(btn => {
    const id = btn.dataset.story;
    const story = storyById(id);
    const tag = document.createElement("b");
    tag.textContent = id;
    btn.textContent = "";
    btn.append(tag, document.createTextNode(story ? story.title : "story removed"));
    btn.classList.toggle("gone", !story);
    btn.title = story ? "Open story " + id + ": " + story.title : id + " is no longer on the board";
    btn.setAttribute("aria-label", btn.title);
  });
}

// The card is a summary; everything else is one click away in the dialog. Notes
// are clamped here rather than truncated in the data, so nothing is lost.

/* ---- what the task board says about itself ------------------------------
   The QA half's two panels answer "all cases" and "this run". The task half's
   answer the two questions worth asking of a board: where is the work, and
   what is on it. Same rule as the QA side — every figure is also a filter. */

const tstate = {
  col: "all", kind: "all", tprio: "all", has: "all",
  owner: "all", story: "all", search: "", archive: "active"
};
try { Object.assign(tstate, JSON.parse(localStorage.getItem("qa-board-tasks") || "{}")); } catch (e) {}
const savedTaskColumn = tstate.col;
let linkedTaskColumn = new URLSearchParams(location.search).get("column");
// /tasks?card=T-0012 opens that card, once: the Notes page links its cards here.
let linkedCard = new URLSearchParams(location.search).get("card");
if (COL_KEYS.includes(linkedTaskColumn)) tstate.col = linkedTaskColumn;

function failingCase(t) {
  const h = HISTORY || {};
  return (t.cases || []).some(id => h[id] && h[id].last_status === "FAIL");
}

function passedCases(t) {
  const ids = t.cases || [];
  const h = HISTORY || {};
  return ids.length > 0 && ids.every(id => h[id] && h[id].last_status === "PASS");
}

// A claim that holds needs no sentence; one that breaks does. The line is empty
// until the board contradicts itself, and then it is the only prose on the page.
function headnote(claim) {
  const el = document.getElementById("headnote");
  el.innerHTML = claim.bad ? claim.note : "";
  el.hidden = !claim.bad;
}

function taskStats() {
  // Every column counts now that Backlog is one of them; the figures name the
  // columns you are actually looking at, so folding one away takes its card
  // count with it rather than leaving a number for a column that is not there.
  const shown = shownCols();
  const keys = shown.map(([key]) => key);
  // ...and the round you are in. A header saying 264 cards over a board showing
  // twelve is a header nobody reads twice.
  const sprint = activeSprint();
  const here = t => keys.includes(t.status || "todo") &&
    (sprint === "all" || t.status === "backlog" || (t.sprint || "") === sprint);
  const active = TASKS.filter(t => !t.archived && here(t));
  const by = { backlog: 0, todo: 0, doing: 0, testing: 0, review: 0, done: 0 };
  let bugs = 0, stories = 0, p0 = 0, shots = 0, backed = 0, unlinked = 0, last = "";
  active.forEach(t => {
    by[t.status] = (by[t.status] || 0) + 1;
    if (t.kind === "bug") bugs++;
    if (t.kind === "story") stories++;
    if (t.priority === "P0") p0++;
    if ((t.shots || []).length) shots++;
    if (failingCase(t)) backed++;
    if (t.kind === "bug" && !(t.cases || []).length) unlinked++;
    if (t.updated > last) last = t.updated;
  });
  const open = active.length - by.done;
  const plain = active.length - bugs - stories;
  const archived = TASKS.filter(t => t.archived && here(t)).length;
  const FIG = {backlog: ["backlog", "backlog"], todo: ["to do", ""],
               doing: ["in progress", "doing"], testing: ["in testing", "testing"],
               review: ["needs your review", "review"], done: ["done", "done"]};
  const whereTitle = "Where the work is";
  const whereMeter = meter(shown.map(([key]) => [key, by[key]]));
  const whereFigures = shown.map(([key]) =>
    fig("col", key, FIG[key][0], by[key], FIG[key][1])).join("");

  document.getElementById("stats").innerHTML =
    '<section class="panel"><h2 class="ptitle">' + whereTitle +
      "<span>" + active.length + " active card" + (active.length === 1 ? "" : "s") + "</span></h2>" +
      whereMeter + '<ul class="figs">' + whereFigures + "</ul>" +
      '<p class="pnote">' + open + " open" +
        (last ? " &middot; last moved " + ago(last) : "") +
        (archived ? " &middot; " + archived + " archived" : "") + "</p>" +
    "</section>" +
    '<section class="panel"><h2 class="ptitle">What is on it' +
      "<span>a bug is a defect found; a task is work decided; a story is the outcome they serve</span></h2>" +
      meter([["FAIL", bugs], ["PASS", plain], ["story", stories]]) +
      '<ul class="figs">' +
        fig("kind", "bug", "bug" + (bugs === 1 ? "" : "s"), bugs, "bug") +
        fig("kind", "task", "task" + (plain === 1 ? "" : "s"), plain) +
        fig("kind", "story", "stor" + (stories === 1 ? "y" : "ies"), stories, "story") +
        fig("tprio", "P0", "P0", p0, "FAIL") +
        fig("has", "shots", "with a screenshot", shots) +
        fig("has", "failing", "on a failing case", backed) +
      "</ul>" +
      '<p class="pnote">' + (unlinked
        ? unlinked + " bug" + (unlinked === 1 ? "" : "s") + " name no case &mdash; nothing will " +
          "settle " + (unlinked === 1 ? "it" : "them")
        : (bugs ? "every bug names the case that will settle it" : "no bugs on the board")) +
      "</p>" +
    "</section>";

  document.querySelectorAll("#stats button[data-f]").forEach(b => {
    b.setAttribute("aria-pressed", tstate[b.dataset.f] === b.dataset.v ? "true" : "false");
  });
  // No claim of its own. The headnote belongs to the QA tab, where a broken
  // traceability claim is news; a card in testing that names no case is an
  // ordinary Tuesday here, and a line that says so every day is not read.
  headnote({bad: false, note: ""});
}

function taskVisible(t, ignoreColumn) {
  const sprint = activeSprint();
  if (sprint !== "all" && t.status !== "backlog" && (t.sprint || "") !== sprint) return false;
  if (tstate.archive === "active" && t.archived) return false;
  if (tstate.archive === "archived" && !t.archived) return false;
  if (!ignoreColumn && tstate.col !== "all" && t.status !== tstate.col) return false;
  if (tstate.kind !== "all" && (t.kind || "task") !== tstate.kind) return false;
  if (tstate.tprio !== "all" && t.priority !== tstate.tprio) return false;
  if (tstate.has === "shots" && !(t.shots || []).length) return false;
  if (tstate.has === "failing" && !failingCase(t)) return false;
  if (tstate.owner !== "all" && (t.owner || "") !== tstate.owner) return false;
  // One story's view: the story itself and every card that belongs to it.
  if (tstate.story !== "all" && t.id !== tstate.story && (t.story || "") !== tstate.story) return false;
  const q = (tstate.search || "").trim().toLocaleLowerCase();
  if (q && ![t.id, t.title, t.notes, t.owner, t.story || ""].concat(t.cases || [])
      .join(" ").toLocaleLowerCase().includes(q)) return false;
  return true;
}

function taskSort(a, b) {
  const rank = {P0: 0, P1: 1, P2: 2, P3: 3, "": 4};
  const byPriority = (rank[a.priority || ""] ?? 4) - (rank[b.priority || ""] ?? 4);
  return byPriority || String(a.id).localeCompare(String(b.id), undefined, {numeric: true});
}

// Numbers only: nothing here comes from the project's text.
function storyProgressInner(p) {
  const share = p.total ? Math.round(100 * p.done / p.total) : 0;
  return '<span class="sprog-meter" aria-hidden="true"><i style="width:' + share +
    '%"></i></span><span>' + progressLabel(p) + "</span>";
}

function taskCard(t) {
  const cases = (t.cases || []).map(caseRef).join(" ");
  const moved = (t.moves || []).length ? (t.moves || [])[t.moves.length - 1] : null;
  const shots = (t.shots || []).length;
  const notes = (t.notes || "").length > 190 ? t.notes.slice(0, 190).trim() + "…" : (t.notes || "");
  return '<article class="task' + (t.archived ? " archived" : "") +
    '" draggable="' + (t.archived ? "false" : "true") + '" data-id="' + esc(t.id) +
    '" id="' + esc(t.id) +
    '" data-kind="' + esc(t.kind || "task") + '">' +
    '<div class="tmeta">' +
      '<button type="button" class="tid" title="Copy ' + esc(t.id) + '">' +
        esc(t.id) + "</button>" +
      kindPill(t.kind) +
      (t.priority ? '<span class="prio p-' + esc(t.priority) + '">' + esc(t.priority) + "</span>" : "") +
      (t.owner ? '<span class="owner">' + esc(t.owner) + "</span>" : "") +
      '<span class="grow"></span>' +
    "</div>" +
    '<h3 title="Open the full card">' + esc(t.title) + "</h3>" +
    (t.kind === "story" ? '<p class="sprog">' + storyProgressInner(storyProgress(t.id)) + "</p>" : "") +
    (t.kind !== "story" && t.story
      ? '<button type="button" class="storyref" data-story="' + esc(t.story) + '"></button>' : "") +
    (notes ? '<p class="tnotes">' + esc(notes) + "</p>" : "") +
    '<div class="tfoot">' + cases +
      (shots ? '<span class="shots-n">' + shots + " shot" + (shots > 1 ? "s" : "") + "</span>" : "") +
      '<span class="grow" title="' + esc(stamp(t.updated)) + '">' +
      (moved && moved.at === t.updated ? "moved " : "updated ") + ago(t.updated) +
      (moved && moved.by ? " by " + esc(moved.by) : "") + "</span>" +
      (passedCases(t) && t.status !== "done" && !t.archived
        ? '<span class="move"><button class="settle" data-settle="1">Cases pass &middot; Done</button></span>'
        : "") +
      '<span class="move"><button data-open="1">Open</button></span>' +
    "</div></article>";
}

/* ---- the detail dialog -------------------------------------------------- */

let OPEN_ID = null;
// Voice capture asks which card is open, so what is said about it can link to it.
window.caddieCaptureContext = () => ({card: OPEN_ID && document.getElementById("detail").open ? OPEN_ID : ""});
// A note voice capture just saved or linked shows under the open card at once.
window.addEventListener("caddie:captured", ev => {
  const made = Array.isArray(ev.detail) ? ev.detail : [];
  const dlg = document.getElementById("detail");
  if (OPEN_ID && dlg && dlg.open && made.some(e => e && e.ok && (e.type === "note" || e.op === "note.link"))) fillDetailNotes(OPEN_ID);
});

function shotFigure(id, shot) {
  // Built with the project prefix here: an <img> written through innerHTML starts
  // loading before project-routing.js could rewrite its address.
  const url = window.caddieURL ? window.caddieURL(shot.url) : shot.url;
  return '<figure class="shot"><img src="' + esc(url) + '" alt="' + esc(shot.name) +
    '" data-zoom="' + esc(url) + '">' +
    '<button class="rm" type="button" data-shot="' + esc(shot.name) + '" title="Remove this screenshot">&times;</button>' +
    "<figcaption>" + esc(shot.name) + " &middot; " + Math.max(1, Math.round(shot.bytes / 1024)) +
    " KB</figcaption></figure>";
}

function detailHtml(t) {
  const kinds = [["task", "Task"], ["bug", "Bug"], ["story", "Story"]];
  const shots = (t.shots || []).map(sh => shotFigure(t.id, sh)).join("");
  const moves = (t.moves || []).slice().reverse().map(m =>
    "<li><b>" + esc(COL_TITLE[m.to] || m.to) + "</b>" +
    "<span>" + esc(stamp(m.at)) + "</span>" +
    (m.by ? "<span>by " + esc(m.by) + "</span>" : "") + "</li>").join("");
  return '<form class="dwrap" id="dform">' +
    '<div class="dhead">' +
      '<button type="button" class="tid" title="Copy ' + esc(t.id) + '">' +
        esc(t.id) + "</button>" + kindPill(t.kind) +
      (t.priority ? '<span class="prio p-' + esc(t.priority) + '">' + esc(t.priority) + "</span>" : "") +
      '<span class="pill">' + esc(COL_TITLE[t.status] || t.status) + "</span>" +
      '<button class="x" type="button" data-close="1">Close</button>' +
    "</div>" +
    '<div class="dbody">' +
      "<div>" +
        '<div class="dfield"><label for="d-title">Title</label>' +
          '<input id="d-title" name="title" value="' + esc(t.title) + '" maxlength="200" required></div>' +
        '<div class="dfield"><label for="d-notes">Notes &mdash; what it is, and what proving it looks like</label>' +
          '<textarea id="d-notes" name="notes">' + esc(t.notes || "") + "</textarea></div>" +
        // A story's own half: what proves it is met, and the cards delivering it.
        // Filled in by fillDetailStory, so every title is written as text.
        '<div class="dfield" id="d-accept-field"><label id="d-accept-label">Acceptance criteria' +
          ' &mdash; what has to be true for the story to be met</label>' +
          '<p class="accept-empty" id="d-accept-empty">None yet.</p>' +
          '<ol class="accept" id="d-accept" aria-labelledby="d-accept-label"></ol>' +
          '<div class="drow spaced"><button type="button" id="d-accept-add">Add criterion</button></div>' +
        "</div>" +
        (t.kind === "story"
          ? '<div class="dfield" id="d-story-cards-field"><label id="d-story-cards-label">Cards in this story</label>' +
              '<p class="sprog" id="d-story-progress"></p>' +
              '<ul class="scards" id="d-story-cards" aria-labelledby="d-story-cards-label"></ul>' +
              '<div class="drow slink"><select id="d-story-link" aria-label="A task or bug to put in this story"></select>' +
                '<button type="button" id="d-story-link-go">Link</button></div>' +
              '<div class="drow spaced"><button type="button" id="d-story-filter">' +
                "Show only this story’s cards</button></div>" +
            "</div>"
          : "") +
        // Notes linked to this card (notes.py). Loaded after the dialog paints and
        // filled by fillDetailNotes, every title written as text.
        '<div class="dfield" id="d-notes-field"><label id="d-notes-label">Linked notes</label>' +
          '<p class="scards-empty" id="d-notes-state" role="status">Reading notes\u2026</p>' +
          '<ul class="scards" id="d-note-list" aria-labelledby="d-notes-label"></ul>' +
          '<div class="drow slink"><select id="d-note-link" aria-label="A note to link to this card"></select>' +
            '<button type="button" id="d-note-link-go">Link note</button></div>' +
        "</div>" +
        '<div class="dfield"><label>Screenshots</label>' +
          '<div class="shots" id="d-shots">' + shots + "</div>" +
          '<div class="drop-shot" id="d-drop">Drop an image here, paste one, or ' +
            '<label for="d-file">choose a file</label>' +
            '<input type="file" id="d-file" accept="image/png,image/jpeg,image/gif,image/webp" multiple>' +
          "</div>" +
        "</div>" +
      "</div>" +
      '<div class="dside">' +
        '<div class="dfield"><label for="d-status">Column</label><select id="d-status" name="status">' +
          ALL_COLS.map(c => '<option value="' + c[0] + '"' + (c[0] === t.status ? " selected" : "") +
            ">" + c[1] + "</option>").join("") + "</select></div>" +
        '<div class="dfield"><label for="d-kind">Kind</label><select id="d-kind" name="kind">' +
          kinds.map(k => '<option value="' + k[0] + '"' +
            (k[0] === (t.kind || "task") ? " selected" : "") + ">" + k[1] + "</option>").join("") +
          "</select></div>" +
        '<div class="dfield" id="d-story-field"><label for="d-story">Story</label>' +
          '<select id="d-story" name="story"></select>' +
          (t.story ? '<button type="button" class="storyref" data-story="' + esc(t.story) + '"></button>' : "") +
        "</div>" +
        '<div class="dfield"><label for="d-prio">Priority</label><select id="d-prio" name="priority">' +
          ["", "P0", "P1", "P2", "P3"].map(x => '<option value="' + x + '"' +
            (x === (t.priority || "") ? " selected" : "") + ">" + (x || "No priority") +
            "</option>").join("") + "</select></div>" +
        '<div class="dfield"><label for="d-owner">Owner</label>' +
          '<input id="d-owner" name="owner" value="' + esc(t.owner || "") + '" maxlength="40"></div>' +
        '<div class="dfield"><label for="d-cases">QA cases it closes against</label>' +
          '<input id="d-cases" name="cases" value="' + esc((t.cases || []).join(" ")) +
          '" placeholder="QA-WEB-015"></div>' +
        '<div class="dfield"><label>Linked cases</label><div class="drow">' +
          ((t.cases || []).map(caseRef).join(" ") || '<span class="shots-n">None yet</span>') +
        "</div></div>" +
        '<div class="dfield"><label>The code</label>' +
          '<div id="d-commits" class="dcommits"><span class="shots-n">Reading git\u2026</span></div></div>' +
        '<div class="dfield"><label>Every column change</label><ul class="dmoves">' + moves +
        "</ul></div>" +
        '<div class="dfield"><label>Created</label><span class="shots-n">' +
          esc(stamp(t.created)) + "</span></div>" +
      "</div>" +
    "</div>" +
    '<div class="dfoot">' +
      // Delete sits alone on the left, away from Save: the two buttons a
      // mis-aimed click could confuse are the ones that must not be adjacent.
      // Closing is the head's X — one way out of the card, not two.
      '<button class="go danger" type="button" data-del="1">Delete task</button>' +
      '<span class="right">' +
      (t.archived
        ? '<button class="go" type="button" data-archive="false">Restore</button>'
        : (t.status === "done"
          ? '<button class="go" type="button" data-archive="true">Archive</button>' : "")) +
      '<span class="dsaved" id="d-saved"></span>' +
      '<button class="go" type="submit">Save</button></span>' +
    "</div></form>";
}

function growNotes(el) {
  if (!el) return;
  // Measure from scratch: scrollHeight only shrinks back if the box is allowed
  // to be small first, so a note that got shorter would keep the taller box.
  el.style.height = "auto";
  el.style.height = (el.scrollHeight + 2) + "px";
}


// Edits in the open card that Save has not written yet. Moving to another card
// from inside the dialog (a story's card list, a card's story) asks first.
let DETAIL_DIRTY = false;

function openDetail(id) {
  const t = TASKS.find(x => x.id === id);
  if (!t) return;
  OPEN_ID = id;
  DETAIL_DIRTY = false;
  const dlg = document.getElementById("detail");
  dlg.innerHTML = detailHtml(t);
  fillDetailStory(t);
  fillDetailNotes(id);
  if (!dlg.open) dlg.showModal();
  dlg.querySelector("#d-title").focus();
  growNotes(dlg.querySelector("#d-notes"));
  fillCommits(id);
}

async function leaveDetailEdits() {
  return !DETAIL_DIRTY || await CaddieConfirm.ask({title: "Discard your unsaved changes?",
    message: "This card has changes that are not saved yet.",
    confirmLabel: "Discard changes", cancelLabel: "Cancel", tone: "danger", focus: "cancel"});
}

/* The story half of the detail: the Story picker on a task or bug, and on a
   story its acceptance criteria and the cards it holds. Which half shows
   follows the Kind picker, so changing the kind shows what Save will keep. */
function fillDetailStory(t) {
  fillStorySelect(document.getElementById("d-story"), t.story || "");
  fillStoryRefs(document.getElementById("detail"));
  (t.kind === "story" ? (t.acceptance || []) : []).forEach(text => addAcceptRow(text, false));
  syncAcceptRows();
  if (t.kind === "story") fillStoryCards(t.id);
  applyDetailKind();
}

function applyDetailKind() {
  const kind = document.getElementById("d-kind");
  if (!kind) return;
  const story = kind.value === "story";
  document.getElementById("d-story-field").hidden = story;
  document.getElementById("d-accept-field").hidden = !story;
  const cards = document.getElementById("d-story-cards-field");
  if (cards) cards.hidden = !story;
}

function addAcceptRow(text, focus) {
  const list = document.getElementById("d-accept");
  if (!list || list.children.length >= MAX_ACCEPTANCE) return;
  const row = document.createElement("li");
  const field = document.createElement("input");
  field.className = "accept-item";
  field.maxLength = MAX_ACCEPTANCE_CHARS;
  field.value = text || "";
  field.placeholder = "Something a person can check";
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "accept-rm";
  remove.textContent = "\u00d7";
  row.append(field, remove);
  list.append(row);
  syncAcceptRows();
  if (focus) field.focus();
}

// Numbers the rows for screen readers and keeps the Add button honest about the limit.
function syncAcceptRows() {
  const list = document.getElementById("d-accept");
  if (!list) return;
  Array.from(list.children).forEach((row, i) => {
    row.querySelector(".accept-item").setAttribute("aria-label", "Criterion " + (i + 1));
    row.querySelector(".accept-rm").setAttribute("aria-label", "Remove criterion " + (i + 1));
  });
  document.getElementById("d-accept-empty").hidden = list.children.length > 0;
  const add = document.getElementById("d-accept-add");
  add.disabled = list.children.length >= MAX_ACCEPTANCE;
  add.title = add.disabled ? "A story takes at most " + MAX_ACCEPTANCE + " criteria" : "";
}

function acceptValues() {
  return Array.from(document.querySelectorAll("#d-accept .accept-item"))
    .map(field => field.value.trim()).filter(Boolean);
}

// The cards list and the link picker are redrawn on their own, so linking or
// unlinking a card never throws away what is being typed in the story itself.
function fillStoryCards(storyId) {
  const list = document.getElementById("d-story-cards");
  if (!list) return;
  const cards = storyCards(storyId).sort(taskSort);
  list.textContent = "";
  cards.forEach(c => {
    const row = document.createElement("li");
    const open = document.createElement("button");
    open.type = "button";
    open.className = "scard-open" + (c.status === "done" ? " done" : "");
    open.dataset.openCard = c.id;
    const id = document.createElement("code"); id.textContent = c.id;
    const title = document.createElement("span"); title.className = "tt"; title.textContent = c.title;
    const status = document.createElement("span"); status.className = "st";
    status.textContent = COL_TITLE[c.status] || c.status || "";
    open.append(id, kindPillEl(c.kind), title, status);
    open.setAttribute("aria-label", "Open " + c.id + ": " + c.title + " (" + status.textContent + ")");
    const unlink = document.createElement("button");
    unlink.type = "button";
    unlink.dataset.unlink = c.id;
    unlink.textContent = "Unlink";
    unlink.setAttribute("aria-label", "Take " + c.id + " out of this story");
    row.append(open, unlink);
    list.append(row);
  });
  if (!cards.length) {
    const empty = document.createElement("li");
    empty.className = "scards-empty";
    empty.textContent = "No cards in this story yet. Link a task or bug below, or pick this story on the card.";
    list.append(empty);
  }
  const p = storyProgress(storyId);
  document.getElementById("d-story-progress").innerHTML = storyProgressInner(p);
  const pick = document.getElementById("d-story-link");
  pick.textContent = "";
  const first = document.createElement("option");
  first.value = ""; first.textContent = "Link a task or bug…";
  pick.append(first);
  TASKS.filter(c => c.kind !== "story" && !c.archived && c.story !== storyId).sort(taskSort).forEach(c => {
    const opt = document.createElement("option");
    opt.value = c.id;
    opt.textContent = c.id + " · " + KIND_LABEL[kindOf(c.kind)] + " · " + c.title +
      (c.story ? " (now in " + c.story + ")" : "");
    pick.append(opt);
  });
  document.getElementById("d-story-link-go").disabled = pick.options.length < 2;
}

// One way to change a card's story from inside a story, for both directions.
async function setCardStory(cardId, storyId) {
  try {
    await taskApi("/api/tasks/" + encodeURIComponent(cardId), {story: storyId, by: "board"});
    await reloadTasks();
    return true;
  } catch (e) {
    boardNotice("Could not " + (storyId ? "link " + cardId + " to " + storyId : "unlink " + cardId), e.message);
    return false;
  }
}

/* The notes linked to the open card. A note is its own record (the Notes page
   owns it), so linking and unlinking write at once and never touch this card's
   unsaved edits; opening one leaves for the Notes page. */
async function fillDetailNotes(cardId) {
  const state = () => document.getElementById("d-notes-state");
  let linked, all;
  try {
    const [mine, every] = await Promise.all([
      fetch("/api/notes?card=" + encodeURIComponent(cardId)),
      fetch("/api/notes")
    ]);
    const a = await mine.json(), b = await every.json();
    if (!mine.ok || !every.ok) throw new Error(a.error || b.error || "the server refused");
    linked = a.notes || []; all = b.notes || [];
  } catch (e) {
    if (OPEN_ID !== cardId || !state()) return;
    state().textContent = "Notes could not be read: " + e.message;
    state().hidden = false;
    document.getElementById("d-note-link").disabled = true;
    document.getElementById("d-note-link-go").disabled = true;
    return;
  }
  const list = document.getElementById("d-note-list");
  if (OPEN_ID !== cardId || !list) return;      // another card opened meanwhile
  list.textContent = "";
  linked.forEach(n => {
    const row = document.createElement("li");
    const open = document.createElement("a");
    open.className = "scard-open";
    open.href = "/notes?note=" + encodeURIComponent(n.id);
    open.dataset.openNote = n.id;
    const id = document.createElement("code"); id.textContent = n.id;
    const title = document.createElement("span"); title.className = "tt"; title.textContent = n.title;
    const when = document.createElement("span"); when.className = "st"; when.textContent = ago(n.updated);
    open.append(id, title, when);
    open.setAttribute("aria-label", "Open note " + n.id + " on the Notes page: " + n.title);
    const unlink = document.createElement("button");
    unlink.type = "button";
    unlink.dataset.unlinkNote = n.id;
    unlink.textContent = "Unlink";
    unlink.setAttribute("aria-label", "Unlink note " + n.id + " from " + cardId);
    row.append(open, unlink);
    list.append(row);
  });
  const empty = state();
  empty.hidden = linked.length > 0;
  empty.textContent = "No notes linked yet. Link one below, or write one on the Notes page.";
  const pick = document.getElementById("d-note-link");
  pick.textContent = "";
  const first = document.createElement("option");
  first.value = ""; first.textContent = "Link a note\u2026";
  pick.append(first);
  all.filter(n => !(n.cards || []).includes(cardId)).forEach(n => {
    const opt = document.createElement("option");
    opt.value = n.id;
    opt.textContent = n.id + " \u00b7 " + n.title;
    pick.append(opt);
  });
  pick.disabled = pick.options.length < 2;
  document.getElementById("d-note-link-go").disabled = pick.disabled;
}

async function setNoteLink(noteId, cardId, link) {
  try {
    await taskApi("/api/notes/" + encodeURIComponent(noteId), link ? {link: cardId} : {unlink: cardId});
    return true;
  } catch (e) {
    boardNotice("Could not " + (link ? "link " + noteId + " to " : "unlink " + noteId + " from ") + cardId, e.message);
    return false;
  }
}

/* The commits behind a card. Not a field on the card: a sha copied onto a card
   is a second source of truth that can disagree with git, and it cannot be
   clicked. The commit message carries the link instead — a `Task: T-0285`
   trailer — and this reads it back out. Loaded after the dialog paints,
   because it costs a git subprocess and the card should open instantly. */
async function fillCommits(id) {
  const slot = () => document.getElementById("d-commits");
  let data;
  try {
    data = await (await fetch("/api/tasks/" + encodeURIComponent(id) + "/commits")).json();
  } catch (e) { data = null; }
  const box = slot();
  if (!box || OPEN_ID !== id) return;      // the card closed while git was thinking
  const rows = (data && data.commits) || [];
  if (!rows.length) {
    box.innerHTML = '<span class="shots-n">No commit claims this card.</span>' +
      '<p class="why">End the commit message with <code>' + esc(data ? data.trailer : "Task:") +
      " " + esc(id) + "</code> and it will show up here, linked.</p>";
    return;
  }
  const base = (data && data.base) || "";
  box.innerHTML = rows.map(c => {
    const inner = "<code>" + esc(c.short) + "</code>" +
      '<span class="sub">' + esc(c.subject) + "</span>";
    return base
      ? '<a class="' + (c.claimed ? "" : "loose") + '" href="' + esc(base) + "/commit/" +
        esc(c.sha) + '" target="_blank" rel="noopener" title="' +
        esc(c.subject + " \u2014 " + c.author) + '">' + inner + "</a>"
      : '<span class="c ' + (c.claimed ? "" : "loose") + '">' + inner + "</span>";
  }).join("") + (rows.some(c => !c.claimed)
    ? '<p class="why">Dimmed ones only mention ' + esc(id) +
      " somewhere in the message \u2014 they may not be its work.</p>" : "");
}

function closeDetail() {
  OPEN_ID = null;
  const dlg = document.getElementById("detail");
  if (dlg.open) dlg.close();
  dlg.innerHTML = "";
}

/* An image becomes base64 in the page and travels as JSON: the board has a
   FileReader, and a multipart parser is not worth writing for this. */
function readAsDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error("could not read " + file.name));
    reader.readAsDataURL(file);
  });
}

async function attachShots(id, files) {
  const list = Array.prototype.slice.call(files).filter(f => /^image\//.test(f.type));
  if (!list.length) return;
  for (const file of list) {
    try {
      const data = await readAsDataUrl(file);
      await taskApi("/api/tasks/" + encodeURIComponent(id) + "/shots",
                    { name: file.name || "pasted.png", data: data });
    } catch (e) {
      boardNotice("Could not attach " + (file.name || "that image"), e.message);
    }
  }
  await reloadTasks();
  if (OPEN_ID === id) openDetail(id);
}

// The columns dropdown. The button says how many are folded away, because that
// changes what the board and every figure over it are counting; the menu is
// one checkbox per column with its card count beside it. The last visible
// column cannot be unticked — an empty board is indistinguishable from a
// broken one.
function renderColumnSwitches() {
  const counts = {};
  COLS.forEach(([key]) => { counts[key] = 0; });
  // The same scope the columns themselves use. Without it Done counted every
  // card ever finished, so the menu said 259 next to a column showing 4 — and
  // the number you are shown beside a column has to be that column's.
  const sprint = activeSprint();
  TASKS.forEach(t => {
    if (tstate.archive === "active" && t.archived) return;
    if (tstate.archive === "archived" && !t.archived) return;
    const key = t.status || "todo";
    if (!(key in counts)) return;
    if (sprint !== "all" && key !== "backlog" && (t.sprint || "") !== sprint) return;
    counts[key]++;
  });
  const shown = COLS.length - hidden.size;
  document.getElementById("colsw-label").innerHTML = "Columns" + (hidden.size
    ? ' <em>' + shown + "/" + COLS.length + "</em>" : "") + '<span class="chev"></span>';
  document.getElementById("colmenu").innerHTML = COLS.map(([key, title]) => {
    const on = !hidden.has(key);
    const locked = on && shown === 1;
    return '<label class="' + (locked ? "locked" : "") + '">' +
      '<input type="checkbox" data-col-toggle="' + key + '"' + (on ? " checked" : "") +
      (locked ? " disabled" : "") + ">" + esc(title) +
      "<span>" + counts[key] + "</span></label>";
  }).join("") + (hidden.size
    ? '<button type="button" data-col-toggle="*">Show all</button>' : "");
}

function renderSprintSwitch() {
  const label = document.getElementById("sprintsw-label");
  const menu = document.getElementById("sprintmenu");
  if (!label || !menu) return;
  const here = activeSprint();
  const open = {}, held = {};
  SPRINTS.forEach(sp => { open[sp.id] = 0; held[sp.id] = 0; });
  let loose = 0, looseHeld = 0, allOpen = 0;
  TASKS.forEach(t => {
    if (t.status === "backlog") return;
    const running = !t.archived && t.status !== "done";
    const key = t.sprint && t.sprint in open ? t.sprint : "";
    if (key) { held[key]++; if (running) open[key]++; }
    else { looseHeld++; if (running) loose++; }
    if (running) allOpen++;
  });
  label.innerHTML = (here === "all" ? "All sprints" : esc(sprintName(here))) +
    '<span class="chev"></span>';
  // A round with nothing open is not empty, it is finished — so it says how
  // much it closed rather than a zero that reads like it holds nothing.
  const tally = (running, total) => running
    ? String(running)
    : (total ? total + ' <i>done</i>' : "0");
  const row = (id, title, count, note) =>
    '<button type="button" class="pick' + (here === id ? " on" : "") +
      '" data-sprint="' + esc(id) + '">' + esc(title) +
      (note ? ' <em>' + esc(note) + "</em>" : "") +
      '<span>' + count + "</span></button>";
  const rows = SPRINTS.slice().reverse().map(sp =>
    row(sp.id, sp.name, tally(open[sp.id] || 0, held[sp.id] || 0),
        sp.id === CURRENT_SPRINT ? "current" : ""));
  if (looseHeld) rows.push(row("", "No sprint", tally(loose, looseHeld), ""));
  menu.innerHTML =
    row("all", "All sprints", tally(allOpen, allOpen), "") +
    (rows.length ? '<hr>' + rows.join("") : "") +
    '<form class="newsprint" id="newsprint">' +
      '<input id="sprintname" placeholder="Next sprint\u2019s name" maxlength="40" ' +
      'aria-label="Name the next sprint">' +
      '<button type="submit">Start</button>' +
    "</form>" +
    '<p class="hint">Starting a sprint carries every card that is not done and ' +
    "not in the backlog into it.</p>";
}

function renderTasks() {
  const kan = document.getElementById("kan");
  const shown = tstate.col === "all" ? shownCols() : COLS.filter(([key]) => key === tstate.col);
  renderColumnSwitches();
  renderSprintSwitch();
  kan.style.gridTemplateColumns = "repeat(" + shown.length + ", minmax(0, 1fr))";
  // A story the board no longer has cannot be the one being looked at.
  if (tstate.story !== "all" && !storyById(tstate.story)) tstate.story = "all";
  fillStorySelect(document.getElementById("task-story"), tstate.story === "all" ? "" : tstate.story,
                  "All stories");
  const storyPick = document.getElementById("task-story");
  storyPick.options[0].value = "all";
  storyPick.value = tstate.story;
  const filtered = tstate.col !== "all" || tstate.kind !== "all" ||
                   tstate.tprio !== "all" || tstate.has !== "all" || tstate.story !== "all" ||
                   tstate.owner !== "all" || tstate.search || tstate.archive !== "active";
  // The sprint is a scope, not a filter: a column's own count is what that
  // column holds in the round you are looking at, and the badge's fraction is
  // still about the filter bar.
  const sprint = activeSprint();
  kan.innerHTML = shown.map(([key, title]) => {
    const all = TASKS.filter(t => (t.status || "todo") === key &&
      (sprint === "all" || key === "backlog" || (t.sprint || "") === sprint) &&
      (tstate.archive === "all" || (tstate.archive === "archived" ? t.archived : !t.archived)));
    const mine = all.filter(task => taskVisible(task, false)).sort(taskSort);
    // The column keeps its real count; the filter says how much of it is showing.
    const badge = filtered && mine.length !== all.length
      ? mine.length + "/" + all.length : String(all.length);
    const cards = mine.length
      ? mine.map(taskCard).join("")
      : '<p class="hint">' + (all.length ? "Nothing here matches that." : "Nothing here yet.") +
        "</p>";
    return '<section class="col" data-col="' + key + '"><header><h2>' + title +
      '</h2><span class="n">' + badge + "</span></header>" +
      (key === "review" ? '<p class="hint">Your decision or approval is needed. Technical review stays in the work columns.</p>' : '') +
      (key === "backlog" ? '<p class="hint">Parked until you promote it. Agents do not take their next card from here.</p>' : '') +
      '<div class="drop">' + cards + "</div></section>";
  }).join("");
  fillStoryRefs(kan);
  const owner = document.getElementById("task-owner");
  const owners = Array.from(new Set(TASKS.map(t => t.owner).filter(Boolean))).sort();
  owner.innerHTML = '<option value="all">All owners</option>' + owners.map(name =>
    '<option value="' + esc(name) + '"' + (name === tstate.owner ? " selected" : "") + '>' +
      esc(name) + '</option>').join("");
  if (!owners.includes(tstate.owner)) { tstate.owner = "all"; owner.value = "all"; }
  document.getElementById("task-search").value = tstate.search || "";
  document.querySelectorAll("#taskbar button[data-f]").forEach(b => {
    b.setAttribute("aria-pressed", tstate[b.dataset.f] === b.dataset.v ? "true" : "false");
  });
  if (TAB === "tasks") taskStats();
  try { localStorage.setItem("qa-board-tasks", JSON.stringify(
    linkedTaskColumn ? {...tstate, col:savedTaskColumn} : tstate)); } catch (e) {}
  const active = TASKS.filter(t => !t.archived && t.status !== "backlog" &&
    (sprint === "all" || (t.sprint || "") === sprint));
  const done = active.filter(t => t.status === "done").length;
  const bugs = active.filter(t => t.kind === "bug").length;
  const stories = active.filter(t => t.kind === "story").length;
  const plain = active.length - bugs - stories;
  document.getElementById("tasknote").textContent = active.length
    ? active.length + " active card" + (active.length === 1 ? "" : "s") + " — " + bugs + " bug" +
      (bugs === 1 ? "" : "s") + ", " + plain + " task" + (plain === 1 ? "" : "s") +
      (stories ? ", " + stories + " stor" + (stories === 1 ? "y" : "ies") : "") +
      "; " + (active.length - done) + " open, " + done +
      " done. Priority orders each column. Click a card to open it; drag or use arrows to move it."
    : "No cards yet. The first field below is the whole ceremony.";
}

async function taskApi(url, body) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {})
  });
  if (!res.ok) {
    let message = res.status + "";
    try { message = (await res.json()).error || message; } catch (e) {}
    throw new Error(message);
  }
  return res.json();
}

async function reloadTasks() {
  const file = await (await fetch("/api/tasks")).json();
  TASKS = file.tasks || [];
  SPRINTS = file.sprints || [];
  CURRENT_SPRINT = file.sprint || "";
  BOARD_VERSION = await boardVersion();
  renderTasks();
}

/* ---- keeping up with everyone else -------------------------------------- */
/* The board is not only edited here: an agent moves a card over MCP, the CLI
   writes one from a terminal, and the page had no idea until someone pressed
   reload. It cannot poll the board itself to find out — that is 744 KB to
   learn "nothing happened". So it polls a fingerprint of the files instead,
   31 bytes, and fetches the board only when that changes. */
const BOARD_POLL_MS = 4000;
let BOARD_VERSION = null;
let boardTimer = null;

async function boardVersion() {
  try {
    const res = await fetch("/api/tasks/version", { cache: "no-store" });
    return res.ok ? (await res.json()).version : null;
  } catch (e) { return null; }        // the console going down is not an error here
}

function boardBusy() {
  // Never pull the ground out from under someone mid-edit: a detail dialog
  // open, or a half-typed card in the composer, means the reload waits for the
  // next tick rather than discarding what they were doing.
  const detail = document.getElementById("detail");
  if (detail && detail.open) return true;
  const title = document.querySelector("#compose input.title");
  const description = document.getElementById("t-description");
  return !!taskDraftCall || !!(title && title.value.trim()) || !!(description && description.value.trim());
}

async function pollBoard() {
  if (TAB !== "tasks" || document.hidden || boardBusy()) return;
  const seen = await boardVersion();
  if (seen && BOARD_VERSION && seen !== BOARD_VERSION) await reloadTasks();
  else if (seen && !BOARD_VERSION) BOARD_VERSION = seen;
}

function startBoardPoll() {
  if (boardTimer) return;
  boardTimer = setInterval(pollBoard, BOARD_POLL_MS);
  // A tab that was hidden for an hour should be right the moment it is looked
  // at again, not four seconds later.
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) pollBoard();
  });
}


async function moveTask(id, status) {
  const task = TASKS.find(t => t.id === id);
  if (!task || task.status === status) return;
  const before = task.status;
  task.status = status;           // optimistic, so the card lands where it was dropped
  renderTasks();
  try {
    await taskApi("/api/tasks/" + encodeURIComponent(id), { status: status });
    await reloadTasks();
  } catch (e) {
    task.status = before;         // the file is the truth; put it back and say why
    renderTasks();
    boardNotice("Could not move " + id, e.message);
  }
}

/* Drag and drop is the fast path, never the only one: the arrows on every card
   do the same move from the keyboard. */
document.addEventListener("dragstart", ev => {
  const card = ev.target.closest(".task");
  if (!card) return;
  ev.dataTransfer.setData("text/plain", card.dataset.id);
  ev.dataTransfer.effectAllowed = "move";
  card.classList.add("dragging");
});
document.addEventListener("dragend", ev => {
  const card = ev.target.closest(".task");
  if (card) card.classList.remove("dragging");
  document.querySelectorAll(".col.over").forEach(c => c.classList.remove("over"));
});
document.addEventListener("dragover", ev => {
  const col = ev.target.closest(".col");
  if (!col) return;
  ev.preventDefault();
  ev.dataTransfer.dropEffect = "move";
  document.querySelectorAll(".col.over").forEach(c => { if (c !== col) c.classList.remove("over"); });
  col.classList.add("over");
});
document.addEventListener("drop", ev => {
  const col = ev.target.closest(".col");
  if (!col) return;
  ev.preventDefault();
  col.classList.remove("over");
  const id = ev.dataTransfer.getData("text/plain");
  if (id) moveTask(id, col.dataset.col);
});

// The menu stays open while you tick through it — hiding three columns is one
// decision, not three trips to the same button — and closes on the next click
// outside it or on Escape.
document.getElementById("colsw").addEventListener("change", ev => {
  const box = ev.target.closest("input[data-col-toggle]");
  if (box) toggleCol(box.dataset.colToggle);
});
document.getElementById("colsw").addEventListener("click", ev => {
  const all = ev.target.closest('button[data-col-toggle="*"]');
  if (!all) return;
  hidden = new Set();
  try { localStorage.setItem("qa-board-cols", "[]"); } catch (e) {}
  renderTasks();
});
document.addEventListener("click", ev => {
  document.querySelectorAll("details.colsw[open]").forEach(dd => {
    if (!dd.contains(ev.target)) dd.open = false;
  });
});
document.addEventListener("keydown", ev => {
  if (ev.key !== "Escape") return;
  document.querySelectorAll("details.colsw[open]").forEach(dd => { dd.open = false; });
});

/* The sprint the board is looking at, and the one gesture that opens the next
   one. Naming it is the whole ceremony: the carry-over is the server's job,
   because doing it card by card is how a board stops being trusted. */
document.getElementById("sprintsw").addEventListener("click", ev => {
  const pick = ev.target.closest("button[data-sprint]");
  if (!pick) return;
  document.getElementById("sprintsw").open = false;
  setSprintView(pick.dataset.sprint);
});
document.getElementById("sprintsw").addEventListener("submit", async ev => {
  ev.preventDefault();
  const field = document.getElementById("sprintname");
  const name = (field.value || "").trim();
  if (!name) { field.focus(); return; }
  const button = ev.target.querySelector("button");
  button.disabled = true;
  try {
    const made = await taskApi("/api/sprints", { name: name });
    document.getElementById("sprintsw").open = false;
    await reloadTasks();
    setSprintView(made.id);
    document.getElementById("tasknote").textContent = made.name +
      " started \u2014 " + made.moved.length + " card" +
      (made.moved.length === 1 ? "" : "s") + " carried over from the last round.";
  } catch (e) {
    boardNotice("Could not start that sprint", e.message);
  } finally {
    button.disabled = false;
  }
});

document.addEventListener("click", ev => {
  // A case reference jumps to that case, on the tab that holds it.
  const ref = ev.target.closest("a.caseref");
  if (ref) {
    ev.preventDefault();
    tabTo("qa");
    const target = document.getElementById(ref.dataset.case);
    if (target) { location.hash = ref.dataset.case; target.scrollIntoView({ block: "center" }); }
    else boardNotice(ref.dataset.case + " is not a case in this repository.");
    return;
  }

  // A card's story, on the card or in its detail, opens that story.
  const sref = ev.target.closest(".storyref[data-story]");
  if (sref) { openStoryFrom(sref.dataset.story, !!sref.closest("#detail")); return; }

  const tid = ev.target.closest(".tid");
  if (tid) {
    // Not the title, not the URL — the id alone, which is what a commit
    // message and a curl both want.
    const id = tid.textContent.trim();
    if (copyId(id)) {
      tid.textContent = "COPIED";
      tid.classList.add("copied");
      clearTimeout(tid._back);
      tid._back = setTimeout(() => {
        tid.textContent = id;
        tid.classList.remove("copied");
      }, 1100);
    } else {
      // A browser that refused the write should not leave you thinking it
      // worked. Select it instead so Cmd-C still has something to take.
      const r = document.createRange();
      r.selectNodeContents(tid);
      const sel = getSelection();
      sel.removeAllRanges();
      sel.addRange(r);
    }
    return;
  }

  const settle = ev.target.closest(".task [data-settle]");
  if (settle) {
    const task = TASKS.find(t => t.id === settle.closest(".task").dataset.id);
    if (task) moveTask(task.id, "done");
    return;
  }

  // Anywhere on the card that is not one of its own controls opens the card.
  const card = ev.target.closest(".task");
  if (card && !ev.target.closest("button") && !ev.target.closest("a")) {
    openDetail(card.dataset.id);
  }
  const open = ev.target.closest(".task [data-open]");
  if (open) openDetail(open.closest(".task").dataset.id);
});

/* execCommand is deprecated but synchronous and permission-free; the async
   clipboard API needs a granted origin, which a tool served over plain http on
   localhost does not reliably have. Same approach as the Scripts page. */
function copyId(text) {
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.style.cssText = "position:fixed;top:0;left:0;width:1px;height:1px;opacity:0";
  document.body.appendChild(ta);
  ta.select();
  let ok = false;
  try { ok = document.execCommand("copy"); } catch { ok = false; }
  ta.remove();
  return ok;
}

/* ---- dialog events ------------------------------------------------------ */

document.getElementById("detail").addEventListener("click", ev => {
  if (ev.target.closest("[data-close]")) { closeDetail(); return; }
  // The backdrop is the dialog element itself: the form fills it, so a click
  // that lands on the dialog and not on the form landed outside the card.
  if (ev.target.id === "detail") { closeDetail(); return; }

  const zoom = ev.target.closest("[data-zoom]");
  if (zoom) {
    const box = document.getElementById("lightbox");
    box.innerHTML = '<img src="' + esc(zoom.dataset.zoom) + '" alt="">';
    box.showModal();
    return;
  }

  const ref = ev.target.closest("a.caseref");
  if (ref) {
    ev.preventDefault();
    closeDetail();
    tabTo("qa");
    const target = document.getElementById(ref.dataset.case);
    if (target) { location.hash = ref.dataset.case; target.scrollIntoView({ block: "center" }); }
    else boardNotice(ref.dataset.case + " is not a case in this repository.");
  }
});

async function openStoryFrom(id, fromDetail) {
  if (!storyById(id)) return;
  if (fromDetail && !await leaveDetailEdits()) return;
  openDetail(id);
}

/* The story controls inside the detail. Linking and unlinking write at once
   (they change another card, not this one); the criteria are this card's and
   wait for Save like every other field. */
document.getElementById("detail").addEventListener("click", async ev => {
  const add = ev.target.closest("#d-accept-add");
  if (add) { addAcceptRow("", true); DETAIL_DIRTY = true; return; }

  const rm = ev.target.closest(".accept-rm");
  if (rm) {
    const row = rm.closest("li");
    const next = row.nextElementSibling || row.previousElementSibling;
    row.remove();
    syncAcceptRows();
    DETAIL_DIRTY = true;
    (next ? next.querySelector(".accept-item") : document.getElementById("d-accept-add")).focus();
    return;
  }

  const openCard = ev.target.closest("[data-open-card]");
  if (openCard) {
    if (await leaveDetailEdits()) openDetail(openCard.dataset.openCard);
    return;
  }

  const openNote = ev.target.closest("[data-open-note]");
  if (openNote) {
    ev.preventDefault();
    if (await leaveDetailEdits()) location.assign(openNote.href);
    return;
  }

  const unlinkNote = ev.target.closest("[data-unlink-note]");
  if (unlinkNote && OPEN_ID) {
    const cardId = OPEN_ID;
    const row = unlinkNote.closest("li");
    const after = row.nextElementSibling ? row.nextElementSibling.querySelector("[data-unlink-note]") : null;
    const nextId = after ? after.dataset.unlinkNote : "";
    unlinkNote.disabled = true;
    const done = await setNoteLink(unlinkNote.dataset.unlinkNote, cardId, false);
    if (OPEN_ID !== cardId) return;
    await fillDetailNotes(cardId);
    const target = (done && nextId && document.querySelector('#d-note-list [data-unlink-note="' + CSS.escape(nextId) + '"]'))
      || (done ? document.getElementById("d-note-link")
               : document.querySelector('#d-note-list [data-unlink-note="' + CSS.escape(unlinkNote.dataset.unlinkNote) + '"]'));
    if (target) target.focus();
    return;
  }

  const linkNote = ev.target.closest("#d-note-link-go");
  if (linkNote && OPEN_ID) {
    const pick = document.getElementById("d-note-link");
    if (!pick.value) { pick.focus(); return; }
    const cardId = OPEN_ID;
    linkNote.disabled = true;
    await setNoteLink(pick.value, cardId, true);
    if (OPEN_ID !== cardId) return;
    await fillDetailNotes(cardId);
    document.getElementById("d-note-link").focus();
    return;
  }

  const unlink = ev.target.closest("[data-unlink]");
  if (unlink && OPEN_ID) {
    const storyId = OPEN_ID;
    const row = unlink.closest("li");
    const after = row.nextElementSibling ? row.nextElementSibling.querySelector("[data-unlink]") : null;
    const nextId = after ? after.dataset.unlink : "";
    unlink.disabled = true;
    const done = await setCardStory(unlink.dataset.unlink, "");
    if (OPEN_ID !== storyId) return;
    fillStoryCards(storyId);
    const target = (done && nextId && document.querySelector('#d-story-cards [data-unlink="' + CSS.escape(nextId) + '"]'))
      || (done ? document.getElementById("d-story-link") : document.querySelector('#d-story-cards [data-unlink="' + CSS.escape(unlink.dataset.unlink) + '"]'));
    if (target) target.focus();
    return;
  }

  const link = ev.target.closest("#d-story-link-go");
  if (link && OPEN_ID) {
    const pick = document.getElementById("d-story-link");
    if (!pick.value) { pick.focus(); return; }
    const storyId = OPEN_ID;
    link.disabled = true;
    await setCardStory(pick.value, storyId);
    if (OPEN_ID !== storyId) return;
    fillStoryCards(storyId);
    document.getElementById("d-story-link").focus();
    return;
  }

  const only = ev.target.closest("#d-story-filter");
  if (only && OPEN_ID) {
    const storyId = OPEN_ID;
    if (!await leaveDetailEdits()) return;
    tstate.story = storyId;
    closeDetail();
    renderTasks();
    document.getElementById("task-story").focus();
  }
});

document.getElementById("detail").addEventListener("keydown", ev => {
  // Enter in a criterion starts the next one rather than saving the card.
  if (ev.key !== "Enter" || !ev.target.classList.contains("accept-item")) return;
  ev.preventDefault();
  addAcceptRow("", true);
  DETAIL_DIRTY = true;
});

["input", "change"].forEach(name => {
  document.getElementById("detail").addEventListener(name, ev => {
    if (ev.target.id === "d-story-link" || ev.target.id === "d-note-link" || ev.target.id === "d-file") return;
    if (ev.target.closest("#dform")) DETAIL_DIRTY = true;
    if (name === "change" && ev.target.id === "d-kind") applyDetailKind();
  });
});

document.getElementById("lightbox").addEventListener("click", ev => {
  ev.currentTarget.close();
  ev.currentTarget.innerHTML = "";
});

// The dialog closes on Escape and on the backdrop by itself; this is only so the
// markup does not sit in the document holding stale values afterwards.
document.getElementById("detail").addEventListener("close", () => {
  OPEN_ID = null;
  document.getElementById("detail").innerHTML = "";
});

document.addEventListener("change", ev => {
  if (ev.target.id === "d-file" && OPEN_ID) attachShots(OPEN_ID, ev.target.files);
  if (ev.target.id === "task-owner") {
    tstate.owner = ev.target.value;
    renderTasks();
  }
  if (ev.target.id === "task-story") {
    tstate.story = ev.target.value || "all";
    renderTasks();
  }
  if (ev.target.id === "t-kind") applyComposeKind();
});

document.addEventListener("input", ev => {
  if (ev.target.id === "d-notes") { growNotes(ev.target); return; }
  if (ev.target.id !== "task-search") return;
  tstate.search = ev.target.value;
  renderTasks();
});

// Paste a screenshot straight in — the fastest path from a capture to evidence.
document.addEventListener("paste", ev => {
  if (!OPEN_ID || !ev.clipboardData) return;
  const files = Array.prototype.slice.call(ev.clipboardData.files || []);
  if (files.length) { ev.preventDefault(); attachShots(OPEN_ID, files); }
});

["dragenter", "dragover"].forEach(name => {
  document.addEventListener(name, ev => {
    const zone = ev.target.closest && ev.target.closest("#d-drop");
    if (!zone) return;
    ev.preventDefault();
    zone.classList.add("over");
  });
});
document.addEventListener("dragleave", ev => {
  const zone = ev.target.closest && ev.target.closest("#d-drop");
  if (zone) zone.classList.remove("over");
});
document.addEventListener("drop", ev => {
  const zone = ev.target.closest && ev.target.closest("#d-drop");
  if (!zone || !OPEN_ID) return;
  ev.preventDefault();
  ev.stopPropagation();          // this drop is a file, never a column move
  zone.classList.remove("over");
  attachShots(OPEN_ID, ev.dataTransfer.files);
}, true);

document.addEventListener("click", async ev => {
  const rm = ev.target.closest("#detail [data-shot]");
  if (!rm || !OPEN_ID) return;
  if (!await CaddieConfirm.ask({title: "Remove this screenshot?",
      message: rm.dataset.shot + " will be removed from " + OPEN_ID + ".",
      confirmLabel: "Remove", cancelLabel: "Cancel", tone: "danger", focus: "cancel"})) return;
  try {
    await taskApi("/api/tasks/" + encodeURIComponent(OPEN_ID) + "/shots/" +
                  encodeURIComponent(rm.dataset.shot) + "/delete", {});
    await reloadTasks();
    openDetail(OPEN_ID);
  } catch (e) { boardNotice("Could not remove that screenshot", e.message); }
});

document.addEventListener("submit", async ev => {
  const form = ev.target;

  if (form.id === "compose") {
    ev.preventDefault();
    const title = document.getElementById("t-title").value.trim();
    if (!title) return;
    const note = document.getElementById("t-notes").value.trim();
    const outcome = document.getElementById("t-outcome").value.trim();
    const kind = document.getElementById("t-kind").value;
    const storyFields = kind === "story"
      ? {acceptance: document.getElementById("t-accept").value.split("\n").map(x => x.trim()).filter(Boolean)}
      : {story: document.getElementById("t-story").value};
    try {
      await taskApi("/api/tasks", {
        title: title,
        kind: kind,
        ...storyFields,
        status: document.getElementById("t-status").value,
        priority: document.getElementById("t-prio").value,
        owner: document.getElementById("t-owner").value,
        cases: document.getElementById("t-cases").value,
        notes: note + (outcome ? (note ? "\n\n" : "") + "How will you know it works: " + outcome : ""),
        by: "board"
      });
    } catch (e) { boardNotice("Could not add that task", e.message); return; }
    ["t-title", "t-notes", "t-outcome", "t-cases", "t-description", "t-accept", "t-story"].forEach(id => { document.getElementById(id).value = ""; });
    document.getElementById("task-assist-toggle").checked = false;
    document.getElementById("task-describe").hidden = true;
    document.getElementById("task-followups").hidden = true;
    document.getElementById("task-fields").hidden = false;
    document.querySelector("#add .dtitle").textContent = "Add a task";
    taskDraftResult = null;
    addDialog().close();
    await reloadTasks();
    return;
  }

  if (form.id !== "dform" || !OPEN_ID) return;
  ev.preventDefault();
  const data = new FormData(form);
  const id = OPEN_ID;
  const kind = data.get("kind");
  // A story names no story and keeps its criteria; a task or bug keeps its story.
  const storyFields = kind === "story"
    ? {story: "", acceptance: acceptValues()} : {story: data.get("story") || ""};
  try {
    await taskApi("/api/tasks/" + encodeURIComponent(id), {
      title: data.get("title"), notes: data.get("notes"), owner: data.get("owner"),
      priority: data.get("priority"), cases: data.get("cases"),
      kind: kind, status: data.get("status"), ...storyFields, by: "board"
    });
    await reloadTasks();
    // Re-render rather than close: the point of saving is usually to keep going.
    openDetail(id);
    const saved = document.getElementById("d-saved");
    if (saved) {
      saved.textContent = "Saved";
      setTimeout(() => { if (saved.isConnected) saved.textContent = ""; }, 2200);
    }
  } catch (e) { boardNotice("Could not save " + id, e.message); }
});

document.addEventListener("click", async ev => {
  const archive = ev.target.closest("#detail [data-archive]");
  if (archive && OPEN_ID) {
    const id = OPEN_ID;
    const archived = archive.dataset.archive === "true";
    try {
      await taskApi("/api/tasks/" + encodeURIComponent(id), {archived: archived, by: "board"});
      closeDetail();
      await reloadTasks();
    } catch (e) { boardNotice("Could not " + (archived ? "archive " : "restore ") + id, e.message); }
    return;
  }
  const del = ev.target.closest("#detail [data-del]");
  if (!del || !OPEN_ID) return;
  const task = TASKS.find(t => t.id === OPEN_ID);
  const held = task.kind === "story" ? storyCards(task.id).length : 0;
  if (!await CaddieConfirm.ask({title: "Delete " + task.id + "?",
      message: [task.title, "Its screenshots go with it."].concat(held
        ? [held + " linked card" + (held === 1 ? " stays" : "s stay") +
           " on the board without a story."] : []),
      confirmLabel: "Delete task", cancelLabel: "Cancel", tone: "danger", focus: "cancel"})) return;
  try {
    await taskApi("/api/tasks/" + encodeURIComponent(task.id) + "/delete", {});
    closeDetail();
    await reloadTasks();
  } catch (e) { boardNotice("Could not delete " + task.id, e.message); }
});

// The catalogue, the run and the history are files in the repository. The page
// asks for them rather than carrying a copy of them: one source, and a reload
// picks up a rebuild without the server re-serialising 600 KB into every
// document it hands out.
async function boot() {
  const board = document.getElementById("board");
  try {
    const [catalogue, run, history, taskFile] = await Promise.all([
      fetch("/api/qa/cases").then(r => r.json()),
      fetch("/api/qa/runs/" + encodeURIComponent(RUN_ID)).then(r => r.json()),
      fetch("/api/qa/history").then(r => r.json()),
      fetch("/api/tasks").then(r => r.json())
    ]);
    CATALOGUE = catalogue;
    ENVIRONMENTS = catalogue.environments;
    RUN = run;
    HISTORY = history;
    TASKS = taskFile.tasks || [];
    SPRINTS = taskFile.sprints || [];
    CURRENT_SPRINT = taskFile.sprint || "";
  } catch (e) {
    board.innerHTML = '<p class="loading">The board could not read the catalogue: ' +
      e.message + "</p>";
    return false;
  }
  render();
  renderTasks();
  // The server-selected address wins; otherwise the last board view wins.
  let want = INITIAL_TAB || (location.hash === "#tasks" ? "tasks" : null);
  if (!want) { try { want = localStorage.getItem("qa-board-tab"); } catch (e) {} }
  // A deep link to a case (#QA-WEB-015) always wins — it is a case, so show cases.
  if (location.hash && location.hash !== "#tasks") want = "qa";
  if (linkedCard) want = "tasks";
  tabTo(["qa", "tasks", "backlog"].includes(want) ? want : "qa");
  if (linkedCard) {
    const wanted = linkedCard.trim().toUpperCase();
    linkedCard = null;
    if (TASKS.some(t => t.id === wanted)) openDetail(wanted);
    else boardNotice(wanted + " is not on the board.");
  }
  let open = "0";
  try { open = localStorage.getItem("qa-board-filters-open") || "0"; } catch (e) {}
  // The chips already say what is filtering, so the panel only reopens if the
  // last visit left it open.
  if (open === "1") {
    document.getElementById("ftoggle").setAttribute("aria-expanded", "true");
    document.getElementById("fpanel").hidden = false;
  }
  BOARD_VERSION = await boardVersion();
  startBoardPoll();
  return true;
}

async function refreshBoardPage() {
  if (boardBusy() && !await CaddieConfirm.ask({title: "Discard your unsaved changes?",
      message: "Refreshing reloads the saved board. What you changed on this page since the last save will be lost.",
      confirmLabel: "Discard changes", cancelLabel: "Cancel", tone: "danger", focus: "cancel"})) return false;
  return boot();
}
const refreshBoardNow = ConsoleNav.registerRefresh(refreshBoardPage);
refreshBoardNow();
"""


def js_literal(value) -> str:
    """A JSON value safe to sit inside a <script> element.

    The HTML parser ends a script at the first `</script`, wherever it appears
    — a string literal is no shelter. A run whose note quoted that tag once
    truncated the whole board and left every later byte painted as page text.
    """
    return json.dumps(value).replace("</", "<\\/")


def js_bool(value: bool) -> str:
    return "true" if value else "false"


def page(catalogue: dict, run: dict, runs: list, report: dict,
         initial_tab: str = "", repo: str = "", env: str = "Local",
         assistant: dict | None = None) -> str:
    """The whole board, as one document."""
    surfaces: list[str] = []
    for case in catalogue["cases"]:
        if case["surface_name"] not in surfaces:
            surfaces.append(case["surface_name"])

    if report["ok"]:
        # Whatever this project's checks returned, in their own words: the
        # labels come from the project, so the sentence is assembled rather
        # than written. A project that supplies no inventories is not silently
        # congratulated on tracing nothing.
        counts = report["counts"]
        traced = {k: v for k, v in counts.items()
                  if k not in ("cases", "unlaned", "traced inventories")}
        if traced:
            parts = [f"{n} {label.lower()}s" for label, n in sorted(traced.items())]
            listed = ", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else parts[0]
            verify_note = f"Traceability verified &mdash; {listed} each have a case."
        else:
            verify_note = (f'{counts.get("cases", 0)} cases, all executable. '
                           "This project traces no route inventories.")
        verify_bad = False
    else:
        problems = "; ".join(html.escape(p) for p in report["problems"][:3])
        more = len(report["problems"]) - 3
        verify_note = (
            f'Traceability failed &mdash; {len(report["problems"])} problem(s): {problems}'
            + (f" and {more} more" if more > 0 else "")
        )
        verify_bad = True

    run_options = "".join(
        f'<option value="{html.escape(r["id"])}"'
        f'{" selected" if r["id"] == run["id"] else ""}>'
        f'{html.escape(r["title"])} ({r["verdicts"]})</option>'
        for r in runs
    )
    surface_buttons = "".join(
        f'<button data-f="surface" data-v="{html.escape(s)}">{html.escape(s)}</button>'
        for s in surfaces
    )
    export = f'/api/qa/runs/{html.escape(run["id"])}/export.csv'
    # /backlog lights the Tasks tab: it is that board with one column showing.
    nav_bar = nav.bar("tasks" if initial_tab == "backlog" else (initial_tab or "qa"),
                      repo, env)

    assistant = assistant or {}
    assistant_ready = bool(assistant.get("available") and assistant.get("authenticated"))
    if not assistant.get("available"):
        assistant_reason = "Your configured assistant is not installed."
    elif not assistant.get("authenticated"):
        assistant_reason = "Your configured assistant is not signed in."
    else:
        assistant_reason = ""

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(project.NAME)} console &mdash; QA and tasks</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wght@500;600;700&amp;family=IBM+Plex+Mono:wght@400;500;600&amp;family=IBM+Plex+Sans:wght@400;500;600&amp;display=swap">
<link rel="stylesheet" href="/confirm-dialog.css">
<style>{nav.CSS}{CSS}</style></head><body>

{nav_bar}

<header class="top"><div class="wrap">
  <div class="acts">
    <div class="act">
      <button class="addbtn ghost" id="nextbtn" type="button">
        <span aria-hidden="true">&#9654;</span> Continue</button>
      <span id="verify-qa"><button class="addbtn" id="newrun" type="button">
        <span>+</span> New run</button></span>
      <span id="verify-tasks" hidden>
        <details class="colsw sprintsw" id="sprintsw">
          <summary id="sprintsw-label">Sprint<span class="chev"></span></summary>
          <div class="colmenu" id="sprintmenu"></div>
        </details>
        <button class="addbtn" id="addbtn" type="button">
        <span>+</span> Add task</button></span>
    </div>
  </div>
  <div class="panels" id="stats"></div>
  <p class="headnote" id="headnote"></p>
</div></header>

<nav class="bar" id="qabar"><div class="wrap">
  <div class="row lead">
    <button class="fbtn" id="ftoggle" aria-expanded="false" aria-controls="fpanel">
      <span class="chev" aria-hidden="true"></span>Filters<b id="fcount" hidden></b></button>
    <div class="chips" id="fchips"></div>
    <div class="grp runs">
      <select id="run" title="The run these verdicts belong to">{run_options}</select>
      <a class="cid" href="{export}">Run CSV</a>
      <a class="cid" href="/api/qa/history.csv">History CSV</a>
    </div>
    <span class="shown" id="shown"></span>
  </div>
  <div class="fpanel" id="fpanel" hidden>
    <div class="grp"><i>Surface</i>
      <button data-f="surface" data-v="all" aria-pressed="true">All</button>
      {surface_buttons}
    </div>
    <div class="grp"><i>Lane</i>
      <button data-f="lane" data-v="all" aria-pressed="true">All</button>
      <button data-f="lane" data-v="Business">Business</button>
      <button data-f="lane" data-v="UX">UX</button>
      <button data-f="lane" data-v="Functional">Functional</button>
      <button data-f="lane" data-v="">Unlaned</button>
    </div>
    <div class="grp"><i>Priority</i>
      <button data-f="prio" data-v="P0">P0 only</button>
    </div>
    <div class="grp"><i>History</i>
      <button data-f="ever" data-v="ran">Ran before</button>
      <button data-f="ever" data-v="never">Never run</button>
    </div>
  </div>
</div></nav>

<nav class="bar" id="taskbar" hidden><div class="wrap">
  <div class="row lead">
    <input id="task-search" type="search" placeholder="Search id, title, notes or case"
           autocomplete="off" aria-label="Search tasks">
    <select id="task-owner" aria-label="Filter tasks by owner">
      <option value="all">All owners</option>
    </select>
    <select id="task-story" aria-label="Show one story and its cards">
      <option value="all">All stories</option>
    </select>
    <div class="grp" aria-label="Task priority">
      <button data-f="tprio" data-v="P0">P0</button>
      <button data-f="tprio" data-v="P1">P1</button>
      <button data-f="tprio" data-v="P2">P2</button>
      <button data-f="tprio" data-v="P3">P3</button>
    </div>
    <div class="grp" aria-label="Task archive">
      <button data-f="archive" data-v="active" aria-pressed="true">Active</button>
      <button data-f="archive" data-v="archived">Archived</button>
      <button data-f="archive" data-v="all">All</button>
    </div>
    <details class="colsw" id="colsw">
      <summary id="colsw-label">Columns<span class="chev"></span></summary>
      <div class="colmenu" id="colmenu"></div>
    </details>
  </div>
</div></nav>

<main class="wrap">
<section id="view-qa">
<div id="board"><p class="loading">Reading the catalogue…</p></div>
<p class="empty" id="empty">Nothing matches that combination.</p>
</section>

<section id="view-tasks" hidden>
  <div class="kan" id="kan"></div>

  <p class="tasknote" id="tasknote"></p>
</section>

<dialog id="add" aria-label="Add a task"><form class="dwrap" id="compose">
  <div class="dhead"><b class="dtitle">Add a task</b>
    <button class="x" type="button" data-close="add" aria-label="Close">Close</button></div>
  <div class="dbody one">
    <div class="task-compose-mode">
      <label><input type="checkbox" id="task-assist-toggle"{' disabled' if not assistant_ready else ''}>
        Describe it and let your assistant fill this in</label>
      <span class="hint" id="task-assist-reason"{' hidden' if assistant_ready else ''}>{html.escape(assistant_reason)} <a href="/settings">Settings</a></span>
    </div>
    <div class="task-describe" id="task-describe" hidden>
      <textarea id="t-description" maxlength="6000" placeholder="Describe the change in your own words" aria-label="Describe the change"></textarea>
      <div class="task-draft-actions"><span class="task-draft-progress" id="task-draft-progress"></span>
        <button type="button" id="task-draft-cancel" hidden><span data-console-icon="stop"></span>Cancel</button>
        <button type="button" id="task-draft-start">Draft the card</button></div>
    </div>
    <div id="task-followups" hidden></div>
    <div class="fields" id="task-fields">
      <input class="title" id="t-title" placeholder="What needs doing" required
             autocomplete="off" maxlength="200">
      <select id="t-kind" title="Is this a bug, a task or a story" aria-label="Kind">
        <option value="task">Task</option>
        <option value="bug">Bug</option>
        <option value="story">Story</option>
      </select>
      <select id="t-story" title="The story this belongs to" aria-label="Story">
        <option value="">No story</option>
      </select>
      <select id="t-status" title="Which column it starts in">
        <option value="todo">To do</option>
        <option value="backlog">Backlog</option>
        <option value="doing">In progress</option>
        <option value="testing">In testing</option>
        <option value="review">Needs your review</option>
        <option value="done">Done</option>
      </select>
      <select id="t-prio" title="Priority">
        <option value="">No priority</option>
        <option value="P0">P0</option><option value="P1">P1</option>
        <option value="P2">P2</option><option value="P3">P3</option>
      </select>
      <input class="small" id="t-owner" placeholder="Owner" autocomplete="off" maxlength="40">
      <input class="small" id="t-cases" placeholder="QA-WEB-015 QA-API-009"
             autocomplete="off" title="Case ids this task will be closed against">
      <textarea id="t-notes" rows="4"
        placeholder="Notes &mdash; what the change is"></textarea>
      <textarea id="t-outcome" rows="3" maxlength="3000"
        placeholder="How will you know it works?" aria-label="How will you know it works?"></textarea>
      <textarea id="t-accept" rows="3" hidden
        placeholder="Acceptance criteria, one per line" aria-label="Acceptance criteria, one per line"></textarea>
    </div>
  </div>
  <div class="dfoot"><span class="hint">A card goes up before the work starts, not after it turns
    out to be interesting.</span>
    <span class="right"><button type="button" data-close="add">Cancel</button>
    <button class="go" type="submit">Add task</button></span></div>
</form></dialog>

<dialog id="next" aria-label="What to pick up next"><div class="dwrap">
  <div class="dhead"><b class="dtitle" id="next-title">What to pick up next</b>
    <button class="x" type="button" data-close="next" aria-label="Close">Close</button></div>
  <div class="dbody one" id="next-body"></div>
  <div class="dfoot"><span class="hint" id="next-hint"></span>
    <span class="right"><button type="button" data-close="next">Close</button></span></div>
</div></dialog>

<dialog id="detail" aria-label="Task detail"></dialog>
<dialog id="lightbox" class="lightbox"></dialog>

</main>

<div class="board-notice" id="board-notice" role="alert" hidden><span id="board-notice-text"></span>
  <button type="button" id="board-notice-dismiss">Dismiss</button></div>

<script>
const RUN_ID = {js_literal(run["id"])};
const INITIAL_TAB = {js_literal(initial_tab)};
const VERIFY = {{note: {js_literal(verify_note)}, bad: {js_bool(verify_bad)}}};
const TASK_ASSISTANT = {js_literal({"ready": assistant_ready, "label": assistant.get("label", "assistant")})};
const MAX_ACCEPTANCE = {tasks.MAX_ACCEPTANCE}, MAX_ACCEPTANCE_CHARS = {tasks.MAX_ACCEPTANCE_CHARS};
let CATALOGUE, ENVIRONMENTS, RUN, HISTORY;
</script>
<script src="/question-asker.js"></script>
<script src="/confirm-dialog.js"></script>
<script>{JS}</script>
</body></html>"""
