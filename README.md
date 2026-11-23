# Caddie

One local page for the three things a repository asks every day: **run a
script**, **say what QA proved**, **say what is being worked on**. Personal
tool, one machine, localhost only.

Caddie is a standalone repository. Clone it separately from the projects it manages.
Run these commands from this directory:

```bash
./console                         # project list at http://localhost:7777
./console --project /path/to/app   # open one project directly
```

Add a project by giving it a name and an existing folder path. Caddie creates
`.console/` inside that folder for its settings, scripts, task board, QA records,
and generated data. Adding an existing project preserves its records. Setup also initializes the
workspace database, builds the QA catalogue, inspects architecture, discovers
command suggestions, indexes documentation, and checks local tools. Its local
report is `.console/var/setup.json`. The projects page reports actual step progress;
it does not execute discovered commands. Existing projects receive missing setup
on their next start. The project
list is shared across Caddie windows and survives restarts. It lives in
`~/.local/share/caddie/projects.json` (or `$XDG_DATA_HOME/caddie/projects.json`);
`CADDIE_PROJECTS_FILE` selects a different registry for isolated installations.

Open a saved project to work on it. Caddie uses one public address,
`http://localhost:7777`, with project pages under `/p/<project-id>/`.
Each project keeps its own data and running services. Private Unix sockets connect
project processes to the shared server; they do not open additional TCP ports.
Switching projects or opening two project tabs keeps requests attached to the
correct project. The project picker is available on every project page;
**Add project** opens the project list and form at `/projects`. Services launched by your projects
still use their configured ports.

Starting Caddie without `--project` or `CADDIE_PROJECT` always opens the project
list. No project data is created in Caddie's own source folder by that launcher.


Stdlib Python only — the system `python3` (3.10 or newer) is enough, no venv, no
dependencies, no login. Project configuration and records stay in each managed project’s `.console/`.

## Repository layout

The standard Python `src` layout:

| Path | What is in it |
|---|---|
| `console`, `update-local` | the two launchers you run; their usage is unchanged |
| `src/caddie/` | the `caddie` package: every application module (`hub.py`, `serve.py`, `project_registry.py`, `mcp_server.py`, …) |
| `src/caddie/web/` | the pages, styles and scripts served to the browser (`home.html`, `scripts.html`, `team.js`, …) |
| `src/caddie/bundled_skills/` | the skills Caddie offers to install |
| `tests/` | the test suite, `test_*.py` |
| `docs/` | [`PRODUCT.md`](docs/PRODUCT.md) and the [user guide](docs/USER_GUIDE.md) |
| `pyproject.toml` | package metadata (setuptools, no dependencies) and the `caddie` entry point |
| `.console/` | this repository's own Caddie project data (Caddie manages itself as a project) |
| `README.md`, `LICENSE`, `AGENTS.md`, `CLAUDE.md`, `Dockerfile`, `.dockerignore`, `.gitignore` | the rest of the root |

**How it starts.** `./console` runs the package folder by its absolute path,
`python3 <checkout>/src/caddie <program> [args]`; `src/caddie/__main__.py` puts
`src/` on the import path and runs `caddie.<program>` (`hub`, `serve`,
`project_registry`, `bootstrap`, `cli_client`, `record`, `task`, `public_package`,
`mcp_server`, …). The hub starts each project worker and the assistant
registrations start the MCP adapter the same way, so the checkout path is always
on the process command line: that is how `./update-local` stops only this
checkout's processes. Nothing needs installing; `PYTHONPATH=src python3 -m caddie
<program>` starts the same program, and `pip install -e .` (Python 3.10 or newer)
adds a `caddie <program>` command (for example `caddie hub --port 7777`).

**Tests.** From the repository root, without installing anything:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```

The suite writes test runs into the project it is pointed at, so for a clean
run use a copy of the checkout with `CADDIE_PROJECT` and `CADDIE_PROJECTS_FILE`
set to temporary fixtures (see `.console/references/testing.md`). One file:
`PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_team*.py'`.

**Docker.** The `Dockerfile` starts the console with
`python3 src/caddie serve --no-open` in `/caddie`. Known gap, older than the src
layout and not fixed by it: `.dockerignore` is `*`, so the build context is empty,
`COPY . /caddie` copies nothing and the image does not contain Caddie.

**Updating from the flat layout.** Run → Caddie → **Update and restart Caddie**
(or `./update-local`) moves an older checkout to this layout: the restart stops
the old `hub.py`/`serve.py` processes of this checkout and starts the new hub.
An assistant connection made before the update still names
`<checkout>/mcp_server.py`, which no longer exists; Settings then shows
"Project connection needs reconnecting". Choose **Review connection** and connect
again (**Connect this project**: Caddie replaces its own entry, and refuses with
"Connection was edited; preserve and resolve manually" if you changed it since),
then reload the assistant. A registration you wrote by hand is not detected and
needs its args changed to `["<checkout>/src/caddie", "mcp_server"]`.

## It is a tool you point at a project

The code here knows nothing about the project it serves. Everything about a
project lives in that project's own `.console/`, and which project that is comes from
`$CADDIE_PROJECT`, or `--project`, or — like git finding its root — the
nearest `.console/` above the working directory.

| In `<project>/.console/` | What is in it |
|---|---|
| `config.json` | what the tool cannot guess: the project's name, its production URL and the read-only checks worth making against it, where the log inbox is, which extra checks it supplies |
| `scripts/` | `scripts.json` — the registry the Scripts tab runs — and `bin/`, the scripts it points at |
| `board/` | `cards/` — one JSON file per card — plus `meta.json` (the rounds) and screenshots under `shots/<id>/` |
| `notes/` | `N-0001.json`, … — one JSON file per note, written from the Notes page |
| `qa/` | `lanes/` (the case markdown), `runs/` (one JSON file per run of verdicts), `docs/` (the notes around them) |
| `checks/` | optional python modules the project supplies for `verify` — see below |
| `home.html` | optional: the project's own notes, injected into the front page |
| `var/` | everything generated — the compiled catalogue, script run logs, lock files. **The only part that is gitignored** |

Everything else in `.console/` is committed on purpose: a board, a verdict and a
registry are that project's record and have to travel with the repository.
`var/runs/latest/output.log` is always the newest script output.

**Adding a project** is one directory: create `.console/config.json` with a
name, and the five pages work. `python3 src/caddie migrate --apply` is
what moved this project's data out of the tool, and is idempotent.

### What a project describes about itself

```jsonc
{
  "name": "Example Shop",
  "prod": {
    "base_url": "https://shop.example",
    "checks": [ { "label": "API", "path": "/api/config/settings",
                  "kind": "json", "needle": "rentalMode", "why": "config settings" } ]
  },
  "logs":   { "inbox": "infra/monitoring/logs-inbox", "containers": true },
  "verify": { "checks": ["routes"] }
}
```

A `kind: "json"` check is failed by an HTML answer — a broken API route that
falls through to the SPA answers 200 `text/html` and would pass a
status-code-only check. A project that configures no production gets a panel
that says so, rather than a green tick earned by probing nothing.

`verify.checks` names modules in `.console/checks/`, each exposing
`inventories(repo) -> {label: {token, ...}}`. Every token they return has to
appear in a CASE row of the traceability table. Which files declare a route,
and how a route reads once declared, is project shaped in a way no
configuration flattens — a React switch, a Dart router and a Spring controller
tree are three different parsing problems — so the tool does not guess. A
managed project can supply its own `.console/checks/routes.py`.

## The five pages

| Address | What it answers |
|---|---|
| `/` | Home — the dashboard for whichever environment the switch is on: that environment's services or smoke checks, this working copy, its recent runs, and what QA and the board say. The repo's traps and the agent roster fold out underneath |
| `/qa` | The 168 QA cases, what each has ever been judged, and what this run says |
| `/tasks` | Backlog · To do · In progress · In testing · Needs your review · Done |
| `/notes` | Things worth keeping that are not work: a decision, a finding, what was said in a call. A note can link to the tasks, bugs and stories it is about and then shows inside them; "Turn into task" makes a card from it |
| `/logs` | The log estate of the environment the switch is on |
| `/scripts` | The script runner in that environment: services, Docker, the database, the phones, the checks locally; deploys, the smoke test, prod logs and store builds in production |

QA and Tasks are one page with one board showing, and the address follows the
tab, so both are linkable. `/scripts/local`, `/scripts/production` and the
pre-merge `/console` all still resolve; the first two also choose the
environment. `/backlog` was a page of its own until the backlog became the
board's first column — it still resolves, and opens the board with every other
column folded away.

**The environment switch is global, and it is not a filter everywhere.** It
scopes Home, Logs and Scripts, which read one environment's ports, logs and
scripts. It does not scope QA and Tasks: a case and a card belong to the
repository, not to a server. On those two pages the switch is drawn dimmed and
says so in its tooltip, rather than sitting bright over content it is not
touching. `nav.ENV_SCOPED` is the list.

All five carry the same bar across the top — brand mark, the destinations,
the repo path — written once in [`nav.py`](src/caddie/nav.py) and injected into the static
pages and the generated board alike. It names its colours literally rather than
through each page's tokens, because the pages call the same palette by
different names (`--panel` in one, `--surface` in another) and the bar is the
one thing that must not drift between them. The pages themselves are one dark
palette now: the board used to be light-or-dark green while home and scripts
were dark violet, which made two tabs of one tool look like two products. Lane
and verdict colours stayed distinct — those carry meaning.

### What home reads

Two answers sit across the top: the environment the switch is on, and this
working copy. It showed both environments at once until the switch was made a
filter — which meant reading the local ports while the bar said Production.

- **Local** — the TCP check per declared port, the same one the sidebar dots use.
  It tries both loopbacks: vite binds `::1` only, and a v4-only check called the
  backoffice down while it was serving pages.
- **Production** — the read-only GETs declared in `prod.checks`. They must be
  safe to repeat; the answer is cached for two minutes and **re-check** forces
  one. JSON rows are gated on the content type, because a reverse proxy may serve
  index.html for anything it does not route — a broken API answers 200 text/html
  and passes a status-code check.
- **This working copy** — branch, how much is uncommitted, last commit. What is
  checked out here, which is not what production is running. In Production it is
  titled *what you would be deploying*, because that is the question it answers
  there.

Only the half on screen is polled: production is somebody else's server, and the
local port checks are a socket a second. Recent runs is scoped the same way — a
run belongs to the environment its script was declared in.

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
- Every run is written to `.console/var/runs/<timestamp>_<script>/output.log` alongside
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

### Automatic scripts

A script with `"mode": "automatic"` also runs on its `schedule`, from a clock
inside the console process (it checks every 20 seconds). `at` is a list of
`HH:MM` times, optionally only on some `days` (three-letter names) and in a
time zone (`tz`, an IANA name; the Mac's own zone when left out). `every` is an
interval from 5 minutes to 24 hours, counted from midnight in that zone, so
`every 2h` runs at 00:00, 02:00, 04:00 and so on. A long-running `service` cannot
be automatic.

```json
{
  "id": "nightly-report",
  "name": "Nightly report",
  "cmd": "python3 tools/report.py",
  "mode": "automatic",
  "schedule": {"at": ["13:00", "21:00"], "tz": "Africa/Cairo"},
  "enabled": false
}
```

- The rail shows a clock beside every automatic script (faint while paused, red
  when its schedule cannot be read) and the filter above it narrows the list to
  **Manual** or **Automatic**. The script's panel says the schedule in words,
  when it runs next, and what each recent slot did, with a link to that run's
  log. **Run now** still runs it by hand.
- **Pause** and **Resume** switch the schedule off and on (`enabled` in
  `scripts.json`); **Edit** takes one line — `13:00, 21:00 weekdays
  Africa/Cairo`, `every 30m`, or `manual` to make it an ordinary script again. A
  manual script's **Schedule** button makes it automatic, starting paused.
- A scheduled run goes through the same path as Run, one at a time per script,
  and its log opens with `# started by its schedule for the <slot> slot`; the
  process gets `CADDIE_TRIGGER=schedule` (`manual` when run by hand). A script
  that asks for confirmation (`confirm`, or the Production tab) runs on its
  schedule without asking — switching the schedule on is that consent, the log
  says so, and so resuming one asks first.
- A slot that comes due while the script is still running is recorded as
  *skipped*. Slots that passed while the console was not running (or the Mac
  slept) are recorded as *missed* and never run late: a slot runs only within 5
  minutes of its time. The scheduler only runs while this project's console is
  up.
- The record of what the scheduler did is `.console/var/schedule.json`; the
  definition stays in `scripts.json`. A broken schedule shows its error on the
  page and never stops the rest of the registry from loading.
- Agents can pause any script (`ops_schedule` MCP tool, `POST
  /api/scripts/schedule`) and resume one that needs no confirmation; resuming a
  confirm or Production script, and editing a schedule, is the person's, on the
  Scripts page.

### When something fails

**Copy** puts a self-contained report on the clipboard: script name, the exact
command, working directory, exit code, log path, and the last 200 lines of
output. Paste it into Claude Code and it has everything it needs.

The report is fetched before the click, because a browser only allows a
clipboard write inside a live user gesture and awaiting the fetch first spends
it (`NotAllowedError`). If the write is refused anyway, the report opens in a
textarea with everything already selected — ⌘C, Esc.

If you'd rather have Claude run the thing itself, the footer shows the log path
— "read `.console/var/runs/latest/output.log` and fix it" works just as well.

### Adding a script

The quickest way is the Suggestions panel on the Run page. It reads your
project's files (tests, Makefile targets, compose files, go, cargo, Gradle and
Maven, plus a few git commands) and lists what it found with the command and
where it came from. A TesterArmy `e2e.config.ts` (or `.mts`) at the project root
or one folder down is offered as **E2E tests**, `npx e2e run`; its side effects
note says it writes `.e2e/`, downloads a Playwright browser on the first run and,
for agent steps wired to Caddie's executor, uses the `claude` or `codex` CLI on your
existing sign-in (no API key). **Add** puts the entry in `scripts.json` for you; **Dismiss**
hides it for this project, and *Show dismissed* brings it back. Nothing runs
until you add it and press Run.

Or append to [`.console/scripts/scripts.json`](.console/scripts/scripts.json) yourself. It is
re-read on every request, so a new entry shows up on the next refresh — no restart.

```json
{
  "id": "worker-deploy",
  "name": "Deploy worker to Docker",
  "env": "Local",
  "group": "Docker",
  "cmd": "docker cp services/worker/app example-worker:/app && docker restart example-worker",
  "note": "Copies reviewed worker code into the local container"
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
| `mode` | `manual` (the default) or `automatic`: run on a `schedule` |
| `schedule` | automatic only: `{"at": ["13:00", "21:00"], "days": ["mon", ...], "tz": "Africa/Cairo"}` or `{"every": "30m"}` |
| `enabled` | automatic only: `false` pauses the schedule (the default is `true`) |

`options` is how one entry covers a variation instead of two near-identical
ones. "Deploy to iPhone" uses it to pick the backend:

```json
"options": [{
  "id": "backend", "label": "Backend", "default": "local",
  "choices": [
    {"id": "local", "label": "Local",
     "env": {"API_BASE_URL": "http://127.0.0.1:8080", "APP_NAME": "Example Local"}},
    {"id": "prod",  "label": "Production",
     "env": {"API_BASE_URL": "https://shop.example", "APP_NAME": "Example"}}
  ]
}]
```

### Removing a script

Select a script on the Run page and press **Remove**, or use the small bin
beside a group's name to remove the whole group in the tab you are looking at.
Caddie lists exactly which scripts go, says when one that runs on a schedule
loses that schedule, and asks before anything changes. A script that is
running has to be stopped first. Only its entry leaves `scripts.json`: the
files it runs stay where they are, and the rest of the file — other entries,
`//` comments, formatting — is left exactly as it was. Your assistant can see
what a removal would take away but cannot remove anything.

From a terminal: `./console scripts rm <id> [<id>...]`, or
`./console scripts rm --group <name> [--env Local|Production]`. It prints the
list and asks `[y/N]`; `--yes` skips the question (needed when there is no
terminal to ask in).

### OTP/SMS safety

The local Twilio account is live and **can send real SMS messages**. Never probe
an OTP or phone-invite endpoint with a routable number you do not own and control.
The provider's daily cap resets and is not a safety barrier: a request can still
be delivered and charged. A `555`-looking fixture is only test data; by itself it
does not isolate the transport or prove that delivery and charges are impossible.

Automated phone/OTP checks must replace `SmsSender` with a mocked, intercepted,
or otherwise controlled test transport before making the request. Use this
existing regression command; both selected Spring integration tests declare
`@MockitoBean SmsSender`, so outbound delivery is impossible:

```bash
./project-test --tests 'invite delivery with mocked SMS' \
  --tests 'OTP exposure with mocked SMS'
```

`OTP_EXPOSE_IN_RESPONSE=true` only controls whether the generated code is echoed
in the HTTP response. It does **not** disable, mock, or intercept SMS delivery.

The Java API's Sign-in OTP option is deliberately resolved into the Spring
command-line property passed through `bootRun --args`. Spring command-line
properties outrank both `secrets.local.properties` and environment inherited
by a long-lived Gradle daemon, so **Delivered only** reliably passes `false`
and **Also in the response** reliably passes `true`. Keep both choices
explicit; an environment variable by itself does not override an imported,
already-resolved Spring property on this local stack.

Scripts shell out to the real scripts. Don't reimplement a script's logic in
the registry — [`DEPLOYMENT.md`](../../DEPLOYMENT.md) stays the canonical prose,
the `.sh` files stay the canonical behaviour, and the registry is only a pointer.

### AI model rows and the backend cache

Do not normally update `app.config_admin.ai_model_*` with SQL. Use the authenticated admin settings
API documented in [`DEPLOYMENT.md`](../../DEPLOYMENT.md#changing-ai-model-settings-locally): first
`GET /api/admin/ai-settings`, then send the area's uppercase entry from the response `versions` map
as the required `If-Match` header on `PUT /api/admin/ai-settings/{area}`. This validates the model,
guards against lost updates, and evicts the cache. The GET value is an effective resolved model;
fallbacks and the `CHAT`/`BEST_DEAL` per-plan overrides mean it need not equal one database row.

The `aiModelSettings` cache is local to each Java process and has no expiry. Its first proxied read
(often at startup) populates it; direct SQL neither signals nor evicts it. Supported `set`,
`setVersioned`, reset, and explicit-refresh calls evict when invoked through Spring's proxy. Internal
`resolvePlanModel` self-invocation bypasses that proxy, so do not describe all model reads as stale or
all rows as read exactly once at boot.

For an emergency **local** SQL edit, commit it and restart the `Java API (bootRun)` script on the
Local page, keeping the current Relevance and Sign-in OTP selections. Never use
`use-default-for-all` merely to refresh: it destructively removes every area override. This is not a
production restart instruction; production remains a separately approved release operation.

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
worked on*, in six columns — **Backlog, To do, In progress, In testing, Needs
your review, Done**.

Backlog is the first of them rather than a page of its own. It holds ideas and
low priority work parked until you promote them, and agents do not take their
next card from it; but it is the same card in the same file, so promoting one
should be a move to the right like every other move, not a change of address.

Six columns is more than most days need — Done alone is two hundred cards — so
the **Columns** dropdown at the end of the filter bar folds any of them away,
with each column's card count beside it. The choice is per browser
(`localStorage`, not `tasks.json`): it is how one person is reading the board
today, not a fact about the work. The last visible column cannot be unticked,
because an empty board and a broken one look the same. What is folded away is
also out of the figures over the board — those name the columns you are
actually looking at.

### Sprints

A sprint is the round the work belongs to, and the dropdown beside **Add task**
is the whole of it: it picks the round the board is showing, and names the next
one.

Starting a sprint carries every card that is neither done nor in the backlog
into it. That is what starting a round means in practice, and doing it card by
card is how a board stops being trusted. Done cards keep the sprint they were
finished in, so a closed round still says what it closed.

The backlog belongs to no sprint. It is the pile you pull the next round from,
not part of one, so it shows in every sprint view; a card moved into it leaves
its round, and a card promoted out of it joins the current one. The board's own
figures follow the same scope — a header saying 264 cards over a board showing
twelve is a header nobody reads twice.

From a shell:

```bash
./console task sprint                # the rounds, with what each is carrying
./console task sprint "Sprint 4"     # open it, and carry the unfinished work over
./console task sprint "Before sprints" --adopt   # once: give the old work a round
./console task add "..." --sprint S-03
./console task edit T-0001 --sprint S-03         # or "" for none
```

`--adopt` is the other gesture, and it is used once. It claims every card that
belongs to no sprint at all — finished ones included, the backlog excepted —
and does not become the current round, because a sprint holding only finished
work is not the one you are in.

"In testing" is its own column rather than a footnote on "in progress" because
of this repository's own rule: a change is not done because it compiles, it is
done when it has been verified in the running app. Work needs somewhere to sit
while that happens.

Every card is a **bug** or a **task**. A bug is a claim that something shipped
is wrong and can be reproduced; a task is work that was decided. They are read
differently — a bug with no reproduction is incomplete, a task with none is
normal — so the card says which it is instead of leaving it to be guessed from
the title.

A card can also be a **story**: the outcome a person wants ("As a ... I want ...
so that ..."), with a short list of acceptance criteria. Tasks and bugs name the
story they belong to, and the story card shows how many of them are done.
Deleting a story never deletes its cards; they just lose the link. Stories sit
one level deep, so a story cannot belong to another story.

A **note** is something worth keeping that is not a commitment to do anything. Notes
live on their own page (`/notes`), one file each under `.console/notes/`, and can
link to the cards they are about, so a linked note shows in that card's dialog.
Deleting a card leaves the link in the note, shown as removed. Assistants can read
notes but only the person in the console writes them.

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

### Capture by voice or typing

The round button in the bottom-right corner of every project page takes what
you say or type and turns it into up to five items: tasks, bugs, stories,
notes, QA test scenarios or Run-page scripts. One click opens a small panel and
starts listening; the panel has one status line, the text, a mic/stop button
with a timer, **Note** and **Next**. **Space** starts and stops listening, and
**Space twice** starts over; **Ctrl+Shift+Space** does the same anywhere
(Control on a Mac too). Listening stops by itself after a pause or at two
minutes, and **Esc** cancels whatever is under way. Your words are never sent
to the assistant until **Next** is pressed (by you, or automatically after a
pause, see below), and closing the panel drops any transcription or sorting
still running.

**Hands-free.** Press **Space**, speak, then say "done" or just pause. After
about five seconds without new words (or two seconds after an end word such as
"done"), Caddie presses **Next** for you and shows the preview; you still press
**Create** or **Do it** yourself. A thin bar and the line "Sending in 1s" show
for the last second and a half, and talking, **Space** or **Esc** cancels it
and keeps you listening. End your sentence with "save as a note" to save it
straight as a note. Set the pause (off, 3, 5 or 8 seconds), the end words and
the Space shortcut in **Settings, Voice**. Space keeps its normal job in a
field, on a button or link, and while another dialog is open; inside the voice
panel it always belongs to voice, except in the text box while you can type.

Nothing is written until you have seen it. Your assistant (`capture_route`,
read-only, the transcript treated as data) proposes the items, writing them in
the language you spoke and never translating. The preview is compact: a
checkbox, the type and the title for each item, with the other fields under
*Details*; a script's command stays in view, marked with caution. You can
change each item's type and fields or untick it; **Create** writes the
ones you keep, through the same code each page uses, and the notice links to
them. A captured script is added to the Run page under *Captured*, with
`confirm: true`, and is never run. A scenario is written under the *General*
QA surface as `QA-GEN-NNN`. If the assistant is not installed, not signed in
or fails, what you said is offered as one note instead. The **Note** button
skips the assistant: it saves your text straight as a note, linked to the card
you have open, and the card's *Linked notes* list updates at once.

The assistant may also suggest changes to things that already exist, listed
next to any new items: move a card to another column, update a card (title,
priority, owner, add text to its notes, link or unlink a story), link a note to
cards, open a page, card or note, or open a Run-page script. Each change shows
what it was and what it will be (for example *Column: To do → Done*), and the
button reads **Do it**. It never deletes anything and never runs anything: a
script is only selected on the Run page. Caddie checks every suggestion twice,
when it shows the preview and again when you press **Do it**; one it cannot
make (an unknown card, say) is listed as dropped with the reason. The
assistant sees a bounded list of your cards, notes and Run-page scripts (up to
150, 60 and 60) to name them, treated as data. Opening a page or script
happens last, after the other changes.

Typing always works. Speech has three engines, chosen per browser in
**Settings, Voice** (there is also *Off*, for typing only):

- **Live** (the default). The browser's own speech recognition shows your
  words while you speak: the finished text in normal type, the phrase still
  being heard dimmed. It keeps listening through pauses and stops after four
  seconds of silence, at two minutes, or when you press the button or the
  shortcut; **Esc** cancels and brings back the text that was there before.
  Chrome and Edge provide it, and Safari may. Where the browser can recognise
  your language on the computer it does, so the audio stays here; otherwise
  the browser's speech service hears it (Google's, in Chrome) and a one-time
  line says so. Set the **Spoken language** in Settings, Voice (for example
  `en-US` or `ar-EG`); blank uses the browser's language. If the browser has
  no recognizer, or it stays silent or fails, Caddie switches to Whisper in
  the browser using the same recording, so nothing you said is lost, and the
  words then appear after you stop. Changing the engine in Settings tries live
  words again.
- **Whisper in browser**. Whisper runs in a Web Worker on your computer
  through Transformers.js; the audio never leaves it, and your words appear
  after you stop. The model downloads once
  from Hugging Face and stays in the browser cache: *Fast* (whisper-base) is
  about 150 MB, *Accurate* (whisper-small) about 330 MB, and about 210 MB and
  590 MB where the browser can use the GPU. Whisper transcribes and never
  translates: it uses the spoken language you set in Settings, Voice, or
  detects it, so Arabic stays Arabic. It needs no install, on any OS or in
  Docker. Firefox and other browsers without a recognizer use it from the
  start. The model for this engine is the **Whisper engine model** setting.
- **Speech endpoint**: any OpenAI-compatible `/v1/audio/transcriptions`
  service, hosted or your own. The base URL and model are project settings in
  `.console/config.json` (`voice.endpoint_url`, `voice.endpoint_model`). The
  key is read only from `CADDIE_STT_API_KEY` in the environment that started
  Caddie; it is never saved under `.console` and never sent to the page.
  Recordings go through this console (`POST /api/capture/transcribe`, at most
  about 1.4 MB, 60 second timeout, no redirects followed), and the page asks
  once per endpoint before the first one is sent. Your words appear after you
  stop.

**Finish automatically** (Settings, Voice) takes *Off*, 3, 5 (the default) or
8 seconds. Its **End words** field holds a comma separated list, by default
done, next, send, over and the three Arabic words khalas, tamam and yalla
(written in Arabic script there). Only the last word you say counts, and case,
accents and Arabic letter variants are ignored. The end word is removed from
your text before it is sent. The note phrases "save as a note", "as a note"
and "save note", and the Arabic words malahza and kamalahza ("note", "as a
note"), save a note directly. An automatic run never stops to ask about a model
download: it skips polishing and uses the live words. Limits: steady noise at
the microphone can keep cancelling the countdown, and adding text to a card's
notes can lose an edit made to that same card at the same moment.

**Polish after speaking** (on by default, for live words). Live words are
quick but guess as they go. When you stop, Whisper in your browser hears the
same recording again, kept in memory only and never stored, and its text
replaces the live words of that recording; anything that was already in the
box stays. A muted line under the text says which engine wrote it, for example
*Live words · polished with Whisper Turbo*. Turn it off, or choose the model,
in **Settings, Voice**:

- **Turbo** (the default, *Polish model*): Whisper large-v3-turbo on WebGPU,
  about 1.6 GB. Without WebGPU, Whisper small polishes instead: 586 MB with
  WebGPU, 325 MB without. *Fast* (whisper-base) is 206 MB on WebGPU and 147 MB
  on WASM.
- The first polish with a model your browser does not have yet shows its size
  with **Download** or **Skip**. Nothing downloads when a page loads, and a
  model downloads once: the browser keeps it, so later polishes start at once.
- **Skip**, **Esc** and Cancel keep the live words. If polishing fails, or the
  polished text loses too much compared with the live words, the live words
  are kept and one line says so.
- Whisper never translates. If you set a **Spoken language**, Whisper uses it
  too; otherwise it detects the language, within the scripts found in the live
  words. When the live words mix scripts (for example Arabic and English),
  they go to Whisper as a hint so both languages are kept.
- Limits: Turbo stays in GPU memory for as long as the page is open. Skipping
  does not stop a Whisper run already in progress; its result is ignored.

The microphone needs a secure page (`https://` or `localhost`). Where it is
missing, blocked or switched off, the panel says why and stays open for
typing. "Nothing was heard" appears only when the microphone itself stayed
quiet, and names the input the browser chose, since a different input than the
one you speak into is the usual cause. Pressing stop while the browser is still
asking for the microphone ends at once, and a browser that has no microphone
says "No microphone was found". Capturing is for the person in the
console: assistants cannot call `/api/capture/create` (which applies the
suggested changes too), `/api/capture/transcribe` or the `scripts.add` action.

Third-party code loaded by the Whisper engine, from public CDNs and only
when it is first used: [Transformers.js](https://github.com/huggingface/transformers.js)
4.2.0 (Apache-2.0), and the ONNX conversions of OpenAI's Whisper
(`onnx-community/whisper-base`, `whisper-small` and `whisper-large-v3-turbo`,
pinned to exact revisions).
OpenAI released Whisper's code and weights under the MIT license; the
Hugging Face model cards for `openai/whisper-*` say Apache-2.0, and the ONNX
conversions declare no license of their own.

## The CLI

```bash
./console                                # serve
./console state                          # ports, QA, open cards — one call
./console scripts [where]                # the registry; filter by env or section
./console scripts rm <id>... | --group <name> [--env <tab>] [--yes]   # take scripts off the Run page; their files stay
./console run <script>                   # start one through the running console
./console build                          # recompile qa/cases.json + cases.csv
./console verify                         # completeness + traceability; exits 1
./console cases store-hub                # list cases, optionally one surface
./console record <case> <environment> <status> "evidence"
./console report [run]                   # a run as a table
./console history [case]                 # every verdict ever, per case
./console next [run]                     # where was I
./console tasks [column]                 # the board, as a list
./console task add "Fix the thing" --bug --prio P1 --case QA-WEB-015 --note "..."
./console task add "Checkout works offline" --kind story --accept "The cart survives a reload"
./console task add "Cache the cart" --story T-0002
./console task shot T-0001 capture.png
./console task move T-0001 doing         # then testing, then done
./console task edit T-0001 --owner sanad
./console task rm T-0001
```

`QA_RUN` selects the run for `record` and `report` (default `current`).
`record` posts to the running console so one code path writes the file, and
writes the file directly when nothing is listening — a long pass does not lose
its verdicts to a stopped server.

## For Claude

While the console is running on :7777, Claude can drive it directly instead of
waiting to be told what happened — no copying, no screenshots.

**As tools.** [`mcp_server.py`](src/caddie/mcp_server.py) exposes thirteen. Settings →
**Review connection** registers it in the project's `.mcp.json` (Claude Code) or
`.codex/config.toml` (Codex) as `python3 <checkout>/src/caddie mcp_server`, so a
new session finds them in its tool list without being told the console exists:

| Tool | What it does |
|---|---|
| `ops_state` | Running scripts, recent exit codes, which ports answer, every script that can be started, and the automatic ones with their next run |
| `ops_run` | Start a script, wait for it, return the full report. Services return straight away |
| `ops_report` | The paste-ready report for a run; defaults to the newest |
| `ops_stop` | Kill a run's process group |
| `ops_schedule` | Pause an automatic script, or resume one that needs no confirmation |
| `board_state` | What is being worked on. Read before starting anything |
| `card_add` | File the work **before** doing it |
| `card_move` | Move the card as the work moves — doing, testing, done |
| `card_shot` | Attach the before/after that proves a visible change |
| `qa_state` | What QA has proved; with a case id, that case's whole history |
| `card_note` | Append to a card without losing what it already said |
| `qa_record` | A verdict against a case, in an environment, after executing it |
| `qa_verify` | Every shipped entry point against the cases covering it |
| `logs_search` | A filtered window on a log source, never the log itself |

Thirteen is close to where it stops, and the line is drawn by frequency times
the cost of getting it wrong, not by coverage. Every tool costs context in
every session that loads the server — all ~30 console actions would be roughly
4,850 tokens charged to sessions that never touch the board, against ~2,150 for
these — so a wider surface would make agents worse rather than better. The
descriptions carry the workflow, not just the arguments, because a tool an
agent can reach but does not know when to use is a tool it uses wrongly.

Some things are left off deliberately. The CSV exports are for a spreadsheet,
`/api/scripts/stream` is for the live page, and `archive`, `restore`, `rm` and
`unshot` stay shell-only: a destructive board action should cost a considered
command rather than sit one token away in an agent's autocomplete.

**As curl:**

```bash
curl -s localhost:7777/api/state                       # everything: scripts, ports, QA, cards,
                                                       #   the last prod reading, git
curl -s localhost:7777/api/scripts/state               # scripts and live port checks only
curl -s localhost:7777/api/health/prod                 # is the configured prod up (cached 120s)
curl -s "localhost:7777/api/health/prod?force=1"       # ... check it now
curl -s localhost:7777/api/health/repo                 # branch, uncommitted count, last commit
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
curl -s -X POST localhost:7777/api/tasks/T-0001 -H 'Content-Type: application/json' \
     -d '{"archived":true}'                # done cards only; false restores one
curl -s -X POST localhost:7777/api/tasks/T-0001/delete
```

A verdict status outside `PASS`, `FAIL`, `BLOCKED`, `IDLE` is refused, and so is
a case id that is not in this repository; `IDLE` clears a verdict. A screenshot
arrives as base64 or a `data:` URL — the board has a `FileReader` and a
multipart parser is not worth writing for this. `POST /api/tasks/<id>` is a
patch: a field you do not send is a field left alone.

The Tasks tab searches ids, titles, notes, owners and linked case ids, filters
by owner/priority/archive state, and orders every column P0 through P3 before
unprioritised work. Linked case verdicts sit on the card; when every linked case
passes, the card offers a direct move to Done. Done cards can be archived and
restored without deleting their history or screenshots. Browser and CLI writes
share a file lock and replace one card's file atomically, so concurrent edits
do not overwrite each other.

### Where the cards are kept

One JSON file per card, `board/cards/T-0286.json`, and that layout is the
answer to the only question a second developer asks about this tool. The board
used to be a backlog file plus one per sprint, which is fine for one person and
hostile to two: two branches that both add a card append to the end of the same
array *and* both claim the same next id, and any two branches that touched the
board at all collided on the `updated` timestamp `meta.json` rewrote on every
write. Measured, on the same two-developer scenario:

| | old layout | one file per card |
|---|---|---|
| two people add a card | conflict in `backlog.json` **and** `meta.json`, both cards claiming `T-0002` | merges clean, both cards kept |
| two people move different cards | possible | two different files |
| two people edit the same card | conflict | conflict — correctly; that is a real disagreement |

`meta.json` holds the rounds and nothing else. The board's `updated` is derived
from its newest card, because a board-level timestamp rewritten on every write
is a line two branches collide on without disagreeing about anything.

A project that wants one shared board instead of one per branch can say so:

```json
"board": {"storage": "sqlite", "path": "var/board.db"}
```

`board_store.py` holds both, behind four operations — `lock`, `read`, `write`,
`version` — and the same test suite runs against each, so the rules about ids,
sprints and moves cannot drift between them. `files` is the default, and the
trade going the other way is worth stating plainly: a database is not in the
repository, so the board stops arriving in the same diff as the change that
closes a card, and stops branching with the work. That is the whole reason the
`Task: T-0286` trailer works, so a project that wants its board in git stays on `files`.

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
- Legacy QA and task data moved into the engine temporarily; both moved again
  in 2026-09 to `.console/qa/` and `.console/board/` when Caddie became a tool
  you point at a project.
