# Verification and completion
Choose checks that demonstrate the behavior changed, including meaningful failure cases. Use the project's declared commands and current toolchain, not another project's assumptions.

## Project records
- `.console/scripts/scripts.json`: available checks and services.
- `.console/qa/lanes/`: authored QA scenarios, when present.
- `.console/qa/runs/`: recorded QA results.
- `.console/var/runs/`: command results and logs.
- `.console/board/`: task records.

## Evidence to keep
Run the affected local behavior end to end. Restart changed services when required by the project. Confirm project isolation, data preservation, errors and recovery when those are affected. Report actual test counts, failed checks and HTTP or UI observations, not unsupported claims. Distinguish unavailable prerequisites from product failures.
Update this reference when the verification workflow changes. Store concise command examples and results here; keep full logs in the run records. Do not commit, publish or deploy unless the user's instructions authorize it.


## Current Caddie checks
- Run `python3 -m unittest discover` from an isolated source copy with `CADDIE_PROJECT` and `CADDIE_PROJECTS_FILE` pointing to temporary fixtures. Local server tests require loopback access.
- Check edited JavaScript with `node --check`; extract inline scripts to a temporary file when needed.
- Verify affected behavior in the running browser on port 7777. Test destructive options against disposable projects and use Cancel when inspecting real-project confirmations.
- `test_project_references.py` covers index size, preserved instructions, topic selection, prompt limits, both AI transports and documentation links.
- Read local status via `/api/projects`; project-specific APIs stay below `/p/<checkout-id>/`. Never send a project mutation through another project's path.

## Team verification (2026-10-02)
`test_team.py` covers defaults, persistence, validation, stale revisions, identity checks, user-only edits, project isolation, audit events and no agent launch. Full suite: 518 tests, 2 skipped. Browser: saved Codex and a custom agent, reloaded to confirm persistence, restored Any agent, and confirmed Cancel discards draft edits.

## Home workflow and graph verification (2026-10-02)
Full suite: 521 tests run, 2 skipped, no failures; final focused Home/diagram/graph checks: 84 passed. `test_architecture_graph.py` checks real Caddie source references, edge endpoints, source-only fallback and empty projects. Browser checks confirmed role save/reload, restored Any agent, guarded dirty role switching and Cancel, component details and viewer zoom/Fit/Close, and Rafeeqy Simple/Full map. Responsive checks covered the existing narrow pane and 1280px desktop; viewport override was reset.

## Model and effort verification (2026-10-02)
528 tests run, 2 skipped, no failures. Added persistence, legacy-record/default migration, old-client preservation, model/client validation, invalid effort, custom ID, and public-only catalog checks. Browser saved Sol with High effort, reloaded to confirm, checked Opus/Max and Haiku default-only behavior, and restored default role preferences.

## Page performance review (2026-10-02)
Reviewed Home, Run, Skills, QA, Tasks, Docs, Logs and Settings for Caddie and Rafeeqy. 534 tests run, 2 skipped, no failures. New tests cover concurrent scan reuse, immediate edit/add/delete/root invalidation, immutable cached data, retry after failure, compact board counts, Home completing while architecture remains pending, and default Settings skipping the model probe.
Local measurements, before → repeated warm response: Caddie architecture 277 → 4 ms, Caddie skills 280 → 4 ms, Rafeeqy architecture 1388 → 282 ms, Rafeeqy skills 941 → 59 ms. Rafeeqy architecture response 318715 → 91577 bytes; Home task response 1783349 → 1006 bytes. All 54 tested page/API responses were HTTP 200; extra checks covered run history, QA data, docs read/search and local Docker log reads. Browser checks covered every page, Settings Not checked / Check model, Home order and graph readiness; zero browser errors were observed. Backend restored and health returned 200 UP. These are local endpoint measurements, not network-wide load-time guarantees; source changes still require a fresh scan.
Raw benchmark results are in `/tmp/caddie-perf-before.json`, `/tmp/caddie-perf-after-warm.json`, and `/tmp/caddie-perf-extra.json`.

## Team workflow validation (2026-10-02)
- `python3 -m unittest discover`: 558 tests, OK, 2 skipped. `test_team_workflow.py` covers role binding, missing/stale checkpoints, independent reviewer role, contract documentation, configuration flags, secrets redaction, reference sync, and a local fixture CLI stopped on model mismatch. No paid agent sessions were launched.
- Live browser: Home link opens Team sessions; task selection shows checkpoints; Qaid review shows saved high effort and inherited model; Cancel launches nothing; premature Sanad launch returns HTTP 400 and an actionable message. Browser error log empty.
- Backend restored with existing options; `/actuator/health` returned HTTP 200 UP. Public Caddie port remains 7777.

## Compact reference checks
2026-10-02: 585 regression tests, OK with 2 skipped. Live compact briefing omitted team, architecture and history; copied task prompt excluded source snapshots. Both Caddie and Rafeeqy indexes measured 601 characters / 70 words and linked an existing backend reference. Restored backend returned HTTP 200 UP.

## Team switches and parallel limit (2026-10-04)
- Focused run from an isolated copy with temporary `CADDIE_PROJECT` and `CADDIE_PROJECTS_FILE`: `python3 -m unittest test_team test_team_workflow test_home` ran 113 tests, OK. The full suite was not run for this entry.
- `test_team.py` (6 new tests; the former drift test now covers reading the team): defaults and legacy records read as enabled with limit 2; juniors and Katib switch off with their agent/model/effort kept and TEAM.md marks them off; the core-role rule (Qaid, one Sanad, one Raqeeb) and non-boolean on/off values are refused without changing the revision; the parallel limit is validated (whole numbers 1-10), saved, stale-revision checked and written to TEAM.md; an older page that omits both fields keeps the saved values; reading the team repairs drift and writes a missing section with authored text kept, reports `instruction_sync` only when a write was attempted, and reports a failed write (read-only file) without changing the saved revision.
- `test_team_workflow.py` (3 new tests): Katib off drops the documentation blocker and Katib launch, verification can pass and the task is ready, and switching Katib back on restores the blocker; a switched-off role is refused at review and at start while a switched-on role still resolves; the parallel limit refuses a launch at review, and a second approval at start after another session began, and allows one once runs finish (runs are simulated in `runner.RUNS`; no agent was launched).
- `test_home.py` (1 new test): Home has no "Update team instructions" button, has the 10-option "Agents at once" select, shows the instructions line only for a failed write, and `team.js` renders `role="switch"` and saves `max_parallel`. These are static source checks; the UI behaviour is recorded in ui.md.
- Follow-up fixes (2026-10-04): `test_team.py` adds concurrent reads (6 threads x 40 rounds keep authored text and one marker pair, no temp files left) and the marker test now asserts that a read reports `malformed_markers` and leaves the file byte-for-byte; `test_team_workflow.py` adds a start refused at the limit leaving no plan reservation, team launch row, managed workflow, consumed approval or run folder. Full suite: 607 tests, OK, 2 skipped (`test_agent...test_finished_cli_reaps_a_live_orphaned_child` depends on the container reaping orphans and failed in earlier runs here). Stress scripts outside the suite: 4 threads x 300 and 12 threads x 1000 concurrent team reads lost no authored text; 20 two-thread start races at limit 1 launched exactly one session with no leftovers.
- Second follow-up (2026-10-04): `test_team_workflow.py` adds a double start of one approved plan (the losing start no longer frees the winner's slot; a negative control with a shared slot key fails it) and a run whose process fails to start (finished with exit code 127, no longer counted, no reservation left). Full suite: 609 tests, OK, 2 skipped. Raqeeb's `t10r-dup.py` ended at 2 team runs for limit 2 in 6 of 6 runs (previously 3 in 5 of 6); `t10r-race.py` had 0 problems in 12 three-way trials at limit 1.
