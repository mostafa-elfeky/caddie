# The console

One local page for the three things this repo asks every day: **run a script**,
**say what QA proved**, **say what is being worked on**. Personal tool, one
machine, localhost only.

```bash
tools/console/console            # http://localhost:7777
```

Stdlib Python only — the system `python3` is enough, no venv, no dependencies,
no container, no login. `pnpm console` from the repo root does the same thing.

It was two tools until 2026-09-01: an ops console on :7777 and a QA board on
:7788, each with its own port, its own page and its own answer to "where does
this stand". They are one server now, and everything the tool owns lives in
this folder:

| Folder | What is in it |
|---|---|
| `scripts/` | `scripts.json` — the registry the Scripts tab runs — and the shell scripts it points at |
| `qa/` | the case markdown, the compiled catalogue, and one JSON file per run of verdicts |
| `tasks/` | `tasks.json`, the four columns of cards, and their screenshots under `shots/<id>/` |

Run logs stay outside it, in `.ops-runs/` at the repo root, because they are
transient and gitignored. `.ops-runs/latest/output.log` is always the newest.

## The four pages

| Address | What it answers |
|---|---|
| `/` | Home — the dashboard: local services, production, and this working copy across the top, then recent runs, what QA and the board say, how many tokens the agent team has spent, and the rules that cost the most time when forgotten |
| `/scripts/local` | The script runner in the local environment: services, Docker, the database, the phones, the checks |
| `/scripts/production` | The same runner pointed at askrafeeky.com: deploys, the smoke test, prod logs, store builds |
| `/qa` | The 168 QA cases, what each has ever been judged, and what this run says |
| `/tasks` | To do · In progress · In testing · Done |

Local and Production are one page with one environment showing; QA and Tasks
are one page with one board showing. In both, the address follows the tab, which
is why all four are linkable — and neither page carries a second strip of tabs
of its own. `/scripts` and the pre-merge `/console` both mean the local one.

All five carry the same bar across the top — brand mark, the destinations,
the repo path — written once in [`nav.py`](nav.py) and injected into the static
pages and the generated board alike. It names its colours literally rather than
through each page's tokens, because the pages call the same palette by
different names (`--panel` in one, `--surface` in another) and the bar is the
one thing that must not drift between them. The pages themselves are one dark
palette now: the board used to be light-or-dark green while home and scripts
were dark violet, which made two tabs of one tool look like two products. Lane
and verdict colours stayed distinct — those carry meaning.

### What home reads

Three answers sit across the top, because the question is usually "which side is
broken":

- **Local** — the TCP check per declared port, the same one the sidebar dots use.
  It tries both loopbacks: vite binds `::1` only, and a v4-only check called the
  backoffice down while it was serving pages.
- **Production** — the four read-only GETs `deploy/smoke.sh` makes against
  askrafeeky.com (the app shell, config settings, typeahead through to postgres,
  the price-drops feed), minus its ssh container check. No scrape, no AI call, so
  they are safe to repeat; the answer is cached for two minutes and **re-check**
  forces one. JSON rows are gated on the content type, because Caddy serves
  index.html for anything it does not route — a broken API answers 200 text/html
  and passes a status-code check.
- **This working copy** — branch, how much is uncommitted, last commit. What is
  checked out here, which is not what production is running.

`PROD_BASE_URL` points the production column somewhere else (staging, say).

## Scripts

- Pick the environment in the bar, open a section, click a script, watch its
  output stream in live. Sections start collapsed and remember what you opened;
  a section holding something that is still running says so on its head, and so
  does the environment tab you are not looking at.
- The dot next to a script is green when its declared port answers — so "is the
  backend up?" is visible without running anything, even if you started it in
  another terminal.
- Long-running scripts (dev servers) get a **stop** button that kills the whole
  process group, not just the shell.
- Every run is written to `.ops-runs/<timestamp>_<script>/output.log` alongside
  a `meta.json` with the command, exit code and duration.

Scripts run with the PATH of the shell that launched the server, topped up with
`/opt/homebrew/bin`, `/usr/local/bin`, `~/flutter/bin` and corepack's shim
directory — that last one is what makes `pnpm` resolve on this machine, where
pnpm is only installed as an unlinked corepack shim.

Quitting the console stops everything it started: each script runs on a pty the
server owns, and closing it hangs up the terminal those processes are attached
to. That keeps orphans from piling up, but it does mean restarting the server
takes your dev servers down with it. Editing `scripts/scripts.json` never needs
a restart.

### When something fails

**Copy** puts a self-contained report on the clipboard: script name, the exact
command, working directory, exit code, log path, and the last 200 lines of
output. Paste it into Claude Code and it has everything it needs.

The report is fetched before the click, because a browser only allows a
clipboard write inside a live user gesture and awaiting the fetch first spends
it (`NotAllowedError`). If the write is refused anyway, the report opens in a
textarea with everything already selected — ⌘C, Esc.

If you'd rather have Claude run the thing itself, the footer shows the log path
— "read `.ops-runs/latest/output.log` and fix it" works just as well.

### Adding a script

Append to [`scripts/scripts.json`](scripts/scripts.json). It is re-read on every
request, so a new entry shows up on the next refresh — no restart.

```json
{
  "id": "scraper-deploy",
  "name": "Deploy scraper to Docker",
  "env": "Local",
  "group": "Docker",
  "cmd": "docker cp services/product-scraper/app trynbuy-product-scraper:/ && docker restart trynbuy-product-scraper",
  "note": "Editing the 8081 uvicorn does nothing for search"
}
```

| Field | Meaning |
|---|---|
| `cmd` | run through `bash -c` (required) |
| `cwd` | relative to the repo root, default `.` |
| `env` | which tab it lives on — `Local` or `Production` |
| `group` | the collapsible section inside that tab |
| `note` | the grey subtitle; falls back to the command |
| `port` | show a green dot when this localhost port answers |
| `service` | long-running — expects to be stopped, not to exit |
| `confirm` | ask before running (prod deploys, store builds) |
| `options` | choices shown next to Run; each one sets env vars |

`options` is how one entry covers a variation instead of two near-identical
ones. "Deploy to iPhone" uses it to pick the backend:

```json
"options": [{
  "id": "backend", "label": "Backend", "default": "local",
  "choices": [
    {"id": "local", "label": "Local",
     "env": {"API_BASE_URL": "http://192.168.1.13:8080", "APP_NAME": "Rafeeky Local"}},
    {"id": "prod",  "label": "Production",
     "env": {"API_BASE_URL": "https://askrafeeky.com", "APP_NAME": "Rafeeky"}}
  ]
}]
```

Scripts shell out to the real scripts. Don't reimplement a script's logic in
the registry — [`DEPLOYMENT.md`](../../DEPLOYMENT.md) stays the canonical prose,
the `.sh` files stay the canonical behaviour, and the registry is only a pointer.

## QA cases

| Thing | Where | Written by |
|---|---|---|
| Case definitions | `qa/*/scenarios/*.md` | a person, in a diff |
| Compiled catalogue | `qa/cases.json` | `console build`, from the markdown |
| Flat catalogue | `qa/cases.csv` | `console build`, for a spreadsheet |
| Verdicts | `qa/runs/<run>.json` | the board, the CLI, or an agent |
| Execution history | every file in `qa/runs/`, read together | `store.history()` |

Markdown is what a person authors and reviews. Nothing at runtime parses it: the
page and every agent read `cases.json`, which is rebuilt automatically whenever
a scenario file is newer than it. `cases.csv` is an export, never an input — a
case carries a step table and a list of pass criteria, and in CSV those either
become one row per step, losing the case as a unit, or a newline-stuffed cell
that no spreadsheet round-trips safely.

Verdicts live in the repository on purpose: a verdict is evidence about a
commit, so it belongs in the same diff as the case it judges.

### A run and the history are different questions

A **run** answers *what did this round prove*. The **history** — every run file
read together — answers *has this case ever been executed, when, by whom, and
what did it say then*. The page shows both and keeps them visually apart: the
first three counters and each case's status line are the whole history, the last
three counters and the chips on the right are the run picked in the toolbar.

The distinction is the point. A board that only knows the selected run calls a
case that has passed in every round for a year "not run", and a release gets
signed off against a number that means nothing.

Every verdict also stores the **fingerprint** of the case text it judged. When
the case is later edited, the board marks that verdict `case edited since`
rather than letting an old PASS vouch for wording nobody has executed.

The 264 verdicts recorded in Kiwi TCMS in July 2026 were imported once, by
[`import_kiwi.py`](import_kiwi.py), into sixteen ordinary run files named
`kiwi-*.json`. That import is read-only against Kiwi and does not need repeating.

### What `verify` checks

1. Every case is executable — it has an Objective, Preconditions/data, a
   Step/Action/Expected-result table and Pass criteria. A broad checklist row is
   not a case.
2. No duplicate case ids.
3. Every shipped Storefront route, mobile route (both router files — Store Hub's
   screens are declared in `store_routes.dart` and mounted from `app_router.dart`),
   Backoffice `ActivePage` and Spring controller has a `CASE` row in
   `qa/coverage-traceability.md`.

Adding an entry point without a case row fails verification. That is the point.

## Tasks

The QA tab answers *what has been proved*. The Tasks tab answers *what is being
worked on*, in four columns — **To do, In progress, In testing, Done**.

"In testing" is its own column rather than a footnote on "in progress" because
of this repository's own rule: a change is not done because it compiles, it is
done when it has been verified in the running app. Work needs somewhere to sit
while that happens.

Every card is a **bug** or a **task**. A bug is a claim that something shipped
is wrong and can be reproduced; a task is work that was decided. They are read
differently — a bug with no reproduction is incomplete, a task with none is
normal — so the card says which it is instead of leaving it to be guessed from
the title.

Click a card and it opens. The dialog is the whole record: title, notes, kind,
priority, owner, column, the case ids it closes against with their last
verdicts, every column change it has been through, and **its screenshots**.
Drop an image on the dialog, paste one straight from a capture, or pick a file
— evidence a board cannot show is evidence nobody looks at. Screenshots are
files under `tasks/shots/<id>/`, not base64 inside the JSON, so the store stays
readable in a diff; the directory is the truth, so a file deleted by hand
disappears from the board rather than lingering as a broken thumbnail.

Drag a card between columns, or use the arrows on it. Every column change is
written to the file before the card settles, and kept on the card, so *done*
carries when and by whom.

### Work goes on the board before it gets done

Every piece of work anyone here picks up — an agent in this session, Codex, or
a person — gets a card **first**, in **To do**, and is moved as it goes. Not
afterwards, and not only the things that turned out to be interesting.

Work that was never on the board leaves no trace of having been decided, so the
next session cannot tell what is in flight from what was abandoned, and two
agents happily start the same change. A card costs one command.

## The CLI

```bash
tools/console/console                                # serve
tools/console/console state                          # ports, QA, open cards — one call
tools/console/console scripts [where]                # the registry; filter by env or section
tools/console/console run <script>                   # start one through the running console
tools/console/console build                          # recompile qa/cases.json + cases.csv
tools/console/console verify                         # completeness + traceability; exits 1
tools/console/console cases store-hub                # list cases, optionally one surface
tools/console/console record <case> <environment> <status> "evidence"
tools/console/console report [run]                   # a run as a table
tools/console/console history [case]                 # every verdict ever, per case
tools/console/console next [run]                     # where was I
tools/console/console tasks [column]                 # the board, as a list
tools/console/console task add "Fix the thing" --bug --prio P1 --case QA-WEB-015 --note "..."
tools/console/console task shot T-0001 capture.png
tools/console/console task move T-0001 doing         # then testing, then done
tools/console/console task edit T-0001 --owner sanad
tools/console/console task rm T-0001
```

`QA_RUN` selects the run for `record` and `report` (default `current`).
`record` posts to the running console so one code path writes the file, and
writes the file directly when nothing is listening — a long pass does not lose
its verdicts to a stopped server.

## For Claude

While the console is running on :7777, Claude can drive it directly instead of
waiting to be told what happened — no copying, no screenshots.

**As tools.** [`mcp_server.py`](mcp_server.py) exposes four, registered in
`.mcp.json` at the repo root, so a new Claude Code session finds them in its
tool list without being told the console exists:

| Tool | What it does |
|---|---|
| `ops_state` | Running scripts, recent exit codes, which ports answer, every script that can be started |
| `ops_run` | Start a script, wait for it, return the full report. Services return straight away |
| `ops_report` | The paste-ready report for a run; defaults to the newest |
| `ops_stop` | Kill a run's process group |

The QA and task halves need no wrapper — they are small JSON on the same port.

**As curl:**

```bash
curl -s localhost:7777/api/state                       # everything: scripts, ports, QA, cards,
                                                       #   the last prod reading, git
curl -s localhost:7777/api/scripts/state               # scripts and live port checks only
curl -s localhost:7777/api/health/prod                 # is askrafeeky.com up (cached 120s)
curl -s "localhost:7777/api/health/prod?force=1"       # ... check it now
curl -s localhost:7777/api/health/repo                 # branch, uncommitted count, last commit
curl -s localhost:7777/api/scripts/usage               # agent tokens, 7d (cached 90s)
curl -s "localhost:7777/api/scripts/report?run=<id>"   # the paste-ready report
curl -s -X POST localhost:7777/api/scripts/run  -H 'Content-Type: application/json' \
     -d '{"script":"lint-apps"}'                       # add "options" for one that has them
curl -s -X POST localhost:7777/api/scripts/stop -H 'Content-Type: application/json' \
     -d '{"run":"<run_id>"}'

curl -s localhost:7777/api/qa/state                    # cases, verdicts, ever-run, traceability
curl -s localhost:7777/api/qa/next                     # where was I: open cards + unjudged cases
curl -s localhost:7777/api/qa/cases                    # the whole catalogue
curl -s localhost:7777/api/qa/history                  # every verdict ever, per case
curl -s localhost:7777/api/qa/history/QA-STOREHUB-033  # one case's whole record
curl -s localhost:7777/api/qa/verify                   # traceability, as data
curl -s localhost:7777/api/qa/runs                     # every run
curl -s localhost:7777/api/qa/runs/current             # one run's verdicts
curl -s localhost:7777/api/qa/runs/current/export.csv  # that run, flattened
curl -s -X POST localhost:7777/api/qa/runs/current/result \
  -H 'Content-Type: application/json' \
  -d '{"case":"QA-STOREHUB-033","environment":"Mobile EN — iOS",
       "status":"FAIL","note":"LOGO_BAR selected; nothing drawn","by":"sanad"}'

curl -s localhost:7777/api/tasks
curl -s -X POST localhost:7777/api/tasks -H 'Content-Type: application/json' \
     -d '{"title":"Fix the thing","priority":"P1","cases":["QA-WEB-015"]}'
curl -s -X POST localhost:7777/api/tasks/T-0001 -H 'Content-Type: application/json' \
     -d '{"status":"testing"}'
curl -s -X POST localhost:7777/api/tasks/T-0001/delete
```

A verdict status outside `PASS`, `FAIL`, `BLOCKED`, `IDLE` is refused, and so is
a case id that is not in this repository; `IDLE` clears a verdict. A screenshot
arrives as base64 or a `data:` URL — the board has a `FileReader` and a
multipart parser is not worth writing for this. `POST /api/tasks/<id>` is a
patch: a field you do not send is a field left alone.

Once something is up, verify it in the real thing rather than by reading code:
the browser tools against `localhost:5173`, the simulator tools for iOS,
`adb exec-out screencap -p` for Android.

## What the merge changed

- One port. `localhost:7788` answers nothing; every QA and task endpoint moved
  to `:7777` under `/api/qa/…` and `/api/tasks…`.
- The ops "task" is now a **script** — `/api/scripts/…`, and `state.scripts`
  where it used to be `state.tasks`. "Task" in this tool means a card on the
  board and nothing else.
- No container. The QA board used to have one; the merged server runs scripts on
  ptys it owns, which a container cannot do, so it runs on the host like the
  rest of this tool. `docker-compose.yml` no longer has a `qa-board` service.
- `docs/test-flows/` is now `tools/console/qa/`, and `docs/tasks/` is
  `tools/console/tasks/`.
