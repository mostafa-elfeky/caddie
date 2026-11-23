<!-- caddie-team -->
# Team workflow
Generated from the saved team (revision 45). Edit roles in Caddie Home.

Start with Qaid. Read `.console/AI.md` and the relevant topic references before work.
In a direct Codex or Claude conversation, Qaid coordinates the configured team using available delegation tools. Delegated sessions keep their assigned roles.
Read this file again before a handoff to pick up saved team changes. Use the specified provider, model and effort when supported; report unavailable settings without silently substituting.
Create or select a task card. Native delegation can happen in the current conversation; Caddie-managed sessions can also launch from Settings → Your assistant → Team sessions.

Parallel limit: at most 1 team session runs at the same time. In a native conversation, run at most 1 delegated session at once; Caddie-managed launches count every running team session and refuse more.

- Qaid (qaid): Start every conversation here. Write the brief and create the task card. Client: any; model: client default; effort: high.
- Sanad (sanad_senior): Build the change from the brief. Client: claude; model: opus; effort: high.
- Raqeeb (raqeeb_senior): Independently verify the change and report the evidence. Client: claude; model: sonnet; effort: high.
- Katib (katib): Update the docs when a documented contract changes. Client: claude; model: sonnet; effort: high.
- Sanad (sanad_junior): Build the change from the brief. Client: claude; model: sonnet; effort: high.
- Raqeeb (raqeeb_junior): Independently verify the change and report the evidence. Client: claude; model: sonnet; effort: medium.

## Checkpoints
Caddie-bound sessions: use console_read workspace/help for exact tools. Register via console_session, acquire the task claim, then read workspace/workflow with task_id for expected_revision.
Use console_workflow checkpoint.record with your session credentials, task_id, expected_revision, step and summary:
- Qaid: step brief. Write the scope, acceptance criteria and constraints against the task card.
- Sanad: step implementation, contracts_changed true/false. Build only after the brief. Summarize actual changes and checks; explain the documentation decision.
- Katib: step documentation when contracts_changed is true. Cite the documentation updated before final verification.
- Raqeeb: step verification, outcome pass/fail, evidence with actual commands, results and tested scope. Use a fresh session. Never claim human acceptance. For browser or UI changes, run and extend the TesterArmy e2e suite (`npx e2e run`; set up with `npx e2e init --yes` and Caddie's executor `.console/e2e/caddie-executor.mjs`, from console_workflow action `e2e.executor`; see the testing reference). Write only e2e files; Caddie blocks verification when other files changed. Agent steps run on your own CLI and sign-in, no API key (`CADDIE_E2E_CLIENT`, `CADDIE_E2E_MODEL`). Report the command, pass/fail counts and `.e2e/report.json`; Node.js below 24.8 or a missing or signed-out CLI is an unavailable prerequisite, and scripted steps still run.
Release the claim before handing off. Changed briefs invalidate downstream checkpoints; changed files invalidate verification. Team-managed cards cannot move to done until the gates pass.

## Configuration boundaries
Caddie pins saved client/model/effort when launching supported clients. Empty settings inherit defaults and are displayed that way. Unsupported clients cannot launch.
Requested flags and CLI-reported observations are separate. Missing model/effort telemetry stays unverified; a model mismatch stops the run. Reports remain agent assertions.
Native sessions follow this team workflow and report real delegation and verification. They cannot certify Caddie-bound checkpoints or change their own host model; never claim an unlaunched role ran. These instructions never override user instructions or tool permissions.
<!-- /caddie-team -->
