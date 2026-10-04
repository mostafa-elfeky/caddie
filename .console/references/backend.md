# Backend updates
Read the project's backend instructions and canonical API or data documentation.

- Trace the actual endpoint, caller, validation, persistence and response contract before editing.
- Follow the existing architecture, authentication, error handling and migration conventions.
- Add a new migration when required; preserve project data and unrelated work.
- Verify the changed behavior with focused checks, including relevant error paths. Restart changed local services when required.
- After a change, record affected endpoints, data contracts, migrations and observed checks here. Update the architecture reference if service relationships changed.

## Project documents
- [README.md](../../README.md)
- [PRODUCT.md](../../docs/PRODUCT.md)

## Maintained backend decisions
Record verified project-specific paths and contracts here.

## Run page suggestions API (2026-10-04)
Code (all in `src/caddie/`): `suggestions.py` (contracts), `bootstrap.py` (`inspect`, `curated`), `console_app.py` (`read` section `suggestions`/`inspect`, `mutate` actions), `mcp_server.py`. Nothing in a proposal is executed.
- `GET /api/v1/project/suggestions` (`console_app.read` project/`suggestions`, `suggestions.view`) returns `{digest, items, dismissed, registry_error, note}`. `items` are the detected recipes then the curated ones, each as the recipe fields plus `origin` (`project` or `curated`) and `why` (the recipe's `purpose`, else its `note`). `dismissed` holds the same shape plus `dismissed_at` (epoch seconds) for items whose id was dismissed. A recipe already registered is left out of both lists, whether the registry has the same `id` or the same trimmed `cmd` in the same `cwd` (`suggestions.registered`; `cwd` compared after `os.path.normpath`, empty meaning `.`). A `scripts.json` that cannot be read or parsed is reported as text in `registry_error` (empty otherwise) with HTTP 200, and every suggestion is still listed.
- `read` project/`inspect` returns the inspection plus `curated` and `digest`. `digest` is `sha256(json.dumps(recipes + curated, sort_keys=True))` (`suggestions.digest`), which equals the earlier recipes-only formula when `curated` is empty. A curated recipe whose id matches a detected recipe is dropped (`suggestions.proposal`). The digest is computed from project files only, so registering, dismissing or restoring does not change it; a file change does.
- `setup.import` `{project_id, checkout_id, digest, recipe_ids}` (`suggestions.import_recipes`): user only, the digest must equal the current proposal's, at most 30 ids, each in the proposal (detected or curated), the registry must not be a symlink or resolve outside the project. It skips a recipe already registered by id or by `cmd`+`cwd`, appends the rest to `.console/scripts/scripts.json` (`bootstrap.write_json`) and returns `{added: [ids], requires_execution_review: true}`. The proposal is inspected before the per-process lock (`REGISTRY_LOCK`); the lock covers reading and writing the registry, so two quick adds cannot drop each other and a slow inspection never holds it. The ids are checked after the digest and before the registry is read or written. Errors, unchanged: `Recipe import requires user review`, `Setup proposal changed; inspect and review it again`, `Unknown recipe selected` (also for a non-list or more than 30 ids), `Registry path leaves project`.
- `setup.dismiss` `{project_id, checkout_id, recipe_ids}` (`suggestions.dismiss`): user only; `recipe_ids` is a list of 1 to 30 id-shaped strings (duplicates collapse) and each must be in the current proposal (an already registered id still passes); no digest is needed. Returns `{dismissed: [ids]}`. Errors: `Dismissing a suggestion requires a user action`, `Choose between 1 and 30 suggestions` (also for a non-list, a non-string or a malformed id), `Unknown suggestion`.
- `setup.restore`, same arguments (`suggestions.restore`): user only; any valid-shaped id is accepted, not only ones in the proposal; returns `{restored: [ids]}` listing only the ids that were dismissed, the rest ignored. Errors: `Restoring a suggestion requires a user action`, `Choose between 1 and 30 suggestions`.
- Dismissals are `workspace.sqlite3` records of kind `suggestion_dismissal` in the project's own `<project data>/var/workspace.sqlite3` (`.console/var/` in a normal project), keyed by the recipe id, holding `{recipe_id, name, cmd, dismissed_at}` plus the standard record fields (`id`, `revision`, `updated_at`, `project_id`, `checkout_id`). Restore deletes the row. Another project never sees them (`tests/test_suggestions.py`).
- MCP `console_mutate` refuses `setup.dismiss` and `setup.restore` like `setup.import` (`This action requires the user in the console...`). All three also need the project and checkout ids, as every project mutation does.
- The Run page is the only caller (`src/caddie/web/scripts.html`; see the UI reference).

## Compact assistant context
`workspace/briefing?compact=1` returns the current task, identity and short AI reference. Its source snapshot is used by launch review and excluded from the prompt sent to the model. Full briefing remains available on demand. `project/prompt` and assistant launches request the compact form.
