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

## Home simplification (T-0009, 2026-10-03)
Components: `home.html` (styles, summary-card renderer, source-map node markup, map reservation), `team.css`, `team.js` (config label only). No API, route or shared-file change. Impeccable was unavailable on this machine; conventions above were followed.
- One heading style (`.home-section-head`: 17px/600, sentence case) and spacing scale (24px between sections, 20px panel padding) for Team and Architecture; summary-card titles are 15px. Team status and architecture load status sit in the heading row so they never move content.
- Summary cards share one shape: title, 13px content, footer pinned to the bottom with the 12px meta line left and a neutral 32px action right. The placeholder reserves 300px (about a populated card: 260–365px); loaded cards keep a 240px floor, so an empty card is not padded to the placeholder and shrinks at most 60px. With no QA cases and no verdicts, the QA card shows only its sentence (no empty bars). "Check my changes" omits "on <branch>" when the branch is empty and says the repository error when git is unavailable.
- Buttons on Home are one quiet secondary style (panel-2 fill, 32px, violet-tinted hover border, violet focus ring); the role Save stays violet. Transitions are 150ms and disabled under reduced motion.
- Team tree fills its section: lanes share subgrid rows so Senior/Junior align; Qaid and Katib sit at lane width; the Katib join mirrors the Qaid split (legs at 25%/75% of the roster, 12px below the lanes); an open inline editor no longer stretches its neighbours. ≤720px is one column without connectors. Defaults read "Any provider · defaults" in the faint colour; saved choices name only what was saved (e.g. "Claude · Opus · High effort").
- Source-map nodes carry `node-source` instead of a state class: neutral outline, no state dot or kind caption, name centred, also in the fullscreen viewer. Service maps keep state classes and colours. The drawing starts 16px from the top (was 48px).
- Layout reservation: the map placeholder stays until the architecture read answers or fails; the team roster reserves 624px (928px narrow) while loading.
Observed (live copy, Caddie source map): 1440px and 390px scrollWidth equal the viewport. CLS with summary responses mocked 0.4s late (full, empty, no-branch, git-error, QA-verdicts states, 3 runs each) stayed at or below HEAD: 1440px ≤0.024 (HEAD 0.016–0.178), 390px 0 (HEAD 0–0.035); zero console errors (a blank `rel="icon"` removed the favicon 404). Inline Edit opened one editor; saved Claude/Opus/High showed "Claude · Opus · High effort"; Escape returned focus to Edit; restored to defaults afterwards. Role-details editor beside (desktop) and below (narrow), dirty guard and Cancel worked. Fullscreen viewer showed 7 neutral nodes and returned focus. Not checked live: a declared service map (no such project in this environment).

## Team switches and parallel limit (T-0010, 2026-10-04)
Components: `home.html` (Team header), `team.js`, `team.css`; `settings.html` marks off roles in the launch selector (" · off") and its workflow list shows the documentation step as "not separate" when Katib is off.
- The "Update team instructions" button is gone: TEAM.md syncs on save and whenever Home reads the team. Nothing shows while that works; a failed write shows one quiet line (`role="alert"`) with Retry, which calls `team.sync_instructions`.
- "Agents at once" (1–10 select, described for screen readers) sits where the button was and saves `max_parallel` with the team revision.
- Every role except Qaid has an On/Off `role="switch"` button beside Edit. An off card is transparent with faint text and an "Off" pill; its settings stay editable. A Sanad or Raqeeb whose partner is off is `aria-disabled` and explains why when pressed.
Observed live (1440/390): keyboard Space switched Sanad · Junior off and kept focus; locked Sanad · Senior refused with the reason; Katib off and limit 1 saved and appeared in TEAM.md; a hand edit of the marked section was repaired on the next read with authored text kept; mocked write failure showed the line and Retry cleared it. scrollWidth equalled the viewport; no Home console errors. The live team was restored afterwards.

## Run page suggestions (T-0012, 2026-10-04)
Components: `scripts.html` only (styles, markup, script); data from `console_app.read` project/`suggestions` (`suggestions.py`). Impeccable was unavailable on this machine; Home's T-0009 conventions were followed.
- Layout: action rail | output | Suggestions panel (320px) at ≥1181px; 721–1180px puts the panel in a full-width row under both (max 42vh, scrolls inside); ≤720px is one scrolling column (rail max 45vh, output, then the panel). The header's "Suggestions <count>" button (`aria-expanded`, `aria-controls="sugg"`) and the panel's × hide/show it. The choice is stored per project in `localStorage` under `<CADDIE_PROJECT_PREFIX>console.suggestions.panel` (`shown`/`hidden`, reads and writes in try/catch). With no saved choice the panel opens when the page loads with something to suggest; that default is fixed for the page, so dismissing the last item does not hide it.
- Panel: "From this project" (detected recipes) then "Nice to have" (curated). Compact cards: name with Add and Dismiss on one line, the command (monospace, wraps), then one muted paragraph: `in <folder>/ ·` (outside the root) `from <source>`, a package.json script or the Make rule line and commands as code, the reason where the name does not say it (curated items' purpose, Python's discovery line) and the recipe's `side_effects`, so warnings (clean, compose up, wrappers, fetch, the Caddie suite run in place) are visible before Add. Add and Dismiss are quiet 32px buttons (violet hover border, violet focus ring, 150ms, no transition under reduced motion). "Show dismissed (n)" lists hidden items with "Show again". Loading, load error with Try again, broken `scripts.json` (Add disabled with the reason) and nothing-to-suggest states are text in the panel.
- Every project-derived string on the Run page is set as text: rail names, the status dot class (lowercase letters only), option labels, log placeholders and button labels. `innerHTML` is only assigned clears, icon SVG and the fold glyphs.
- When the header toggle or the empty state's Show suggestions opens the panel below the fold (stacked layouts), the page scrolls it to the top, clear of the sticky bar (`scroll-margin-top: 76px`, smooth unless reduced motion), and focus moves to the heading or the first Add. Where the panel opens in view, focus stays on the toggle.
- Add posts `setup.import` with the digest the panel was rendered from; the new action is selected in the rail with its section opened, the card leaves the panel and focus moves to the next card. A changed proposal reloads the panel and says so. Dismiss/Show again post `setup.dismiss`/`setup.restore`; focus stays in the panel. The panel reloads when the registry's ids change.
- Empty rail: "No actions yet" with a "Show suggestions" button (or a pointer to `.console/scripts/scripts.json` when there is nothing to suggest); "No actions in <env>" when the other environment has them; `Nothing here matches "…"` only for a search. Rail rows are focusable (Enter/Space selects); rail controls got a violet focus ring. A blank `rel="icon"` stops the favicon 404.
Observed (live copy, 1440 and 390, fresh browser context per width): fixture project (package.json, Makefile, compose.yaml, pytest tests/, nested go.mod, git with origin) showed 18 suggestions; Caddie copy showed Python unittest checks and Update and restart Caddie. Hide → reload stayed hidden; Enter on the toggle → reload stayed shown. Tab from × reached the first Add. Enter on Add moved Make test (and Make lint at 390) into `scripts.json` and the rail, selected it and focused the next Add. Dismiss survived reload, appeared under Show dismissed (1) and Show again restored it after reload. Panel stayed open after the last item was dismissed. scrollWidth equalled the viewport at 1440, 1000 and 390; zero console errors. The live Caddie data and the fixture registration were restored/removed afterwards.
Follow-up (after review): a folder named `<img src=x onerror=window.__xss=4>` with a dev script was added from the panel; the rail and header showed the name as text, no `img` was created and `window.__xss` stayed unset. Fixture panel at 1440: 18 cards 96–146px, 2008px in total (previously 185–203px, 3523px); at 390 the page is 3204px tall (previously 4640px). At 390 the toggle and the empty-state button scrolled the panel to 76px from the top with focus on the heading or the first Add, with and without reduced motion. The Add/Dismiss/Show again/toggle flows above were repeated at 1440 and 390 with the same results, scrollWidth equal to the viewport and zero console errors.
