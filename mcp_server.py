#!/usr/bin/env python3
"""MCP wrapper around the console, so Claude Code gets ops_* tools.

Everything here is already reachable with curl against localhost:7777 — this
exists so Claude *knows* it is reachable without being told, and so the answers
come back small. `/api/scripts/state` is a few hundred lines of JSON; `ops_state`
renders the same thing as a dozen lines of text.

The board and QA halves have wrappers too, for a different reason: not to
shrink an answer but to carry the workflow. A tool an agent can reach but does
not know *when* to use is a tool it uses wrongly, so `card_add` says the card
comes before the work and `qa_record` says a verdict follows an execution.
Everything is still plain JSON on the same port: `/api/qa/state`,
`/api/qa/next`, `/api/tasks`.

Registered in .mcp.json at the repo root. Stdlib only, like serve.py: this runs
under whatever python3 Claude Code has, with no venv.

The console is the source of truth. If it is not running, every tool says so
and says how to start it, instead of failing with a connection error.
"""
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

PORT = os.environ.get("CONSOLE_PORT", os.environ.get("OPS_PORT", "7777"))
BASE = "http://localhost:%s" % PORT
NOT_RUNNING = (
    "The console is not running on :%s, so there is nothing to query.\n"
    "Start it with:  python3 tools/console/serve.py\n"
    "(Warning: starting it is fine, but *re*starting it kills every service it "
    "already owns — the user's dev servers included.)" % PORT
)


# --- talking to the console ---------------------------------------------------

def http(path, payload=None, timeout=30):
    """GET, or POST when payload is given. Returns (ok, body_or_error)."""
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        BASE + path, data=data,
        headers={"Content-Type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return True, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:400]
        try:
            body = json.loads(body).get("error") or body
        except ValueError:
            pass
        return False, "%s: %s (HTTP %s)" % (path.split("?")[0], body, exc.code)
    except (urllib.error.URLError, OSError):
        return False, NOT_RUNNING


def get_json(path):
    ok, body = http(path)
    if not ok:
        return None, body
    return json.loads(body), None


# --- formatting ---------------------------------------------------------------

def ago(ts):
    if not ts:
        return ""
    secs = max(0, int(time.time() - ts))
    if secs < 90:
        return "%ds ago" % secs
    if secs < 5400:
        return "%dm ago" % (secs // 60)
    if secs < 172800:
        return "%dh ago" % (secs // 3600)
    return "%dd ago" % (secs // 86400)


def run_line(run):
    bits = ["%-18s" % run["script_id"], "%-8s" % run["status"]]
    if run.get("exit_code") is not None:
        bits.append("exit %-3s" % run["exit_code"])
    else:
        bits.append("        ")
    bits.append("%6.1fs" % (run.get("duration") or 0))
    bits.append("%-9s" % ago(run.get("started")))
    bits.append(run["id"])
    return "  " + " ".join(bits)


def format_state(state, group=None):
    out = ["Repo: %s" % state["repo"], ""]

    running = [s for s in state["scripts"]
               if s.get("run") and s["run"]["status"] == "running"]
    if running:
        out.append("RUNNING")
        for script in running:
            out.append(run_line(script["run"]))
        out.append("")

    finished = [r for r in state["runs"] if r["status"] != "running"][:8]
    if finished:
        out.append("RECENT RUNS (newest first)")
        for run in finished:
            out.append(run_line(run))
        out.append("")

    ports = [s for s in state["scripts"] if s.get("port")]
    if ports:
        out.append("PORTS  " + " · ".join(
            "%s %s%s" % (t["port"], "up" if t["port_open"] else "DOWN", "")
            for t in sorted(ports, key=lambda t: t["port"])))
        out.append("")

    # Registry order, keyed by the tab the script lives on and the section in it.
    groups = {}
    for script in state["scripts"]:
        key = (script.get("env", "Local"), script["group"])
        groups.setdefault(key, []).append(script)
    out.append("SCRIPTS")
    for (env, section), scripts in groups.items():
        # The filter takes either half: "Production" or "Checks" both narrow.
        if group and group.lower() not in (env.lower(), section.lower()):
            continue
        out.append("  %s / %s:" % (env, section))
        for script in scripts:
            flags = []
            if script["service"]:
                flags.append("service")
            if script["confirm"]:
                flags.append("confirms")
            for opt in script["options"]:
                flags.append("%s=%s" % (
                    opt["id"], "|".join(c["id"] for c in opt["choices"])))
            suffix = ("  [%s]" % ", ".join(flags)) if flags else ""
            out.append("    %-18s %s%s" % (script["id"], script["name"], suffix))
    return "\n".join(out)


def latest_run_id(state, script_id=None):
    for run in state["runs"]:
        if script_id is None or run["script_id"] == script_id:
            return run["id"]
    return None


# --- the tools ----------------------------------------------------------------

def tool_state(args):
    state, err = get_json("/api/scripts/state")
    if err:
        return err
    return format_state(state, args.get("group"))


def tool_run(args):
    script = args.get("script") or args.get("task")
    if not script:
        return "ops_run needs a script id. Call ops_state to see them."

    ok, body = http("/api/scripts/run", {"script": script, "options": args.get("options")})
    if not ok:
        if "unknown script" in body:
            body += "\nCall ops_state for the script ids — scripts.json is edited live."
        return body
    started = json.loads(body)
    if started.get("error"):
        return "Could not start %r: %s" % (script, started["error"])
    run = started["run"]
    head = "Started %s (%s)\n  $ cd %s && %s\n  log: %s" % (
        run["script_name"], run["id"], run["cwd"], run["full_cmd"], run["log"])

    if run["service"]:
        return (head + "\n\nThis is a long-running service — it is not expected "
                "to exit. Check on it with ops_state, read its output with "
                "ops_report, and stop it with ops_stop.")

    budget = float(args.get("wait_seconds", 120))
    deadline = time.time() + budget
    while time.time() < deadline:
        time.sleep(1.5)
        state, err = get_json("/api/scripts/state")
        if err:
            return head + "\n\n" + err
        current = next((r for r in state["runs"] if r["id"] == run["id"]), None)
        if current and current["status"] != "running":
            ok, report = http("/api/scripts/report?run=" + run["id"])
            return report if ok else head + "\n\n" + report

    return (head + "\n\nStill running after %gs. It was not stopped — call "
            "ops_report with run=%s when you want the outcome." % (budget, run["id"]))


def tool_report(args):
    run_id = args.get("run")
    if not run_id or run_id == "latest":
        state, err = get_json("/api/scripts/state")
        if err:
            return err
        wanted = args.get("script") or args.get("task")
        run_id = latest_run_id(state, wanted)
        if not run_id:
            return "No runs yet%s." % (" for script %r" % wanted if wanted else "")
    ok, body = http("/api/scripts/report?run=" + run_id)
    return body


def tool_stop(args):
    run_id = args.get("run")
    if not run_id:
        state, err = get_json("/api/scripts/state")
        if err:
            return err
        running = [r for r in state["runs"] if r["status"] == "running"]
        if len(running) != 1:
            return ("ops_stop needs a run id — %d runs are active. Call "
                    "ops_state to pick one." % len(running))
        run_id = running[0]["id"]
    ok, body = http("/api/scripts/stop", {"run": run_id})
    if not ok:
        return body
    return "Stopped %s (the whole process group, not just the shell)." % run_id


# --- the board ----------------------------------------------------------------
#
# The scripts half of this server has been here from the start; the board and
# the QA record were reachable only over HTTP or the CLI, which meant an agent
# could run this project's build but could not say what it was working on. That
# is backwards: the board is the part that keeps two sessions from starting the
# same change.

_COLS = ("backlog", "todo", "doing", "testing", "review", "done")


def _card_line(task):
    cases = " ".join(task.get("cases") or [])
    shots = len(task.get("shots") or [])
    bits = ["%-8s" % task["id"], "%-8s" % task.get("status", ""),
            "%-3s" % (task.get("priority") or "--"),
            "%-4s" % task.get("kind", "task")[:4],
            task.get("title", "")[:64]]
    if task.get("owner"):
        bits.append("@" + task["owner"])
    if cases:
        # A card can name forty cases; the board is a list of what is in
        # flight, not the card's own contents.
        ids = (task.get("cases") or [])
        bits.append(" ".join(ids[:3]) + (" +%d" % (len(ids) - 3) if len(ids) > 3 else ""))
    if shots:
        bits.append("%d shot%s" % (shots, "" if shots == 1 else "s"))
    return "  " + " ".join(bits)


def tool_board(args):
    data, err = get_json("/api/tasks")
    if err:
        return err
    tasks = data["tasks"]
    if args.get("column"):
        tasks = [t for t in tasks if t.get("status") == args["column"]]
    if args.get("sprint"):
        tasks = [t for t in tasks if (t.get("sprint") or "") == args["sprint"]]
    if not args.get("include_done"):
        tasks = [t for t in tasks if t.get("status") != "done" and not t.get("archived")]
    if args.get("search"):
        needle = args["search"].lower()
        tasks = [t for t in tasks
                 if needle in (t.get("title", "") + t.get("notes", "")).lower()
                 or needle in t.get("id", "").lower()]

    current = data.get("sprint") or ""
    sprints = {s["id"]: s.get("name", s["id"]) for s in data.get("sprints") or []}
    out = ["sprint %s%s" % (sprints.get(current, current or "none"),
                            " \u00b7 %d round(s)" % len(sprints) if sprints else "")]
    if not tasks:
        out.append("  nothing matches \u2014 the board holds %d card(s) in total"
                   % len(data["tasks"]))
        return "\n".join(out)
    for column in _COLS:
        mine = [t for t in tasks if t.get("status") == column]
        if not mine:
            continue
        out.append("%s (%d)" % (column, len(mine)))
        out.extend(_card_line(t) for t in mine)
    return "\n".join(out)


def tool_card_add(args):
    payload = {k: v for k, v in {
        "title": args.get("title", ""),
        "status": args.get("column") or "todo",
        "notes": args.get("notes", ""),
        "priority": args.get("priority", ""),
        "kind": args.get("kind") or "task",
        "cases": args.get("cases"),
        "owner": args.get("owner", ""),
        "by": args.get("by") or "agent",
    }.items() if v not in (None, "")}
    ok, body = http("/api/tasks", payload)
    if not ok:
        return body
    card = json.loads(body)
    return ("%s created in %s \u2014 move it to doing when you start, and to "
            "testing when it needs proving." % (card["id"], card.get("status")))


def tool_card_move(args):
    card_id = args.get("card", "")
    column = args.get("column", "")
    if column not in _COLS:
        return "column must be one of: %s" % ", ".join(_COLS)
    payload = {"status": column, "by": args.get("by") or "agent"}
    if args.get("notes"):
        payload["notes"] = args["notes"]
    ok, body = http("/api/tasks/" + card_id, payload)
    if not ok:
        return body
    card = json.loads(body)
    tail = ""
    if column == "done":
        # The update response is the card as stored; its screenshots are read
        # from the directory, so ask for the card as the board sees it.
        seen, _ = get_json("/api/tasks/" + card_id)
        card["shots"] = (seen or {}).get("shots") or []
    if column == "done" and not card["shots"]:
        tail = ("  (no screenshot on this card \u2014 if the change is visible, "
                "attach the before and after with card_shot.)")
    if column == "done":
        seen_c, _ = get_json("/api/tasks/%s/commits" % card_id)
        if not any(c.get("claimed") for c in (seen_c or {}).get("commits", [])):
            tail += ("  (no commit claims this card \u2014 end the commit message "
                     "with a 'Task: %s' line so the card links to the diff.)" % card_id)
    return "%s \u2192 %s.%s" % (card["id"], column, tail)


def tool_card_shot(args):
    card_id = args.get("card", "")
    path = args.get("file", "")
    try:
        with open(os.path.expanduser(path), "rb") as fh:
            blob = base64.b64encode(fh.read()).decode("ascii")
    except OSError as exc:
        return "cannot read %s: %s" % (path, exc)
    ok, body = http("/api/tasks/%s/shots" % card_id,
                    {"name": os.path.basename(path), "data": blob})
    if not ok:
        return body
    shot = json.loads(body).get("added") or {}
    saved = shot.get("was", shot.get("bytes", 0)) - shot.get("bytes", 0)
    return "%s + %s (%d KB%s)" % (
        card_id, shot.get("name", ""), shot.get("bytes", 0) // 1024,
        ", %d KB smaller" % (saved // 1024) if saved > 1024 else "")


def tool_card_note(args):
    """Append to a card's notes rather than replacing them.

    card_move takes notes too, but they replace. Closing a card honestly is
    plan-plus-outcome, so replacing throws away the half that says what was
    intended — and doing it as read-then-write costs the old prose twice, once
    coming out and once going back in. The read happens here instead, where
    nothing it returns lands in anyone's transcript.
    """
    card_id = args.get("card", "")
    text = (args.get("note") or "").strip()
    if not text:
        return "nothing to append \u2014 pass the note to add."
    card, err = get_json("/api/tasks/" + card_id)
    if err:
        return err
    card = (card or {}).get("task", card) or {}
    if not card.get("id"):
        return "no card %s on this board." % card_id
    before = (card.get("notes") or "").rstrip()
    notes = (before + "\n\n" + text) if before else text
    ok, body = http("/api/tasks/" + card_id,
                    {"notes": notes, "by": args.get("by") or "agent"})
    if not ok:
        return body
    return "%s \u2014 note appended (%d chars on the card now)." % (card_id, len(notes))


# --- what the server said -----------------------------------------------------

def tool_logs_search(args):
    """A filtered window on a log source, never the log itself."""
    source = args.get("source") or "prod"
    params = ["source=" + urllib.parse.quote(source),
              "limit=%d" % max(1, min(int(args.get("limit") or 40), 200))]
    for key in ("level", "q", "since"):
        if args.get(key):
            params.append("%s=%s" % (key, urllib.parse.quote(str(args[key]))))
    data, err = get_json("/api/logs?" + "&".join(params))
    if err:
        return err
    rows = data.get("rows") or []
    tally = ", ".join("%d %s" % (n, k) for k, n in
                      sorted((data.get("counts") or {}).items()))
    head = "%s \u2014 %d matched of %d scanned%s" % (
        source, data.get("matched", 0), data.get("scanned", 0),
        (" \u00b7 " + tally) if tally else "")
    if not rows:
        return head + "\nNothing matched. Widen the window, or check the source " \
                      "name with an empty search."
    out = [head, "showing %d, newest first:" % len(rows)]
    for r in rows:
        out.append("  %s %-5s %-22s %s" % (
            (r.get("ts") or "")[:19], (r.get("level") or "")[:5],
            (r.get("service") or r.get("source") or "")[:22],
            (r.get("message") or "").replace("\n", " ")[:150]))
    if data.get("truncated"):
        out.append("  \u2026 %d more matched. Narrow with level or q rather than "
                   "raising limit." % (data["matched"] - len(rows)))
    return "\n".join(out)


def tool_qa_verify(args):
    """Every shipped entry point, against the cases that claim to cover it."""
    report, err = get_json("/api/qa/verify")
    if err:
        return err
    counts = report.get("counts") or {}
    inventories = {k: v for k, v in counts.items()
                   if k not in ("cases", "unlaned")}
    out = ["%d case(s) against %s" % (
        counts.get("cases", 0),
        ", ".join("%d %s" % (n, k.lower()) for k, n in sorted(inventories.items()))
        or "no project inventory (nothing under verify.checks)")]
    problems = report.get("problems") or []
    if not problems:
        out.append("No gaps: every entry point has a case row.")
        return "\n".join(out)
    out.append("%d problem(s) \u2014 something shipped that no case covers:" % len(problems))
    for line in problems[:25]:
        out.append("  " + line)
    if len(problems) > 25:
        out.append("  \u2026 and %d more." % (len(problems) - 25))
    out.append("A gap is a card, not a case to invent on the spot: file it, then "
               "author the case in the lane it belongs to.")
    return "\n".join(out)


# --- what QA has proved -------------------------------------------------------

def tool_qa_state(args):
    if args.get("case"):
        data, err = get_json("/api/qa/history/" + args["case"])
        if err:
            return err
        if not data or not data.get("entries"):
            return "%s has never been executed in any run." % args["case"]
        out = ["%s \u2014 %d execution(s)" % (args["case"], len(data["entries"]))]
        for e in data["entries"][-12:]:
            out.append("  %-8s %s  %-26s %s" % (e["status"], e["at"][:10],
                                                e["environment"], e["note"][:60]))
        return "\n".join(out)

    nxt, err = get_json("/api/qa/next")
    if err:
        return err
    state, err = get_json("/api/qa/state")
    if err:
        return err
    out = ["run %s \u2014 %d case(s), %d executed in this run, %d never executed "
           "in any run" % (state["run"], state["cases"], state["executed_cases"],
                           state["never_executed"])]
    if not state["verified"]:
        out.append("  %d traceability problem(s) \u2014 a shipped entry point has "
                   "no case" % len(state["problems"]))
    pending = (nxt.get("pending") or [])[:15]
    if pending:
        out.append("not judged in this run:")
        for c in pending:
            out.append("  %-22s %-3s %s" % (c["id"], c.get("priority", ""),
                                            c.get("title", "")[:60]))
    return "\n".join(out)


def tool_qa_record(args):
    status = (args.get("status") or "").upper()
    if status not in ("PASS", "FAIL", "BLOCKED"):
        return "status must be PASS, FAIL or BLOCKED"
    run = args.get("run") or "current"
    environment = args.get("environment") or "Unspecified"
    ok, body = http("/api/qa/runs/%s/result" % run, {
        "case": args.get("case", ""),
        "environment": environment,
        "status": status,
        "note": args.get("note", ""),
        "by": args.get("by") or "agent",
    })
    if not ok:
        return body
    return "%s recorded %s in %s (%s)." % (args.get("case"), status, run, environment)


TOOLS = [
    {
        "name": "ops_state",
        "description":
            "What the console is doing right now: running scripts, the last "
            "few runs with their exit codes, whether each declared port answers, "
            "and every script that can be started. Use this instead of asking the "
            "user what is running or what broke. QA verdicts and the task board "
            "are on the same port: GET /api/qa/state, /api/qa/next, /api/tasks.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "group": {"type": "string",
                          "description": "Only list scripts in this environment "
                                         "(Local, Production) or section "
                                         "(Services, Docker, Database, Mobile, "
                                         "Checks, Deploy, Verify, Configuration, "
                                         "App releases)."},
            },
        },
        "fn": tool_state,
    },
    {
        "name": "ops_run",
        "description":
            "Start a script by id and wait for it, returning the full report "
            "(command, exit code, last 200 lines). Long-running services return "
            "immediately. Scripts marked 'confirms' in ops_state are destructive "
            "or deploy to production — ask the user before running those.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "script": {"type": "string", "description": "Script id from ops_state."},
                "options": {
                    "type": "object",
                    "description": "Option choices, e.g. {\"backend\": \"prod\"}. "
                                   "ops_state lists each script's option ids.",
                },
                "wait_seconds": {
                    "type": "number",
                    "description": "How long to wait before returning early "
                                   "without stopping the run. Default 120.",
                },
            },
            "required": ["script"],
        },
        "fn": tool_run,
    },
    {
        "name": "ops_report",
        "description":
            "The self-contained report for a run: script, command, working "
            "directory, chosen options, exit code, log path and the last 200 "
            "lines. Defaults to the most recent run of any script.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run": {"type": "string", "description": "Run id, or 'latest'."},
                "script": {"type": "string",
                           "description": "Report on the newest run of this script."},
            },
        },
        "fn": tool_report,
    },
    {
        "name": "ops_stop",
        "description":
            "Stop a running script, killing its whole process group. Defaults to "
            "the only active run when there is exactly one.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run": {"type": "string", "description": "Run id from ops_state."},
            },
        },
        "fn": tool_stop,
    },
    {
        "name": "board_state",
        "description":
            "What is being worked on, from this project's board. Read it before "
            "starting anything: work already in progress is on here, and two "
            "agents starting the same change is what the board exists to "
            "prevent. Open cards only, unless include_done is set.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "column": {"type": "string",
                           "enum": ["backlog", "todo", "doing", "testing",
                                    "review", "done"],
                           "description": "Only this column."},
                "sprint": {"type": "string", "description": "Only this round's cards."},
                "search": {"type": "string", "description": "Match id, title or notes."},
                "include_done": {"type": "boolean",
                                 "description": "Include finished and archived cards."},
            },
        },
        "fn": tool_board,
    },
    {
        "name": "card_add",
        "description":
            "Put a piece of work on the board BEFORE doing it, not after. Every "
            "change gets a card: yours, a subagent's, a fix noticed on the way "
            "past. Work that was never on the board leaves no trace of having "
            "been decided, so the next session cannot tell what is in flight "
            "from what was abandoned. A bug is a claim that something shipped is "
            "wrong and can be reproduced; a task is work that was decided.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "What the work is, in one line."},
                "notes": {"type": "string",
                          "description": "The detail: what is wrong, how to reproduce "
                                         "it, what done will look like."},
                "kind": {"type": "string", "enum": ["task", "bug"]},
                "priority": {"type": "string", "enum": ["P0", "P1", "P2", "P3"]},
                "column": {"type": "string",
                           "enum": ["backlog", "todo", "doing", "testing", "review", "done"],
                           "description": "Where it starts. Default todo; backlog is "
                                          "for work nobody should pick up yet."},
                "cases": {"type": "array", "items": {"type": "string"},
                          "description": "QA case ids this card will be closed against."},
                "owner": {"type": "string", "description": "Who is doing it."},
            },
            "required": ["title"],
        },
        "fn": tool_card_add,
    },
    {
        "name": "card_move",
        "description":
            "Move a card as the work moves: doing when you start, testing when it "
            "needs proving, done when it is proved. Not all at the end — a board "
            "updated only on completion cannot answer what is in flight.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "card": {"type": "string", "description": "Card id, e.g. T-0142."},
                "column": {"type": "string",
                           "enum": ["backlog", "todo", "doing", "testing", "review", "done"],
                           "description": "Where it goes."},
                "notes": {"type": "string",
                          "description": "Replace the card's notes — what was found, "
                                         "what was done, what proves it."},
            },
            "required": ["card", "column"],
        },
        "fn": tool_card_move,
    },
    {
        "name": "card_shot",
        "description":
            "Attach a screenshot to a card. A change anything can see is proved by "
            "a picture, not by a claim: take the BEFORE while the defect is still "
            "reproducing — once it is fixed that evidence is unrecoverable — and "
            "the AFTER from the same route, same language, same viewport. Not "
            "every card has a visible surface; say so on the card rather than "
            "attaching a screenshot of a terminal to look thorough.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "card": {"type": "string", "description": "Card id."},
                "file": {"type": "string",
                         "description": "Path to a png/jpg/webp on this machine."},
            },
            "required": ["card", "file"],
        },
        "fn": tool_card_shot,
    },
    {
        "name": "card_note",
        "description":
            "Add to what a card says, without losing what it said. card_move "
            "also takes notes, but those replace: a card closed honestly carries "
            "the plan it was filed with AND what actually happened, so append "
            "the outcome rather than overwriting the intent. Use it whenever you "
            "learn something the next session would need — a trap paid for, why "
            "an approach was abandoned, what proves the fix.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "card": {"type": "string", "description": "Card id, e.g. T-0142."},
                "note": {"type": "string",
                         "description": "What to add. It is appended after a "
                                        "blank line, not merged into the prose."},
            },
            "required": ["card", "note"],
        },
        "fn": tool_card_note,
    },
    {
        "name": "qa_state",
        "description":
            "What QA has proved: the cases in this project, which ones this run "
            "has judged, and which have never been executed in any run. With a "
            "case id, that case's whole execution history instead. A case "
            "existing means authored, never passed.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "case": {"type": "string", "description": "One case id, for its history."},
            },
        },
        "fn": tool_qa_state,
    },
    {
        "name": "qa_record",
        "description":
            "Record a verdict against a case, in an environment — only after "
            "actually executing it. A verdict is a claim about a commit, so the "
            "note should say what you did and what you saw. BLOCKED is for a case "
            "that could not be executed, which is not the same as FAIL.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "case": {"type": "string", "description": "Case id from qa_state."},
                "status": {"type": "string", "enum": ["PASS", "FAIL", "BLOCKED"]},
                "environment": {"type": "string",
                                "description": "Which environment it was executed in."},
                "note": {"type": "string", "description": "What you did and what you saw."},
                "run": {"type": "string",
                        "description": "Run id. Defaults to the current run."},
            },
            "required": ["case", "status"],
        },
        "fn": tool_qa_record,
    },
    {
        "name": "logs_search",
        "description":
            "What the server actually said, filtered. Use this instead of "
            "reading a log file: a log read whole is the most expensive mistake "
            "available to you, and it buries the four lines that matter. Ask "
            "with a level or a search term first and widen only if nothing "
            "matches. Sources are 'prod' (every shipped-in file merged), "
            "'docker:<container>' for a running one, or 'file:<path>' for a "
            "single file — call it with no source to see what exists.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string",
                           "description": "'prod', 'docker:<container>' or "
                                          "'file:<relative path>'. Default prod."},
                "level": {"type": "string", "enum": ["error", "warn", "info", "debug", "trace"],
                          "description": "This level and worse."},
                "q": {"type": "string", "description": "Substring of the message."},
                "since": {"type": "string",
                          "description": "A window, e.g. 15m, 2h, 3d. Default everything."},
                "limit": {"type": "integer",
                          "description": "Rows returned, 1-200. Default 40. Narrow "
                                         "with level or q before raising this."},
            },
        },
        "fn": tool_logs_search,
    },
    {
        "name": "qa_verify",
        "description":
            "Hold every shipped entry point against the cases that claim to "
            "cover it, and name what has none. Run it BEFORE calling a piece of "
            "work done, not after: a route with no case row is untested however "
            "green the suite looked. A gap it reports is a card to file, not a "
            "case to invent on the spot.",
        "inputSchema": {"type": "object", "properties": {}},
        "fn": tool_qa_verify,
    },
]



# --- JSON-RPC over stdio ------------------------------------------------------

PROTOCOL_VERSION = "2025-06-18"


def handle(msg):
    """Returns a response dict, or None for notifications."""
    method = msg.get("method")
    msg_id = msg.get("id")
    params = msg.get("params") or {}

    def result(payload):
        return {"jsonrpc": "2.0", "id": msg_id, "result": payload}

    if method == "initialize":
        return result({
            "protocolVersion": params.get("protocolVersion", PROTOCOL_VERSION),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "ops", "version": "1.0.0"},
        })

    if method == "ping":
        return result({})

    if method == "tools/list":
        return result({"tools": [
            {k: t[k] for k in ("name", "description", "inputSchema")}
            for t in TOOLS
        ]})

    if method == "tools/call":
        name = params.get("name")
        tool = next((t for t in TOOLS if t["name"] == name), None)
        if not tool:
            return result({
                "content": [{"type": "text", "text": "No such tool: %s" % name}],
                "isError": True,
            })
        try:
            text = tool["fn"](params.get("arguments") or {})
        except Exception as exc:  # a tool must never take the server down
            return result({
                "content": [{"type": "text",
                             "text": "%s failed: %s: %s" % (
                                 name, type(exc).__name__, exc)}],
                "isError": True,
            })
        return result({"content": [{"type": "text", "text": text}]})

    if msg_id is None:  # a notification we do not care about
        return None

    return {"jsonrpc": "2.0", "id": msg_id,
            "error": {"code": -32601, "message": "Method not found: %s" % method}}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        response = handle(msg)
        if response is not None:
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
