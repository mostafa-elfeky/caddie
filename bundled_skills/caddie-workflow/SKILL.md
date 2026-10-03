---
name: caddie-workflow
description: First-party guidance for project work and evidence.
license: MIT
metadata:
  version: "1.0.0"
---

Read a bounded project/task briefing. Respect applicable project rules and the user request. For implementation, register a session and claim the task before changing files. Investigate actual call sites, implement the agreed scope, and run registered relevant checks. Report failures and uncertainty honestly. Attach the run ID and tested snapshot. Distinguish proposals, agent assertions, execution evidence, human verification, and human acceptance. Ask focused clarification questions in the active conversation when needed; silence is not consent. Release the claim when finished. Read-only questions do not need a new task or check run.


Console tool arguments use snake_case. Start with `console_read` using `domain: "project", section: "identity", args: {}`. Then read `domain: "workspace", section: "briefing", args: {"task_id": "<actual board task ID>"}`.

For implementation or a requested independent review, read `console_read` with `domain: "workspace", section: "help", args: {"task_id": "<actual task>"}` for exact examples and identity fields. Register using `console_session` with `project_id`, `checkout_id`, `client: "codex"` (or `"claude-code"`), and `role: "builder"` or `"reviewer"`. Keep its returned `id` and `session_token` private.

Use `console_workflow` with flat fields `project_id`, `checkout_id`, `action: "claim.acquire"`, `task_id`, `session_id`, and `session_token`. All workflow calls retain those identity/session fields. Report progress with `action: "event.add"`, `status: "investigating"`, and `summary`. Heartbeats and record updates need `expected_revision` from the corresponding returned record.

Use `evidence.add` with `kind: "agent_assertion"` and `summary` for a clearly labeled report. Observed execution evidence requires `kind: "observed_execution"`, a finished task-bound `run_id`, and `summary`; assertions cannot substitute for actual execution. Human approvals belong in the browser.

Finish with `console_workflow`, `action: "claim.release"`, and the current claim revision. These narrow tools write local workflow metadata only. They cannot execute commands, install skills, alter implementation files, or approve actions. Read bundled skill text with `console_read`, `domain: "skills", section: "content", args: {"skill_id": "caddie-workflow"}`.
