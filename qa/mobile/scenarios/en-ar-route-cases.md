# Mobile — EN/AR Route and Journey QA Cases

[Mobile plan](../plan.md) · [Coverage traceability](../../coverage-traceability.md) ·
[QA template](../../templates/test-case-template.md)

Run every case on Android and iOS in both `MOBILE-EN` (LTR) and `MOBILE-AR` (RTL), unless its matrix
says otherwise. Use a clean install for first-run behavior and a warm install for persistence. Mobile
does not currently ship Try/Rent listing, booking, or rental-detail routes; those journeys are Web-only
and are recorded as N/A in the traceability matrix.

Universal acceptance rules: visible copy, validation, empty/error states, dates, numbers, and EGP prices
follow the selected locale; IDs, URLs, model numbers, email addresses, and phone numbers are not
translated or visually reversed; safe areas, keyboard, text scaling, and Back behavior remain usable.

## `QA-MOBILE-009` — Locale, startup shell, home, and primary navigation persist

| Field | Value |
|---|---|
| Requirement/scenario | `/`; shell; locale persistence; startup |
| Priority | `P0` |
| Type | Functional / Localization / Lifecycle |
| Execution | Manual; Flutter integration candidate |
| Locale/device matrix | Android and iOS, EN/LTR and AR/RTL |

### Objective

Prove cold/warm startup, locale switching, home content, and primary navigation are coherent.

### Preconditions and data

- Successful and partially failed home fixtures, bilingual category, and EN-only fallback item.
- Clean install followed by a signed-in warm install.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Cold-launch, inspect splash/loading, Home, bottom navigation, and Chat entry | One shell appears without a blank frame, duplicate request, or wrong selected destination. |
| 2 | Switch EN→AR and inspect navigation, cards, icons, prices, and mixed Arabic/Latin text | Direction changes globally; semantic layout mirrors while data tokens remain readable. |
| 3 | Move Home → Search → Plans → Profile → Home and use system Back | Route, selected tab, title, and retained state agree after each transition. |
| 4 | Kill/relaunch, then return one failed home section and retry | Locale persists; healthy sections remain; retry replaces only failed content without duplicates. |

### Pass criteria

- All four variants start and navigate without locale reset, overflow, untranslated keys, or stale content.

## `QA-MOBILE-010` — Authentication, profile completion, guards, expiry, and sign-out

| Field | Value |
|---|---|
| Requirement/scenario | `/sign-in`; `/profile/complete`; `/profile`; `/profile/edit` |
| Priority | `P0` |
| Type | Functional / Security / Localization |
| Execution | Manual; controlled integration candidate |
| Locale/device matrix | Android and iOS, EN/LTR and AR/RTL |

### Objective

Verify protected-route recovery and account lifecycle without open redirects or cached-user leakage.

### Preconditions and data

- Guest, incomplete user, complete user, invalid/valid OTP, expired token, safe and unsafe return URLs.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open a protected deep link signed out; submit invalid then valid authentication | Validation is localized; invalid input creates no session; success resumes the safe target once. |
| 2 | Attempt an external or scheme-relative return URL | It is rejected for a safe in-app destination. |
| 3 | Complete and edit profile, including address/location, then relaunch | Required fields validate and saved values return in the active locale. |
| 4 | Trigger concurrent 401s, sign out, press Back, and sign in as a second user | Session clears once; private data never flashes or crosses accounts. |

### Pass criteria

- Auth guards, persistence, expiry recovery, sign-out, and user isolation pass on both platforms/locales.

## `QA-MOBILE-011` — Browse, categories, price drops, picks, and coupons resolve correctly

| Field | Value |
|---|---|
| Requirement/scenario | `/browse`; `/category/:id`; `/price-drops`; `/hot-deals`; `/rafeeqy-picks`; `/coupons` |
| Priority | `P1` |
| Type | Functional / Routing / Localization |
| Execution | Manual; Flutter integration candidate |
| Locale/device matrix | Android and iOS, EN/LTR and AR/RTL |

### Objective

Prove discovery routes, compatibility redirects, filters, paging, and card actions.

### Preconditions and data

- Bilingual categories, empty category, price-drop and pick items, active/expired coupons, partial failure.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open Browse and direct-open `/category/{id}` | Browse selects the correct category; unknown ID has a localized safe empty state. |
| 2 | Open `/price-drops` and `/hot-deals` | Both redirect to `/browse?type=price-drops` without a loop or lost locale. |
| 3 | Open Picks/Coupons; filter, page, favorite, and open an item | Eligible content is ordered once; mutations/navigation target the visible item. |
| 4 | Fail one feed, retry, and render an EN-only record in AR | Other content remains; retry does not duplicate; documented fallback is legible in RTL. |

### Pass criteria

- All discovery routes and redirects preserve identity, locale, filters, and one-action/one-mutation behavior.

## `QA-MOBILE-012` — Full Chat route supports streaming, wizard, actions, and recovery

| Field | Value |
|---|---|
| Requirement/scenario | `/chat`; Chat plan A–K; `QA-MOBILE-002` boundary contract |
| Priority | `P0` |
| Type | Functional / Streaming / Localization |
| Execution | Manual with controlled SSE; Flutter integration candidate |
| Locale/device matrix | Android and iOS, EN/LTR and AR/RTL |

### Objective

Verify the user journey around the lower-level controlled Chat stream case.

### Preconditions and data

- Greeting, FAQ, search wizard, result actions, plan mode, quota, disconnect, and retry fixtures.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open Chat from navigation and a product context; send greeting, FAQ, and search intent | Context seeds once; assistant state/copy matches locale; no internal signal is visible. |
| 2 | Complete/skip/backtrack the clarification wizard and stream results | Answers persist correctly; chunks render in order; cancel/back prevents stale completion. |
| 3 | Execute product, compare, plan, external-link, and sign-in actions | Each action validates payload and opens the intended safe destination exactly once. |
| 4 | Exercise plan mode, quota, disconnect, retry, background/resume, and feedback | State recovers without double usage, duplicate message, or cross-session leakage. |

### Pass criteria

- Chat intent, stream, actions, plan state, quota, feedback, lifecycle, and bilingual UI remain consistent.

## `QA-MOBILE-013` — Search route restores, streams, deep-searches, and navigates safely

| Field | Value |
|---|---|
| Requirement/scenario | `/search`; Search plan A–I; `QA-MOBILE-003` boundary contract |
| Priority | `P0` |
| Type | Functional / Streaming / Localization |
| Execution | Manual with controlled SSE; Flutter integration candidate |
| Locale/device matrix | Android and iOS with English and Arabic queries |

### Objective

Prove direct and persisted Search journeys across success, partial, quota, and recovery states.

### Preconditions and data

- Cached/fresh/persisted/partial/failed/quota fixtures and equivalent EN/AR product queries.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Direct-open Search with query/language and open a persisted request | Query, locale, providers, winner, and incomplete state hydrate without an extra scrape. |
| 2 | Run fresh Search, switch provider, request more stores/deep search, then refresh | Results remain in canonical slot; usage decrements once; stale streams cannot overwrite new state. |
| 3 | Open a result, best deal, and safe external offer, then return | Correct product/provider survives Back; external URL is allow-listed. |
| 4 | Exercise no-results, partial-provider, quota, disconnect, retry, and locale change | Localized recovery follows policy and never mixes old-language suggestions/results. |

### Pass criteria

- Search identity, SSE completion, persistence, locale, usage, retry, and navigation agree.

## `QA-MOBILE-014` — Product detail keeps media, offers, and mutations on one product

| Field | Value |
|---|---|
| Requirement/scenario | `/products/:id`; product, review, history, favorite, plan, Chat APIs |
| Priority | `P0` |
| Type | Functional / Integration / Media |
| Execution | Manual; integration candidate |
| Locale/device matrix | Android and iOS, EN/LTR and AR/RTL |

### Objective

Verify direct product identity and every shipped product action.

### Preconditions and data

- Complete, partial, unknown, and EN-only products; multiple offers; price history; reviews; video.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Direct-open known/unknown IDs and rotate/resume during loading | Known content stays on its ID; unknown shows not-found; lifecycle causes no duplicate fetch/mutation. |
| 2 | Inspect gallery/video, offers/best deal, history, availability, and reviews | Optional failure is isolated; units, price, dates, and fallback content match locale. |
| 3 | Favorite, add to a chosen plan, ask Chat, and submit valid/invalid review | Each action targets the displayed product once and persists as documented. |
| 4 | Open an external offer and return | Safe HTTP(S) destination opens once; tracking failure cannot block it. |

### Pass criteria

- Product identity, optional modules, actions, validation, and safe navigation pass in all variants.

## `QA-MOBILE-015` — Compare preserves side identity, optional content, and deep links

| Field | Value |
|---|---|
| Requirement/scenario | `/compare`; Chat compare action; comparison APIs |
| Priority | `P1` |
| Type | Functional / Localization / Integration |
| Execution | Manual |
| Locale/device matrix | Android and iOS, EN/LTR and AR/RTL |

### Objective

Verify product selection, direct query links, saved comparison content, reviews, and videos.

### Preconditions and data

- Two products, ambiguous suggestions, same-product attempt, reviews/videos, optional-service failure.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Select both sides and attempt the same product twice | Suggestions resolve explicit IDs and duplicate-side selection is prevented. |
| 2 | Open compare query deep link from Chat and relaunch it | Both sides hydrate once in the correct order and locale. |
| 3 | Inspect specs, verdict, offers, reviews, and videos with one optional failure | Core comparison remains; side identity never swaps; failure is disclosed locally. |
| 4 | Share, change locale, and use Back | Share data names both products; stable IDs persist; prior route/state restores. |

### Pass criteria

- Selection, side identity, partial failure, localization, and deep-link lifecycle are correct.

## `QA-MOBILE-016` — Shorts media lifecycle and linked actions remain deterministic

| Field | Value |
|---|---|
| Requirement/scenario | `/shorts`; video feed; product/comparison actions |
| Priority | `P1` |
| Type | Media / Functional / Accessibility |
| Execution | Manual on physical Android and iOS |
| Locale/device matrix | Android and iOS, EN/LTR and AR/RTL |

### Objective

Verify paging, active-media ownership, lifecycle, captions, and linked item actions.

### Preconditions and data

- Product video, comparison video, removed media, empty and next-page fixtures.
- AI review-summary fixture with populated and empty/failed variants for the verdict panel.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Scroll product/comparison items across a page boundary | One visible item plays; off-screen items pause; paging has no duplicates. |
| 2 | Swipe right to the product panel and left to the verdict panel on the visible item | Right panel's View full details / Buy now target the visible item and Back restores feed position; left verdict story lazy-loads rating → verdict → pros/cons → top comments with its own empty/failure state; horizontal axes never disturb vertical paging or active-media ownership. |
| 3 | Lock/unlock, background/resume, interrupt audio, and rotate | No stacked audio or phantom playback; current item recovers safely. |
| 4 | Fail media and enable screen reader/reduced motion | Localized placeholder/retry, labels, and non-motion controls remain operable. |

### Pass criteria

- Playback ownership, paging, actions, lifecycle, and accessibility pass on physical devices.

## `QA-MOBILE-017` — Plans, templates, detail, invite, and collaboration complete end to end

| Field | Value |
|---|---|
| Requirement/scenario | `/plans`; `/plans/templates`; `/plans/:id`; `/plans/invite/accept` |
| Priority | `P0` |
| Type | Functional / Collaboration / Localization |
| Execution | Manual against local integration stack |
| Locale/device matrix | Android and iOS, EN/LTR and AR/RTL |

### Objective

Prove plan creation and collaboration beyond the existing detail and refresh regression cases.

### Preconditions and data

- Owner, editor, viewer, outsider; valid/expired/reused invite; bilingual template; linked product.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Create from blank/template, edit metadata/budget, add/reorder/update/delete item | Each mutation persists once and totals/progress recompute correctly. |
| 2 | Invite editor/viewer and accept while signed out/in; retry expired/reused token | Safe sign-in recovery works; invalid tokens do not change membership. |
| 3 | Add/edit/resolve comment and test owner/editor/viewer/outsider operations | Server-enforced permissions match visible controls and audit identity. |
| 4 | Trigger remote update, offline edit/retry, and deletion while detail is open | Refresh reconciles without duplicates; conflicts/errors are explicit; removed plan exits safely. |

### Pass criteria

- Plan lifecycle, math, invites, roles, comments, concurrency, and localization pass.

## `QA-MOBILE-018` — Public registry reservation, save, share, and isolation are safe

| Field | Value |
|---|---|
| Requirement/scenario | `/registry/:slug`; Registry API/OG metadata |
| Priority | `P0` |
| Type | Functional / Security / Concurrency |
| Execution | Manual; API-assisted concurrency |
| Locale/device matrix | Android and iOS, EN/LTR and AR/RTL |

### Objective

Verify public registry behavior for guests, owners, and competing reservers.

### Preconditions and data

- Public/private/unknown registries; available/reserved items; two guest identities; signed-in saver.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open public, private, and unknown slugs | Public data is intentionally limited; private/unknown reveal no owner or item details. |
| 2 | Reserve/unreserve and submit two competing reservations | One valid final owner wins; conflict is localized; counts do not double increment. |
| 3 | Save registry to account, relaunch, and verify another user | Saved reference persists only for the acting user. |
| 4 | Share/open link and inspect preview data | Slug and locale survive; metadata contains only allowed public fields. |

### Pass criteria

- Visibility, concurrency, save isolation, share/deep link, and bilingual content are correct.

## `QA-MOBILE-019` — Favorites, notifications, and push remain consistent across app states

| Field | Value |
|---|---|
| Requirement/scenario | `/favorites`; `/notifications`; Push API; `QA-MOBILE-006/007` |
| Priority | `P0` |
| Type | Functional / Push / Security |
| Execution | Manual on physical devices |
| Locale/device matrix | Android and iOS, EN/LTR and AR/RTL |

### Objective

Extend optimistic-state and deep-link regressions through paging, read state, token lifecycle, and accounts.

### Preconditions and data

- Two users/devices, multiple notification types, invalid destination, push permission states.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Favorite/unfavorite from list/detail under success/failure and relaunch | State converges with server, no duplicate rows, rollback is localized. |
| 2 | Page notifications; mark one/all read; retry a failed mutation | Badges/list agree and idempotent retry cannot double-change counts. |
| 3 | Deliver valid/invalid push while foreground, background, and terminated | One localized notification opens one allowed destination; invalid data opens safe fallback. |
| 4 | Rotate push token, sign out, sign in as another user, and deliver again | Old/user-mismatched tokens cannot expose the previous account's data. |

### Pass criteria

- Favorites, read state, badge, token registration, push routing, and account isolation pass.

## `QA-MOBILE-020` — Pricing, contact, privacy, and terms are complete and localized

| Field | Value |
|---|---|
| Requirement/scenario | `/pricing`; `/contact`; `/privacy`; `/terms` |
| Priority | `P1` |
| Type | Content / Functional / Localization |
| Execution | Manual |
| Locale/device matrix | Android and iOS, EN/LTR and AR/RTL |

### Objective

Verify informational routes, external actions, legal content, and unavailable-network behavior.

### Preconditions and data

- Current EN/AR content, contact links, offline mode, one unavailable remote document fixture.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open all four routes directly and from Profile/navigation | Correct localized title/content loads and Back returns to the originating route. |
| 2 | Exercise email, phone, web, and subscription/plan actions | Only allow-listed schemes/URLs open and action labels describe the destination. |
| 3 | Inspect links, version/effective date, scrolling, selection, and RTL text | Content is complete/readable, no raw HTML/key, and mixed tokens remain ordered. |
| 4 | Repeat offline or with document failure | Cached content or localized retry/explicit unavailability appears; no blank webview. |

### Pass criteria

- All content routes are reachable, localized, safe, and recoverable.

## `QA-MOBILE-021` — Loading, empty, partial, offline, and retry states do not corrupt data

| Field | Value |
|---|---|
| Requirement/scenario | Cross-route resilience contract |
| Priority | `P0` |
| Type | Resilience / UX / Localization |
| Execution | Manual with network shaping |
| Locale/device matrix | Android and iOS, EN/LTR and AR/RTL |

### Objective

Apply the same failure-state standard to every shipped data route.

### Preconditions and data

- Slow, empty, partial, offline, timeout, 401, 403, 404, 409, 429, and 5xx fixtures.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Visit each data route under slow and empty responses | Stable skeleton/progress appears; empty state names the resource and offers a valid next action. |
| 2 | Return partial and terminal errors, then retry repeatedly | Healthy data remains; one retry makes one request; no duplicate list item/mutation. |
| 3 | Go offline during read and write, then reconnect | Pending/failed state is explicit; retry is safe; server truth eventually wins. |
| 4 | Exercise auth, permission, conflict, quota, and not-found errors | Each maps to distinct localized recovery without exposing payloads, tokens, or stack traces. |

### Pass criteria

- Every route has deterministic, localized, non-destructive loading/empty/error/retry behavior.

## `QA-MOBILE-022` — Route stack, lifecycle, adaptive layout, and accessibility pass globally

| Field | Value |
|---|---|
| Requirement/scenario | Full mobile route inventory; accessibility release gate |
| Priority | `P0` |
| Type | Routing / Accessibility / Responsive / Lifecycle |
| Execution | Manual on smallest supported phone and tablet/large phone |
| Locale/device matrix | Android and iOS, EN/LTR and AR/RTL; text scale 100%, 200% |

### Objective

Prove every route can be directly opened, restored, backed out of, and used without layout or access barriers.

### Preconditions and data

- Valid/invalid deep links for every route, screen reader, large text, reduce motion, keyboard where supported.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Direct-open every traced route, rotate, background/resume, kill/restore, and press Back | Destination and parameters survive where safe; no loop, blank screen, or stale child route. |
| 2 | Test smallest viewport, large device, safe-area cutouts, and keyboard-open forms | Primary content/actions remain visible without clipped controls or unintended horizontal scroll. |
| 3 | Enable 200% text, screen reader, reduced motion, and high contrast | Reading/focus order, names/roles/values, tap targets, errors, and alternatives remain usable. |
| 4 | Inspect all EN and AR routes for direction/overflow and missing keys | Direction is global and per-widget exceptions are intentional; no untranslated key or reversed stable token. |

### Pass criteria

- The traceability route list passes navigation, lifecycle, adaptive layout, accessibility, and localization gates.

## `QA-MOBILE-023` — Global chat head — tap panel, long-press radial actions, and edge snap behave on every route

| Field | Value |
|---|---|
| Requirement/scenario | Persistent chat head overlay; radial quick actions; edge snap |
| Priority | `P0` |
| Type | Functional / Interaction / Localization / Accessibility |
| Execution | Manual on physical Android and iOS; Flutter integration candidate (raw-pointer rig) |
| Locale/device matrix | Android and iOS, EN/LTR and AR/RTL |

### Objective

Prove the root-mounted floating head's tap panel, long-press radial menu, edge snap, and route visibility are correct.

### Preconditions and data

- Signed-in session reachable across several routes; persisted head position fixture; localized action labels/icons.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | From several routes, tap the head, then long-press ~600ms | Raw-pointer tap toggles the compact chat panel open/closed; the held press charges a border ring then blooms the radial menu. |
| 2 | Fire each of the 5 fixed radial actions by slide-release and by lift-then-tap | full_chat pushes `/chat` (no duplicate stack), search goes `/search`, reviews pushes `/shorts`, hot_deals pushes `/hot-deals`, compare pushes `/compare`; center ⨯ dismisses without acting. |
| 3 | Drag the head, then change routes | Head snaps to the logical (RTL-aware) edge and its position persists across navigation. |
| 4 | Visit `/chat`, `/sign-in`, `/profile/complete`, then switch to AR | Head is hidden on those three routes; AR mirrors fan side and snap edge; labels/icons localized; tap targets clear and no gesture conflict. |

### Pass criteria

- Tap/long-press, all 5 destinations with no duplicate `/chat`, edge snap/persistence, route-hiding, and RTL/localization pass.

## `QA-MOBILE-024` — Chat panel continuity and cross-route choreography preserve one conversation

| Field | Value |
|---|---|
| Requirement/scenario | `ChatPanelSheet`; head flight; minimize snapshot; results nudge; Search pick bubble |
| Priority | `P1` |
| Type | Functional / State integrity / Animation-lifecycle |
| Execution | Manual on physical Android and iOS; integration candidate |
| Locale/device matrix | Android and iOS, EN/LTR and AR/RTL |

### Objective

Prove one conversation survives panel↔page transitions and the head's choreography across the nav↔floating boundary.

### Preconditions and data

- Active chat session; results-ready fixture; Search "Get Rafeeqy's pick" action; keyboard-open device.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Tap head to open the ~75% modal panel, converse, expand to `/chat`, then New-chat | Panel opens (not the route) sharing the conversation with no message loss; expand pushes `/chat`; keyboard inset lifts the panel; New-chat starts a fresh session. |
| 2 | Leave `/chat` with an active session | Full-screen snapshot shrinks into the head once, guarded against double-consume or disposed widget. |
| 3 | Navigate across the nav↔floating boundary | Head flies between the nav-center slot and floating position with no duplicate or aborted flight on a hidden route. |
| 4 | Trigger the results-ready nudge; from Search fire "Get Rafeeqy's pick" | Nudge pill deep-links back into chat; the assistant bubble appears above the head, collapses to a "•••" chip, and re-expands on a new id; AR variants mirror correctly. |

### Pass criteria

- Conversation continuity, expand/new-chat controls, minimize snapshot, head flight, results nudge, and Search bubble pass in EN and AR.
