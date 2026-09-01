# Platform and Storefront — Detailed Remaining QA Scenarios

[Platform plan](../plan.md) · [Scenario inventory](../../scenario-inventory.md) ·
[Test-case template](../../templates/test-case-template.md)

## `QA-PLATFORM-001` — Representative lazy routes load without chunk failures

| Field | Value |
|---|---|
| Requirement/scenario | `PLATFORM-F6`, planned `PLATFORM-UI-01` |
| Priority | P2 |
| Type | UI integration, regression, performance |
| Execution | Planned automation |

### Objective

Verify that route-level code splitting remains executable at runtime and that map/chart dependencies
are fetched only when their route or feature is opened.

### Preconditions

1. Build/start the production-like storefront with a clean browser cache.
2. Intercept `/api/**` with stable fixtures and seed an authenticated user for protected routes.
3. Fail the case on `pageerror`, visible error boundary, or failed JavaScript request.

### Test data

| Route group | Route | Fixture/result |
|---|---|---|
| Public/legal | `/pricing` | Pricing response and heading |
| Discovery | `/coupons` | One active coupon |
| Authenticated | `/plans` | One user plan |
| Product/chart | `/product/{id}` | Product with price history |
| Map/profile | `/edit-profile` | User profile with coordinates |

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Load `/pricing` directly | Pricing surface renders; no unrelated plan/map/chart chunk fails |
| 2 | Load `/coupons` directly | Coupon fixture renders once; no full-page error boundary |
| 3 | Seed auth and load `/plans` directly | Plans surface renders the seeded plan without redirect loop |
| 4 | Load product detail and open price history | Product then chart render; chart chunk loads on demand |
| 5 | Load edit profile and open location picker | Profile then map render; Leaflet JS/CSS load only now |
| 6 | Review console and failed requests for all rows | No chunk, module, CSS, or uncaught runtime error exists |

### Pass criteria

- Every representative route renders and lazy dependencies are loaded no earlier than needed.

### Automation note

Implement as one parameterized Playwright suite with shared API fixtures.

## `QA-PLATFORM-002` — FastAPI lifespan executes startup and cleanup policy

| Field | Value |
|---|---|
| Requirement/scenario | `PLATFORM-F3`, planned `PLATFORM-PY-01` |
| Priority | P3 |
| Type | Service integration, lifecycle |
| Execution | Planned automation |

### Objective

Verify schema setup is conditional and connection-pool cleanup always runs exactly once when the
FastAPI application lifespan exits.

### Preconditions

1. Use `with TestClient(main.app)` so lifespan is actually entered.
2. Mock `feedback_store.ensure_schema` and `feedback_store.close_pool`; do not connect to a live DB.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Enter/exit client with empty `DATABASE_URL` | `ensure_schema` is not called; health works; `close_pool` runs once |
| 2 | Enter/exit a fresh client with configured `DATABASE_URL` | `ensure_schema` and `close_pool` each run once |
| 3 | Make `ensure_schema` raise and enter the client | Warning policy allows application startup; health remains available |
| 4 | Exit after the setup exception | `close_pool` still runs once; original setup failure is not converted into a teardown failure |

### Pass criteria

- All call counts and availability expectations pass without deprecation warnings.

## `QA-PLATFORM-003` — Sign-in and profile/address changes persist safely

| Field | Value |
|---|---|
| Requirement/scenario | `PLATFORM-A5` |
| Priority | P1 |
| Type | End-to-end functional, security |
| Execution | Partial/manual release case |

### Objective

Verify safe protected-route sign-in, profile/address persistence, reload, and sign-out isolation.

### Preconditions

1. Use a disposable user and record original profile/address values.
2. OTP dev exposure may be enabled only in the local test environment.

### Test data

| Field | Value |
|---|---|
| Name | `QA Profile User` |
| Address | Valid in-zone test address and coordinates |
| Return route | `/plans` or `/favorites` |

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open a protected route signed out | Sign-in is required; intended return route is preserved safely |
| 2 | Complete sign-in | One authenticated session is stored and the intended route resumes |
| 3 | Edit name/address/location and save | One patch request succeeds; success state appears; no duplicate save |
| 4 | Hard reload and reopen profile | Saved values and service-zone state persist |
| 5 | Sign out, then revisit the protected route | Token/user state clears and protected data is not visible |

### Pass criteria

- Auth transition, return route, persistence, and sign-out isolation all pass.

### Cleanup

- Restore profile data or delete the disposable user.

## `QA-PLATFORM-004` — Favorite lifecycle remains consistent across product and list views

| Field | Value |
|---|---|
| Requirement/scenario | `PLATFORM-B4` |
| Priority | P2 |
| Type | UI/API integration |
| Execution | Partial/manual release case |

### Objective

Verify favorites remain idempotent and synchronized across product, list, reload, and API failure.

### Preconditions

1. Sign in as a user with an empty favorites list.
2. Use a stable catalog product.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open product detail and select Favorite rapidly twice | At most one persisted favorite exists; UI settles selected |
| 2 | Reload product detail | Favorite remains selected |
| 3 | Open `/favorites` | Product appears once with correct title/image/navigation |
| 4 | Remove from favorites | Product disappears and favorite ids update |
| 5 | Return to product detail | Favorite is unselected |
| 6 | Force add/remove API failures in a controlled pass | Optimistic UI rolls back and presents recoverable feedback |

### Pass criteria

- UI and persisted favorite state agree after every navigation/reload/failure.

## `QA-PLATFORM-005` — Direct plan UI mutation is persisted exactly once

| Field | Value |
|---|---|
| Requirement/scenario | `PLATFORM-C5` |
| Priority | P1 |
| Type | End-to-end integration |
| Execution | Partial/manual release case |

### Objective

Verify a directly created plan and item mutation persist exactly once and remain owner-scoped.

### Preconditions

1. Sign in as a disposable user with no active plan fixture of the chosen title.

### Test data

| Name | Value |
|---|---|
| Plan title | `QA Direct Plan <timestamp>` |
| Item | `Apple AirPods Pro 2` |

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open `/plans` directly | Lazy route renders without error and correct empty/list state appears |
| 2 | Create the plan with one click | Exactly one plan row is created and detail opens |
| 3 | Add the item and wait for completion | Exactly one item exists; loading resolves; duplicate requests do not occur |
| 4 | Change item status and add a note/comment | Mutations persist and current UI updates |
| 5 | Hard reload detail | Plan, item status, and note remain correct |
| 6 | Sign in as another user and request the plan URL | Foreign plan content is denied/not exposed |

### Pass criteria

- Plan/item/note state persists exactly once after reload and remains inaccessible to another user.

### Cleanup

- Delete the disposable plan.

## `QA-PLATFORM-006` — Try/Rent disabled and coming-soon modes expose no broken booking path

| Field | Value |
|---|---|
| Requirement/scenario | `PLATFORM-D2` |
| Priority | P1 |
| Type | Configuration, UI integration |
| Execution | Partial/manual release case |

### Objective

Verify disabled and coming-soon Try/Rent modes expose truthful copy and no usable mutation path.

### Preconditions

1. Ability to set and restore local Try/Rent service modes.
2. Use a product that would be rentable when enabled.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Set both modes `DISABLED`; visit `/try`, `/rent`, and product detail | Disabled messaging/navigation is coherent; no actionable booking CTA reaches a broken form |
| 2 | Ask Chat to browse/book rentals | Chat respects disabled state and offers a valid alternative |
| 3 | Set one mode `COMING_SOON`; repeat routes and Chat | Coming-soon copy is shown for that mode; no request can be confirmed |
| 4 | Inspect network | No rental mutation request occurs from disabled/coming-soon UI |

### Pass criteria

- Both modes, routes, product actions, and Chat expose no broken or unauthorized booking mutation.

### Cleanup

- Restore original service modes.

## `QA-PLATFORM-007` — Enabled booking creates one correctly typed rental

| Field | Value |
|---|---|
| Requirement/scenario | `PLATFORM-D3` |
| Priority | P1 |
| Type | End-to-end integration |
| Execution | Partial/manual live case |

### Objective

Verify an enabled Try/Rent booking validates availability and creates one correctly typed rental record.

### Preconditions

1. Enable the selected Try or Rent mode locally and sign in with a complete in-zone address.
2. Use an available rentable product/date fixture.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open product detail and choose Try or Rent | Booking route opens with correct product and experience type |
| 2 | Select available date/time/address | Validation accepts available values and rejects incomplete/blocked values |
| 3 | Confirm once, including a rapid second click | One rental request is created; confirmation shows one id |
| 4 | Open `/my-rentals` and correct tab | New booking appears once with correct type/status |
| 5 | Open detail | Product, schedule, address, and status match the submitted request |

### Pass criteria

- Validation, double-submit protection, list/detail identity, type, schedule, address, and status pass.

### Cleanup

- Cancel/delete test booking if supported and restore service modes.

## `QA-PLATFORM-008` — Price-drop notification opens the correct destination and read state

| Field | Value |
|---|---|
| Requirement/scenario | `PLATFORM-E5` |
| Priority | P1 |
| Type | End-to-end notification/push |
| Execution | Partial/manual live case |

### Objective

Verify a qualifying price drop creates one owned notification with correct deep link, read state, and deduplication.

### Preconditions

1. Sign in as a user with notification preferences enabled and a tracked product/plan item.
2. Browser push permission and VAPID configuration are valid when testing push.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Trigger a price drop above the configured threshold | Exactly one notification row is created; allowed push channel sends once |
| 2 | Open notification center | Unread badge/count and localized notification content are correct |
| 3 | Select the notification | Correct product/plan deep link opens and belongs to current user |
| 4 | Return to notification center | Selected notification is read and counts agree |
| 5 | Trigger the same price again, then a deeper qualifying drop | Duplicate is suppressed; deeper drop follows the re-alert policy |

### Pass criteria

- Delivery, destination, ownership, localization, read state, and deduplication all pass.
