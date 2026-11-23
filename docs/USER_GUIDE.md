# Your project console

Build in Codex or Claude Code, with Caddie alongside as a local project helper. Keep coding conversations and execution in your client; use Caddie for project context, team settings, tasks, architecture, QA, documentation, and local service controls. It runs on your computer and keeps project records with your project.

This guide accompanies the implementation in development. Check the release's supported-platform and feature verification notes before distributing it. The product name is Caddie; the license is MIT.

## Start with an existing project

Run `./console` in the installed Caddie directory and open the local address it
prints. The first page lists your projects. In **Add project**, enter a name and
select **Browse folders** to choose an existing folder, then **Use this folder**.
You can also type the full path. Select **Add project** when ready. Caddie creates
`.console/` inside that folder and preserves any existing project records.
Creation shows progress for folder validation, data folders, workspace identity,
QA indexing, architecture inspection, command discovery, documentation, and local
tools. Completed steps remain visible; a failed step shows its error so you can
correct the issue and retry. Discovered commands are suggestions, not executed jobs.
The Architecture section is available even when no services have been configured.

Select **Open** beside a project. Its services, tasks, QA, documentation, and
settings belong to that folder. Use the project picker beside its name to switch,
or **Add project** to open the project list and form at `/projects`. Other projects keep running. Every
project stays on `localhost:7777`; only its URL path changes.

To remove a project, select **Remove** on the projects page. By default, Caddie
keeps the project's `.console` folder so adding it again restores its records.
Select **Also delete this project's .console folder** to delete that data permanently.
The confirmation shows the exact folder. Either option stops the project's console
and services it started; project source files stay in place.

You can also open one project directly:

```sh
./console --project "/path/to/your app"
```

Open `/` at the local address printed by the console. The initializer preserves existing configuration and records. If configuration is invalid, correct the named file and try again; deleting your project is not a recovery step.

Home shows the architecture graph; its explanation lives in Docs → architecture reference. Select a source-map node to open its source details. A source map describes code components and their relationships; it does not report service health. A declared service map shows the configured services with their observed runtime state.

Open **Docs → architecture reference** (`.console/references/architecture.md`) for the source inventory and project setup information. The saved setup report at `.console/var/setup.json` contains the architecture scan, setup step records, and discovered command suggestions. Suggestions remain unrun and unconfigured until reviewed and explicitly configured or started. Review configured project commands on Run before starting them. If the project has a TesterArmy `e2e.config.ts` (or `.mts`) at the root or one folder down, Run suggests **E2E tests** (`npx e2e run`); adding it does not run it, and its side effects note says it writes `.e2e/`, downloads a Playwright browser on the first run, may fetch `e2e` through npx, and, when its agent steps use Caddie's executor, asks the `claude` or `codex` CLI on your existing sign-in (no API key; a config that names an API model uses that provider's key from the environment instead). Use Tasks to plan work and QA cases to record observed results.

The console's own Python process must start before a browser page can help diagnose your app. If Python is missing, use the installation instructions for your operating system. Native Windows compatibility has not yet been qualified; do not assume the Unix launcher works in PowerShell.

## Choose technology for the app you need

Describe the behaviors that matter: whether people edit shared data at the same time, whether work must continue offline, whether updates should appear instantly, what background work runs, and where the app will be hosted. “I don't know” is a valid answer; an unknown should remain visible in the recommendation.

An architecture recommendation should explain why a choice fits those requirements, what its limits are, and what evidence supports it. A popular framework is not automatically the right framework. A simpler database is not automatically the wrong database. Keep an existing choice when it meets the requirements.

Selecting an architecture records a decision. It does not prove the app can handle an estimated workload, and it does not migrate existing data. Run the proposed validation checks and review any migration separately.

## Choose relevant skills

Skills provide reusable instructions and reference material to a coding assistant. Start with recommendations for your selected stack and current task. For example, a mobile lifecycle review and a web layout review may need different guidance.

Read the source, version, purpose, compatibility, and installation scope before installing. Installation does not mean an assistant has loaded or followed the skill. Availability and reported usage are separate states. Your project rules and explicit instructions still apply.

Disable a skill if it conflicts with your workflow. Updates should show changed instructions and dependencies. User-edited files should be preserved rather than silently overwritten.

## Work with Claude Code or Codex

Start a coding conversation in your project folder in Codex or Claude Code. Caddie maintains a short routing index in `.console/AI.md`, discovered through the project's `AGENTS.md` or `CLAUDE.md`. Saved team settings are available in `.console/TEAM.md` for native delegation when the client supports it. Keep the work in that conversation and use Caddie alongside it to review tasks, architecture, QA evidence, and docs.

Open **Connect an assistant**, select the client, and review the configuration destination before connecting. The console writes only its own project entry in `.codex/config.toml` or `.mcp.json`. Reload the client, then ask it to call `console_read` with `domain: "project"` and `section: "identity"`. For a task briefing, use `domain: "workspace"`, `section: "briefing"`, and `args: {"task_id": "T-0001"}`, replacing the task ID with yours.

For coordination, the assistant registers with `console_session` and uses `console_workflow` for claims, progress, and evidence. These tools update local records; execution and user approval remain separate. Exact examples are available through `console_read` with `domain: "workspace"` and `section: "help"`.

Client installation and working model access are separate prerequisites. If a client reports an unsupported or unavailable model, resolve that client's version or account/model configuration and retry. A successful `--version` command does not establish model access.

MCP is the connection that lets an active assistant read the project briefing and use console actions. It does not automatically launch or resume every assistant. The connection test should confirm the client, project, and available tools.

Give a task a clear expected outcome. The assistant can claim it, report progress, run relevant checks, attach evidence, and release the claim.

If the assistant disconnects, inspect its last activity before assigning the task again. A request to stop an external assistant is not confirmation that it has stopped. The console must distinguish that request from stopping a process it owns.

## Run scripts on a schedule

A script on the Run page is either **Manual** (it runs when you press Run) or **Automatic** (it also runs on a schedule). Use the filter above the list to see one kind or the other; automatic scripts have a clock beside their name. Select one to see its schedule in words, when it runs next, and what its recent times did: ran (with a link to that run's log), skipped because it was still running, or missed because the console was not running then. Missed times are never run late.

- **Schedule** on a manual script makes it automatic. Type the times on one line, for example `13:00, 21:00 Africa/Cairo`, `09:00 weekdays` or `every 30m`. It starts paused.
- **Resume** switches the schedule on; **Pause** switches it off. A script that asks before it runs (Production, or marked to confirm) asks once when you resume it, because from then on it runs on its schedule without asking.
- **Edit** changes the times; `manual` makes it an ordinary script again. **Run now** always works.
- The schedule runs only while this project's console is running.

Your assistant can pause a scheduled script but cannot switch one back on if it asks before running, and cannot change a schedule.

### Remove a script or a group

Select a script and choose **Remove**, or choose the bin beside a group's name to remove every script in that group in the tab you are looking at. Caddie shows which scripts will go and asks first; if one runs on a schedule, it says that schedule stops too. Stop a running script before you remove it. Removing takes the script off the Run page only: the files it runs are not deleted, and the rest of `scripts.json` is left as it was. Your assistant cannot remove scripts. From a terminal, `./console --project "/path/to/your app" scripts rm <id>` (or `scripts rm --group <name>`) does the same after asking.

## Capture by voice or typing

Click the round button in the bottom-right corner of any project page, or press **Space** (or **Ctrl+Shift+Space**, Control on a Mac too). A small panel opens and starts listening. Press **Space** again to stop; press it twice quickly (within 0.4 seconds) to throw away the text and start over. Say or type what you have in mind, for example a bug you just saw, the story behind it and a scenario to test it. Your words appear as you speak, and listening stops after a pause or at two minutes. Check the words, fix them if you like, and press **Next**; nothing goes to your assistant before that (see *Hands-free* below if you want Next pressed for you). **Esc** cancels listening and brings back the text that was there before. Closing the panel drops anything still being transcribed or sorted.

Your assistant sorts what you said into up to five items: tasks, bugs, stories, notes, QA test scenarios or Run-page scripts. Each item shows a checkbox, its type and its title; the other fields are under **Details**, and a script's command stays in view. The items are written in the language you spoke. Change what you need, untick what you do not want, and choose **Create**. Nothing is written before that. A captured script is added to the Run page only; read its command before you run it there. If the assistant is unavailable, what you said is offered as a note.

**Note button.** **Note**, next to **Next**, saves your text straight as a note without asking the assistant. If a card is open, the note is linked to it and the card's *Linked notes* list updates.

**Changes to things that already exist.** Along with new items, your assistant may suggest changes: move a card to another column, update a card (title, priority, owner, add text to its notes, link or unlink a story), link a note to cards, open a page, card or note, or open a script on the Run page. Each change shows what it was and what it will be, for example *Column: To do → Done*, and the button reads **Do it**. Nothing is ever deleted and nothing is ever run; opening a script only selects it on the Run page. Caddie checks each suggestion when it shows the preview and again when you press **Do it**; one it cannot make, such as a card that does not exist, is listed as dropped with the reason. Pages, cards, notes and scripts to open happen last. The assistant is given a bounded list of your cards, notes and scripts (up to 150, 60 and 60) so it can name them, and treats it as data.

**Hands-free.** To finish without touching the mouse:

1. Press **Space**. The panel opens and listens.
2. Speak. For example: "Move T-0012 to done and set its priority to high, done."
3. Say "done", or just stop talking.

After about five seconds without new words, or two seconds after an end word such as "done", Caddie presses **Next** for you. A thin bar fills on the button and the status line says "Sending in 1s" for the last second and a half; talking again, **Space** or **Esc** cancels it and you keep listening. The end word is removed from your text. You still review the preview and press **Create** or **Do it**, because the automatic step only sorts what you said and never creates or changes anything.

Ending with "save as a note", "as a note" or "save note" (or the Arabic words malahza and kamalahza) saves a note directly, like the **Note** button. The default end words are done, next, send, over and the Arabic khalas, tamam and yalla. Only your last word counts, and case, accents and Arabic letter variants are ignored. An automatic run never stops to ask about a model download: it skips polishing and keeps the live words.

**Space** keeps its normal job in a field, on a button or link, and while another dialog is open. Inside the voice panel it always belongs to voice, except in the text box while you can type there; **Enter** still presses the panel's buttons. In **Settings, Voice** you can turn **Space starts voice** off, set **Finish automatically** (Off, 3, 5 or 8 seconds; 5 is the default) and edit the **End words**.

Limits: steady noise at the microphone can keep cancelling the countdown, so in a noisy room press **Next** yourself or set **Finish automatically** to Off. Adding text to a card's notes can lose an edit made to the same card at the same moment.

By default the words appear while you speak (the **Live** engine). Chrome and Edge give live words, and Safari may. In other browsers, or if live words stay silent or fail, Caddie switches to Whisper in your browser using the same recording, and your words appear after you stop. Where the browser can recognise your language on your computer it does, so the audio stays here; otherwise the browser's own speech service hears it (Google's, in Chrome), and Caddie tells you once. Whisper keeps the audio on your computer; its first use downloads the speech model once (about 150 MB for Fast, 330 MB for Accurate, more where the browser uses the GPU).

**Polish after speaking** is on by default. Live words appear while you speak, and when you stop, Whisper in your browser hears the same recording again and replaces that recording's live words with its more accurate text. The recording stays in memory and is never stored, and a small muted line under the text says which engine wrote it. The default model is Whisper large-v3-turbo, which needs WebGPU and is about 1.6 GB. Without WebGPU, Whisper small polishes instead (586 MB with WebGPU, 325 MB without); the Fast model is 206 MB or 147 MB. The first time you polish with a model your browser does not have yet, Caddie shows its size and asks you to **Download** or **Skip**; nothing downloads when a page loads, and the download happens once, because the browser keeps the model. **Skip** and **Esc** keep the live words, and if polishing fails or the polished text loses too much of what you said, the live words are kept and one line says so. Turbo stays in your GPU's memory while the page is open, and skipping does not stop a Whisper run that has already started (its result is ignored).

Tip for Arabic and English speakers: Whisper never translates, and it writes one language at a time, so a sentence that mixes both can lose a phrase. Caddie passes your live words to Whisper as a hint, which keeps both languages, and it keeps the live words if Whisper still drops part of what you said. Live words follow the **Spoken language** in Settings, Voice, so set it to the language you speak most (for example `ar-EG`).

In **Settings, Voice** you can also choose the engine (Live, Whisper in browser, a speech endpoint, or typing only), set the spoken language for live words (for example `en-US` or `ar-EG`; blank uses your browser's language), turn **Polish after speaking** on or off, choose the **Polish model** (Turbo, Accurate or Fast) and the **Whisper engine model** (for the Whisper in browser engine), and test a recording. When you set a spoken language, Whisper uses it too; otherwise it detects the language. A speech endpoint is any OpenAI-compatible transcription service; its key is read only from the `CADDIE_STT_API_KEY` environment variable when Caddie starts, and the console asks once before it sends audio to a new endpoint.

The microphone needs `https://` or `localhost`. If the browser blocks it, the panel tells you why and you can type instead. If there is no microphone at all, the panel says "No microphone was found", and pressing stop while the browser is still asking for permission ends at once. "Nothing was heard" means the microphone stayed quiet; check that the browser is using the input you speak into.

## Review what was proved

- **Service responding:** a process answered a connection or readiness check.
- **Check passed:** a named check succeeded against a recorded version and environment.
- **AI reports success:** the assistant made a claim; inspect the supporting evidence.
- **You accepted the work:** your review decision was recorded.
- **Stale evidence:** relevant code or configuration changed after the check.

Open the preview and try the behavior described in the task. If it is still broken, record what you did, expected, and observed. A screenshot may help explain a visual or interaction problem; a screenshot alone does not prove database or API behavior.

## Recover from a problem

Read the failure explanation and its supporting output. When the cause is uncertain, the console should say so. Copy a focused AI request containing the expected behavior, observed failure, and run reference. Review the text for private information before sharing it outside your coding environment.

If a tool call times out, find the existing run before retrying. The run may still be working. A lost browser connection does not mean a process failed, and a retry should not create a duplicate operation.

## Local preview and publishing

A local preview is visible on your computer. Publishing changes an external deployment. A publishing adapter must name its destination, artifact/version, check results, and the action being approved. A provider that is not configured must not display a successful deployment.

Rollback depends on the hosting and data architecture. Restoring an earlier application build does not necessarily restore database changes or external side effects.

## Project data and privacy

The existing console keeps configuration, scripts, task cards, and QA definitions under `.console/`. Generated logs and private runtime state live under `.console/var/`, which the initializer excludes from version control. Keep credentials out of task notes, skill files, and versioned configuration.

Before publishing a project or sharing a support report, inspect the files being included. Before a release update that migrates stored formats, keep the offered backup and check that your task and QA records remain available.

The console's action permissions apply to actions executed through the console. A coding assistant's separate terminal, filesystem, or network access remains governed by that client's own permissions.

## Build a development distribution

From the console source directory, create a new archive path:

```sh
./console package /path/to/caddie-dev.zip
```

The development archive includes a file manifest and the MIT license. Extract it into its own directory and follow the startup steps above. Keep project data separate from the installed tool. Do not publish the original repository or copy its project records into a demonstration package.

The name and distribution channel remain provisional. The current development build has local fixture coverage; clean-machine platform qualification and observed beginner trials remain release work.

## Project references for AI

Each project receives a short `.console/AI.md` index linking to architecture,
UI and skills, development, and testing references under `.console/references/`.
Caddie includes only the small AI.md routing index in assistant prompts, including
architecture reviews and failure explanations. Topic excerpts are not automatically
inserted; the assistant reads relevant references when needed. The Docs page also
lists these files.

Small pointer sections in AGENTS.md and CLAUDE.md make the same index discoverable
in coding sessions outside Caddie. Existing instructions and edited references
are preserved. After project changes, update the relevant detailed reference with
verified decisions, paths and checks; keep AI.md short. External tools must support
and read their instruction files for automatic discovery to work.


## Optional team launches through Caddie

For sessions launched and tracked by Caddie, open Settings → Your assistant → Team sessions. This is optional; normal coding work starts in Codex or Claude Code as described above. Create or select a task card, choose Qaid, and review the launch. The saved role chooses the client, model and effort. Any client uses the selected project assistant; blank model/effort inherit client defaults, explicitly shown in the review. Codex and Claude are supported; Other must be reconfigured before launching. Each role starts a fresh session.

Qaid records the brief on the selected card. Sanad records the implementation and whether a documented contract changed. If it did, Katib records the documentation update. Raqeeb then records independent pass/fail evidence from a separate launched session. For browser or UI changes, Raqeeb's guidance is to run the project's [TesterArmy e2e](https://e2e.tester.army/docs/llms.txt) suite (`npx e2e run`), adding or updating its tests, and to report the command, pass/fail counts and `.e2e/report.json`. A project without `e2e.config.ts` is told to set it up with `npx e2e init` (engine Web, model None) and then wire Caddie's executor: `import { caddieExecutor } from './.console/e2e/caddie-executor.mjs'`, `agents: { default: { executor: caddieExecutor() } }` and `timeout: 300_000`. Agent steps (`agent.act`, `agent.assert`) then run on Raqeeb's own CLI (`claude` or `codex`) and the existing sign-in, with no API key. The CLI only decides from a text listing of the page, read-only and without tools; every click and keystroke still goes through e2e's own actions. `agent.waitFor` and `agent.extract` also need `npm install -D ai` (still no key). A Caddie team launch sets `CADDIE_E2E_CLIENT` and `CADDIE_E2E_MODEL` from the saved Raqeeb (the launch review lists them as `e2e_env`); in a native session Raqeeb sets them itself (client defaults to `claude`; on some machines `claude -p` rejects its default model, so set `CADDIE_E2E_MODEL`). `CADDIE_E2E_CALL_TIMEOUT_MS` (default 90 seconds) limits each CLI call. An API model such as `anthropic('claude-sonnet-5-5')` with `ANTHROPIC_API_KEY` in the environment remains an optional alternative; a key is never written to a file. A missing or signed-out CLI blocks the step as `MODEL_UNAVAILABLE`, and a Node.js older than 24.8 (22.22.3 on Node.js 22) is also reported as an unavailable prerequisite, not a product failure; scripted steps still run. Caddie keeps the executor at `.console/e2e/caddie-executor.mjs`: it creates the file when missing and refreshes an unedited older copy on setup, team saves and team reads, but leaves a copy you edited alone and reports it as `edited` (delete it to get the current one back). New projects get this guidance in their generated testing reference; existing projects get it in `.console/TEAM.md` on the next team save or resync, and their authored `testing.md` is never edited. The executor has been run live against a Caddie page with both `claude` and `codex` on their sign-ins, with no API key. Each agent uses the documented `console_workflow` checkpoint action and releases its claim before handoff. Team-managed cards cannot move to Done without required checkpoints, successful session exits, and verification of the current source snapshot. Editing the card's title/notes requires a new brief; rewriting the brief clears downstream checkpoints. Other existing cards remain unchanged until a team launch enrolls them.

Refresh workflow status in Team sessions to see blockers and each run's requested and CLI-reported configuration. Run details also show configuration observations. Missing telemetry is unverified, not success: Claude's initialization can report a model, while these adapters do not attest runtime effort. A reported model mismatch stops the run and blocks completion. Checkpoint evidence remains an agent report, not proof of correctness or human acceptance.

`.console/TEAM.md` is generated from saved roles and linked from the short `.console/AI.md` index used by AGENTS.md/CLAUDE.md. Team saves refresh it while preserving authored text outside the generated section. External chats receive guidance; Caddie cannot change their host model or stop direct filesystem edits. Launch through Caddie for role binding and checkpoint enforcement. These checks coordinate cooperative local agents; they are not a security boundary against a process with write access to the repository or Caddie's SQLite database.

Adapter references: [Codex model and reasoning configuration](https://learn.chatgpt.com/docs/config-file/config-reference) and [Claude CLI options](https://code.claude.com/docs/en/cli-reference).


## Small AI reference

Every Caddie assistant prompt includes only `.console/AI.md`, a short routing index (under 1,200 characters including its wrapper). It points to architecture, UI, backend, development, testing and team references. Topic contents and the full team roster are not automatically inserted. Read only the files relevant to the task. Root AGENTS.md and CLAUDE.md point external sessions to the same index.

Team launches and Copy task prompt start with the current task and this index. Detailed task history, architecture and workflow records remain available through `console_read` when needed. Source snapshots stay server-side for launch review. Existing launch and completion gates are unchanged.


## Automatic startup instructions

Adding or opening a project generates or updates a short Caddie-managed block in root `AGENTS.md` (Codex) and `CLAUDE.md` (Claude Code). Team saves maintain the same block. Caddie preserves authored content outside its markers and reports symlinks or malformed markers without overwriting them.

The block makes direct user conversations start as Qaid; explicitly delegated sessions retain their assigned role. It points to the small `.console/AI.md` index, then `.console/TEAM.md` when implementation needs delegation. The team reference contains current provider/model/effort choices. Native delegation happens in the host conversation when supported; unavailable settings must be reported, never silently substituted. Caddie's launch-bound checkpoints remain available for sessions launched through Caddie.

Startup discovery depends on the session's project directory. Start a new session in the intended project to load the updated instructions. Existing sessions may retain previously loaded rules. These files guide the agent; they do not grant unavailable tools or change the current session's model.

Sources: [Codex instruction discovery](https://learn.chatgpt.com/docs/agent-configuration/agents-md), [Claude project instructions](https://code.claude.com/docs/en/memory).
