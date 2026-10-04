# Architecture updates
Read the project instructions and canonical documents before changing components or dependencies.

## Project documents
- [README.md](../../README.md)
- [PRODUCT.md](../../docs/PRODUCT.md)

## Setup source inventory
This is a setup snapshot, not a service graph or proof of runtime behavior. Validate it against current code.
- Python: 48 source files; examples: `src/caddie/__init__.py`, `src/caddie/__main__.py`, `src/caddie/advisor.py`
- HTML: 7 source files; examples: `src/caddie/web/docs.html`, `src/caddie/web/home.html`, `src/caddie/web/logs.html`
- JavaScript: 6 source files; examples: `src/caddie/web/confirm-dialog.js`, `src/caddie/web/diagram-viewer.js`, `src/caddie/web/folder-picker.js`
- CSS: 4 source files; examples: `src/caddie/web/confirm-dialog.css`, `src/caddie/web/diagram-viewer.css`, `src/caddie/web/folder-picker.css`
(Re-measured 2026-10-04 after T-0015 with `advisor.inspect_stack`; tests in `tests/` are not counted.)

## Where Caddie keeps the evidence
- `.console/config.json`: project settings and any explicitly declared service topology.
- `.console/scripts/scripts.json`: configured commands and their working directories.
- `.console/var/setup.json`: architecture scan, discovered commands and setup results.
- The Architecture section: current inspection and any separately requested AI review.

## Project setup and discovered commands
Open this reference from Docs for the setup source inventory above. `.console/var/setup.json` keeps the saved architecture scan, setup step records (`id`, `state`, and `detail`), discovered command suggestions, and the number of configured commands at setup time. These are setup records; inspect current code and configuration before relying on them. Suggested commands remain unrun and unconfigured until reviewed and explicitly configured or started. Configured commands and working directories live in `.console/scripts/scripts.json`; review them on Run before starting them.

## Before and after an architecture change
Trace real entry points, callers, storage boundaries and external services. Describe the change, affected contracts, migration needs and tradeoffs. Use only evidence from this project; do not assume another project's framework or service layout. Do not invent connections that have not been verified.
After implementation, record the resulting components, data flow, affected paths and verification here. Update declared topology only when the actual relationships are known. Preserve project records and obtain any required deployment authorization.

## Maintained project decisions
Record confirmed decisions here as the project changes.


## Current Caddie architecture
Module names below are in the `caddie` package, `src/caddie/`; browser files are in `src/caddie/web/`. See "Repository layout" below.
- `hub.py` owns the single public localhost port, 7777. Project pages and APIs use `/p/<checkout-id>/` routes.
- `project_registry.py` stores the shared name/path registry and starts project workers. `project_transport.py` connects them over private Unix sockets.
- Each `serve.py` worker binds its project through `CADDIE_PROJECT`. Project records, configuration and runtime data live under that project's `.console/`.
- `project_setup.py` initializes workspace/QA records, inspects code, discovers commands, prepares AI references and indexes documents. `project_creation.py` reports real setup progress.
- `agent.py` handles streaming and structured AI calls; `project_references.py` appends the small index and relevant topic excerpts. The separate failure-explanation adapter in `integrations.py` uses the same references.
- Removal unregisters the selected project and stops its verified worker. `.console` deletion is optional; source files stay in place.

## Team configuration
`team.py` owns six stable role IDs. `GET /api/v1/project/team` returns defaults at revision 0 or the saved team; `POST /api/v1/project/team.save` requires browser authorization, matching project/checkout identity, expected_revision and all six roles. Changes use the workspace SQLite record `team/project` and its audit log. Stale revisions are rejected. `workspace.read('briefing')` includes the saved team for AI task context. These are role assignments, not process orchestration.

## Architecture graph fallback
The source map describes code components and their relationships, not service health. Select a source-map node on Home to open its source-file details. A declared service map shows configured services and their observed runtime state.

`advisor.get_state()` includes `graph` from `architecture_graph.build(root, source_groups)`. Caddie’s engine-root map documents Browser UI → hub → isolated worker → workflows, with registry lookup, AI clients and project data. A different project gets only observed source-group containment. Empty projects return no graph. `home.html` prefers existing declared service topology and otherwise uses this source graph; graph provenance must not be displayed as live service health.

## Role model preferences
Team records now include optional `model` and `effort` strings (empty means client/model default). `team_models.py` reads only public model picker fields from the local Codex model cache, excludes hidden entries, and provides fallback suggestions plus Claude aliases. The browser team response includes `model_options`; AI briefings include only role preferences, not the catalog. Known model/client and effort mismatches are rejected; legacy saves omit new fields without erasing existing preferences. These fields describe team preferences and do not launch or reconfigure an existing session. Claude aliases/effort reference: https://code.claude.com/docs/en/model-config ; local CLI `--help` was also checked.

## Page performance
`inspection_cache.py` shares immutable copies of bounded static scans across Architecture and Skills. The key includes project root, source/manifest metadata and Git enumeration metadata; edits, new/deleted files and project switches invalidate immediately. Concurrent reads share a scan. Runtime `.console` writes do not invalidate source inspection. Architecture browser responses omit the server-only analysis snapshot while keeping result/freshness metadata. `tasks.overview()` supplies Home with full board counts and only five in-progress card titles; the full board API is unchanged.

## Repository layout and launch (T-0015, 2026-10-04)
- PyPA src layout. Root: `README.md`, `LICENSE`, `AGENTS.md`, `CLAUDE.md`, `Dockerfile`, `.gitignore`, `.dockerignore`, `pyproject.toml`, the launchers `console` and `update-local`, plus `.console/` (this repository's own project data, still found by `CADDIE_PROJECT`/walk-up) and `.git`. Code: `src/caddie/*.py` (one flat package, relative imports), `src/caddie/web/` (all `*.html`, `*.css`, `*.js` served to the browser), `src/caddie/bundled_skills/`. Tests: `tests/test_*.py`. Docs: `docs/PRODUCT.md`, `docs/USER_GUIDE.md`.
- `caddie/__init__.py` holds the location constants: `PACKAGE_DIR`, `WEB_DIR` (pages/assets; serve.py, hub.py, project_routes.py read from it), `CHECKOUT` (the source checkout, recognised by `src/caddie` with `pyproject.toml` two levels up; `None` for an installed copy), `HOME` (`CHECKOUT` or the package folder: worker/setup working directory, folder-picker "Caddie" shortcut, the legacy no-`.console` data fallback in project.py/migrate.py/export_review.py, and advisor's embedded-engine exclusion). `command(program, *args)` builds `[sys.executable, <PACKAGE_DIR>, program, *args]`; `launched(cmdline, program)` recognises this Caddie's process, including the pre-src `<checkout>/<program>.py` form.
- Launch: `python3 <checkout>/src/caddie <program> [args]` runs `src/caddie/__main__.py` (the one launcher shim: it replaces the package folder on `sys.path` with `src/`, then `runpy.run_module('caddie.<program>', run_name='__main__')`). `PROGRAMS`: hub, serve, mcp_server, project_registry, project_setup, bootstrap, cli_client, record, task, public_package, export_review, migrate, health. Also `python3 -m caddie <program>` and, after `pip install -e .`, `caddie <program>`. No module modifies `sys.path`; `./console`'s inline `-c` blocks insert `$HERE/src`.
- Spawned command lines (they carry the absolute package path, which is the process identity): hub `python3 <checkout>/src/caddie hub [--port N --no-open]` (from `./console serve` or `project_registry.ensure_hub`); worker `python3 <checkout>/src/caddie serve --port N --socket <sock> --no-open` (cwd = checkout); setup `python3 <checkout>/src/caddie project_setup <root>`; MCP adapter registration and dock/team launches `{"command": <python>, "args": ["<checkout>/src/caddie", "mcp_server"]}`. `project_registry._stop_project` verifies a worker with `caddie.launched(cmd, 'serve')` plus `--socket <expected>`. `./update-local` stops `"$HERE/src/caddie hub|serve "` and the old `"$HERE/hub.py|serve.py "` processes. Dockerfile: `CMD ["python3", "src/caddie", "serve", "--no-open"]` in `/caddie`.
- Engine detection: `bootstrap.is_caddie_engine(root)` is `root == CHECKOUT` with an executable `update-local`; `architecture_graph.build` draws the Caddie map when `root == CHECKOUT` and names checkout-relative files (`src/caddie/hub.py`, `src/caddie/web/home.html`, ...).
- MCP after the move: a registration Caddie wrote before the update names `<checkout>/mcp_server.py`. `console_app.connection_stale(record)` is true when the saved owned entry lacks the current adapter args (an entry naming `<checkout>/mcp_server.py`, or another checkout's `src/caddie`); the Settings response carries `connection_stale`, and the Assistant section then reads "Project connection needs reconnecting" with a notice. Review connection → Connect replaces Caddie's own entry in place (`install_connection` removes the stale owned entry first, refusing if it was edited); hand-written registrations are not detected.
- Docker (known gap, not caused by T-0015): `.dockerignore` is `*`, so the build context is empty and the Dockerfile's `COPY . /caddie` copies nothing; the image does not contain Caddie. Only the Dockerfile CMD was updated to the new launch form; `docker build` has not been run here.
- `public_package.build` needs a checkout and mirrors it under `caddie/`: `console`, `LICENSE`, `pyproject.toml`, `docs/USER_GUIDE.md`, every `src/caddie/*.py`, every `src/caddie/web/*.{html,css,js}`, `src/caddie/bundled_skills/*/SKILL.md`, `tests/test_*.py`, `MANIFEST.json` (no `README.md` or `update-local`, although `pyproject.toml` names `README.md` as its readme: building from the extracted archive only warns, observed with `pip install -e .`). Before T-0015 its fixed module list left out `agent.py`, `icons.py`, `suggestions.py` and `export_review.py`, so the extracted archive could not start a worker; it now takes every package module.
