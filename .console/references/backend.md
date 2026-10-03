# Backend updates
Read the project's backend instructions and canonical API or data documentation.

- Trace the actual endpoint, caller, validation, persistence and response contract before editing.
- Follow the existing architecture, authentication, error handling and migration conventions.
- Add a new migration when required; preserve project data and unrelated work.
- Verify the changed behavior with focused checks, including relevant error paths. Restart changed local services when required.
- After a change, record affected endpoints, data contracts, migrations and observed checks here. Update the architecture reference if service relationships changed.

## Project documents
- [README.md](../../README.md)
- [PRODUCT.md](../../PRODUCT.md)

## Maintained backend decisions
Record verified project-specific paths and contracts here.

## Compact assistant context
`workspace/briefing?compact=1` returns the current task, identity and short AI reference. Its source snapshot is used by launch review and excluded from the prompt sent to the model. Full briefing remains available on demand. `project/prompt` and assistant launches request the compact form.
