# Project updates
Read root AGENTS.md and CLAUDE.md when present. Their existing project-specific rules remain in force.

## Project documents
- [README.md](../../README.md)
- [PRODUCT.md](../../PRODUCT.md)

## Working rules
Find the real implementation and callers before changing code. Keep the requested scope, naming and conventions. Preserve unrelated work and project data. Project-specific tool records belong in `.console/`; other registered projects must remain isolated.
Use `.console/scripts/scripts.json` for declared commands and working directories. Discovery in `.console/var/setup.json` is a list of suggestions, not permission to install dependencies, execute commands or deploy. Review a command and its side effects before running it.
After each update, maintain the relevant reference with changed behavior, key file paths, decisions and remaining gaps. Keep these notes factual and concise; do not duplicate full logs or secret values.


## Current Caddie repository
- Standalone source: `/Users/mostafa/IdeaProjects/caddie`. TrynBuy is a managed project, not the engine's source repository.
- Python standard library backend and plain HTML/CSS/JavaScript frontend. Start the hub with `./console serve --no-open`.
- `./update-local [branch] [--open|--log [N]]` fetches and fast-forwards the branch, stops this checkout's hub and workers (their launched services stop too) and restarts the hub. Run → Caddie → Update and restart Caddie runs it with `--detach`, so the restart survives the worker. It never stashes, resets or kills a foreign process on the port. Every run, including a no-update or refused one, is appended to `.console/var/updates.log` as a block (time, branch, old -> new, result, one line per new commit, the commit now checked out, and whether Caddie came up; the detached restart adds its own `caddie:` line); `./update-local --log [N]` (N a whole number of runs, default 5) prints the last N blocks without fetching or restarting. Each block header ends with a run id (`#<id>`); the detached restart uses it to put its outcome line into the right block, and writers share a lock. If the log cannot be written the run only warns.
- Changes to imported Python modules require the affected process to restart. Preserve and restore any services owned by a project worker if it must restart.
- Preserve concurrent edits. Do not commit or push; leave changes for the user's review.

## Team updates
Keep team role IDs and levels stable; user-facing names, responsibilities and agent assignments are editable. Team data lives in each project's `.console/var/workspace.sqlite3`. Defaults apply to existing and newly added projects without overwriting saved edits. Assignments do not authorize or launch agents.

## Performance-sensitive contracts
`GET /api/tasks?view=home` is a compact Home view; ordinary `/api/tasks` still returns full cards. `project/settings` defaults to no model probe; explicit `check_model=1` and `project/model.status` retain live checking. Preserve actual scan invalidation on source edits; do not replace it with a stale time-only cache.

## Team launch and workflow contracts (2026-10-02)
- `team_workflow.py` resolves the six saved roles, binds launched sessions using a one-use private environment token, and records revisioned checkpoints. `console_app.launch` pins supported client/model/effort and invalidates reviewed plans when team settings, workflow revision, or source changes.
- `workspace/workflow` exposes task blockers and requested versus observed run configuration. `checkpoint.record` requires a bound session and task claim. Brief → implementation → required documentation → independent verification; reports are agent assertions. `tasks.update` gates Done for enrolled tasks.
- `project_references.sync_team` maintains `.console/TEAM.md` on setup and team save, preserving user text outside its marked section. The AI index and Docs link it.
- Home links to Settings → Team sessions. Existing cards remain unenrolled until a reviewed team launch starts. External chats receive instructions but cannot inherit host model changes. Runtime effort remains unverified; Claude initialization model mismatches stop the run.

## AI context budget
`.console/AI.md` is the 70-word routing index. `project_references.context` injects only this index (at most 1,200 characters with wrapper); it does not inject topic files or TEAM.md. Load linked references only for the current task. Setup adds a backend reference and migrates the prior generated index while preserving custom authored guidance.
