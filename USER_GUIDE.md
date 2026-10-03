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

Open **Docs → architecture reference** (`.console/references/architecture.md`) for the source inventory and project setup information. The saved setup report at `.console/var/setup.json` contains the architecture scan, setup step records, and discovered command suggestions. Suggestions remain unrun and unconfigured until reviewed and explicitly configured or started. Review configured project commands on Run before starting them. Use Tasks to plan work and QA cases to record observed results.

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
python3 public_package.py build /path/to/caddie-dev.zip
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

Qaid records the brief on the selected card. Sanad records the implementation and whether a documented contract changed. If it did, Katib records the documentation update. Raqeeb then records independent pass/fail evidence from a separate launched session. Each agent uses the documented `console_workflow` checkpoint action and releases its claim before handoff. Team-managed cards cannot move to Done without required checkpoints, successful session exits, and verification of the current source snapshot. Editing the card's title/notes requires a new brief; rewriting the brief clears downstream checkpoints. Other existing cards remain unchanged until a team launch enrolls them.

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
