#!/usr/bin/env python3
"""Write the shareable, read-only twin of the board.

The board is a working surface on a port on one machine. This is the same
catalogue and the same execution record as one file that can be sent to someone
for review — every case, not a round's worth, and no way to record a verdict
from it.

    tools/console/export_review.py [out.html]

It shares `board.CSS`, so the two never drift apart visually.
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import project
import board  # noqa: E402
import build  # noqa: E402
import store  # noqa: E402

DEFAULT_OUT = Path(__file__).resolve().parent / "qa" / "review.html"

EXTRA_CSS = """
.top .wrap{padding-top:40px}
.panels.one{grid-template-columns:1fr}
/* The lane definitions are reference, not headline: folded away by default so
   the header ends at the numbers and the filters sit near the top of the page. */
details.legend{margin-top:20px;border-top:1px solid var(--line);padding-top:11px}
.lanes{margin-top:12px;display:grid;gap:11px 20px;
  grid-template-columns:repeat(auto-fit,minmax(185px,1fr))}
.lanes div{border-left:3px solid var(--line-2);padding:1px 0 1px 11px;font-size:13px;
  color:var(--ink-2);line-height:1.5}
.lanes b{display:block;font-family:"IBM Plex Mono",monospace;font-size:10px;letter-spacing:.1em;
  text-transform:uppercase;margin-bottom:1px}
.lanes .l-b{border-color:var(--business)}.lanes .l-b b{color:var(--business)}
.lanes .l-u{border-color:var(--ux)}.lanes .l-u b{color:var(--ux)}
.lanes .l-f{border-color:var(--functional)}.lanes .l-f b{color:var(--functional)}
.lanes .l-n{border-color:var(--unlaned)}.lanes .l-n b{color:var(--unlaned)}
"""

JS = r"""
const state = { surface:"all", lane:"all", prio:"all", ever:"all" };
const esc = s => String(s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const inline = s => esc(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
                          .replace(/`([^`]+)`/g, "<code>$1</code>");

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

function ranLine(c) {
  const h = HISTORY[c.id];
  if (!h) return '<p class="ran never"><span class="dot"></span>Never executed &mdash; ' +
    "authored, not yet proved</p>";
  const runs = h.runs.length;
  return '<p class="ran s-' + h.last_status + '"><span class="dot"></span><b>' + h.last_status +
    "</b>" + '<span title="' + esc(stamp(h.last_at)) + '">' + ago(h.last_at) + "</span>" +
    '<span class="sub">&middot; ' + esc(h.last_environment) + " &middot; " +
    esc(h.last_run_title) + (h.last_by ? " &middot; by " + esc(h.last_by) : "") + "</span>" +
    '<span class="sub">&middot; ' + h.executions + " execution" + (h.executions > 1 ? "s" : "") +
    " across " + runs + " run" + (runs > 1 ? "s" : "") + "</span></p>";
}

function historyTable(c) {
  const h = HISTORY[c.id];
  if (!h) return "";
  const rows = h.entries.map(e =>
    '<tr><td><span class="v ' + e.status + '">' + e.status + "</span></td><td>" +
    esc(stamp(e.at)) + "</td><td>" + esc(e.run_title) + "</td><td>" + esc(e.environment) +
    "</td><td>" + esc(e.by || "&mdash;") + '</td><td class="note">' + esc(e.note || "") +
    "</td></tr>").join("");
  return "<h4>Execution history &mdash; " + h.executions + " across every run</h4>" +
    '<div class="tablewrap"><table class="hist"><thead><tr><th>Status</th><th>When</th>' +
    "<th>Run</th><th>Environment</th><th>By</th><th>Evidence</th></tr></thead><tbody>" +
    rows + "</tbody></table></div>";
}

function caseCard(c) {
  const lane = c.lane || "";
  const h = HISTORY[c.id];
  const steps = c.steps.map(s =>
    '<tr><td class="n">' + esc(s[0]) + "</td><td>" + inline(s[1]) + "</td><td>" +
    inline(s[2]) + "</td></tr>").join("");
  const pass = c.pass_criteria.map(p => "<li>" + inline(p) + "</li>").join("");
  return '<article class="case" data-surface="' + esc(c.surface_name) + '" data-lane="' +
    esc(lane) + '" data-prio="' + esc(c.priority) + '" data-ever="' +
    (h ? h.last_status : "never") + '" id="' + c.id + '">' +
    '<div class="stripe lane-' + esc(lane) + '"></div><div class="body">' +
      '<div class="meta">' +
        '<a class="cid" href="#' + c.id + '">' + c.id + "</a>" +
        '<span class="pill lane-' + esc(lane) + '">' + esc(lane || "Unlaned") + "</span>" +
        '<span class="prio p-' + esc(c.priority) + '">' + esc(c.priority) + "</span>" +
      "</div><h3>" + esc(c.title) + '</h3><p class="obj">' + inline(c.objective) + "</p>" +
      ranLine(c) +
      "<details><summary><span>" + c.steps.length + " steps, pass criteria and " +
        (h ? h.executions + " past verdict" + (h.executions > 1 ? "s" : "") : "no history") +
        "</span></summary>" +
        '<div class="tablewrap"><table><thead><tr><th class="n">#</th><th>Action</th>' +
        "<th>Expected result</th></tr></thead><tbody>" + steps + "</tbody></table></div>" +
        '<h4>Pass criteria</h4><ul class="pass">' + pass + "</ul>" +
        '<p class="matrix"><span>Matrix</span> ' + inline(c.matrix) +
        ' &middot; <span>Type</span> ' + inline(c.type) +
        ' &middot; <span>Source</span> ' + esc(c.source) + "</p>" +
        historyTable(c) +
      "</details></div></article>";
}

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

function apply() {
  let n = 0;
  document.querySelectorAll(".case").forEach(el => {
    const everOk = state.ever === "all"
      || (state.ever === "ran" ? el.dataset.ever !== "never" : el.dataset.ever === state.ever);
    const ok = (state.surface === "all" || el.dataset.surface === state.surface)
            && (state.lane === "all" || el.dataset.lane === state.lane)
            && (state.prio === "all" || el.dataset.prio === state.prio) && everOk;
    el.style.display = ok ? "" : "none";
    if (ok) n++;
  });
  document.querySelectorAll(".group").forEach(g => {
    g.style.display = Array.prototype.slice.call(g.querySelectorAll(".case"))
      .some(c => c.style.display !== "none") ? "" : "none";
  });
  document.getElementById("shown").textContent = n + " of " + CATALOGUE.count + " shown";
  document.getElementById("empty").style.display = n ? "none" : "block";
  document.querySelectorAll("button[data-f]").forEach(b => {
    b.setAttribute("aria-pressed", state[b.dataset.f] === b.dataset.v ? "true" : "false");
  });
}

document.querySelectorAll("button[data-f]").forEach(b => b.addEventListener("click", () => {
  const f = b.dataset.f, v = b.dataset.v;
  state[f] = (f === "prio" || f === "ever") ? (state[f] === v ? "all" : v) : v;
  apply();
}));
apply();
"""


def build_page() -> str:
    catalogue = build.read()
    history = store.history()

    rec = {"PASS": 0, "FAIL": 0, "BLOCKED": 0, "none": 0}
    for case in catalogue["cases"]:
        entry = history.get(case["id"])
        rec[entry["last_status"] if entry else "none"] += 1
    ever = catalogue["count"] - rec["none"]
    laned = sum(1 for c in catalogue["cases"] if c["lane"])
    runs = len(store.list_runs())
    verdicts = sum(h["executions"] for h in history.values())

    meter = "".join(
        f'<i class="{name}" style="flex:{rec[name]}"></i>'
        for name in ("PASS", "FAIL", "BLOCKED", "none") if rec[name]
    )
    figures = "".join(
        f'<li><button data-f="ever" data-v="{value}" class="f-{cls}'
        f'{"" if rec[key] else " zero"}"><b>{rec[key]}</b>{label}</button></li>'
        for key, value, label, cls in (
            ("PASS", "PASS", "last passed", "PASS"),
            ("FAIL", "FAIL", "last failed", "FAIL"),
            ("BLOCKED", "BLOCKED", "blocked", "BLOCKED"),
            ("none", "never", "never run", ""),
        )
    )

    surfaces: list[str] = []
    for case in catalogue["cases"]:
        if case["surface_name"] not in surfaces:
            surfaces.append(case["surface_name"])
    surface_buttons = "".join(
        f'<button data-f="surface" data-v="{html.escape(s)}">{html.escape(s)}</button>'
        for s in surfaces
    )

    return f"""<title>QA Case Catalogue</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wght@500;600;700&amp;family=IBM+Plex+Mono:wght@400;500;600&amp;family=IBM+Plex+Sans:wght@400;500;600&amp;display=swap">
<style>{board.CSS}{EXTRA_CSS}</style>

<header class="top"><div class="wrap">
  <p class="eyebrow">{project.NAME} &middot; .console/qa</p>
  <h1>QA Case Catalogue</h1>
  <p class="lede">Every executable case in the repository &mdash; all {catalogue["count"]},
  old and new &mdash; with what it last said, when, and in whose run. A case existing means
  <strong>authored</strong>; only a recorded verdict means executed. Any figure below is
  also a filter.</p>
  <div class="panels one">
    <section class="panel">
      <h2 class="ptitle">The record
        <span>every run recorded in this repository, all {catalogue["count"]} cases</span></h2>
      <div class="meter">{meter}</div>
      <ul class="figs">{figures}</ul>
      <p class="pnote">{ever} executed at least once &middot; {verdicts} verdicts across
      {runs} runs &middot; {laned} laned, {catalogue["count"] - laned} predate lanes</p>
    </section>
  </div>
  <details class="legend"><summary><span>How to read a lane</span></summary>
    <div class="lanes">
      <div class="l-b"><b>Business</b>Proved only when the refusal actually happens.</div>
      <div class="l-u"><b>UX</b>Names a trip-wire you can measure &mdash; overlap, a clipped
        glyph, a 44pt target.</div>
      <div class="l-f"><b>Functional</b>The default. The behaviour happens or it does not.</div>
      <div class="l-n"><b>Unlaned</b>Authored before lanes existed. Still executable.</div>
    </div>
  </details>
</div></header>

<nav class="bar"><div class="wrap">
  <div class="row">
    <div class="grp">
      <button data-f="surface" data-v="all" aria-pressed="true">All surfaces</button>
      {surface_buttons}
    </div>
  </div>
  <div class="row">
    <div class="grp">
      <button data-f="lane" data-v="all" aria-pressed="true">All lanes</button>
      <button data-f="lane" data-v="Business">Business</button>
      <button data-f="lane" data-v="UX">UX</button>
      <button data-f="lane" data-v="Functional">Functional</button>
      <button data-f="lane" data-v="">Unlaned</button>
    </div>
    <div class="sep"></div>
    <div class="grp">
      <button data-f="prio" data-v="P0">P0 only</button>
      <button data-f="ever" data-v="ran">Ran before</button>
    </div>
    <span class="shown" id="shown"></span>
  </div>
</div></nav>

<main class="wrap"><div id="board"></div>
<p class="empty" id="empty">Nothing matches that combination.</p>
<footer><p>Read-only. Verdicts are recorded on the board itself &mdash;
<code>tools/console/console</code>, then <code>localhost:7777/qa</code> &mdash; and land in
<code>.console/qa/runs/</code> in the repository. The history above is every one of those
run files read together, including the sixteen imported from the Kiwi install this tool
replaced.</p></footer></main>

<script>
const CATALOGUE = {json.dumps(catalogue, ensure_ascii=False)};
const HISTORY = {json.dumps(history, ensure_ascii=False)};
</script>
<script>{JS}</script>
"""


def main(argv: list[str]) -> int:
    out = Path(argv[0]) if argv else DEFAULT_OUT
    page = build_page()
    out.write_text(page, encoding="utf-8")
    print(f"{out} — {len(page) // 1024} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
