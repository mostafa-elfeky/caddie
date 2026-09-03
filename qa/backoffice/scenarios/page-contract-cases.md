# Backoffice — Page and Operations QA Cases

[Backoffice plan](../plan.md) · [Coverage traceability](../../coverage-traceability.md) ·
[QA template](../../templates/test-case-template.md)

Backoffice is currently English-only. Run functional cases as an `admin`; repeat rental authorization
checks as a `rentals` user. Every mutation must prove server persistence, authorization, validation,
idempotent retry, audit identity where available, and isolation from unrelated records.

## `QA-BACKOFFICE-009` — Products page supports complete catalog lifecycle safely

| Field | Value |
|---|---|
| Requirement/scenario | `/products`; Product/Admin APIs |
| Priority | `P0` |
| Type | Functional / Authorization / Data integrity |
| Execution | Manual; UI automation candidate |

### Objective

Verify search/filter/paging, create/edit/status, media, flags, tags, and destructive controls.

### Preconditions and data

- Admin and rentals users; valid/invalid products; duplicate identifiers; media; tags/categories/stores.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Search, filter, sort, page, direct-open/edit one product | URL/page state and selected identity remain stable; one request per committed change. |
| 2 | Create/edit bilingual identity, offers, flags, tags, media, and status using invalid then valid data | Field errors prevent partial persistence; valid record round-trips exactly. |
| 3 | Retry a timed-out save and attempt duplicate identifier/destructive action | Retry is idempotent; conflict is explicit; destructive action requires confirmation and affects one record. |
| 4 | Repeat read/write as rentals user and reload | Unauthorized data/action is server-blocked; admin change persists after reload. |

### Pass criteria

- Catalog lifecycle is validated, authorized, idempotent, auditable where supported, and isolated.

## `QA-BACKOFFICE-010` — Shorts Manager keeps upload, moderation, and links consistent

| Field | Value |
|---|---|
| Requirement/scenario | `/shorts`; video/media APIs |
| Priority | `P1` |
| Type | Functional / Media / Security |
| Execution | Manual |

### Objective

Verify video list, upload/link, product/comparison association, status, preview, and deletion.

### Preconditions and data

- Supported/unsupported/oversized files, safe/unsafe URLs, product and comparison targets, removed media.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Filter/page videos and preview one item | Preview belongs to selected row; media failure is contained and recoverable. |
| 2 | Upload/link valid and invalid media, associating product/comparison | Type/size/scheme validation blocks unsafe input; valid association round-trips. |
| 3 | Change visibility/moderation status and retry a timeout | Public feed reflects allowed state once; retry creates no duplicate. |
| 4 | Delete with cancel then confirm while another row is selected | Cancel changes nothing; confirm removes only original target and cleans feed reference safely. |

### Pass criteria

- Media validation, association, moderation, preview, retry, and deletion preserve identity.

## `QA-BACKOFFICE-011` — Tags, categories, and stores enforce reference integrity

| Field | Value |
|---|---|
| Requirement/scenario | `/product-tags`; `/categories`; `/stores`; routing configuration |
| Priority | `P0` |
| Type | Functional / Integration / Data integrity |
| Execution | Manual with Search verification |

### Objective

Verify three reference-data pages and their downstream catalog/routing effects.

### Preconditions and data

- In-use and unused records, duplicate names/codes, EN/AR labels, enabled/disabled providers.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Create/edit tag, category, and store using invalid/duplicate then valid values | Validation/conflict is specific; valid IDs and bilingual values persist. |
| 2 | Attach references to a product and run matching Search | Catalog filter and configured provider routing reflect the saved references. |
| 3 | Disable a store/category and refresh affected surfaces | New traffic follows policy without erasing historical identity. |
| 4 | Delete in-use then unused records | In-use delete is blocked or safely cascaded per contract; unrelated references remain. |

### Pass criteria

- Reference CRUD, uniqueness, routing propagation, disablement, and delete integrity pass.

## `QA-BACKOFFICE-012` — Rentals, duration pricing, hours, and locations form one operational contract

| Field | Value |
|---|---|
| Requirement/scenario | `/rentals`; `/locations`; rental/pricing/hours APIs |
| Priority | `P0` |
| Type | Functional / Authorization / Integration |
| Execution | Manual as admin and rentals role |

### Objective

Verify inventory configuration and rental state operations without role escape or invalid transitions.

### Preconditions and data

- Try/Rent products, overlapping dates, valid/invalid transitions, locations/hours, duration tiers.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Configure location, hours, closures, duration price and product availability | Valid values round-trip; overlaps/invalid ranges are rejected atomically. |
| 2 | Filter/direct-open rental and perform allowed delivery/return/cancel transition | Status and timestamps advance once and availability is recalculated. |
| 3 | Attempt skipped/repeated/unauthorized transition and timed-out retry | Server rejects invalid state/role; retry is idempotent. |
| 4 | Confirm quote/booking surfaces using the configuration | User-visible eligibility, price, location, and hours match Backoffice truth. |

### Pass criteria

- Configuration and rental lifecycle agree, with strict roles, transitions, and retry safety.

## `QA-BACKOFFICE-013` — All moderation queues preserve target, reason, and audit state

| Field | Value |
|---|---|
| Requirement/scenario | `/moderation`; `/comparisons`; `/enrichments`; `/buy-deals` |
| Priority | `P0` |
| Type | Functional / Moderation / Audit |
| Execution | Manual |

### Objective

Apply one deterministic contract to review videos, comparisons, enrichment proposals, and buy deals.

### Preconditions and data

- Pending/approved/rejected items in every queue, stale version, invalid reason, concurrent moderator.
- Note: an approval takes no reason anywhere; a rejection requires one in every queue — reviews, comparisons, enrichments and buy deals alike (a rejection nobody can explain is the row that gets argued about later).

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Filter/page each queue and inspect source/target/evidence | Detail belongs to selected row and contains enough evidence to decide safely. |
| 2 | In a reason-required queue, reject with missing then valid reason; approve one | Required reason is enforced where the queue demands it; accepted action leaves queue once with moderator identity/time. |
| 3 | On an enrichment proposal, approve, then reject another with a missing then a valid reason | An approval needs no reason; a rejection without one is a `400`. The item leaves the queue by `requestId` and records moderator identity/time — once per shared query, even where several requests share it. |
| 4 | Edit-before-approve an enrichment (reassign categoryCode / expand query) then approve | Update with the `approve` flag persists the edited category/query and approves in one committed action. |
| 5 | Submit competing decisions or retry after timeout | Stale/conflict is explicit; final state is singular and retry cannot invert/duplicate it. |
| 6 | Verify affected public/search content, enrichment reuse, and unauthorized access | Only approved state propagates; an approved enrichment is reused without an AI call; rejected is never served/reused; rentals role is server-denied. |

### Pass criteria

- Every moderation queue is target-safe, correctly reasoned per contract, authorized, conflict-aware, and traceable; enrichment edit-before-approve and no-AI reuse are verified.

## `QA-BACKOFFICE-014` — Plan Templates support nested lifecycle and public propagation

| Field | Value |
|---|---|
| Requirement/scenario | `/plan-templates`; Admin/public template APIs |
| Priority | `P1` |
| Type | Functional / Integration / Data integrity |
| Execution | Manual |

### Objective

Verify template metadata, sections/items, ordering, localization, status, cloning, and deletion.

### Preconditions and data

- Draft/published templates, bilingual text, linked/missing product, duplicate order and invalid budget.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Create template and nested sections/items with invalid then valid values | Validation prevents partial tree; IDs/order/budget persist. |
| 2 | Reorder/edit/clone and publish | Nested identity remains stable; clone is independent; public list shows published version once. |
| 3 | Create a user plan from template in EN and AR | Expected structure/content/fallback is copied without sharing mutable template state. |
| 4 | Archive/delete in-use and unused templates | Policy is explicit; existing user plans remain intact; unrelated templates remain. |

### Pass criteria

- Nested CRUD, order, publish, clone, localization, propagation, and deletion integrity pass.

## `QA-BACKOFFICE-015` — Users, capacity, ban, usage, and tier plans remain scoped

| Field | Value |
|---|---|
| Requirement/scenario | `/users` (`UsersPage`, `TierPlansTab`); capacity, ban, tier-plan APIs |
| Priority | `P0` |
| Type | Functional / Security / Data integrity |
| Execution | Manual |

### Objective

Verify user lookup, capacity (the one tier lever), ban enforcement, and global tier-plan edits stay scoped and isolated.

### Preconditions and data

- Users on Free (0 units), Pro (1 unit) and Special (2+ units); usage near limits; global tier-plan definitions; rentals operator; second unrelated account.
- **Capacity is the whole tier model.** `PUT .../tier/capacity` with `{"proUnits","discountPercent"}` is the only assignment endpoint: 0 = Free, 1 = Pro, 2+ = Special at N× **Pro** (not a multiple of MAX). The older `PUT .../tier` and `PUT|DELETE .../tier/override` were removed with their tables (V121); `PUT .../tier` answers 405 and the override routes answer 404 — a step expecting them is testing an endpoint that no longer exists.
- A disposable account whose token is captured **before** it is banned (needed for step 5).

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Search/filter/direct-open a user and inspect profile, current capacity, and usage | Row/detail identity agrees; sensitive fields are minimized; usage-vs-limit is readable. |
| 2 | Set capacity (`PUT .../tier/capacity`) to 0, then 1, then N≥2, repeating one of the valid calls | Each value persists once and `GET .../tier` reflects it; 0 shows Free, 1 Pro, N Special with every consumption limit multiplied by N while cooldowns, cache TTL, ad-free and queue priority stay at Pro's values; repeat is idempotent. Dropping to 0 also winds up a live subscription (CANCELED, ended now, reason on the row); raising capacity never creates or revives one. |
| 3 | Send invalid capacity: `proUnits` `-1` and `101`, `discountPercent` `-1` and `101` | Each answers **400** with a `detail` naming the field and its range (0–100). Nothing is clamped and nothing is written: re-reading `GET .../tier` shows the capacity and discount from before the call, and no subscription was wound up. The backoffice shows the server's sentence, not a generic failure. |
| 4 | Edit the discount alone (valid, then out of range) from the plan modal | A valid discount persists and never changes limits; an invalid one is refused with the server's message and the stored discount is unchanged. |
| 5 | Block a user (`PATCH .../status?status=BANNED`) and replay a token issued **before** the ban | Every authenticated call with that token answers **401** immediately — no sign-out, rotation or restart needed — including `GET /api/auth/me` and `POST /api/auth/refresh`. Public/guest reads with the same token still answer 200 (a ban ends the session, it does not close the catalogue). Signing in again answers **403** with a `detail` saying the account is blocked. `INACTIVE` behaves the same as `BANNED`; setting `ACTIVE` again makes the same token work. An invalid status value is 400. |
| 6 | In `TierPlansTab`, edit a global tier-plan limit definition (`PUT /admin/tier-plans`) or toggle enable/disable | Change persists and applies immediately to every user on that tier — a fleet-wide effect, not per-user. |
| 7 | Attempt capacity/ban APIs as rentals user and anonymously, then re-open a second account | Anonymous is 401 and a non-admin token is 403; no state or cached detail crosses between users. |

### Pass criteria

- Capacity assignment (including Special as N× Pro), invalid-value refusal with nothing written, ban taking effect on already-issued tokens, global tier-plan edits, roles, and cross-user isolation are correct and auditable.

## `QA-BACKOFFICE-016` — AI settings, providers, training, relevance, and cost propagate safely

| Field | Value |
|---|---|
| Requirement/scenario | `/ai`; AI settings/training/relevance APIs |
| Priority | `P0` |
| Type | Configuration / AI quality / Security |
| Execution | Manual plus deterministic service fixtures |

### Objective

Verify global/plan AI configuration, provider secrets, samples, relevance policy, timeout, and cost views.

### Preconditions and data

- Global and plan overrides, valid/invalid model/provider, masked secret, training sample, golden query.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Read/edit settings with invalid bounds then valid values | Validation is field-specific; secret is never returned/logged; saved version round-trips. |
| 2 | Add/edit/delete training sample and relevance rule | Target identity/version persists and unauthorized input is rejected. |
| 3 | Run golden Chat/Search under global and plan override, timeout, and provider failure | Effective config is correctly scoped; fallback/error follows policy; no runaway retry. |
| 4 | Inspect cost/usage, restore configuration, and rerun | Metrics attribute intended provider/model; restoration returns baseline behavior. |

### Pass criteria

- AI config is validated, secret-safe, scoped, observable, reversible, and behaviorally verified.

## `QA-BACKOFFICE-017` — Health, cache, inspection, and refresh tools are truthful and idempotent

| Field | Value |
|---|---|
| Requirement/scenario | `/catalog-health`; provider health, home cache, inspection, refresh APIs |
| Priority | `P0` |
| Type | Operations / Observability / Integration |
| Execution | Manual with controlled provider state |

### Objective

Verify operational tools report source state and trigger bounded, authorized actions.

### Preconditions and data

- Healthy/degraded/blocked providers, stale/fresh cache, known search request, pending/completed price refresh.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Inspect provider/catalog health and a search request | Status, timestamps, causes, candidates, and source identity match controlled state. |
| 2 | Clear/warm home cache and verify Storefront | Scope is explicit; healthy keys are not over-cleared; rebuilt content matches source. |
| 3 | Queue/retry/cancel price refresh and poll completion | One bounded job exists per idempotency key; status advances truthfully. |
| 4 | Simulate provider failure/recovery and unauthorized trigger | UI reflects transition; dangerous action is confirmed; rentals role is denied. |

### Pass criteria

- Observability is truthful and operational mutations are scoped, authorized, and idempotent.

## `QA-BACKOFFICE-018` — File and media controls reject unsafe content and ownership violations

| Field | Value |
|---|---|
| Requirement/scenario | File API usage across Products/Shorts/settings |
| Priority | `P0` |
| Type | Security / Functional / Data integrity |
| Execution | Manual plus API fixture |

### Objective

Verify local/from-URL upload, preview, listing, replacement, and deletion at Backoffice integration points.

### Preconditions and data

- Valid image/video, oversized/mismatched executable, traversal name, private/loopback URL, two owners.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Upload supported and unsupported files | Content/size/type/name validation uses bytes, not filename alone; invalid input persists nothing. |
| 2 | Import from safe and private/redirecting URLs | Only allow-listed HTTP(S) source is fetched with bounded size/time; SSRF paths are blocked. |
| 3 | Preview/list/replace attached media and reload entity | Correct asset/metadata round-trips; failed replacement preserves prior attachment. |
| 4 | Attempt cross-owner read/delete and confirm valid delete | Unauthorized access is denied; valid delete affects one asset and leaves unrelated files. |

### Pass criteria

- Upload, remote fetch, ownership, replacement, preview, and deletion are safe and atomic.

## `QA-BACKOFFICE-019` — Every page supports direct route, reload, history, and role policy

| Field | Value |
|---|---|
| Requirement/scenario | All 18 `ActivePage` values, including `/chat-config` |
| Priority | `P0` |
| Type | Routing / Authorization / Regression |
| Execution | Manual; Playwright candidate |

### Objective

Prove navigation entries and route parsing have one complete source of truth.

### Preconditions and data

- Admin and rentals sessions; valid nested product/rental state; unknown route.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Direct-open and reload each traced page URL, especially `/chat-config` | Requested page remains selected and rendered; no fallback to Products or blank page. |
| 2 | Navigate across all entries and use browser Back/Forward | URL, selected nav, page, filters, and opened entity agree. |
| 3 | Open unknown path and admin path as rentals user | Unknown route has deterministic fallback; rentals role is restricted to Rentals server-side. |
| 4 | Expire session on a heavy page, sign in, and resume | Private page/data disappears; safe intended page resumes once after auth. |

### Pass criteria

- All 18 pages pass direct/reload/history; current static omission of `chat-config` must be fixed before PASS.

## `QA-BACKOFFICE-020` — Loading, empty, partial, concurrency, and errors recover safely

| Field | Value |
|---|---|
| Requirement/scenario | Cross-page resilience contract |
| Priority | `P0` |
| Type | Resilience / UX / Security |
| Execution | Manual with API interception |

### Objective

Apply deterministic async and error behavior to every Backoffice page.

### Preconditions and data

- Slow, empty, partial, offline, timeout, concurrent 401, 403, 404, 409, 422, 429, and 5xx fixtures.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Load every page slowly and empty | Stable progress/skeleton and resource-specific empty state appear without layout jump. |
| 2 | Return partial/error and retry reads/writes | Healthy data remains; one retry makes one request; mutations are not duplicated. |
| 3 | Trigger concurrent 401s and permission/conflict/validation/quota responses | One auth recovery occurs; distinct status gets specific safe message/action. |
| 4 | Change filter/page while earlier request is delayed | Stale response is aborted/ignored and cannot overwrite current selection. |

### Pass criteria

- All pages recover deterministically without stale data, duplicate writes, secret exposure, or toast storms.

## `QA-BACKOFFICE-021` — Keyboard, focus, responsive layout, and destructive UX are accessible

| Field | Value |
|---|---|
| Requirement/scenario | Backoffice accessibility and responsive release gate |
| Priority | `P1` |
| Type | Accessibility / Responsive / UX |
| Execution | Manual at 1280px and 768px, keyboard and screen reader |

### Objective

Verify all operational work is usable without a mouse and remains safe at supported widths.

### Preconditions and data

- Keyboard, screen reader, 200% zoom, reduced motion, long values, large tables/forms.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Navigate login, sidebar, table, paging, menu, form, dialog, and toast by keyboard | Focus order/indicator is visible; no trap; names/roles/values are announced. |
| 2 | Open edit/destructive dialogs and produce validation/server errors | Initial/returned focus is correct; errors are associated; destructive target is named and confirmed. |
| 3 | Test 200% zoom and 768px with long content | Primary actions/columns are reachable with deliberate scrolling and no clipped modal. |
| 4 | Check contrast, icon-only controls, status semantics, and reduced motion | Text/status is not color-only; controls have labels; animation is nonessential. |

### Pass criteria

- Core operations meet keyboard, focus, label, error, contrast, zoom, and confirmation expectations.

## `QA-BACKOFFICE-022` — Stores page store-routing and Arabic-support configuration drive live search

| Field | Value |
|---|---|
| Requirement/scenario | `/stores` (`StoresPage`); store routing, localization, and enable/disable APIs |
| Priority | `P0` |
| Type | Functional / Integration / Data integrity |
| Execution | Manual with Search verification |

### Objective

Verify a store's routing and localization config changes live search dispatch and backfill scraping, not just presence.

### Preconditions and data

- Stores with/without `generalProvider`, `supportsArabic` off, per-category and `marketSegment` routing, logo/miniLogo, delivery windows; duplicate/invalid code; AR and EN search queries.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Enable `generalProvider` on a scoped store and save | The category list is cleared (`categories: []`) and the store is treated as all-categories in search dispatch. |
| 2 | Set `supportsArabic` and run a subsequent AR search | Title_ar backfill scraping is triggered for that store only; EN behavior is unchanged. |
| 3 | Edit per-category routing / `marketSegment` and run a matching Search | Live dispatch routes the query to the configured store per the saved routing/segment. |
| 4 | Edit `logoUrl`/`miniLogoUrl` and a delivery window, then reload | Values round-trip exactly with no partial persistence. |
| 5 | Disable the store and drive new search traffic | New traffic follows policy without erasing historical identity/offers. |
| 6 | Save an invalid or duplicate store code | Conflict/validation is specific and nothing persists. |

### Pass criteria

- Store routing, `generalProvider`, `supportsArabic` backfill, localization assets, disablement, and uniqueness are validated and prove downstream search/scraping effects.

## `QA-BACKOFFICE-023` — Chat Config page manages all option groups and wizard questions with propagation

| Field | Value |
|---|---|
| Requirement/scenario | `/chat-config` (`ChatConfigPage`); option-group and wizard-question APIs |
| Priority | `P1` |
| Type | Functional / Configuration / Integration |
| Execution | Manual |

### Objective

Verify CRUD/reorder/activation across all five option groups plus wizard questions, and confirm they propagate to storefront/mobile/chat.

### Preconditions and data

- Existing `starter_hint`, `clarification_hint`, `quick_action` (icon + URL), `intent`, `faq` entries; wizard questions; invalid and valid values; baseline snapshot.
- Known defect BACKOFFICE-ROUTE-01: `chat-config` is missing from `ALL_PAGES`, so a direct `/chat-config` reload falls back to Products.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | For each of the five option groups, create/edit/sort/activate/deactivate/delete with invalid then valid values | Invalid rejected; valid persists once with the saved order and active flag. |
| 2 | Edit a `quick_action` (icon + URL) and check the storefront quick actions and mobile radial menu | The updated icon/URL propagates to both storefront quick actions and the mobile radial menu. |
| 3 | Open the "Wizard questions" tab and CRUD a wizard question | The chat clarification wizard reflects the added/edited question. |
| 4 | Restore the baseline configuration | Original entries, order, and active flags are returned. |
| 5 | Reload `/chat-config` directly | Cross-reference BACKOFFICE-ROUTE-01: the page currently falls back to Products until the route defect is fixed. |

### Pass criteria

- All five option groups and wizard questions support validated CRUD/reorder/activation, quick_action edits propagate to storefront/mobile, wizard edits reach the chat, and the route defect is cross-referenced.
