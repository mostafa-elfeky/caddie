# UI updates and skills
Preserve the project's established interface unless the user requests a redesign. Inspect the real components and the running screen before choosing changes.

## Design references
- [README.md](../../README.md)
- [PRODUCT.md](../../PRODUCT.md)

## Installed skill references
Read the relevant SKILL.md before applying its guidance. These are local setup discoveries, not a claim that every skill applies. Recheck availability if the machine changes.
- [flutter-apply-architecture-best-practices](/Users/mostafa/.agents/skills/flutter-apply-architecture-best-practices/SKILL.md)
- [impeccable](/Users/mostafa/.agents/skills/impeccable/SKILL.md)
- [vercel-react-best-practices](/Users/mostafa/.agents/skills/vercel-react-best-practices/SKILL.md)

## UI implementation and verification
Follow the existing component, styling, icon and translation conventions. Cover loading, success, empty and error states; keyboard focus, accessible names, outside-click and Escape behavior where appropriate. Respect reduced motion. Keep project identity in navigation and requests.
Verify the affected interaction in the running app. After an update, record the components changed, applicable skill paths, design decisions and observed checks here. Do not claim visual approval on the user's behalf.


## Current Caddie UI
- `projects.html`: saved projects, folder selection, ten setup-progress steps, and the removal confirmation with optional data deletion.
- `nav.py`: shared navigation and project switcher. Outside clicks and Escape dismiss the menu; Add project links to `/projects`.
- `home.html`: an architecture overview independent of the optional service map. Keep it visible for projects without configured services.
- `project-routing.js`: keeps requests, links and browser history inside the selected project's URL path.
- `folder-picker.js` and `folder-picker.css`: shared folder-selection dialog.
- Keep the established dark interface. Use the installed Impeccable skill for UI work; respect reduced motion, keyboard focus and actual loading/error state.

## Editable project team
After the three summary cards, Home uses a team workflow layout: Qaid leads, Build and Verify lanes each contain senior/junior roles, and Katib covers documentation. Cards show saved provider, model and effort as compact plain text. Edit reveals configuration inline for that card only; Done or Escape returns to the summary. The secondary Edit role action inside the inline editor opens the focused role-details editor; desktop places it beside the team and narrow layouts place it below. Save updates only the selected role while preserving the others. Cancel discards drafts; choosing another role or leaving the page protects unsaved edits. Names, responsibilities and Any agent / Claude / Codex / Other assignments remain editable and project-scoped.

## Architecture graph
Home shows the architecture graph using the existing topology renderer and diagram viewer. Its explanation lives in Docs → architecture reference. Source inventory and project setup information live in Docs → architecture reference (`.console/references/architecture.md`); the source inventory/setup panel is removed from Home. Declared service maps (including Rafeeqy) retain Simple/Full views and observed runtime state. Without a declared map, `architecture_graph.py` supplies a source map. Caddie has documented components and request-flow edges; other projects show detected source containment without invented runtime dependencies. Source components have neutral outlines and no health legend. Selecting a source-map node opens its source-file details; the map describes code, not service health.

## Role models and effort
The focused role editor separates Client, Model and Effort. Known models selected while Client is Any choose their matching client. Switching client resets model/effort; switching model resets effort to its default. Inside each card’s inline editor, Provider → Model → Effort selectors save automatically. Custom fields remain below the selectors, followed by the secondary role-details action. Choose a provider first; models are filtered by that provider. Switching provider resets model and effort to defaults. Custom providers can be named and applied inline; unsupported effort resets to default. Custom IDs can be applied inline. Revision conflicts keep existing settings and offer Reload team. Custom model IDs remain available. Older saved teams display default preferences until edited.

## Home section order
The three summary cards appear first, followed by Team and then Architecture. This order is set in `home.html` DOM order for visual and keyboard consistency.

## Loading and refresh behavior
Home loads summary cards independently of architecture, whose pending/error message stays local to its section. Home requests `/api/tasks?view=home`; source graphs and detailed analysis remain available. Settings reads no longer invoke an AI model probe automatically; Check model is explicit and typing changes marks readiness Not checked. Shared page refreshes and Home state polls avoid overlapping requests; hidden Home tabs skip periodic state/board reads.


## Historical inline preference checks
These checks predate summary-first inline editing; selector counts describe the earlier interface.
Model and effort persisted after browser reload; all six original role preferences were restored after verification. All 12 selectors were present, the details panel stayed closed, no horizontal overflow at 599px, and no browser errors. JavaScript syntax and 74 relevant existing tests passed.

Provider-first verification: Claude showed only Sonnet/Opus/Haiku plus default/custom; custom providers showed default/custom model choices. Provider and model persisted after reload. All original preferences were restored. All 18 selectors were present, no horizontal overflow, no browser errors, and the details panel stayed closed.

## Caddie as a helper
Coding conversations and implementation stay in Codex or Claude Code. Home provides team preferences and project information; its manual session-launch/instructions shortcut row was removed. Team instructions remain in the generated references and Docs. Optional Settings launch controls still exist. Native Raqeeb review passed; live Home retained all 18 selectors, architecture and status with no browser errors.

Earlier team card layout: Provider, Model and Effort shared one row; card content widths of 360px or less stacked the controls. Custom fields and Edit role stayed below. `team.css` used a named card container; `team.js` kept selector DOM/tab order before custom fields. Historical live checks: all six cards aligned at 1440px, narrow cards stacked without overflow, custom-provider field remained below the selectors, 18 selectors remained present. Native Raqeeb review and JavaScript syntax check passed.

Summary-first verification: six saved configuration summaries and zero visible selectors on load; Edit opens only one inline editor. Live effort change saved and was restored; all six original preferences match the pre-check baseline. Done/Escape return focus to Edit. Custom drafts block switching, local validation clears on close, and changing cards closes clean role details. At 390px there was no horizontal overflow in summary or editing states.

Architecture cleanup verification: Home no longer renders the inventory/setup disclosure; source-map footer is hidden and empty. Caddie retained seven graph nodes and Browser UI source details. Docs rendered the architecture reference and setup guidance. Rafeeqy retained six visible service nodes and its operational summary. Raqeeb review passed; 99 focused Home/architecture tests passed; no browser errors observed.

Source maps use a single Architecture frame: the duplicate Component map header, nested border and bottom strip are removed with source-map-scoped CSS. Live checks found seven nodes, working source details, hidden inner header, 0px inner border/bottom padding, and the retained outer border. Declared service-map header, view switch and status remain visible.

The source graph omits the workflows → project-data read/write caption; the edge itself remains. Live check: seven nodes, six edges, five other labels preserved.

The Architecture fullscreen control sits beside Analyse architecture in the header. Its stable button is reused on redraw and opens the current SVG; empty/setup views clear it. Live check: one header control, none over canvas; viewer opened seven nodes, Close returned focus, and 390px layout had no horizontal overflow.
