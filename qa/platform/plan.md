# Platform + Storefront — Integration Test Plan

[Scenario inventory](../scenario-inventory.md) · [Strategy](../strategy.md) ·
[Coverage traceability](../coverage-traceability.md) ·
[Detailed remaining QA cases](scenarios/remaining-cases.md) ·
[Web EN/AR cases](scenarios/web-en-ar-cases.md) ·
[API gap cases](scenarios/api-gap-cases.md) · [Issues](../issues.md)

Canonical scenario IDs use the `PLATFORM-` prefix: table row `F6` is `PLATFORM-F6`.

Authoritative plan for product flows outside the dedicated Chat and Search plans. It covers security,
catalog, favorites, plans, rentals, notifications/push, coupons, usage, direct storefront routes, and
service/build health. The goal is a small integration-first gate, not browser automation for every CRUD
endpoint.

## Environment

- Java integration tests use the real Spring context, Flyway migrations, and PostgreSQL Testcontainers.
- Python deterministic tests run from `services/product_search/.venv` and must not contact live stores.
- Storefront browser tests run through Playwright with controlled API responses.
- Live notification/push checks require a real browser permission grant and a valid VAPID configuration.
- Try/Rent UI expectations must follow the deployed `rentalMode`; `DISABLED` and `COMING_SOON` are valid
  product states and are not treated as test failures.

For manual/live scenarios record the application revision, user identity class, browser/viewport,
expected vs actual result, relevant API response, console error, and screenshot when visual.

Statuses used below:

- `AUTOMATED` — named evidence runs in the default deterministic gate.
- `PARTIAL` — the backend contract is automated but a small user-visible release check remains.
- `PLANNED` — valuable deterministic automation is still missing.

## A. Authentication, identity, and authorization

| ID | Status | Scenario | Steps | Expected / evidence |
|---|---|---|---|---|
| A1 | AUTOMATED | Route security matrix | Call public, user, admin, and internal endpoints with no token, a bad token, user token, admin token, and internal secret | Only the intended identity class succeeds; `SecurityIntegrationTest` |
| A2 | AUTOMATED | Ownership isolation | User B reads or mutates user A's plan/favorites/notifications | Request is denied or returns no foreign data; `SecurityIntegrationTest`, `ShoppingPlanApiTest`, `FavoritesApiTest`, `NotificationApiTest` |
| A3 | AUTOMATED | OTP safety | Request OTP normally, then submit repeated incorrect OTPs | OTP is not echoed and brute-force attempts lock out; `SecurityIntegrationTest` |
| A4 | AUTOMATED | Client identity spoofing | Send another `userId` in a user request body/query | Server uses the JWT identity and ignores the supplied id; `SecurityIntegrationTest`, `UsageApiTest` |
| A5 | PARTIAL | Sign-in/profile round trip | Sign in, edit profile/address, reload, then sign out | Profile persists, protected screens become available, sign-out removes access; API/security boundaries are automated, one live storefront pass remains |

## B. Catalog, favorites, and coupons

| ID | Status | Scenario | Steps | Expected / evidence |
|---|---|---|---|---|
| B1 | AUTOMATED | Public catalog | List categories/products, filter by category, fetch known and unknown product ids | Public reads work, filtering is correct, unknown id is 404; `ProductCatalogApiTest` |
| B2 | AUTOMATED | Favorite lifecycle | Add the same product twice, list ids/items, remove it, repeat with another user | Add is idempotent and data is user-scoped; `FavoritesApiTest` |
| B3 | AUTOMATED | Coupon lifecycle | Publicly list coupons; create/update/delete as admin | Reads and admin mutations preserve the contract; `CouponApiTest` plus security tests |
| B4 | PARTIAL | Storefront saved-product journey | Open product detail, favorite it, open `/favorites`, then remove it | UI state and persisted list agree after reload; backend contract is automated, one release smoke remains |

## C. Plans, collaboration, and savings

| ID | Status | Scenario | Steps | Expected / evidence |
|---|---|---|---|---|
| C1 | AUTOMATED | Plan CRUD and ownership | Create/list/read/update/delete a plan as owner, repeat mutations as outsider | Owner succeeds; outsider is denied; `ShoppingPlanApiTest` |
| C2 | AUTOMATED | Plan item workflow | Add item, update status, comment, remove item, and send invalid payloads | State persists and validation rejects missing fields; `ShoppingPlanApiTest` |
| C3 | AUTOMATED | Members and invite validation | List members, invite without contact, fetch unknown invite | Member view is owner-scoped; invalid/unknown input returns the expected 4xx; `ShoppingPlanApiTest` |
| C4 | AUTOMATED | Savings snapshots | Link an offer, mark purchased, undo, simulate a price rise, and query another owner | Baseline/final prices and non-negative savings are correct and owner-scoped; `SavingsIntegrationTest` |
| C5 | PARTIAL | Direct plans UI | Open `/plans`, create/open a plan, mutate an item, reload | Lazy route loads, UI reflects persisted state, no duplicate mutation; Chat-driven plan creation has browser coverage, direct route remains a release smoke |

## D. Rentals and Try/Rent modes

| ID | Status | Scenario | Steps | Expected / evidence |
|---|---|---|---|---|
| D1 | AUTOMATED | Rental request API | Submit authenticated Rent and Try requests, invalid type, missing query, then list with pagination | Auth and validation hold; invalid type follows documented fallback; pagination is stable; `RentalRequestApiTest` |
| D2 | PARTIAL | Disabled/coming-soon UI | Open `/try`, `/rent`, product detail, and booking entry under each non-enabled mode | No unusable booking path is exposed; copy matches the configured mode |
| D3 | PARTIAL | Enabled booking journey | With rentals enabled, choose product/type/date/address, confirm, then open `/my-rentals` and detail | One booking is created and appears under the correct tab; backend request API is automated, full browser booking remains live/manual |

## E. Notifications, price tracking, and push

| ID | Status | Scenario | Steps | Expected / evidence |
|---|---|---|---|---|
| E1 | AUTOMATED | Notification read lifecycle | List as user, mark one/all read, request unknown id, repeat as another user | Counts/read state are correct, unknown id is 404, data is user-scoped; `NotificationApiTest` |
| E2 | AUTOMATED | Price-drop rules | Apply small/large/repeated/deeper drops and a price rise | Thresholds, drop flag, deduplication, and re-alert behavior are correct; `PriceTrackingIntegrationTest` |
| E3 | AUTOMATED | Preference-aware delivery | Test in-app+push, opt-out, and push-only users in EN/AR | Only allowed channels receive messages; push has localized text and deep link; `PriceTrackingIntegrationTest` |
| E4 | AUTOMATED | Push subscription API | Subscribe, validate missing fields, resubscribe unknown endpoint, unsubscribe twice | Validation holds and unsubscribe is idempotent; `PushApiTest` |
| E5 | PARTIAL | Browser notification journey | Trigger a price drop, open notification center, follow its deep link, mark read | Badge/list/read state and destination are correct; server pipeline is automated, browser permission/delivery remains a live pass |

## F. Usage, service lifecycle, and quality gates

| ID | Status | Scenario | Steps | Expected / evidence |
|---|---|---|---|---|
| F1 | AUTOMATED | Usage visibility and identity | Read guest limits/tier plans; read authenticated usage; pass a legacy user id | Public metadata works, own usage is returned, supplied identity is ignored; `UsageApiTest` |
| F2 | AUTOMATED | Python deterministic suite | Run non-live pytest marker | Classifier/API/parser fixtures pass without network; currently 77 pass and 5 live canaries are deselected |
| F3 | PLANNED | FastAPI lifespan execution | Enter/exit `TestClient` with DB configured and unconfigured | Schema setup runs only when configured; pool cleanup runs once even after failure; add `PLATFORM-PY-01` |
| F4 | AUTOMATED | Storefront static gate | Run lint | Zero errors and warning count stays at or below the configured baseline |
| F5 | AUTOMATED | Storefront build budget | Run production build | TypeScript/Vite build succeeds and every JavaScript chunk is at most 500 kB |
| F6 | PLANNED | Lazy-route runtime matrix | Directly visit representative public, authenticated, map, and chart routes with controlled APIs | Route renders, dynamic chunk loads, and no console/chunk error occurs; add `PLATFORM-UI-01` |

## Missing deterministic flows to add next

### PLATFORM-UI-01 — Representative lazy-route loading smoke

Use one parameterized Playwright test rather than one test per route:

| Route group | Representative route | Minimum assertion |
|---|---|---|
| Public/legal | `/pricing` | Page heading visible; no console or failed chunk request |
| Discovery | `/coupons` | Coupon surface renders from a controlled response |
| Authenticated | `/plans` | Seeded user sees the plans surface |
| Product/chart | `/product/{id}` | Product detail renders; price-history module can open |
| Map/profile | `/edit-profile` | Location picker module loads only after the route is visited |

Intercept `/api/**`, fail the test on `pageerror`, failed `script` requests, or a visible error boundary.
This proves the route splitting without coupling the test to live content.

### PLATFORM-PY-01 — FastAPI lifespan contract

Create a focused test using `with TestClient(main.app)`:

1. With `DATABASE_URL` empty, assert schema setup is not called and pool cleanup runs once.
2. With `DATABASE_URL` set, assert schema setup runs once and cleanup runs once.
3. Make schema setup raise; assert startup remains available by policy and cleanup still runs.

Keep scraper/network calls mocked. This is a lifecycle contract test, not another endpoint suite.

## Deterministic commands

```bash
./gradlew :services:rafeeqy-service:test

cd services/product_search
.venv/bin/pytest -q -m "not live"
cd ../..

pnpm --dir apps/storefront test
pnpm --dir apps/storefront lint
pnpm --dir apps/storefront build
pnpm --dir apps/storefront test:e2e
```

## Small live release gate

Run after deterministic checks pass:

1. Sign in, edit profile/address, reload, and sign out.
2. Favorite one product and confirm it appears under `/favorites` after reload.
3. Create/open one plan and update one item from the direct plans route.
4. If Try/Rent is enabled, complete one booking; otherwise verify its disabled/coming-soon UX.
5. Trigger one price-drop notification and follow its deep link on a push-capable browser.
6. Open representative lazy routes and confirm no chunk-load or console errors after deployment.

Do not repeat all backend CRUD cases manually; the integration suite already owns those contracts.
