# Your project console

The console helps you choose technology for your app, run your project, work with a coding assistant, and review what changed. It runs on your computer and keeps project records with your project.

This guide accompanies the implementation in development. Check the release's supported-platform and feature verification notes before distributing it. The working product name is BuildCompass; the license is MIT.

## Start with an existing project

Use a terminal in the installed console directory. Replace the example path with the folder that contains your app:

```sh
python3 bootstrap.py "/path/to/your app"
COCKPIT_PROJECT="/path/to/your app" python3 serve.py --no-open
```

Open `/studio` at the local address printed by the console. The initializer preserves existing configuration and records. If configuration is invalid, correct the named file and try again; deleting your project is not a recovery step.

In **Overview**, choose **Inspect project setup**. Review the commands declared by your project and add only the actions you understand. Importing adds actions to the console; starting an action is a separate step. Create a task in **Work & review**, describe how you will know it works, and select that task when running its checks.

Use **Open app** for a running preview, **Start a service** to choose a startup action, and **Choose and run a check** to check your changes. Older runs and technical details expand when needed; expanded sections stay open during refresh. **More** contains recovery, publishing, and the advanced console pages. **Project location** reveals the folder this workspace controls.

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

Open **Connect an assistant**, select the client, and review the configuration destination before connecting. The console writes only its own project entry in `.codex/config.toml` or `.mcp.json`. Reload the client, then ask it to call `console_read` with `domain: "project"` and `section: "identity"`. For a task briefing, use `domain: "workspace"`, `section: "briefing"`, and `args: {"task_id": "T-0001"}`, replacing the task ID with yours.

For coordination, the assistant registers with `console_session` and uses `console_workflow` for claims, progress, questions, evidence, and handoffs. These tools update local records; execution and user approval remain separate. Exact examples are available through `console_read` with `domain: "workspace"` and `section: "help"`.

Client installation and working model access are separate prerequisites. If a client reports an unsupported or unavailable model, resolve that client's version or account/model configuration and retry. A successful `--version` command does not establish model access.

MCP is the connection that lets an active assistant read the project briefing and use console actions. It does not automatically launch or resume every assistant. The connection test should confirm the client, project, and available tools.

Give a task a clear expected outcome. The assistant can claim it, report progress, ask questions, run relevant checks, and leave a handoff. Questions and their answers remain attached to the task instead of getting lost across sessions.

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
python3 public_package.py build /path/to/buildcompass-dev.zip
```

The development archive includes a file manifest and the MIT license. Extract it into its own directory and follow the startup steps above. Keep project data separate from the installed tool. Do not publish the original repository or copy its project records into a demonstration package.

The name and distribution channel remain provisional. The current development build has local fixture coverage; clean-machine platform qualification and observed beginner trials remain release work.
