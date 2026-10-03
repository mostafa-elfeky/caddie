# Architecture updates
Read the project instructions and canonical documents before changing components or dependencies.

## Project documents
- [README.md](../../README.md)
- [PRODUCT.md](../../PRODUCT.md)

## Setup source inventory
This is a setup snapshot, not a service graph or proof of runtime behavior. Validate it against current code.
- Python: 40 source files; examples: `agent.py`, `folder_browser.py`, `hub.py`
- HTML: 7 source files; examples: `projects.html`, `settings.html`, `skills.html`
- JavaScript: 4 source files; examples: `folder-picker.js`, `project-routing.js`, `question-asker.js`
- CSS: 2 source files; examples: `folder-picker.css`, `diagram-viewer.css`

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
