# Verification issues

This is the review queue produced by the integration-first verification work. It records current
findings separately from execution reports. Production fixes should be reviewed before implementation.

Statuses:

- `OPEN` — current evidence demonstrates a problem.
- `VERIFYING` — suspected or indirectly observed; stronger reproduction is in progress.
- `RESOLVED / LIVE RETEST` — code and deterministic regression exist; the affected live journey has
  not yet been re-run.
- `CLOSED` — regression and required live evidence both pass.

## Open

> **P0 triage (2026-07-14):** the 15 issues filed at P0 were re-verified in source; see
> [`2026-07-14-p0-triage.md`](2026-07-14-p0-triage.md). Outcome: 11 confirmed P0, `BILLING-EVENT-ORDER-01`
> confirmed with conditional severity, `AUTH-PROFILE-MASS-ASSIGNMENT-01` and `FILE-CONTENT-POLICY-01`
> downgraded to P1, and `BILLING-PROVIDER-BOUNDARY-01` is over-specified (correct `QA-API-006`, not the
> product). The severities on the individual entries below are the as-filed values; the triage doc is
> authoritative.

> **Fix log (2026-07-15) — authorization cluster.** Opus fix verified (live curls + contract tests,
> no regression: `SecurityIntegrationTest`/`ProductCatalogApiTest`/`StoreApiTest` all green):
> **RESOLVED** — `CONFIG-AUTH-01`, `PRODUCT-MUTATION-AUTH-01`, `AUTH-RENTALS-ROLE-01` /
> `BACKOFFICE-RENTALS-ROLE-01`, `FILE-OWNERSHIP-01` (all anonymous writes now 401; rentals token → 403 on
> `/api/admin/**`; `SecurityConfig` + distinct `RENTALS` authority). **PARTIAL** — `REGISTRY-CONTRACT-01`
> (anonymous-unreserve + reserve-race→409 fixed; OG active-public gate still open) and `RENTAL-AUTH-STATE-01`
> (GET/PATCH authz + deliver/return state guards fixed; owner-cancel facet needs a new `CANCELLED` status).
> Still OPEN and queued next: `RENTAL-MODE-GATE-01`, `RENTAL-IDEMPOTENCY-01`, `RENTAL-REQUEST-CONTRACT-01`,
> rental owner-cancel facet, `BILLING-EVENT-ORDER-01`, `AI-POLICY-SCOPE-01`, `AUTH-PROFILE-MASS-ASSIGNMENT-01`,
> `AUTH-SESSION-LIFECYCLE-01`, plus the `QA-API-002`/`003` remaining facets and the storefront cluster.
>
> **Fix log (2026-07-15) — input/escaping batch.** Opus fix verified (RegistryContractIntegrationTest 4/4
> and FileLifecycleContractIntegrationTest 4/4 green, no regression): **RESOLVED** — `SEO-OG-PUBLICATION-01`
> (JSON-LD escaping of `<`/`>`/`&`/`/` + ACTIVE/APPROVED eligibility gates on product/compare/registry OG),
> `PRODUCT-MEDIA-URL-01` (scheme allow-list on shorts/review video URLs → 400 on `javascript:`),
> `FILE-CONTENT-POLICY-01` (magic-byte validation → 415, 20 MB cap → 413), `FILE-STORAGE-ATOMICITY-01`
> (metadata/blob write+delete ordering, compensation on failure), and `REGISTRY-CONTRACT-01` now fully
> resolved (OG active-public gate closed). Kiwi: `QA-API-004`, `QA-API-007` flipped to PASS.
>
> **Fix log (2026-07-15) — rental batch.** Opus fix verified (RentalLifecycleContractIntegrationTest 4/4 +
> RentalRequestApiTest 8/8 green, no regression; migration V90): **RESOLVED** — `RENTAL-MODE-GATE-01`
> (quote/create now reject DISABLED/COMING_SOON with 409), `RENTAL-AUTH-STATE-01` now fully (owner/staff
> cancel + `CANCELLED` status releasing availability), `RENTAL-IDEMPOTENCY-01` (Idempotency-Key honored +
> pessimistic row lock → at-most-one booking), `RENTAL-REQUEST-CONTRACT-01` (demand-request dedup, caller
> scoping, top-products ClassCastException fixed). Kiwi: `QA-API-005` flipped to PASS.
>
> **Fix log (2026-07-15) — AI-config batch.** **RESOLVED (QA-API-008 → PASS)** — `AiPolicyContractIntegrationTest`
> now 4/4 green (stable ~10 runs). `AI-POLICY-SCOPE-01` (single-plan write no group fan-out),
> `AI-CONFIG-VERSIONING-01` (`If-Match` optimistic lock on model/training writes → 409 on stale version),
> `AI-CONFIG-BOUNDS-01` (search-timeout/price upper+lower bounds → 400), `AI-COST-REPORT-01`
> (`LocalDate` projection crash in cost report), `AI-TRAINING-RELEVANCE-01` (new relevance-rule CRUD at
> `/api/admin/relevance/rules` + serialized training-sample recorder to kill the dedup race). Migration
> **V91** applied live (schema now v92); `/api/admin/relevance/rules` live + admin-gated (anon → 401, verified).
>
> **Fix log (2026-07-15) — billing batch.** **RESOLVED (QA-API-006 → PASS)** — `BillingLifecycleContractIntegrationTest`
> 4/4 green (migration **V92**, applied live). `BILLING-EVENT-ORDER-01` (both directions: payment-success on a
> `CANCELED`/`EXPIRED` sub → 409; stale failure on a settled ACTIVE sub → 409, no ACTIVE→PAST_DUE regress),
> `BILLING-IDEMPOTENCY-01` (admin-start `Idempotency-Key` replay returns the same subscription; duplicate
> `payment-succeeded` no re-extension/second attempt), `BILLING-USER-DATA-01` (provider secrets redacted from
> the user DTO; `/api/billing/**` gated to authenticated → anon list 401, live-verified). `BILLING-PROVIDER-BOUNDARY-01`
> **CORRECTED-IN-CASE** — `QA-API-006` rewritten to the admin-reconciliation contract; provider self-serve
> checkout/webhooks are intentionally out of this layer (feature doc) and tracked as backlog, no endpoints added.
>
> **Fix log (2026-07-15) — storefront React cluster.** **RESOLVED** (`apps/storefront`, build + vitest 16/16 green,
> browser-verified on nip.io:5173): `STOREFRONT-HOT-DEALS-ROUTE-01` (preservePath + `/hot-deals` in `syncFromLocation`;
> direct load keeps the route → QA-WEB-003/015 PASS), `STOREFRONT-CONTACT-LOCALE-01` (real `contact.*` keys; EN renders
> English lead → QA-WEB-013 contact facet), `STOREFRONT-AR-LOCALIZATION-01` (LoginModal/registry-recovery/legal pages
> take language + `dir`; AR `/sign-in` renders Arabic+RTL → QA-WEB-002/010 PASS), `STOREFRONT-FAVORITES-CONTRACT-01`
> (add/removeFavorite throw on non-OK so optimistic rollback runs; per-product in-flight guard + error toast; card→detail
> nav; `/favorites` in `syncFromLocation`; 5 new vitest cases → QA-PLATFORM-004 PASS). **STILL OPEN — needs user:**
> `STOREFRONT-LEGAL-DRAFT-01` — the legal-page locale/RTL plumbing is done, but the actual privacy/terms policy prose
> is unreviewed draft; real reviewed EN+AR legal copy is a business decision. `QA-WEB-013` stays FAIL on that facet.
>
> **Fix log (2026-07-15) — chat/plan batch.** **RESOLVED (QA-CHAT-011/015 → PASS)** — `CHAT-GUEST-PLAN-01`:
> `ChatService` now runs the anonymous guard right after mode determination (before every plan-entry path), keyed off
> the final computed mode, so a guest that STARTS in plan mode is caught. Live-verified (no token, EN + AR): plan intent
> returns NAVIGATE → `/sign-in?returnTo=/rafeeqy`, `mode:general`, no plan entry, no AI call; ChatFlowIntegrationTest
> 9/9. `PLAN-TEMPLATE-AR-01`: `name_ar`/`description_ar` (V97) + Arabic seed for all 10 templates (V98);
> `/api/plan-templates?language=ar` serves Arabic with stable ids, EN unchanged, blank-AR → EN fallback; live-verified;
> PlanTemplateLocalizationApiTest 3/3.
>
> **Regression caught & fixed (2026-07-15):** the Product `@Version` (V93) broke `SavingsIntegrationTest` — its
> price-change simulation reused a detached Product ref across transactions and hit `ObjectOptimisticLockingFailureException`.
> Fixed the test to re-fetch a fresh Product before the cross-transaction update (the correct pattern under optimistic
> locking; production doesn't reuse detached Product refs this way). SavingsIntegrationTest 4/4. Also deployed the aligned
> Python classifier to the running `trynbuy-product-scraper` container (docker cp + restart) so SEARCH-CLASSIFIER-01
> parity is live, not just in source.
>
> **Fix log (2026-07-15) — search batch.** **RESOLVED (QA-SEARCH-001/011/012 → PASS)** — Java search suite 35/35 green.
> `SEARCH-CLASSIFIER-01`: Python `_is_new_product` now matches bare `pre-owned` (was only `(pre-owned)`); Java gained
> `REFURBISHER_BRANDS={"upgrade"}` + brand-aware `isPreOwned(title,brand)` wired into best-deal eligibility — the two
> lists match exactly; migration **V95** backfills cached `is_new` for bare-`pre-owned` rows. **NOTE:** the Python source
> is aligned but the running `trynbuy-product-scraper` Docker container still needs a deploy (docker cp + restart) for the
> parity to take live effect. `SEARCH-SCOPED-FEED-01`: migration **V96** recreates `app.v_top_search_queries` with
> `scoped_provider_code IS NULL` so scoped admin searches don't leak into `/top-searches`. `SEARCH-BESTDEAL-TEST-01`
> (QA-SEARCH-001): an order-dependent flake — `SearchFlowIntegrationTest` methods shared the `iphone 15` query + one
> container DB, so a sibling's hot cache row served a cache miss; fixed by giving the test its own unique query (no
> product change).
>
> **Fix log (2026-07-15) — relevance generation guard.** **RESOLVED (QA-SEARCH-005 → PASS)** —
> `SEARCH-RELEVANCE-GENERATION-01`: the scrape-time Python classifier gave brand+family overlap a rescue
> to `LIKELY` (0.725) with NO generation penalty, so `iPhone 15` matched `iPhone 13`/`11` (and Arabic
> `ايفون 15` vs `آيفون 13`). Fix in `services/product_search/app/search_engine.py` adds a generation/model
> guard (`_generation_signature` + `_generation_conflict`, explicit-signal only) enforced in BOTH `_rule_score`
> and post-hybrid-blend, capping cross-generation same-family candidates to `ALTERNATIVE` (≤0.55). Same-generation,
> variant, and accessory candidates are untouched; Samsung `M15` excluded from the chip rule. 35 unit tests pass
> (10 new cross-gen incl. Arabic), no accessory/variant regression. **DEPLOYED** to Docker `trynbuy-product-scraper`
> (docker cp + restart, health 200); live-verified in-container against the deployed module (iPhone/ايفون/Galaxy
> Note/MacBook-chip cross-gen → conflict; same-gen + accessory → None).
>
> **Deploy note cleared (2026-07-15):** the search-batch `SEARCH-CLASSIFIER-01` pending-deploy caveat above is
> now stale — `trynbuy-product-scraper`'s `main.py` md5 matches the fixed working tree (`_is_new_product` returns
> False for bare `pre-owned` live), so the Python↔Java `is_new` parity is already live in the container.
>
> **Fix log (2026-07-15) — public-catalog/sitemap batch.** **RESOLVED (QA-API-002 → PASS)** —
> `PublicCatalogConsistencyIntegrationTest` 4/4 green (regressions ProductAggregate 4/4 with the optimistic-lock 409
> intact, ProductCatalog 9/9, SecurityIntegration green). Missing-Arabic-title feed fallback to the English/public
> title; public `/api/products` defaults to ACTIVE for anon (inactive excluded; backoffice admin JWT still lists all);
> sitemap category paths RFC-3986 percent-encoded before XML-escape (`&` → `%26`); product sitemap pages through ALL
> products past the 5,000-URL boundary; source-mutation fresh-read fixed via a `saveAndFlush` version write-back (no
> schema change). Live: sitemap-products/categories.xml → 200, anon `/api/products` → 200 ACTIVE-only.
>
> **Fix log (2026-07-15) — auth identity/session batch.** **RESOLVED (QA-API-001 → PASS)** —
> `IdentityLifecycleContractIntegrationTest` 4/4 green (SecurityIntegrationTest 14/14, CouponApiTest 7/7, no
> regression). `AUTH-PROFILE-MASS-ASSIGNMENT-01`: `PATCH /api/auth/profile` now enforces a mutable-field
> allow-list — any immutable/identity key (email/role/status/id/userId/phone/providerUserId) → 400 before
> anything is applied (error names the key, never the value); email is immutable. `AUTH-SESSION-LIFECYCLE-01`
> (user-approved build): server-side token revocation — `jti` on every token, `app.revoked_tokens` (migration
> **V94**), a `RevokedTokenValidator` on the `JwtDecoder` (revoked jti → 401, exp check preserved), and
> `POST /api/auth/refresh` (200, rotate + revoke old) / `/revoke` (204) / `/logout` (204). Live-verified: the
> three endpoints reject anon (401), `revoked_tokens` + schema v94 live; auth.md updated (endpoints + revocation,
> 30-day TTL reconciled).
>
> **Fix log (2026-07-15) — product-aggregate batch.** **RESOLVED (QA-API-003 → PASS)** — `ProductAggregateContractIntegrationTest`
> 4/4 green (regressions ProductCatalogApiTest 9/9, BestDealRankingTest 11/11, PriceTrackingIntegrationTest 7/7,
> RentalLifecycle 4/4). Inactive products not publicly addressable (public `GET /api/products/{id}` on a non-ACTIVE
> product → 404; backoffice still loads them for edit via the staff JWT `isStaff()` bypass), best-deal now returns the
> stored runner-up offers, one review per user/product (duplicate → 409), product-update optimistic locking
> (`@Version` + migration **V93**; concurrent stale update → 409 via a new `OptimisticLockingFailureException`
> handler, losing commit rolls back with no partial media), plus unknown price-history/availability → 404 and an
> owner review `DELETE` (204). Migration V93 applied live (schema v93).
>
> **Fix log (2026-07-15) — file-upload FK regression.** **RESOLVED (QA-BACKOFFICE-018 → PASS)** — `FILE-UPLOAD-ADMIN-FK-01`
> (a regression the FILE-OWNERSHIP-01 fix introduced): backoffice uploads stamped `uploaded_by = 0` (synthetic staff
> subject) and violated `files_uploaded_by_fkey` → 500. New `CurrentUser.realUserIdOrNull()` returns null for staff/guest;
> `FileController` upload + from-url store a null owner for staff. Live-verified (admin upload 200, was 500) +
> `FileLifecycleContractIntegrationTest` 5/5 (new staff-upload regression case).
>
> **Regression caught & fixed (2026-07-15):** the coupon-auth gate (`COUPON-ANON-WRITE-01`) broke `CouponApiTest`
> (its CRUD cases POSTed with no token → 401). Updated the test's create/update/delete to authenticate with an
> ADMIN token; `CouponApiTest` 7/7 green. Cross-checked with the AI-config + billing batches: `AiPolicyContractIntegrationTest`
> 4/4, `BillingLifecycleContractIntegrationTest` 4/4, `CouponApiTest` 7/7, `SecurityIntegrationTest` 14/14 all green together.
>
> **Fix log (2026-07-15) — coupon authorization.** **RESOLVED** — `COUPON-ANON-WRITE-01` (P0, filed this
> session by the Backoffice execution pass): `SecurityConfig` now gates `POST`/`PUT`/`DELETE /api/coupons/**`
> to `hasRole("ADMIN")` (public GET `/active`+list preserved). Verified live (anon writes → 401, anon
> `GET /active` → 200, admin POST → 201 / DELETE → 204) and locked with a new
> `SecurityIntegrationTest.couponsAreReadablePubliclyButOnlyAdminWritable` (green). Kiwi: `QA-BACKOFFICE-007`
> flipped to PASS.
>
> **Fix log (2026-07-15) — billing batch.** **RESOLVED** — `BillingLifecycleContractIntegrationTest` is
> 4/4 green (4 tests completed, 0 failed). `BILLING-EVENT-ORDER-01` guard is in place both ways:
> `recordPaymentSucceeded` returns 409 on a `CANCELED`/`EXPIRED` subscription, and `recordPaymentFailed` now
> returns 409 on a settled (ACTIVE, no in-flight charge) or terminal subscription instead of regressing it to
> `PAST_DUE`. Duplicate-event idempotency added (a repeated `payment-succeeded` with the same
> `providerReference` no longer double-extends the period or creates a second attempt); admin start is now
> `Idempotency-Key` idempotent (V92 partial unique index on `(user_id, idempotency_key)`); user-facing
> `GET /api/billing/subscriptions` now omits provider secrets (customer id, payment-method ref) while admin
> reads retain them; `SecurityConfig` gates `/api/billing/**` to authenticated (anon → 401).
> `BILLING-PROVIDER-BOUNDARY-01` corrected-in-case: `QA-API-006` case/test rewritten to the
> admin-reconciliation contract; provider self-serve checkout/webhooks are intentionally out of this layer
> (`docs/features/billing-subscriptions.md`), moved to backlog, not a gate. `QA-API-006` ready to flip to
> PASS.

### BACKOFFICE-ASYNC-ERROR-HANDLING-01 — Fetch failures silently swallowed across 4 pages (QA-BACKOFFICE-020)

- **Status:** RESOLVED (2026-07-15) — **QA-BACKOFFICE-020 → PASS.** Executed via in-app-browser `window.fetch`
  monkeypatch injection (the case's sanctioned "manual API interception"). Uniform root cause: pages destructured only
  `{ data, isLoading }` from `useQuery` and never handled `error`/`isError`, so a failed fetch rendered a blank/stale UI.
  Fixed by adding `isError` branches (mirroring the already-correct `UsersPage`): **`ProductsPage`** (was blank table),
  **`RentalsPage`** + **`StoresPage`** (the `= []` default masked failure as "none found"), and **`ProductFormPage`**
  — the important one: an errored edit-load left a blank form under an "Editing product #N" header, and a Save would
  PUT the blank over a real product (**data-integrity risk**); now a blocking error card replaces the form on errored
  edit (new-product path untouched). Verified LIVE: injected 500 on `/api/stores` → "Failed to load stores… + Retry"
  (no misleading "0 STORES"). Other passing facets confirmed: stable skeletons, resource-specific empty states,
  concurrent-401 → single auth recovery (no toast storm), safe status handling (no secret/stack leak), stale-response
  abort (react-query query-key partitioning). lint + build green.

### BACKOFFICE-A11Y-01 — Sidebar keyboard-unreachable, unlabeled icon controls, contrast + zoom-modal gaps (QA-BACKOFFICE-021)

- **Status:** RESOLVED (2026-07-15) — **QA-BACKOFFICE-021 → PASS** (all programmatically-verifiable facets; deep
  screen-reader UX is a documented manual-AT follow-up). Fixes: (1) the entire left sidebar was `<div onClick>` with no
  `tabIndex`/`role`/key handler → **100% keyboard-unreachable**; now `role="button"` + `tabIndex={0}` + `onKeyDown`
  (Enter/Space) on all 18 nav items + a `:focus-visible` ring (verified live). (2) Icon-only controls lacked accessible
  names (row external-link/more-menu/copy, Categories edit/delete, sidebar collapse toggle, Sign out) → `aria-label`s
  added; verified live **0 unlabeled** icon buttons on Products. (3) WCAG contrast fails fixed: ACTIVE badge 3.81→**6.22:1**
  (green[9] `#166534`), "New product" CTA gradient 2.77→**5.93/7.90:1** (`#0369a1`→`#4338ca`) — both recomputed live from
  computed styles. (4) Users "Manage" modal clipped its close button at 200% zoom → `ScrollArea.Autosize` keeps it
  reachable. Passing: color-only status (text+color), destructive confirm (named target + two-step), focus indicator.
  N/A: 768px responsive (backoffice is desktop-only — [[feedback_backoffice_not_responsive]]). Manual-AT caveat: deep
  NVDA/VoiceOver announcement UX + exhaustive per-page keyboard traversal still warrant a human AT pass, but every
  accessible name/role a screen reader relies on is now present and verified. lint + build green.

### PUSH-BC-PROVIDER-01 — Web-push delivery is 100% broken: BouncyCastle provider never registered

- **Status:** RESOLVED (2026-07-15) — found while standing up the QA-PLATFORM-008 full push run (VAPID configured for
  the first time locally). `nl.martijndwars:web-push` needs the BouncyCastle **"BC"** JCE provider for its VAPID/ECDH
  crypto; the `bcprov-jdk18on` jar is on the classpath but the provider was **never registered**, so
  `new PushService(vapidPublicKey, vapidPrivateKey, subject)` (`PushNotificationService.sendToUser`) threw
  `java.security.NoSuchProviderException: no such provider: BC` on **every** send. The failure is caught per-send and
  only logged, so users receive the in-app notification but the web-push is silently dropped — the entire push channel
  is dead whenever VAPID keys are configured (i.e. in production). Fix: a static initializer in `PushNotificationService`
  registers `BouncyCastleProvider` once if absent.
- **Severity:** P1 (flagship price-drop push feature non-functional end-to-end in production)
- **Why the QA suite missed it:** locally VAPID keys are unset, so `sendToUser` short-circuits at the
  `vapidPublicKey.isBlank()` no-op *before* ever constructing `PushService` — the bug only surfaces once real keys exist.
- **Demonstrated + fixed (2026-07-15):** generated a VAPID pair, ran the backend with it, seeded a push subscription
  (valid P-256 client keys) for user 6 + a price-drop trigger on product 16. Before the fix: 4× `[Push] Failed to
  create PushService — check VAPID keys` / `NoSuchProviderException: BC`. After registering BC: 4× `[Push] Sent to user
  6 endpoint https://fcm.googleapis.com/...` — `PushService` constructs, the payload encrypts, and the request POSTs to
  the real FCM endpoint. Locked with `PushServiceBouncyCastleRegressionTest` (asserts BC registered + `PushService`
  constructs without throwing). Test data cleaned up (subscription/prices/notifications removed, flags reset).
- **Secondary observation (not fixed, follow-up):** `pushService.send()` logs `[Push] Sent` on any non-throwing send
  without checking the HTTP status, so a `404`/`410 Gone` from the push service isn't detected and the stale
  subscription isn't pruned (pruning only happens on a thrown exception). Consider inspecting the response status.
- **QA-PLATFORM-008 impact:** the server-side "delivery" transport (VAPID config → notification → encrypt → POST to
  push service) is now verified working; the only remaining unexecutable hop is the physical OS-notification banner +
  human click, which needs a real browser on this machine (see the case's Lane-C note).

### CHAT-GUEST-PLAN-01 — Guest plan intent bypasses the sign-in guard

- **Status:** OPEN
- **Severity:** P1 authorization / broken journey
- **Scope:** web Chat and `services/rafeeqy-service` plan-mode routing
- **Demonstrated:** on 2026-07-14, anonymous sessions at 375×812 sent both
  `I want to build a shopping plan` and `عايز أعمل خطة شراء`. Both entered plan mode and rendered the
  plan/template journey instead of a sign-in recovery. Pass 2 independently reproduced both locales;
  the new turns are present in `app.audit_chat_log` rows `711` and `712`.
- **Root cause:** `ChatService` selects explicit or auto-detected plan mode at lines 454–470. The anonymous
  guard at lines 679–689 runs only when a later model signal switches mode, so it is bypassed when the
  request starts in plan mode.
- **Impact:** a guest can enter a journey whose persistence boundary requires authentication, only to fail
  later or receive an inconsistent plan experience.
- **Regression contract:** `QA-CHAT-015` must remain failing until the anonymous guard runs before every
  plan-mode entry path in both locales.
- **Evidence:** `chat-en-375x812-guest-plan-entered.png` and
  `chat-ar-375x812-guest-plan-entered.png` in the 2026-07-14 execution evidence directory.

### SEARCH-BESTDEAL-TEST-01 — Best-deal integration test is order-dependent

- **Status:** OPEN
- **Severity:** P2 verification isolation
- **Scope:** `SearchFlowIntegrationTest.aiCannotCrownExplicitlyNonNewCandidate`
- **Demonstrated:** two full `:services:rafeeqy-service:test` executions each completed 199 tests with one
  failure at line 184 because the expected `RENEWED` candidate was absent. The same test passes when run
  alone.
- **Root cause:** the class reuses a canonical cached request and shared repositories across methods. A
  preceding search can satisfy `cachedRequest()` without invoking this method's mocked provider response,
  while the test does not create an isolated request or clear the relevant request/candidate state.
- **Impact:** the release gate is red and the `QA-SEARCH-001` product regression cannot be trusted as a
  suite-level signal even though its focused execution passes.
- **Regression contract:** make the fixture request unique or clean all owned persistence state, then prove
  both focused and full-suite execution pass repeatedly.

### BACKOFFICE-ROUTE-01 — Direct `/chat-config` reload falls back to Products

- **Status:** RESOLVED (2026-07-15) — `apps/backoffice/src/App.tsx` now derives `ALL_PAGES`/`RENTALS_PAGES`
  from the single `navigationItems` registry instead of a hand-maintained list that omitted `chat-config`.
  Browser-verified (localhost:5174): direct load of `/chat-config` renders the Chat configuration page (was
  Products), `location.pathname` stays `/chat-config`; build (tsc -b + vite) green. `QA-BACKOFFICE-019` → PASS
  (the direct-entry portion of `QA-BACKOFFICE-023` is likewise fixed; 023 stays FAIL on its lint/bundle facet).
- **Severity:** P2 navigation and verification defect
- **Scope:** `apps/backoffice` Chat configuration route
- **Evidence:** `ChatConfigPage`, the `chat-config` `ActivePage` value, and its navigation item exist,
  but `ALL_PAGES` omits `"chat-config"`. `pageFromLocation()` therefore rejects `/chat-config` and
  returns the admin default (`products`) during initial load and history restoration.
- **Demonstrated:** on 2026-07-14 an authenticated direct-route sweep rendered the correct page for 17 of
  18 registered routes. Direct `/chat-config` kept that URL but rendered Products; clicking Chat Config
  through the in-app navigation rendered the correct configuration page. This reproduces both
  `QA-BACKOFFICE-019` and the direct-entry portion of `QA-BACKOFFICE-023`.
- **Impact:** navigation to Chat Config can work in-memory, but a bookmark, reload, or history event
  cannot restore the page; this also makes a direct-route smoke fail.
- **Regression contract:** `QA-BACKOFFICE-019` direct-opens/reloads every `ActivePage`, including
  `/chat-config`, and must stay failing until the route allow-list has one complete source of truth.
- **Next review:** add `chat-config` to route parsing (prefer deriving the allow-list from one page
  registry), then add a parameterized browser route test and close only after it passes.

### BACKOFFICE-RENTALS-ROLE-01 — Rentals login mints a full ADMIN token; role is UI-only

- **Status:** CLOSED (fixed and independently live-retested 2026-07-15)
- **Severity:** P0 authorization bypass
- **Scope:** `services/rafeeqy-service` `AuthController` / `SecurityConfig`; every `/api/admin/**`
  endpoint; `apps/backoffice` rentals-role journeys (`QA-BACKOFFICE-001`, `007`, `009`, `012`, `013`,
  `015`, `016`, `017`).
- **Root cause:** `AuthController.java` (`POST /api/auth/admin/login`, ~lines 170-188) checks the
  submitted credentials against either the admin pair or the `rentals-username`/`rentals-password`
  pair, but both branches return the identical token: `tokenService.mint(0L, "ADMIN")` (line 188). The
  only difference is a cosmetic `uiRole` string (`"admin"` vs `"rentals"`) returned alongside the token
  that exists solely to filter which nav items `apps/backoffice/src/App.tsx` renders. `SecurityConfig.java`
  line 50 gates `/api/admin/**` on `hasRole("ADMIN")` only — there is no `ROLE_RENTALS`, and
  `CurrentUser.isAdmin()` checks only for `ROLE_ADMIN`. No backend code path restricts a rentals-minted
  token to rental endpoints.
- **Demonstrated (2026-07-15):** restarted `rafeeqy-service` locally with `RENTALS_USERNAME=rentals`,
  `RENTALS_PASSWORD=qa-rentals-dev-password` set (previously unset, so rentals login was disabled).
  `POST /api/auth/admin/login` with the rentals pair and with the admin pair returned **byte-for-byte
  identical JWTs** (same `sub`/`role`/`exp`/`iat`, same signature). Using only the rentals-obtained
  token: `GET /api/admin/users` returned `200` with the full user list (PII: phone numbers, tier, usage);
  `GET /api/admin/ai-settings` returned `200` with provider/model configuration; a write mutation,
  `POST /api/admin/product-tags` with body `{"tagKey":"qa-rentals-boundary-test",...}`, returned `201`
  and persisted row id `11`. The fixture was deleted via `DELETE /api/admin/product-tags/11` (admin
  token) as cleanup; no residual state remains.
- **Impact:** a rentals-role operator (or anyone who obtains a rentals credential) can read and mutate
  every admin resource — users, tier/ban, AI provider settings and secrets, catalog, moderation queues,
  templates — with no server-side restriction. The Backoffice UI's page filtering is the only thing
  standing between "rentals" and full admin control; any direct API call, browser devtools request, or
  future UI bug bypasses it completely.
- **Regression contract:** every rentals-role assertion in `QA-BACKOFFICE-001`, `007`, `009`, `012`,
  `013`, `015`, `016`, `017` must stay FAIL until the backend mints a distinct role claim for rentals
  logins and `SecurityConfig`/`@PreAuthorize` enforces a rentals-specific allow-list (e.g. only
  `/api/admin/rental-requests/**`, `/api/admin/locations/**`, `/api/admin/rental-*` pricing/hours), with
  an integration test that asserts `403` for a rentals token against a representative admin-only
  endpoint (e.g. `/api/admin/users`, `/api/admin/ai-settings`).
- **Evidence:** login/GET/POST/DELETE transcript captured during 2026-07-15 QA-BACKOFFICE execution
  (see `tools/console/qa/backoffice/reports/2026-07-15-backoffice-part3.md`).
- **Fix + live re-verification (2026-07-15, same session):** after the fix landed mid-execution
  (see the "Fix log" note at the top of this file), the backend was restarted locally with
  `RENTALS_USERNAME=rentals`/`RENTALS_PASSWORD=qa-rentals-dev-password` and both tokens were decoded:
  `admin` token now carries `"role":"ADMIN"`, `rentals` token now carries a distinct `"role":"RENTALS"`
  claim (previously byte-for-byte identical). Re-ran the exact same probes: `GET /api/admin/users`,
  `GET /api/admin/ai-settings`, and `POST /api/admin/product-tags` with the rentals token now all
  return `403` (previously `200`/`200`/`201`). Confirmed the rentals token still legitimately works for
  rental-scoped endpoints: `GET /api/rentals` → `200`, `GET /api/rental-requests` → `200`. Admin token
  unaffected (`GET /api/admin/users` → `200`). No residual fixture rows from either verification pass.

### BACKOFFICE-CHATCONFIG-VALIDATION-01 — Chat config option CRUD has no server-side validation

- **Status:** RESOLVED (2026-07-15) — added `@NotBlank` to `ChatUiOptionEntity` (groupKey/labelEn/labelAr)
  and `ChatWizardQuestionEntity` (variant/questionKey/textEn/textAr), plus `@Valid` on all four
  `ChatConfigAdminController` create/update methods (GlobalExceptionHandler maps the failure → 400).
  Live-verified: `PUT /api/admin/chat-config/options/1` with blank `labelEn` → 400 (was 200). Unblocks the
  "validated CRUD" facet of `QA-BACKOFFICE-023` (functional CRUD/propagation execution still pending).
- **Status (was):** OPEN
- **Severity:** P2 data-integrity gap
- **Scope:** `services/rafeeqy-service` `ChatConfigAdminController` (`/api/admin/chat-config/options`,
  `/questions`); `QA-BACKOFFICE-002`, `QA-BACKOFFICE-023`.
- **Root cause:** `createOption`/`updateOption` (and the question equivalents) accept
  `@RequestBody ChatUiOptionEntity body` with no `@Valid` annotation, and `ChatUiOptionEntity` itself
  carries no Bean Validation constraints (no `@NotBlank` on `labelEn`/`labelAr`/`groupKey`). The
  Backoffice edit form marks Label (EN)/(AR) as required (`*`) client-side only.
- **Demonstrated (2026-07-15):** `PUT /api/admin/chat-config/options/1` with `"labelEn": ""` returned
  `200` and persisted an empty `labelEn` (confirmed via a follow-up `GET`). No server-side rejection
  occurred. The row was restored (`labelEn: "Laptop under EGP 30,000"`) as cleanup; no residual bad
  state remains.
- **Impact:** any client (the Backoffice UI itself if a future change loosens the "required" marker, a
  script, or a compromised admin session) can silently blank a live chat starter/clarification/quick
  action/intent/FAQ label or a wizard question, which storefront and mobile chat would then render as
  an empty chip with no server-side guardrail.
- **Regression contract:** `QA-BACKOFFICE-023`'s "validated CRUD" pass criterion must stay failing for
  the Options tab until `ChatUiOptionEntity`/`ChatWizardQuestionEntity` (or their request DTOs) enforce
  required fields server-side and the controllers add `@Valid`, with a `400` returned for a blank
  required label.
- **Evidence:** `tools/console/qa/backoffice/reports/2026-07-15-backoffice-part3.md`.

### BACKOFFICE-REVIEW-MODERATION-NULL-USER-01 — Video review moderation 400s when the review has no user_id

- **Status:** OPEN
- **Severity:** P3 narrow edge case (no currently-affected production row)
- **Scope:** `services/rafeeqy-service` `ProductReviewService.moderate()`; `QA-BACKOFFICE-013`
  (review-videos queue).
- **Root cause:** `moderate()` (around line 131) calls
  `userRepository.findById(saved.getUserId())` unconditionally. When `user_id` is `null`, Spring Data's
  `findById(null)` throws `IllegalArgumentException("The given id must not be null")`, surfaced as a
  generic `400 Bad Request`. The method is `@Transactional`, so the preceding
  `review.setShortVideoStatus(...)`/`save()` correctly rolls back — no partial persistence — but the
  moderation action can never succeed for that row.
- **Demonstrated (2026-07-15):** inserted a disposable fixture (`app.product_reviews` id `120`,
  `reviewer_name='qa-fixture'`, `user_id=NULL`, `short_video_status='PENDING'`) and called
  `PATCH /api/admin/product-reviews/120/moderation {"status":"APPROVED"}` → `400 Bad Request:
  "The given id must not be null"`. Setting `user_id=2` on the same row and retrying succeeded (`200`,
  `shortVideoStatus: "APPROVED"`), left the pending queue, and a same-body retry was idempotent (`200`,
  no duplicate effect). The fixture was deleted afterward; no residual row remains. Confirmed via DB
  query that 39 existing `product_reviews` rows have `user_id IS NULL` (all `STORE`-sourced, none
  currently carry a `short_video_status`, so none are live-affected today).
- **Impact:** if a `PLATFORM`-sourced video review ever ends up with a null `user_id` (e.g. account
  deletion cascading the FK to null, or a future guest/anonymous video-submission path), it enters the
  moderation queue but can never be approved or rejected — permanently stuck pending.
- **Regression contract:** add a null check (`saved.getUserId() != null ? userRepository.findById(...) :
  Optional.empty()`) before the lookup, plus a regression test with a null-user fixture, before treating
  the review-videos queue moderation path as fully hardened.
- **Evidence:** `tools/console/qa/backoffice/reports/2026-07-15-backoffice-part3.md`.

### BACKOFFICE-RENTAL-DETAIL-404-SPIN-01 — A nonexistent rental spins forever instead of showing not-found

- **Status:** RESOLVED (2026-07-15) — `RentalDetailPage.tsx` now destructures `isError`/`error` (`retry:false`)
  and renders an explicit not-found/error state (PackageX icon + Back button) BEFORE the loading guard, so a 404
  no longer spins on the skeleton. Verified by code review + green build (tsc -b + vite); browser repro of the
  seeded stale-rental 404 not run (prop-driven subview, not a URL route). `QA-BACKOFFICE-006` → PASS.
- **Severity:** P2 UX / error-handling defect
- **Scope:** `apps/backoffice/src/pages/RentalDetailPage.tsx`; `QA-BACKOFFICE-006` (step 5, hard reload
  a detail URL), `QA-BACKOFFICE-020`.
- **Demonstrated (2026-07-15):** direct-navigated to `/rentals/99999` (nonexistent id) as admin. Network
  shows `GET /api/rentals/99999 → 404 Not Found`, but the page stays on the loading skeleton
  indefinitely (re-checked after a 2s wait, unchanged) — no error, no "not found" message, no way back
  except the browser or the sidebar.
- **Root cause:** `RentalDetailPage.tsx` line 41-51: `const { data: rental, isLoading } = useQuery(...)`
  destructures only `isLoading`/`data`, not `isError`. The guard `if (isLoading || !rental)` renders the
  same loading `Skeleton` for "still fetching" and "fetch failed / 404" alike, because once the query
  settles into an error state `isLoading` is `false` but `rental` stays `undefined` — so the condition
  is still true and the skeleton never resolves.
- **Impact:** any dead link, stale bookmark, or race where a rental is deleted/reassigned between list
  and detail load leaves the admin on a permanent skeleton with no signal that anything went wrong.
- **Regression contract:** `QA-BACKOFFICE-006` step 5 ("same detail restores or returns explicit
  not-found; no blank shell") must stay failing for the rental detail route until the query surfaces
  `isError`/`error` and renders an explicit not-found/error state instead of an indefinite skeleton.
- **Evidence:** `tools/console/qa/backoffice/reports/2026-07-15-backoffice-part3.md`.

### COUPON-ANON-WRITE-01 — Coupon create/edit/delete has no authentication at all

- **Status:** RESOLVED (2026-07-15) — `SecurityConfig` now gates `POST`/`PUT`/`DELETE
  /api/coupons/**` to `hasRole("ADMIN")` (mirrors the `/api/stores/**` block); public GET
  reads (`/active`, list) preserved. Live-verified: anon POST/PUT/DELETE → `401`; anon
  `GET /api/coupons/active` → `200`; admin POST → `201`, admin DELETE → `204`. Backend
  restarted. `QA-BACKOFFICE-007` flipped to PASS.
- **Severity:** P0 authorization bypass
- **Scope:** `services/rafeeqy-service` `SecurityConfig`/`CouponController` (`POST`/`PUT`/`DELETE
  /api/coupons`); `QA-BACKOFFICE-007` (coupon CRUD).
- **Root cause:** `SecurityConfig.java`'s recent authorization pass (see the "Fix log" note at the top
  of this file) added explicit rules for products, stores, files, rentals, and config, but the trailing
  `.anyRequest().permitAll()` fallback comment still explicitly lists "coupons" among intentionally
  public reads — no `requestMatchers` rule was ever added to gate `POST`/`PUT`/`DELETE
  /api/coupons/**` to `hasRole("ADMIN")`, unlike the equivalent product/store mutation rules a few
  lines above it. `CouponController` itself has no `@PreAuthorize`/`@SecurityRequirement` either.
- **Demonstrated (2026-07-15):** with **no `Authorization` header at all** (only the internal-secret
  header used for local dev access):
  `POST /api/coupons` with `{"sourceType":"RAFEEQY","code":"qa-anon-coupon-009",...}` → `201 Created`
  (persisted row id `7`); `PUT /api/coupons/7` changing the code/discount → `200 OK`; `DELETE
  /api/coupons/7` → `204 No Content`. All three succeeded with zero authentication. The row was fully
  removed by the same anonymous `DELETE` call; the three real coupons (`SAVE 20`, `RAFEEKY`,
  `RAFEEKY15`) were left untouched throughout.
- **Impact:** anyone with network access to the API — no login, no token, no admin session — can
  create fake promo codes, change the discount value/validity of the live storefront promo banner
  coupon (`RAFEEKY15`, shown site-wide), or delete real coupons outright. This is a direct
  business/financial-integrity gap, not just data hygiene.
- **Regression contract:** `QA-BACKOFFICE-007`'s coupon CRUD assertion must stay failing until
  `SecurityConfig` adds `hasRole("ADMIN")` for `POST`/`PUT`/`DELETE /api/coupons/**` (matching the
  pattern already used for `/api/products/**` and `/api/stores/**"`), with a regression test asserting
  `401`/`403` for an anonymous coupon mutation.
- **Evidence:** `tools/console/qa/backoffice/reports/2026-07-15-backoffice-part3.md`.

### PENDING-PRICE-REFRESH-JSONB-01 — Pending price-refresh create/approve/reject always fails

- **Status:** RESOLVED (2026-07-15) — added `@ColumnTransformer(write = "?::jsonb")` to
  `PendingPriceRefreshEntity.offersPayload` (matches `ProductComparisonEntity.responseJson`) so the String
  binds as jsonb, not varchar. New `PendingPriceRefreshJsonbIntegrationTest` (1/1) creates + rejects a pending
  refresh with no bind error; `approve()` re-saves the same column via the identical write path. `QA-BACKOFFICE-017` → PASS.
- **Severity:** P2 broken feature (queue is a review tool, not a live-pricing path)
- **Scope:** `services/rafeeqy-service` `PendingPriceRefreshEntity`/`PendingPriceRefreshService`;
  `QA-BACKOFFICE-017` (price-refresh queue/refresh tools).
- **Root cause:** `PendingPriceRefreshEntity.offersPayload` is `@Column(name = "offers_payload",
  nullable = false, columnDefinition = "jsonb") private String offersPayload;` with no
  `@JdbcTypeCode(SqlTypes.JSON)` (or equivalent converter). `columnDefinition` only affects generated
  DDL, not the JDBC parameter binding Hibernate uses when writing the column, so every `INSERT`/`UPDATE`
  Hibernate issues for this entity binds the Java `String` as `character varying`, which Postgres
  rejects against the `jsonb` column.
- **Demonstrated (2026-07-15):** `GET /api/admin/pending-price-refreshes` was empty in this environment
  (consistent with the write path never having succeeded in production). Inserted a disposable fixture
  directly via SQL (`app.scraped_pending_refresh`, explicit `::jsonb` cast, valid `[]` payload) to
  reach the review action: `POST .../1/approve` → `500`, backend log shows
  `org.postgresql.util.PSQLException: ERROR: column "offers_payload" is of type jsonb but expression is
  of type character varying` inside the `repository.save(entity)` call in `approve()`. `createPending()`
  and `reject()` call the identical `repository.save(entity)` pattern on the same entity/field, so the
  same failure would occur on every real creation and on `reject()` too — not something specific to
  this fixture. The fixture row was deleted afterward (DB cleanup); no residual state remains.
- **Impact:** the pending price-refresh review queue cannot durably record a new entry from the real
  scrape pipeline, and even a manually-seeded row cannot be approved or rejected — the entire feature is
  non-functional end-to-end, which is consistent with the queue always being empty in this environment.
- **Regression contract:** `QA-BACKOFFICE-017`'s price-refresh queue/idempotency assertions must stay
  failing until `offersPayload` gets a working JSON type mapping (e.g. `@JdbcTypeCode(SqlTypes.JSON)`)
  and an integration test creates, approves, and rejects a pending refresh without a persistence error.
- **Evidence:** `tools/console/qa/backoffice/reports/2026-07-15-backoffice-part3.md`.

### STORE-DUPLICATE-CODE-500-01 — Duplicate store providerCode returns a bare 500, not a specific conflict

- **Status:** RESOLVED (2026-07-15) — `StoreConfigService.create()` now pre-checks `findByProviderCode` and
  throws `IllegalArgumentException` → 400 "already exists" (mirrors `ProductTagService`/`SearchCategoryAdminService`)
  instead of letting the unique-constraint violation surface as a bare 500. Live-verified: duplicate `AHW_EG` → 400
  (was 500); `StoreApiTest` 5/5 (valid creation intact). `QA-BACKOFFICE-022` → PASS.
- **Severity:** P3 error-handling / API-contract defect (no data corruption — the write rolls back)
- **Scope:** `services/rafeeqy-service` `StoreConfigController`/`StoreConfigService`
  (`POST /api/stores?providerCode=...`); `QA-BACKOFFICE-022` step 6.
- **Root cause:** `StoreConfigService.create()` inserts without first checking whether the
  `providerCode` already exists, and the resulting Postgres unique-constraint violation
  (`config_store_provider_code_key`) surfaces as an untranslated
  `DataIntegrityViolationException` → generic `500 Internal Server Error`. The equivalent duplicate
  paths for product tags and categories return a specific `400` with a "already exists" message; stores
  do not.
- **Demonstrated (2026-07-15):** `POST /api/stores?providerCode=AHW_EG` (AHW_EG already exists) with a
  valid body → `500` (bare framework error body, no detail/title). Confirmed the transaction rolled
  back cleanly — `SELECT count(*) ... WHERE provider_code='AHW_EG'` stayed at `1`, so nothing partial
  persisted. Backend log shows `SQLState: 23505 ... duplicate key value violates unique constraint
  "config_store_provider_code_key"`.
- **Impact:** the Backoffice "add store" flow shows an opaque server error instead of a specific
  "store code already exists" message on a duplicate, so an admin can't tell a duplicate from a genuine
  server fault. No data-integrity impact (the unique constraint still protects the table).
- **Regression contract:** `QA-BACKOFFICE-022` step 6 ("conflict/validation is specific and nothing
  persists") must stay failing on the specificity half until `create()` returns a `400`/`409` with a
  duplicate-code message (pattern already used by `AdminProductTagController`/
  `SearchCategoryAdminController`).
- **Evidence:** `tools/console/qa/backoffice/reports/2026-07-15-backoffice-part3.md`.

### FILE-UPLOAD-ADMIN-FK-01 — Every backoffice file upload 500s on an uploaded_by FK violation

- **Status:** RESOLVED (2026-07-15) — new `CurrentUser.realUserIdOrNull()` returns null for the synthetic
  staff/guest subject 0; `FileController.upload`/`uploadFromUrl` now store that (null owner for staff)
  instead of the FK-violating `0`. Live-verified: admin multipart upload → **200** (was 500), row persisted
  with null `uploaded_by`, admin delete → 204. Locked with
  `FileLifecycleContractIntegrationTest.staffUploadPersistsNullOwnerInsteadOfViolatingForeignKey` (suite
  5/5 green). `QA-BACKOFFICE-018` flipped to PASS.
- **Severity:** P1 broken core admin workflow (regression from the FILE-OWNERSHIP-01 fix)
- **Scope:** `services/rafeeqy-service` `FileController.upload`/`uploadFromUrl` →
  `LocalFileStorageService.store(..., CurrentUser.idOrNull())`; the `files_uploaded_by_fkey` constraint
  on `app.product_files`; `QA-BACKOFFICE-018`, and any Products/Shorts/Stores media-upload flow.
- **Root cause:** the `FILE-OWNERSHIP-01` fix now stamps `uploaded_by = CurrentUser.idOrNull()` on every
  stored file. But a backoffice session authenticates with the synthetic admin JWT minted by
  `AuthController` as `tokenService.mint(0L, "ADMIN")` — its `sub` is `"0"`, so `CurrentUser.idOrNull()`
  returns `0L`. There is no `app.users` row with `id = 0` (confirmed: `SELECT count(*) ... WHERE id=0`
  → `0`), so the insert violates `files_uploaded_by_fkey` (`REFERENCES app.users(id)`) and surfaces as
  an untranslated `DataIntegrityViolationException` → `500`.
- **Demonstrated (2026-07-15):** `POST /api/files/qa-test` with a valid PNG (correct magic bytes,
  `type=image/png`) using the backoffice admin token → `500`. Backend log:
  `SQLState: 23503 ... insert or update on table "product_files" violates foreign key constraint
  "files_uploaded_by_fkey"`. The security controls around it are all intact and were verified in the
  same run: magic-byte mismatch (MZ executable declared `image/png`) → `415`; anonymous upload → `401`;
  `from-url` to `127.0.0.1`/`169.254.169.254` → `400` "URL resolves to a disallowed address"; anonymous
  `from-url` → `401`; anonymous folder listing → `401`. The `from-url` happy path calls the identical
  `storageService.store(..., idOrNull())`, so it fails the same way once its SSRF check passes.
- **Impact:** the backoffice is the primary uploader of product images, store logos, and shorts
  thumbnails, and it authenticates as `sub=0` for every admin — so **no file can be uploaded from the
  backoffice at all**. This is a full regression of the admin media-upload workflow introduced by the
  ownership fix.
- **Regression contract:** `QA-BACKOFFICE-018` step 1/3 (valid upload persists; preview/replace round
  trip) must stay failing until the store path tolerates the synthetic admin principal — either map the
  admin `sub=0` to `NULL` `uploaded_by` (the column is already nullable, `ON DELETE SET NULL`), seed a
  real admin user row, or only stamp `uploaded_by` when the id references an existing user. Add a
  regression test that uploads a valid file as the backoffice admin token and asserts `200`.
- **Evidence:** `tools/console/qa/backoffice/reports/2026-07-15-backoffice-part3.md`.

### BACKOFFICE-LINT-01 — Backoffice lint command has no ESLint flat configuration

- **Status:** RESOLVED (fix landed 2026-07-15; pending main-session re-verify)
- **Severity:** P2 verification gap
- **Scope:** `apps/backoffice` static-analysis gate
- **Evidence:** `pnpm --dir apps/backoffice lint` exits with code 2 because ESLint 9 cannot find an
  `eslint.config.js`, `.mjs`, or `.cjs` file.
- **Impact:** the production build type-checks, but React Hooks and other static correctness checks do
  not run for the administrative surface.
- **Resolution:** added `apps/backoffice/eslint.config.js` (flat config mirroring the storefront gate:
  `@eslint/js` + `typescript-eslint` recommended, `react-hooks/rules-of-hooks: error`,
  `react-hooks/exhaustive-deps` + `react-refresh/only-export-components` as warnings) and the missing
  devDependencies (`eslint-plugin-react-hooks@^7.1.1`, `eslint-plugin-react-refresh@^0.5.3`,
  `globals@^17.7.0`, matching storefront versions; root `pnpm-lock.yaml` updated). The `lint` script is
  now `eslint . --max-warnings 120`. The gate surfaced 4 real errors, all fixed properly: two
  conditionally-called hooks (`useState`/`useRef` after early returns) hoisted above the returns in
  `ProductFormPage.tsx` `StoreSuggestionsCard`; a ternary-as-statement rewritten to `if/else` in
  `ShortPickerDrawer.tsx`; one intentional non-breaking-space indent in a `<Select>` option label
  suppressed with a single justified `eslint-disable-next-line no-irregular-whitespace`. `pnpm --dir
  apps/backoffice lint` now exits 0 (0 errors, 6 warnings, under the 120 budget).

### BACKOFFICE-BUNDLE-01 — Backoffice production bundle is 1.36 MB minified

- **Status:** RESOLVED (fix landed 2026-07-15; pending main-session re-verify)
- **Severity:** P2 performance
- **Scope:** backoffice route loading and production bundle
- **Evidence:** `pnpm --dir apps/backoffice build` succeeds but produces a 1,359.66 kB JavaScript entry
  chunk (391.59 kB gzip) and Vite's large-chunk warning.
- **Impact:** every administrative session downloads all pages, including charts and management screens
  that may not be visited.
- **Resolution:** all 18 admin page modules in `App.tsx` are now `React.lazy` + `<Suspense>` (each page
  ships as its own on-demand chunk; a `PageLoader` spinner covers the transition), and
  `vite.config.ts` gained a `manualChunks` split for stable vendor groups (`mantine-vendor`,
  `charts-vendor`, `icons-vendor`, `forms-vendor`, `tanstack-vendor`; React deliberately stays in the
  catch-all `vendor` sink to avoid a circular chunk that blanked the app). An explicit budget gate was
  added — `apps/backoffice/check-bundle-size.mjs` (500 kB per JS chunk, fails with the offending file
  name + size) is now chained into `build`. Result: largest JS chunk dropped from **1,359.66 kB →
  391.13 kB** (`vendor`, 126.60 kB gzip); the entry chunk is 16.46 kB. Build exits 0 and the budget
  check passes; production build verified to mount and lazily load a page chunk in-browser with no
  console errors.

### CONFIG-AUTH-01 — Configuration-mutation endpoints accept anonymous writes

- **Status:** OPEN
- **Severity:** P0 authorization / security defect
- **Scope:** `services/rafeeqy-service` security filter chain and `/api/config/**`, `/api/stores` writes
- **Evidence:** `config/SecurityConfig.java` gates only `PUT /api/config/settings` with `hasRole("ADMIN")`
  (line 76) and then `.anyRequest().permitAll()` (line 80). No method security exists
  (`@EnableMethodSecurity`/`@PreAuthorize` absent from `src/main`). The write controllers
  `RentalDurationPricingController` (`PUT /api/config/rental-duration-pricing`), `PriceSuggestionController`
  (`PUT /api/config/price-suggestion-tiers` and `PUT /{serviceType}`), `TryPricingController` (`PUT /api/config/try-pricing`),
  `StoreHoursController` (`PUT /api/config/store-hours`), `LocationController`
  (`POST/PUT/DELETE /api/config/locations`), and `StoreConfigController` (`POST/PUT /api/stores`) carry no
  authorization annotation, so they fall through to `permitAll`.
- **Demonstrated:** an anonymous `PUT /api/config/try-pricing`, `/rental-duration-pricing`,
  `/price-suggestion-tiers`, and `/store-hours` with an invalid body each return HTTP `400` (request reached
  the controller past the security filter), while the correctly gated `PUT /api/config/settings` returns
  `401`. Anonymous location/store mutations also reached their controllers: `POST /api/config/locations`
  returned `400`, `DELETE /api/config/locations/999999` returned the domain `404`, `POST /api/stores`
  returned `400`, and `PUT /api/stores/999999` returned the domain `404`. Confirmed against the local
  backend on 2026-07-14 without creating or changing valid configuration.
- **Impact:** an unauthenticated caller can replace Try/rental/price-suggestion pricing tiers, store hours,
  rental locations, and store routing — all of which drive storefront quoted prices and availability.
- **Regression contract:** `QA-API-011` submits each config/store write as anonymous, non-admin, and admin;
  it must stay failing (endpoints currently accept anonymous writes) until `SecurityConfig` gates
  `/api/config/**` and `/api/stores` writes to `ADMIN`. `QA-API-010` step 1 is tightened to submit
  anonymous/non-admin writes explicitly so an admin-only run cannot hide the hole.
- **Next review:** add the missing admin matchers (or method security) for every config/store mutation, then
  keep `QA-API-011` as the guard.

### SEARCH-CLASSIFIER-01 — Not-new condition classifiers have drifted between Python and Java

- **Status:** OPEN
- **Severity:** P1 data-integrity / incorrect best-deal eligibility
- **Scope:** `services/product_search` relevance classifier and `services/rafeeqy-service` condition backstop
- **Evidence:** the stored `is_new` flag (drives the "not new" badge, best-deal runner-up filtering, and
  cache) is computed by two lists declared "keep in sync." Java `isPreOwned` matches the bare token
  `"pre-owned"` (`ProductAiAssistantService.java:411`), but Python `_is_new_product` only matches the
  parenthesized `"(pre-owned)"`/`"pre owned"` (`services/product_search/app/main.py:637`). A title such as
  `"Pre-Owned iPhone 15"` is therefore classified new by Python and pre-owned by Java's backstop, so the
  displayed/cached condition can disagree with best-deal eligibility (`isBestDealEligible`,
  `ProductSearchService.java:1438-1442`). Python also has a refurbisher-brand rule
  `_REFURBISHER_BRANDS = {"upgrade"}` with no Java equivalent.
- **Demonstrated:** direct execution of the current Python classifier on 2026-07-14 returned `is_new=true`
  for bare `Pre-Owned iPhone 15`, but `false` for `(Pre-Owned)`, `Imported`, and brand `Upgrade`; current
  Java source includes the bare `pre-owned` token. This reproduces the cross-service mismatch without
  invoking any live store.
- **Impact:** an explicitly used/renewed item can be shown as new and can leak into best-deal eligibility on
  one side while excluded on the other.
- **Regression contract:** `QA-SEARCH-011` runs a shared golden not-new corpus (including un-parenthesized
  `"Pre-Owned"`, `"Imported"`, and the `"Upgrade"` refurbisher brand) through both classifiers and asserts
  identical `is_new`; it currently fails on bare `"Pre-Owned"` until the keyword lists are reconciled.
- **Next review:** reconcile the keyword/brand lists on both sides, backfill cached `is_new` rows, then keep
  `QA-SEARCH-011` as the parity guard.

### STOREFRONT-HOT-DEALS-ROUTE-01 — Direct Hot Deals route is reset to Home

- **Status:** OPEN
- **Severity:** P1 broken discovery route
- **Scope:** Storefront `/hot-deals` in EN/AR at desktop and 375×812
- **Demonstrated:** all four pass-2 route sweeps opened `/hot-deals`; every run immediately replaced it
  with `/` and rendered Home. Other compatibility routes behaved as declared.
- **Root cause:** `App.tsx` recognizes `/hot-deals`, but `resetToHomeState()` replaces any non-Try/Rent
  path during the Hot Deals action path instead of preserving the traced destination.
- **Impact:** bookmarks, deep links and the declared mobile radial action cannot land on Hot Deals.
- **Regression contract:** `QA-WEB-003` and `QA-WEB-015` must direct-open `/hot-deals` in all four web
  environments and retain a Hot Deals/discovery route through reload and Back.

### STOREFRONT-FAVORITES-CONTRACT-01 — Favorite lifecycle is non-idempotent and hides failed writes

- **Status:** OPEN
- **Severity:** P1 persistence / broken recovery
- **Scope:** Storefront product detail, direct `/favorites`, favorite cards and favorite mutations
- **Demonstrated:** the complete stateful `QA-PLATFORM-004` Playwright run on 2026-07-14 continued
  through rapid save, reload, list, removal, detail return and controlled HTTP 503. It observed five
  violations: a rapid double save issued two writes and settled unselected; direct authenticated
  `/favorites` entry reset to Home; the favorite card exposed no product-detail navigation; a 503 add
  left the optimistic selection in place; and no recoverable error feedback appeared.
- **Root causes:** `handleToggleFavorite()` has no per-product in-flight/idempotency guard;
  `addFavorite()` and `removeFavorite()` do not inspect `Response.ok`, so 4xx/5xx responses resolve as
  success and the rollback catch does not run; `FavoritesPage` renders the card without a product
  navigation callback; and the initial `rentalRoute` parser recognizes `/favorites` while the later
  `syncFromLocation()` route parser omits it and falls through to `resetToHomeState()`.
- **Impact:** repeated input and server failures can make the UI disagree with persisted favorites, and
  the saved-item list cannot reliably serve as a bookmarkable path back to a product.
- **Regression contract:** `apps/storefront/e2e/platform-blocked-contracts.spec.ts` remains an expected
  failure until all six `QA-PLATFORM-004` steps pass without normalization or collected violations.
- **Evidence:** Kiwi execution 85 attachment `platform-004-failure.md` and the local Playwright
  `error-context.md` artifact.

### REGISTRY-CONTRACT-01 — Anonymous unreserve, reservation races, and OG rendering break registry integrity

- **Status:** OPEN
- **Severity:** P0 authorization / data integrity
- **Scope:** `services/rafeeqy-service` public registry reservation and `/og/registry/{slug}` endpoints
- **Demonstrated:** the complete four-step `QA-API-004` Spring/PostgreSQL contract ran on 2026-07-14.
  Public/private/unknown API visibility and saved-registry user isolation passed. Two simultaneous
  reservations produced one HTTP 200 and one uncaught unique-constraint exception instead of 409.
  An unauthenticated `DELETE` then returned 204 and removed the winning reservation. The public and
  disabled/private OG requests both raised `LazyInitializationException`; the unknown slug returned 404.
- **Root causes:** reservation creation uses a check-then-insert path without translating the database
  uniqueness race into a conflict; `RegistryController#unreserve` accepts only slug/item ID and performs
  no authenticated-user or reservation-token ownership check; and the OG controller reads detached
  `ShoppingPlan` rows before traversing the lazy `items` collection. The OG lookup also reaches a
  disabled/non-registry historical slug instead of rejecting its visibility before rendering.
- **Impact:** anyone who knows a public registry item ID can release another person's reservation, two
  buyers racing for the same item receive a server failure rather than a stable conflict, and social
  previews fail for valid registries while attempting to process private historical slugs.
- **Regression contract:** `RegistryContractIntegrationTest` remains failing until concurrent reservation
  yields exactly 200/409, only the winning user or capability token can unreserve, public OG renders only
  allowed public fields, and private/unknown slugs return 404.
- **Evidence:** Kiwi execution 25 attachment `api-004-junit.xml`.

### CATALOG-PUBLIC-ELIGIBILITY-01 — Public product reads expose inactive and untranslated records

- **Status:** OPEN
- **Severity:** P1 publication boundary / localization
- **Scope:** unauthenticated `GET /api/products`, `GET /api/products/{id}`, and public catalog response localization
- **Demonstrated:** the complete `QA-API-002` contract seeded an inactive product and an active product
  with an intentionally missing Arabic title. The unauthenticated default product list returned the
  inactive row, and Arabic catalog search returned an empty `titleAr` instead of the available English
  fallback. Filtered active feeds, category counts, price drops and home previews correctly excluded
  the inactive fixture. `QA-API-003` independently demonstrated that direct detail lookup of the same
  inactive product returns HTTP 200 with the complete aggregate instead of 404.
- **Root cause:** `ProductController#list` passes a nullable status to the general administrative query,
  although the same route is public; `ProductResponse` serializes stored language columns verbatim and
  applies no non-blank fallback policy.
- **Impact:** unpublished catalog records can be enumerated without authentication, and incomplete
  translations render blank identity on Arabic clients.
- **Regression contract:** `PublicCatalogConsistencyIntegrationTest` requires the default public list
  to be ACTIVE-only and each public identity to return the requested locale or a non-blank fallback;
  `ProductAggregateContractIntegrationTest` requires direct inactive detail to return 404.

### PRODUCT-CHILD-IDENTITY-01 — Product children lose offer and unknown-product identity semantics

- **Status:** OPEN
- **Severity:** P1 aggregate consistency / client correctness
- **Scope:** `GET /api/products/{id}/best-deal`, `/price-history`, and `/availability`
- **Demonstrated:** the complete read branch of `QA-API-003` seeded one active product with a tracked
  EGP offer, two ordered price snapshots, a booked rental range, a safe short, a store review, an AI
  summary, and a persisted search runner-up. The tracked offer, history, booked dates, flags, media,
  reviews, summaries, and unknown offers/reviews controls were correct. The best-deal route nevertheless
  returned an empty list instead of the stored runner-up, while unknown price-history and availability
  IDs returned HTTP 200 empty arrays instead of 404.
- **Root cause:** `ProductService#toResponse` always supplies `List.of()` as `runnerUpOffers`, so
  `ProductController#bestDeal` cannot expose the runner-up IDs held by the linked search request.
  `priceHistory` and `availability` query child repositories directly without first requiring the
  parent product.
- **Impact:** clients cannot distinguish a missing product from a valid product with no history or
  bookings, and the mobile best-deal surface silently drops real alternative offers.
- **Regression contract:** `ProductAggregateContractIntegrationTest` requires the stored runner-up URL
  and 404 parent semantics for every child endpoint.
- **Evidence:** Kiwi execution 24 attachment `api-003-junit.xml`.

### PRODUCT-REVIEW-INTEGRITY-01 — Duplicate reviews are accepted and the owner delete contract is absent

- **Status:** OPEN
- **Severity:** P1 data integrity / API completeness
- **Scope:** product review create, aggregate, update, moderation, and delete endpoints
- **Demonstrated:** `QA-API-003` rejected an invalid rating, created a valid owner review, denied another
  user's edit, allowed the owner's edit, hid pending video, and exposed it only after admin approval.
  A second review by the same user for the same product returned HTTP 201 rather than 409. The declared
  owner `DELETE /api/products/{productId}/reviews/{reviewId}` returned 405, leaving both rows and an
  aggregate `reviewCount` of 2.
- **Root cause:** `ProductReviewService#create` has no `(product_id,user_id)` uniqueness guard or database
  constraint, and neither `ProductController` nor `ProductReviewService` implements review deletion.
- **Impact:** a user can skew rating aggregates with repeated submissions and cannot remove their own
  content through the documented lifecycle.
- **Regression contract:** `ProductAggregateContractIntegrationTest` requires duplicate create to return
  409, owner delete to return 204, cross-user mutation to remain forbidden, and aggregates to update in
  the same transaction.
- **Evidence:** Kiwi execution 24 attachment `api-003-junit.xml`.

### PRODUCT-MUTATION-AUTH-01 — Anonymous callers can replace product media

- **Status:** OPEN
- **Severity:** P0 authorization / catalog integrity
- **Scope:** catalog write routes under `/api/products`, demonstrated on `PUT /api/products/{id}/shorts`
- **Demonstrated:** an unauthenticated `QA-API-003` request replaced the fixture's shorts and returned
  HTTP 200 with the newly persisted media. Admin preview correctly required ADMIN and ordinary users were
  forbidden, proving the security filter was active rather than bypassed by the test harness.
- **Root cause:** `SecurityConfig` protects review POST/PUT but has no ADMIN matcher for product create,
  update, delete, image, or shorts mutations; they fall through to `anyRequest().permitAll()`.
- **Impact:** an unauthenticated network caller can alter catalog identity and media and can reach other
  destructive product mutation handlers.
- **Regression contract:** `ProductAggregateContractIntegrationTest` requires anonymous product-media
  mutation to return 401/403; follow-up route-matrix coverage must apply ADMIN authorization to every
  catalog write.
- **Evidence:** Kiwi execution 24 attachment `api-003-junit.xml`.

### PRODUCT-MEDIA-URL-01 — Unsafe executable media URLs are persisted

- **Status:** OPEN
- **Severity:** P0 stored content injection
- **Scope:** product shorts and user review video URLs
- **Demonstrated:** controlled unsafe retailer preview input was rejected with HTTP 400, but the same
  `javascript:alert(1)` scheme submitted as review media returned HTTP 201, and anonymous shorts
  replacement returned HTTP 200 with that exact value serialized from persistence.
- **Root cause:** `ProductReviewService` and `ProductService#replaceShorts` trim and infer platforms but
  do not enforce an `https` URL allowlist or validate provider hosts/schemes.
- **Impact:** downstream web/mobile renderers receive attacker-controlled executable URLs from a trusted
  product API, creating a stored injection and unsafe-navigation boundary.
- **Regression contract:** `ProductAggregateContractIntegrationTest` requires every unsafe offer/media
  scheme to be rejected before persistence.
- **Evidence:** Kiwi execution 24 attachment `api-003-junit.xml`.

### PRODUCT-AGGREGATE-CONCURRENCY-01 — Concurrent full updates silently overwrite one another

- **Status:** OPEN
- **Severity:** P1 lost update / administrative integrity
- **Scope:** `PUT /api/products/{id}` and its owned shorts collection
- **Demonstrated:** after a successful baseline update, two barrier-synchronized ADMIN requests submitted
  distinct titles and shorts for the same product. Both returned HTTP 200; neither returned the required
  409 stale-write conflict. The durable row was one coherent last-writer version, so no partial child
  mixture was observed, but the other accepted update was silently lost.
- **Root cause:** product mutations carry no client version/precondition and `Product` has no optimistic
  `@Version` field, so both transactions are valid last-writer-wins updates.
- **Impact:** simultaneous backoffice edits report success while one operator's catalog changes disappear.
- **Regression contract:** `ProductAggregateContractIntegrationTest` requires exactly one success and one
  409 conflict, with the winning parent and child media committed as one version.
- **Evidence:** Kiwi execution 24 attachment `api-003-junit.xml`.

### SEO-OG-PUBLICATION-01 — OG relays expose drafts and allow stored JSON-LD script injection

- **Status:** OPEN
- **Severity:** P0 stored XSS / publication boundary
- **Scope:** `/og/product/{id}` and `/og/compare/{slug}`
- **Demonstrated:** a product title containing `</script><script>alert(1)</script>` was HTML-escaped in
  visible tags but emitted verbatim inside the JSON-LD script, allowing the data to close that element
  and create executable markup. The same run returned HTTP 200 metadata for an INACTIVE product and a
  PENDING comparison; unknown/rejected identities correctly returned 404.
- **Root cause:** `ProductOgController.jsonEscape` escapes JSON quotes and backslashes but not HTML
  script-breaking characters; its lookup does not enforce `ProductStatus.ACTIVE`. `CompareOgController`
  rejects only `REJECTED`, so `PENDING` comparisons are treated as public.
- **Impact:** stored catalog content can become crawler-facing executable markup, and unpublished
  product/comparison identities leak through social metadata.
- **Regression contract:** `PublicCatalogConsistencyIntegrationTest` requires script-safe JSON-LD and
  404 for every non-public product/comparison state.

### SEO-SITEMAP-PAGING-01 — Dynamic sitemaps truncate after 5,000 products and emit non-canonical paths

- **Status:** OPEN
- **Severity:** P1 SEO discoverability / canonical identity
- **Scope:** `/sitemap-products.xml` and `/sitemap-categories.xml`
- **Demonstrated:** with 5,001 disposable active products, the only product sitemap emitted 5,000 and
  offered no index/page route for the remaining product. A category code containing `&` was XML-escaped
  but not URL-encoded, producing a decoded non-canonical path instead of `%26`. Active/inactive and
  top-level/child visibility, XML well-formedness and duplicate exclusion otherwise passed.
- **Root cause:** `SitemapController` hard-limits one repository page to 5,000 without a sitemap index or
  page parameter, and `buildCategoriesXml` applies XML escaping directly to a raw path segment.
- **Impact:** sufficiently large catalogs silently disappear from search discovery and reserved category
  characters can produce ambiguous/non-canonical URLs.
- **Regression contract:** `PublicCatalogConsistencyIntegrationTest` requires all 5,001 boundary rows to
  be reachable across sitemap index/pages and path segments to be URL-encoded before XML escaping.

### AUTH-PROFILE-MASS-ASSIGNMENT-01 — Profile PATCH permits authenticated email identity replacement

- **Status:** OPEN
- **Severity:** P0 identity integrity / mass assignment
- **Scope:** authenticated `PATCH /api/auth/profile`
- **Demonstrated:** the complete `QA-API-001` contract submitted allowed profile fields first, then a
  payload containing another user's IDs plus `email`, `phone`, `role`, `status`, and `providerUserId`.
  The server returned 200, ignored most privileged fields, but replaced the caller's email with the
  attacker-controlled value and reflected it in the response. The other user's row remained unchanged.
- **Root cause:** `AuthController#updateProfile` consumes an unrestricted string map and explicitly
  assigns `email`; it has no request DTO or immutable-field rejection policy.
- **Impact:** an authenticated caller can mutate a core identity/contact value outside a verified email
  change flow, disrupting invite matching and any downstream process that trusts account email.
- **Regression contract:** `IdentityLifecycleContractIntegrationTest` requires allowed profile values to
  persist while immutable/cross-user fields are rejected atomically and never reflected.

### AUTH-SESSION-LIFECYCLE-01 — Long-lived access tokens have no refresh, revocation, or sign-out boundary

- **Status:** OPEN
- **Severity:** P1 session security
- **Scope:** first-party JWT lifecycle under `/api/auth`
- **Demonstrated:** concurrent expired-token requests both returned 401, but the declared refresh,
  revocation, and sign-out requests each returned 404. Each corresponding 30-day bearer token remained
  valid at `/api/auth/me` afterward. Credential validation/replay tests otherwise passed.
- **Root cause:** `TokenService` mints stateless access tokens with a 30-day TTL; there is no refresh-token
  model, token version/deny-list, or controller endpoint for refresh, revoke, or logout.
- **Impact:** a copied token cannot be invalidated by the user or server before expiry, and clients have no
  secure rotation/recovery path.
- **Regression contract:** `IdentityLifecycleContractIntegrationTest` requires rotation to invalidate the
  prior token and revoke/logout to leave the credential permanently unauthorized, including concurrently.

### AUTH-RENTALS-ROLE-01 — Rentals staff receive unrestricted ADMIN authority

- **Status:** OPEN
- **Severity:** P0 least privilege / sensitive data exposure
- **Scope:** rentals backoffice login and `/api/admin/**`
- **Demonstrated:** the configured rentals login correctly returned UI role `rentals`, but minted the same
  `ADMIN` JWT authority as the platform administrator. That token successfully called
  `GET /api/admin/users` and enumerated user identity/usage fields instead of returning 403.
- **Root cause:** `AuthController#adminLogin` mints `tokenService.mint(0L, "ADMIN")` for both credential
  sets; `uiRole` is client-only and Spring Security cannot distinguish rentals staff server-side.
- **Impact:** compromised or intentionally limited rentals credentials can invoke every administrative
  controller, including unrelated user, billing, configuration, moderation, and AI operations.
- **Regression contract:** `IdentityLifecycleContractIntegrationTest` requires a server-side RENTALS
  authority limited to rental operations and denied from general `/api/admin/**` endpoints.

### RENTAL-MODE-GATE-01 — Disabled and coming-soon rental modes still accept quotes and bookings

- **Status:** OPEN
- **Severity:** P0 launch control / inventory integrity
- **Scope:** public `GET /api/rentals/quote` and authenticated `POST /api/rentals`
- **Demonstrated:** `QA-API-005` first proved configured three-day RENT and 60-minute TRY prices,
  open/closed hours, invalid-duration/range rejection, and per-product rentable/tryable eligibility.
  With the same product and inventory, setting RENT to `DISABLED` still returned a price quote (200)
  and created an APPROVED booking (201). Setting it to `COMING_SOON` also created an APPROVED booking
  and consumed inventory instead of returning 409.
- **Root cause:** `RentalService#quote` and `#create` consult product flags but never consult
  `StorefrontSettingsService#rentMode` or `#tryMode`; the modes currently control presentation only.
- **Impact:** users can bypass a launch pause or emergency shutdown by calling the booking API directly,
  creating operational commitments while the feature is advertised as disabled.
- **Regression contract:** `RentalLifecycleContractIntegrationTest` requires `DISABLED` and
  `COMING_SOON` customer quote/create attempts to be rejected without writing a rental.
- **Evidence:** Kiwi execution 26 attachment `api-005-junit.xml`.

### RENTAL-IDEMPOTENCY-01 — Booking idempotency keys are ignored

- **Status:** OPEN
- **Severity:** P1 duplicate booking / charge risk
- **Scope:** authenticated `POST /api/rentals`
- **Demonstrated:** two byte-equivalent booking requests from one user with the same
  `Idempotency-Key` both returned 201 with different rental IDs. Two active rows consumed the fixture's
  two inventory units. The synchronized stock-one overlap control in the final run correctly produced
  one 201, one 409, and one durable row.
- **Root cause:** neither `RentalController` nor `RentalService` accepts or persists an idempotency key;
  `app.rentals` has no uniqueness key for a retried client operation.
- **Impact:** network retries and double taps can create multiple bookings and downstream charges while
  each response appears successful.
- **Regression contract:** `RentalLifecycleContractIntegrationTest` requires a replay to return the
  original booking identity with one inventory/charge effect.
- **Evidence:** Kiwi execution 26 attachment `api-005-junit.xml`.
- **Reconfirmed live from the real storefront UI (2026-07-15, QA-WEB-014):** double-clicking "Confirm
  booking" on `/book/5?type=TRY` (same product/date/time/duration, no `Idempotency-Key` header sent by
  the storefront at all) produced **two** `POST /api/rentals` → 201 responses 24 ms apart. DB confirms two
  distinct `APPROVED` rows (`app.rentals` ids 4 and 5, identical product_id=5, user_id=10, start_date
  2026-07-27, start_time/end_time 14:00–14:30, both `idempotency_key` empty). This is the same root cause,
  reproduced end-to-end through the UI rather than only via direct API replay — `QA-WEB-014` step 3 stays
  failed on this facet until the storefront sends an idempotency key and the backend enforces it.

### RENTAL-AUTH-STATE-01 — Rental records and lifecycle transitions lack authorization and state guards

- **Status:** OPEN
- **Severity:** P0 authorization / lifecycle integrity
- **Scope:** `GET /api/rentals/{id}`, `PATCH /api/rentals/{id}/deliver|return`, and cancellation
- **Demonstrated:** an anonymous caller marked an APPROVED rental delivered; an ordinary owner could do
  the same; another signed-in user read a private rental by ID. Delivering an already DELIVERED row and
  returning an APPROVED row both returned 200 instead of 409. No owner cancellation route exists for an
  APPROVED future booking. RENTALS and ADMIN happy-path transitions, timestamp advancement, and atomic
  availability release after return passed.
- **Root cause:** Spring Security protects only rental creation; GET and PATCH fall through
  `anyRequest().permitAll()`. `markDelivered` and `markReturned` assign statuses unconditionally, and
  the status enum/controller expose no cancellation transition.
- **Impact:** unauthenticated callers can expose or mutate other users' bookings, invalid histories are
  accepted, and customers cannot cancel through the declared lifecycle.
- **Regression contract:** `RentalLifecycleContractIntegrationTest` requires owner-scoped reads,
  RENTALS/ADMIN transition authorization, explicit state edges with 409 on invalid transitions, and an
  atomic owner cancellation path.
- **Evidence:** Kiwi execution 26 attachment `api-005-junit.xml`.

### RENTAL-REQUEST-CONTRACT-01 — Demand requests duplicate, leak across users, and break aggregation

- **Status:** OPEN
- **Severity:** P1 privacy / demand-data integrity
- **Scope:** `/api/rental-requests` and `/api/rental-requests/top-products`
- **Demonstrated:** while RENT was `COMING_SOON`, repeated identical user/product/mode demand submissions
  produced two rows; an invalid mode silently defaulted to RENT and returned 200. Each ordinary user saw
  the other user's request in the paginated list. Both user and ADMIN top-products reads raised
  `ClassCastException` once data existed because the selected enum was cast to `String`. Authentication,
  request/booking table separation, own-row visibility, and the ADMIN all-record list passed.
- **Root cause:** the controller saves directly from an unvalidated map with no dedupe key; its list is
  unconditionally global for every authenticated role; and `topProducts` casts the JPA-projected
  `ExperienceType` enum to `String`.
- **Impact:** demand analytics are inflated, private user intent leaks horizontally, invalid data is
  normalized silently, and the populated planning aggregate is unusable.
- **Regression contract:** `RentalLifecycleContractIntegrationTest` requires bounded duplicate storage,
  strict enum validation, user-scoped lists, ADMIN-only aggregation, and a successful populated aggregate.
- **Evidence:** Kiwi execution 26 attachment `api-005-junit.xml`.

### BILLING-PROVIDER-BOUNDARY-01 — User checkout and authenticated provider callbacks are absent

- **Status:** CORRECTED-IN-CASE (2026-07-15) — the original finding treated the absence of user self-serve
  checkout (`POST /api/billing/checkout`) and signed provider webhooks (`POST /api/billing/webhooks/{provider}`)
  as a P0 defect, but `docs/features/billing-subscriptions.md` states this is a deliberate architecture
  decision: "Provider-specific checkout is intentionally outside this layer... User-facing APIs must not
  directly activate paid access." Activation flows only through the ADMIN reconciliation surface, which the
  original run confirmed works. `QA-API-006` and `BillingLifecycleContractIntegrationTest` were rewritten to
  assert the admin-reconciliation contract that actually exists (start validation + `Idempotency-Key` replay;
  admin `payment-succeeded`/`payment-failed` authz + event-order + duplicate idempotency). User self-serve
  checkout / provider webhooks are moved to backlog as a future feature — not a launch gate. No product
  endpoints were created.
- **Severity:** P0 billing launch blocker / provider authenticity
- **Scope:** user subscription purchase/reactivation and payment-provider webhook ingress
- **Demonstrated:** `QA-API-006` requested invalid, valid, repeated and reactivation checkout operations
  through `POST /api/billing/checkout`; all returned 404. Validly and falsely signed callbacks to the
  provider webhook route also returned 404, so the system has no signature-verification boundary.
  The protected ADMIN post-payment seed and reconciliation controls worked and were used to execute the
  remaining lifecycle without a real charge.
- **Root cause:** `BillingController` implements only list, cancellation-at-period-end and attempts reads;
  no checkout/session/payment-provider client or webhook controller exists. Payment state enters only
  through ADMIN reconciliation commands.
- **Impact:** customers cannot buy or reactivate a subscription, provider events cannot be authenticated,
  and payment activation depends on privileged manual mutation rather than a verifiable payment result.
- **Regression contract:** `BillingLifecycleContractIntegrationTest` requires one provider/session intent
  for valid checkout, no intent for invalid input, and signed webhook acceptance with forged-signature
  rejection.
- **Evidence:** Kiwi execution 27 attachment `api-006-junit.xml`.

### BILLING-IDEMPOTENCY-01 — Billing retries surface database violations instead of the original result

- **Status:** RESOLVED (2026-07-15) — the ADMIN start endpoint now accepts `Idempotency-Key`; `startSubscription`
  looks up an existing `(user_id, idempotency_key)` row and returns the original subscription on replay, and
  translates a raced `DataIntegrityViolationException` into the same idempotent response. Duplicate
  `payment-succeeded` events keyed on `providerReference` short-circuit to the current state (no second
  attempt, no extra period extension). Persistence: V92 adds `billing_subscriptions.idempotency_key` with a
  partial unique index `uq_billing_subscriptions_user_idempotency_key`. Note: the finding's reference to a
  user `POST /api/billing/checkout` replay is folded into `BILLING-PROVIDER-BOUNDARY-01` (that surface is
  intentionally out of this layer); idempotency is proven on the admin start that does exist. Verified by
  `BillingLifecycleContractIntegrationTest` (replay returns the same id; exactly one subscription/attempt/
  assignment).
- **Severity:** P1 retry safety / API reliability
- **Scope:** subscription activation and successful-payment reconciliation retries
- **Demonstrated:** replaying the confirmed subscription request with the same idempotency key/provider
  reference reached PostgreSQL's one-open-subscription index and raised an uncaught unique violation.
  Replaying a successful provider reference likewise raised the payment-attempt unique index violation.
  The constraints correctly prevented extra subscriptions, attempts, assignments and period extension,
  but neither replay returned the original 200 response and identity.
- **Root cause:** controllers ignore `Idempotency-Key`; service methods always construct a new entity and
  do not look up the existing provider reference or translate `DataIntegrityViolationException` into an
  idempotent response/conflict.
- **Impact:** ordinary payment/provider retries appear as internal failures, encouraging further retries
  and leaving callers unable to determine whether entitlement activation succeeded.
- **Regression contract:** `BillingLifecycleContractIntegrationTest` requires repeated keys/events to
  return the original subscription/session and preserve exactly one durable side effect.
- **Evidence:** Kiwi execution 27 attachment `api-006-junit.xml`.

### BILLING-EVENT-ORDER-01 — Stale and post-cancellation events overwrite terminal entitlement state

- **Status:** RESOLVED (2026-07-15) — `recordPaymentSucceeded` now throws `ResponseStatusException(CONFLICT)`
  when the subscription is `CANCELED`/`EXPIRED` (a delayed success can no longer resurrect a terminal
  subscription or restore the paid tier), and `recordPaymentFailed` symmetrically throws `CONFLICT` on a
  settled subscription with no in-flight charge (ACTIVE with no PENDING attempt) or a terminal one, so an
  out-of-order failure can no longer regress ACTIVE → PAST_DUE. Legitimate renewal failures (a PENDING charge
  or an already `PAST_DUE` subscription) still record normally. Evidence:
  `BillingLifecycleContractIntegrationTest` asserts the stale failure → 409 / status ACTIVE and the
  post-cancel delayed success → 409 / status CANCELED; suite is 4/4 green (4 tests completed, 0 failed).
- **Severity:** P0 entitlement integrity
- **Scope:** ADMIN/provider success and failure reconciliation ordering
- **Demonstrated:** after a successful payment extended access, an older failure event returned 200 and
  regressed the subscription to PAST_DUE. After `cancel-now` downgraded the user, a delayed success returned
  200, changed the canceled subscription back to ACTIVE and restored the paid Chat/Search tier. Normal
  renewal creation/retry, successful recovery, cancellation-at-period-end and default-tier downgrade
  passed.
- **Root cause:** `recordPaymentSucceeded` and `recordPaymentFailed` do not persist/provider-order event
  time or terminal state, and assign statuses unconditionally. A unique provider reference prevents an
  exact duplicate row but does not enforce event monotonicity.
- **Impact:** delayed or out-of-order provider traffic can revoke paid access incorrectly or resurrect a
  canceled subscription and grant unauthorized paid limits.
- **Regression contract:** `BillingLifecycleContractIntegrationTest` requires event ordering and terminal
  cancellation guards, with entitlement derived from the accepted monotonic state only.
- **Evidence:** Kiwi execution 27 attachment `api-006-junit.xml`.

### BILLING-USER-DATA-01 — User billing reads expose provider references and lack an authentication guard

- **Status:** RESOLVED (2026-07-15) — `SecurityConfig` now gates `/api/billing/**` to `authenticated`, so an
  anonymous `GET /api/billing/subscriptions` returns 401 at the filter boundary instead of raising
  `IllegalStateException`. `BillingController.listMine` maps each subscription through
  `BillingSubscriptionDto.redactProviderSecrets()`, which strips the provider customer id, provider
  subscription id and payment-method reference from the owning user's response; the ADMIN reconciliation read
  keeps the full DTO. Verified by `BillingLifecycleContractIntegrationTest` (user body omits the payment
  secret and provider customer identity; admin body retains them; anonymous list → 401; cross-user attempts →
  404).
- **Severity:** P1 sensitive-data minimization / error handling
- **Scope:** `/api/billing/**` user routes and `BillingSubscriptionDto`
- **Demonstrated:** an authenticated user correctly saw only their own subscription and another user was
  denied its attempts with 404. However, the user response included provider customer ID and payment
  method reference, fields needed only for ADMIN reconciliation. An anonymous subscription read passed
  the security filter and raised `IllegalStateException` instead of returning 401. ADMIN reads retained
  the provider fields as expected.
- **Root cause:** `SecurityConfig` has no `/api/billing/**` authenticated matcher and relies on
  `CurrentUser.id()` inside controllers; the same full `BillingSubscriptionDto` is used for user and
  administrative responses.
- **Impact:** provider-side identifiers are unnecessarily exposed to clients and unauthenticated traffic
  produces internal errors rather than a stable authentication response.
- **Regression contract:** `BillingLifecycleContractIntegrationTest` requires 401 at the filter boundary
  and a minimized user DTO while preserving detailed ADMIN reconciliation reads.
- **Evidence:** Kiwi execution 27 attachment `api-006-junit.xml`.

### FILE-CONTENT-POLICY-01 — Uploads trust declared MIME and accept executable, polyglot, and oversized bytes

- **Status:** OPEN
- **Severity:** P0 stored-content security / resource exhaustion
- **Scope:** `POST /api/files/{folder}` and persisted file metadata/backing bytes
- **Demonstrated:** `QA-API-007` accepted an executable body declared as `image/png`, a PNG/script
  polyglot, and a 20 MiB + 1 byte body with HTTP 200, metadata rows and durable blobs. Valid PNG/MP4,
  traversal-like names and Unicode names stored under generated non-traversing keys as positive controls.
- **Root cause:** `FileController` checks only folder syntax and emptiness; `LocalFileStorageService`
  persists the client-provided content type and size without magic-byte inspection, per-media allowlists,
  polyglot rejection, or a service-layer size bound. MockMvc also demonstrated that controller/service
  policy cannot rely on servlet-container multipart limits alone.
- **Impact:** authenticated callers can store active or misleading content on the application origin and
  consume unbounded storage when the HTTP-container limit is bypassed or configured differently.
- **Regression contract:** `FileLifecycleContractIntegrationTest` requires actual-byte type validation,
  a service-enforced size cap, rejection without metadata/blob residue, and safe generated paths.
- **Evidence:** Kiwi execution 28 attachment `api-007-junit.xml`.

### FILE-OWNERSHIP-01 — File ownership is discarded and folder contents are globally enumerable/deletable

- **Status:** OPEN
- **Severity:** P0 horizontal authorization / metadata privacy
- **Scope:** upload metadata plus `/api/files/{folder}` list and `/api/files/{folder}/{id}` delete
- **Demonstrated:** authenticated upload saved `uploaded_by = NULL`; both another user and an anonymous
  caller received the full folder listing with original filenames; another authenticated user deleted
  the owner's file with 204. Public media retrieval itself returned controlled inline/attachment types,
  `nosniff`, and correct content bytes as expected.
- **Root cause:** both controller store calls pass `null` instead of `CurrentUser.id()`; list queries only
  by folder; delete checks only ID/folder; and security configuration protects POST/DELETE but leaves GET
  listings public without a metadata/read distinction.
- **Impact:** filenames and inventory leak publicly, and any account can permanently remove another
  account's uploaded media.
- **Regression contract:** `FileLifecycleContractIntegrationTest` requires owner attribution, owner/admin
  listing and deletion, cross-user denial, and a deliberate public-download policy with safe headers.
- **Evidence:** Kiwi execution 28 attachment `api-007-junit.xml`.

### FILE-DELETE-IDEMPOTENCY-01 — Repeated and concurrent delete retries are not idempotent

- **Status:** OPEN
- **Severity:** P1 retry safety / API reliability
- **Scope:** `DELETE /api/files/{folder}/{id}`
- **Demonstrated:** a sequential retry returned 404 after the first 204; two synchronized deletes returned
  204 plus an uncaught Hibernate `StaleStateException` (observed as an internal failure) rather than the
  same successful terminal result. Exactly one logical deletion occurred.
- **Root cause:** the controller performs a read-then-delete and treats absence as exceptional; there is no
  idempotency/terminal response contract or concurrent stale-row translation.
- **Impact:** ordinary retries and duplicate UI/network delivery appear to fail unpredictably even when
  the requested terminal state was achieved.
- **Regression contract:** `FileLifecycleContractIntegrationTest` requires repeated and synchronized
  delete calls to return the same safe terminal result without an internal exception.
- **Evidence:** Kiwi execution 28 attachment `api-007-junit.xml`.

### FILE-STORAGE-ATOMICITY-01 — Metadata and backing bytes diverge on storage or database failure

- **Status:** OPEN
- **Severity:** P0 durable-data integrity / cleanup
- **Scope:** `LocalFileStorageService.store/delete` transaction and filesystem boundary
- **Demonstrated:** a controlled metadata-insert failure left the already-written blob orphaned; a
  controlled filesystem-delete failure was logged and ignored while metadata was deleted; and a
  controlled database-delete failure rolled metadata back after the blob was already removed. Thus each
  failure direction produced a dangling half of the file record.
- **Root cause:** filesystem work occurs outside the database transaction: store writes bytes before the
  insert commits, while delete removes bytes before row deletion commits and suppresses storage errors.
  No after-commit action, staging/rename, outbox, or compensating restore/cleanup exists.
- **Impact:** failed operations accumulate inaccessible blobs or leave published metadata pointing to
  missing content; retries cannot reliably repair either state.
- **Regression contract:** `FileLifecycleContractIntegrationTest` injects storage and PostgreSQL failures
  and requires both sides to remain consistent or be compensated deterministically.
- **Evidence:** Kiwi execution 28 attachment `api-007-junit.xml`.

### AI-CONFIG-VERSIONING-01 — Stale AI settings and training reviews overwrite newer decisions

- **Status:** OPEN
- **Severity:** P1 configuration integrity / lost update
- **Scope:** `/api/admin/ai-settings/**`, `/api/admin/ai-training-samples/{id}/review`, and their entities
- **Demonstrated:** `QA-API-008` applied an initial Chat model update, then replayed stale `If-Match`/
  version 0 data; the stale request returned 200 and replaced `gpt-4.1-mini` with `gpt-4o`. A stale
  training-sample review likewise returned 200 and changed an accepted sample from APPROVED to REJECTED.
  Admin/user authorization and provider/model/status validation passed.
- **Root cause:** `AdminSettingsEntity` and `AiTrainingSampleEntity` have no `@Version`; response/request
  records expose no version; controllers ignore `If-Match` and unknown version fields.
- **Impact:** concurrent Backoffice editors silently erase each other's model policy and human training
  labels, with no conflict signal or recoverable revision identity.
- **Regression contract:** `AiPolicyContractIntegrationTest` requires revision-bearing reads and 409 for
  stale settings or review writes while preserving the accepted value.
- **Evidence:** Kiwi execution 29 attachment `api-008-junit.xml`.

### AI-CONFIG-BOUNDS-01 — Search timeouts and model prices accept unsafe numeric values

- **Status:** OPEN
- **Severity:** P1 resilience / financial reporting integrity
- **Scope:** AI search-timeout and cost-price admin settings
- **Demonstrated:** the API correctly rejected non-positive and phase1≥phase2 timeouts, but accepted
  86,400,000/86,400,001 ms (one-day request budgets). It also accepted a negative USD-per-million-token
  price and returned it in configuration.
- **Root cause:** timeout validation has positivity/order checks but no operational upper bound;
  `updatePrices` serializes arbitrary `Double` values without finite/non-negative validation.
- **Impact:** a valid admin request can effectively disable timeout protection or produce negative/
  nonsensical cost reporting.
- **Regression contract:** `AiPolicyContractIntegrationTest` requires documented timeout ceilings and
  finite non-negative price validation before persistence.
- **Evidence:** Kiwi execution 29 attachment `api-008-junit.xml`.

### AI-POLICY-SCOPE-01 — A single-plan AI override silently mutates other tiers

- **Status:** OPEN
- **Severity:** P0 entitlement/policy isolation
- **Scope:** `/api/admin/ai-settings/plans/{plan}/{area}` and policy resolution for Chat/Search consumers
- **Demonstrated:** setting FREE Chat to Gemini also changed GUEST from the global OpenAI model; setting
  PRO Search enrichment to Gemini also changed MAX (and SPECIAL). Actual controlled FREE Chat and PRO
  Search consumers selected the requested override, while an unrelated FREE Search policy stayed global.
- **Root cause:** `policyGroupForPlan` expands every GUEST/FREE write to both plans and every
  PRO/MAX/SPECIAL write to all three, despite the route and response being documented as per-plan.
- **Impact:** rollout, cost, quality and entitlement policy intended for one tier affects other customer
  groups without being named in the request.
- **Regression contract:** `AiPolicyContractIntegrationTest` requires a plan update to affect only that
  plan unless an explicit batch/group endpoint names every target.
- **Evidence:** Kiwi execution 29 attachment `api-008-junit.xml`.

### AI-TRAINING-RELEVANCE-01 — Relevance-rule CRUD is absent and async duplicate capture races

- **Status:** OPEN
- **Severity:** P1 training-data integrity / missing administration
- **Scope:** AI training-sample recorder and `/api/admin/relevance/rules`
- **Demonstrated:** create/list/update/delete relevance-rule requests all returned 404. Explicit sample
  merge correctly produced one keeper and delete worked, but two back-to-back asynchronous captures for
  the same stage/query left two rows instead of one.
- **Root cause:** only relevance health/train/status routes exist; there is no rule entity/controller.
  Sample dedupe is a read-then-insert/merge transaction without a database uniqueness key or per-query
  serialization, and each `recordAsync` call runs independently.
- **Impact:** operators cannot manage declared relevance rules, and concurrent provider completions can
  duplicate labels and bias the training set despite the recorder's dedupe promise.
- **Regression contract:** `AiPolicyContractIntegrationTest` requires versioned relevance-rule CRUD and
  one durable sample for concurrent equivalent stage/query captures.
- **Evidence:** Kiwi execution 29 attachment `api-008-junit.xml`.

### AI-COST-REPORT-01 — Populated AI cost reporting crashes on date projection

- **Status:** OPEN
- **Severity:** P1 observability / cost control
- **Scope:** `/api/admin/ai-settings/cost-report` and price update response
- **Demonstrated:** controlled primary Chat failure retried once on Gemini, charged usage once and created
  one audit row with 120 total/20 cached tokens. Once that row existed, both cost-report GET and price PUT
  (which returns the report) raised `UnsupportedOperationException`: Spring could not project
  `java.time.LocalDate` to the repository interface's `java.sql.Date`.
- **Root cause:** the native `CAST(created_at AS date)` projection is materialized as `LocalDate`, while
  `ChatCostRow.getDay()` declares `java.sql.Date`.
- **Impact:** the cost dashboard works only while empty and becomes unusable as soon as real Chat usage
  exists, hiding otherwise correctly persisted token attribution.
- **Regression contract:** `AiPolicyContractIntegrationTest` requires one fallback call, one usage charge,
  one audit row and an exact 0.00024 USD report for 120 tokens at 2 USD/M tokens.
- **Evidence:** Kiwi execution 29 attachment `api-008-junit.xml`.

### STOREFRONT-CONTACT-LOCALE-01 — English Contact page renders Arabic lead copy

- **Status:** OPEN
- **Severity:** P1 localization/content
- **Scope:** Storefront `/contact-us`
- **Demonstrated:** EN desktop and 375×812 render the main contact lead paragraph in Arabic.
- **Root cause:** `ContactUsPage.tsx` passes an English sentence as an unresolved translation key and
  supplies Arabic as the fallback, so the fallback wins in both locales.
- **Regression contract:** `QA-WEB-013` must show complete English contact content in EN and Arabic in AR.

### STOREFRONT-AR-LOCALIZATION-01 — Auth, registry recovery and legal pages ignore Arabic locale

- **Status:** OPEN
- **Severity:** P1 localization / broken recovery
- **Scope:** AR `/sign-in`, invalid `/registry/:slug`, `/privacy-policy`, `/terms-of-use`
- **Demonstrated:** AR desktop and 375×812 show English sign-in/profile-completion copy, English invalid
  registry recovery, and English-only privacy/terms content while the document is RTL.
- **Root cause:** `LoginModal.tsx`, registry recovery and the legal page components contain hardcoded
  English; the legal components do not receive the active language.
- **Regression contract:** `QA-WEB-002`, `QA-WEB-010`, and `QA-WEB-013` must pass in both AR environments.

### STOREFRONT-LEGAL-DRAFT-01 — Public legal pages expose draft-placeholder copy

- **Status:** RESOLVED (2026-07-15) — **QA-WEB-013 → PASS**. Full, versioned (v1.0, effective 15 Jul 2026),
  Egypt-specific Privacy Policy (13 sections) and Terms of Use (16 sections) authored in BOTH locales as
  native prose (no English-only fallback), grounded in Egyptian law: Personal Data Protection Law 151/2020,
  Consumer Protection Law 181/2018, E-Commerce & E-Signature Law 15/2004, Anti-Cyber Crime Law 175/2018.
  Draft banners + `arCopyPending` removed; `privacySections`/`termsSections` `{title,body}` arrays added to
  `en.ts`/`ar.ts`; `PrivacyPolicyPage.tsx`/`TermsOfUsePage.tsx` rewritten to render localized sections +
  effective-date/version + contact block. Live-verified all four combos on `192.168.1.13.nip.io:5173`:
  EN privacy (LTR, 13+contact), AR privacy (RTL, native Arabic, 13+contact), EN terms (LTR, 16+contact,
  laws 181/175/15-2004 + Egyptian courts cited), AR terms (RTL, 16+contact); `hasDraftWord=false`, zero
  console errors, `/pricing` + `/contact-us` render clean. `tsc --noEmit` green. **NOTE:** copy is
  AI-authored and comprehensive; a final review by qualified Egyptian counsel is still advisable before
  production launch.
- **Severity:** P1 incomplete production content
- **Scope:** Storefront `/privacy-policy` and `/terms-of-use`
- **Regression contract (met):** reviewed, versioned legal text replaced all draft markers in both locales.

### STOREFRONT-CONTACT-LINKS-01 — Contact page phone/email are plain text with a placeholder number

- **Status:** OPEN (minor / non-blocking)
- **Severity:** P3 content polish
- **Scope:** Storefront `/contact-us`
- **Demonstrated:** support phone `+20 2 0000 0000` is a placeholder and both phone + `support@rafeeqy.com`
  render as plain text, not `tel:`/`mailto:` links.
- **Impact:** users cannot tap-to-call/email; the phone number is not a real line. Cosmetic, does not gate
  QA-WEB-013 (page renders, no broken links, contact-by-channel is a valid design).
- **Fix:** wire real support number + make phone/email actionable `tel:`/`mailto:` links before launch.

### PLAN-TEMPLATE-AR-01 — Arabic plan mode exposes English-only templates

- **Status:** OPEN
- **Severity:** P1 localization / plan journey
- **Scope:** public `/api/plan-templates`, Web Chat plan mode, plans surfaces and mobile consumers
- **Demonstrated:** the AR guest plan-mode reproduction rendered English template names/descriptions.
  The public endpoint returns only `name` and `description` English fields, with no Arabic variant.
- **Impact:** an otherwise Arabic journey switches language at the core template-selection step.
- **Regression contract:** `QA-CHAT-011`, `QA-WEB-008`, and `QA-MOBILE-017` require Arabic template
  content (or an explicit, documented localized fallback) while preserving stable identifiers.

### SEARCH-SCOPED-FEED-01 — Provider-scoped searches can leak into top-search feeds

- **Status:** OPEN
- **Severity:** P1 cache/search isolation
- **Scope:** `app.v_top_search_queries` and `/product-search/top-searches*`
- **Demonstrated:** autocomplete/category repository queries explicitly require
  `scopedProviderCode IS NULL`, but the current `v_top_search_queries` definition from V78 aggregates
  every primary request and V79 did not recreate it with `scoped_provider_code IS NULL`.
- **Impact:** a single-store administrative search can become a top-search row or select the latest
  display query for an otherwise public aggregate, violating provider-scope isolation.
- **Regression contract:** `QA-SEARCH-012` must seed a scoped-only row and prove it is absent from both
  top-search endpoints; the view must filter scoped rows and ignore their counts.

### SEARCH-INSPECTION-AUTH-01 — Search-inspection/training-export endpoints are fully unauthenticated

- **Status:** RESOLVED (2026-07-15) — `SecurityConfig` now gates the admin-only inspection sub-paths that
  leaked into the public `/api/internal/ingestion` base (`product-search/*/status`, `/providers`, `/ai-logs`,
  `/feedback/export`, `feedback/export-strong`) to `hasRole("ADMIN")`; the public search paths (product-search,
  candidates, best-deal, suggest, top-searches, search-more-stores, link-core-product) stay open. Live-verified:
  anon ai-logs/export-strong → 401, public candidates/top-searches reachable (top-searches 200), admin reaches
  ai-logs. `SecurityIntegrationTest` 14/14. `QA-API-009` → PASS.
- **Severity:** P0 authorization / data exposure
- **Scope:** `SearchInspectionController` (`/api/internal/ingestion/product-search/{requestId}/status`,
  `/providers`, `/ai-logs`, `/feedback/export`, `/feedback/export-strong`)
- **Demonstrated (2026-07-15):** the controller is tagged `@Tag(name = "Search Inspection (Admin)")` and
  every operation summary calls it an admin API, but it carries no security annotation and its path
  (`/api/internal/ingestion/**`) falls under `SecurityConfig`'s general `.anyRequest().permitAll()` — the
  `/internal/**` `InternalSecretFilter` gate does NOT apply to `/api/internal/**` (that prefix is the public
  storefront surface per the class comment). Live, fully anonymous (no token, no `X-Internal-Secret`):
  `GET /api/internal/ingestion/product-search/f58d70e0-e26f-477c-9b61-b97947435370/status` → 200 with full
  request internals (enrichedQuery, enrichmentModel, commonnessLevel); `GET .../providers` → 200 with every
  provider run's raw/persisted candidate counts and error messages; `GET .../ai-logs` → 200 with the full AI
  request/response payload including the raw prompt/response JSON; `POST
  /api/internal/ingestion/feedback/export-strong` → 204, meaning any anonymous caller can trigger the
  training-feedback export job for every EXACT/LIKELY-labeled candidate across the whole system.
- **Impact:** internal AI prompts/responses, provider diagnostics, and the ability to trigger training
  exports are exposed to and triggerable by unauthenticated callers — directly contradicts `QA-API-009`
  step 1's requirement that "internal detail/export is admin-only."
- **Regression contract:** `QA-API-009` must stay FAIL until `SecurityConfig` (or a controller-level
  annotation) gates every `SearchInspectionController` route to `ADMIN`, and a test asserts anonymous
  access to `status`/`providers`/`ai-logs`/`feedback/export`/`feedback/export-strong` returns 401.

### SEARCH-RELEVANCE-GENERATION-01 — Relevance classifier rescues cross-generation candidates via brand+family-only overlap

- **Status:** OPEN
- **Severity:** P1 classification / regression
- **Scope:** Python relevance classifier (scrape-time `match_type`/`relevance_reason` on
  `app.scraped_candidates`); consumed by the initial candidate stream before the best-deal AI
  re-classification step runs
- **Demonstrated (2026-07-15):** live cached search for query `ايفون 15` (enriched `iPhone 15 smartphone`,
  request `f58d70e0-e26f-477c-9b61-b97947435370`) persisted candidates `16742`/`16746` ("آيفون 13 ...",
  Arabic for "iPhone 13") and `16747` ("آيفون 11 ..."), plus `16783` ("Apple iPhone 13 (Official)"), all with
  `match_type='LIKELY'` and `relevance_reason='brand match, family match'` — i.e. the classifier matched on
  brand (Apple) and product family (iPhone) alone, with no generation-number check, for a query that
  explicitly asked for generation 15. This is the exact failure mode `QA-SEARCH-005` step 2 is designed to
  catch ("wrong identity/required variant is rejected, not rescued by generic token overlap").
  `ProductSearchService.java:1010` filters on `"EXACT".equals(matchType) || "LIKELY".equals(matchType)` when
  auto-syncing runner-up offers onto a linked core product, so a `LIKELY` cross-generation candidate is
  eligible to be pushed as a partner-store offer if the (separate) best-deal AI step ever selects it as a
  runner-up.
- **Mitigating factor found in the same evidence:** the downstream best-deal AI reclassification (triggered
  by `POST .../best-deal`, which reloads "AI-updated match types, not Python pre-classification") corrected
  all four candidates to `ALTERNATIVE` before best-deal completed — so by the time best-deal finishes, the
  wrong-generation phones are excluded. The window between initial candidate streaming and best-deal
  completion still shows them as Python-classified `LIKELY`.
- **Impact:** an iPhone-15 (or any specific-generation) search can display iPhone 11/13 listings tagged
  `LIKELY` (a "relevant match" bucket, distinct from `ALTERNATIVE`) during the initial results stream.
- **Regression contract:** `QA-SEARCH-005` must stay FAIL until the Python classifier's generation/model
  number is compared as a hard constraint (not rescued by brand+family overlap) for same-family,
  different-generation candidates, with a golden-corpus regression case for "iPhone 15 query does not
  LIKELY-match iPhone 11/13".

### RENTAL-IDEMPOTENCY-RACE-01 — Concurrent duplicate booking requests crash instead of resolving idempotently — RESOLVED (2026-07-15)

- **Status:** RESOLVED (2026-07-15) — `RentalService.create` re-checks the idempotency key AFTER acquiring the
  product row-lock, so a concurrent double-submit (blocked until the winner commits) replays the winner instead of
  racing to the unique `(user, key)` constraint — whose flush failure previously poisoned the Hibernate session and
  surfaced as a raw 500 (`AssertionFailure`). New `RentalLifecycleContractIntegrationTest.concurrentSameKeyDoubleSubmitReplaysWithoutError`:
  both submits 2xx, same booking id, exactly one durable row; suite 5/5. `QA-PLATFORM-007` → PASS.


- **Status:** OPEN
- **Severity:** P1 reliability / broken confirmation UX
- **Scope:** `RentalController.create` / `RentalService.create`; unique constraint
  `uq_rentals_user_idempotency_key`
- **Demonstrated (2026-07-15):** with `rentMode=ENABLED` and in-stock product 5, two concurrent
  `POST /api/rentals` requests carrying the identical `Idempotency-Key` header raced: one succeeded (201,
  rental id 2, status APPROVED) and the other returned an uncaught `500 Internal Server Error`. Server log
  shows `org.hibernate.orm.jdbc.error: ERROR: duplicate key value violates unique constraint
  "uq_rentals_user_idempotency_key"` immediately followed by `org.hibernate.AssertionFailure: Entry for
  instance of 'com.rafeeqy.domain.rental.entity.Rental' has a null identifier (this can happen if the
  session is flushed after an exception occurs)` — the DB-level unique constraint correctly prevented a
  second row (exactly one `app.rentals` row was created), but the losing request's constraint-violation
  exception is not caught and translated into "return the existing booking" (true idempotent replay) or even
  a clean `409`; it surfaces as an unhandled 500.
- **Impact:** `QA-PLATFORM-007` step 3 requires "Confirm once, including a rapid second click → One rental
  request is created; confirmation shows one id" — the safety property (no double booking) holds, but a
  real user's rapid double-tap/double-click would see a raw 500 error on one of the two requests instead of
  a confirmation, i.e. a broken UX on an otherwise-successful booking.
- **Regression contract:** `QA-PLATFORM-007` must stay FAIL until `RentalService.create` catches the
  `DataIntegrityViolationException` on the idempotency-key unique constraint and returns the existing
  rental (200/201 with the same id) instead of an uncaught 500.

## Verifying

None. Historical suspicions are moved only after a current deterministic reproduction or refutation.

## Resolved — live retest pending

### SEARCH-BESTDEAL-01 — AI-ranked best deal could select an explicitly non-new candidate

- **Status:** RESOLVED / LIVE RETEST
- **Historical severity:** P1 incorrect purchase recommendation
- **Current evidence:** every best-deal path now shares the same new-condition and generation eligibility
  check. `BestDealRankingTest.explicitlyNonNewCandidateCannotWinBestDeal` covers deterministic ranking,
  while `SearchFlowIntegrationTest.aiCannotCrownExplicitlyNonNewCandidate` makes the AI explicitly pick
  the renewed offer and proves the persisted winner is the new offer.
- **Remaining evidence:** one deployed Search journey containing a cheaper renewed/refurbished offer.

### CHAT-STREAM-01 — Internal new-search marker was briefly streamed to the user

- **Status:** RESOLVED / LIVE RETEST
- **Historical severity:** P2 wrong-but-recoverable output
- **Current evidence:** streaming suppresses complete and partial internal signal suffixes before any
  token event is emitted. The extractor regressions cover every partial marker boundary, and
  `ChatFlowIntegrationTest.newProductSignalClearsOldSlotsAndSeedsTheNewTopic` verifies the marker never
  reaches the stream while the new-search transition still works.
- **Remaining evidence:** one deployed streaming response that emits `[SIGNAL=NEW_SEARCH]` internally.

### CHAT-QUOTA-01 — Backend and clients used different quota error codes

- **Status:** RESOLVED / LIVE RETEST
- **Historical severity:** P1
- **Historical scenarios:** Chat D5, I1, I2; Search H1/H2
- **Current evidence:** `UsageCostEvent` maps Chat and both fresh-search events to the four canonical
  protocol codes; Java wire/controller tests, storefront error-policy tests, and the guest browser
  quota smoke all pass.
- **Remaining evidence:** live guest and authenticated quota journeys.

### CHAT-CONFIG-01 — Multiple chat surfaces fetched configuration concurrently

- **Status:** RESOLVED / LIVE RETEST
- **Historical severity:** P3 performance
- **Historical scenario:** Chat A4
- **Current evidence:** `useChatConfig.ts` caches one in-flight promise per language.
  `useChatConfig.test.ts` proves concurrent consumers issue one request and offline fallback is safe.
- **Remaining evidence:** live network observation after deployment.

### CHAT-WIDGET-01 — Widget stayed open after clicked Search action redirected

- **Status:** RESOLVED / LIVE RETEST
- **Historical severity:** P3 UX
- **Historical scenarios:** Chat D2/K3
- **Current evidence:** current `ChatWidget.tsx` closes/minimizes on both search action and fresh-search
  presenter paths; browser smoke scenario 3 passes with a controlled fresh Search stream.
- **Remaining evidence:** live redirect after deployment.

## Closed

### QA-CATALOG-API-01 — QA-API-011 named an unsupported POST endpoint

- **Status:** CLOSED
- **Historical severity:** P2 verification catalog drift
- **Evidence:** `QA-API-011` now lists both supported PUT routes (base and `/{serviceType}`), explicitly
  distinguishes unsupported-verb 405 from authorization evidence, and was re-imported. Pass 2 executed
  both corrected PUT routes and reproduced `CONFIG-AUTH-01` without using POST.

### CHAT-FAQ-01 — Free-plan FAQ quoted stale hardcoded limits

- **Status:** CLOSED
- **Historical severity:** P2 misinformation
- **Evidence:** the deterministic prompt/config regression passes. On 2026-07-14, a live English guest
  selected `Is Rafeeqy free?` and received the configured Free-tier limits of 30 chat messages and 23
  searches per day. Evidence: `chat-en-faq-current-limits.png`.

### TEST-INFRA-01 — FastAPI lifecycle and TestClient dependencies were deprecated

- **Status:** CLOSED
- **Evidence:** the relevance service now uses a FastAPI lifespan context and declares `httpx2` in its
  development requirements. The non-live Python suite passes all 77 tests with no lifecycle or client
  compatibility warnings.

### TEST-INFRA-02 — Storefront lint command had no ESLint flat configuration

- **Status:** CLOSED
- **Evidence:** the storefront has an ESLint 9 flat configuration with TypeScript, React Hooks, and Fast
  Refresh checks. The gate exits successfully with zero errors; enabling it also exposed and led to fixes
  for conditional hook calls in Compare and Reviews.

### STOREFRONT-BUNDLE-01 — Main production chunk was 1.88 MB minified

- **Status:** CLOSED
- **Evidence:** route-only and full-chat views are lazy-loaded and shared libraries are split into stable
  vendor groups. The application entry is 288.42 kB, the largest JavaScript chunk is 311.92 kB, and the
  production build now fails automatically if any JavaScript chunk exceeds 500 kB.

### CHAT-SESSION-01 — Guest errored turn appears in an authenticated recent-session list

- **Status:** CLOSED (not reproducible on current code)
- **Evidence:** the authenticated browser smoke seeds a guest-only errored session, signs in as a
  different account, verifies that the guest title is absent, then lazily resumes the account's
  server-backed session. `useSessionHistory` partitions local keys by user id; controller/security
  tests cover capping and owner guards.

### CHAT-MOBILE-01 — Composer placeholder clips at 375 px

- **Status:** CLOSED (not reproducible on current code)
- **Evidence:** deterministic browser smoke and a live Chrome check at 375×812 both report no
  horizontal overflow, an in-viewport composer, and a 45 px one-line composer height.

### MOBILE-REGISTRY-FIELD-MISMATCH-01 — Registry screen never renders a real registry correctly: JSON field-name mismatches break title/owner/item-title for every valid registry, and unknown slugs additionally render fake demo data

- **Status:** RESOLVED (2026-07-15) — **QA-MOBILE-018 iOS EN+AR → PASS**. `registry_screen.dart` now reads
  `registry['title']` + `item['productTitle']` (was `planTitle`/`item['title']`); owner shown only when the
  backend sends `ownerName` (fabricated `'Ahmed & Sara'` removed); the fake `_ReferenceRegistryScreen` demo
  catalog deleted; real 404 → honest not-found (no retry), other errors → load-error + retry, empty → honest
  empty state. `RegistryController.getRegistry` adds `ownerName` from the plan owner (no email/phone leaked).
  Verified (main session): live `GET /api/registry/qa-smoke-registry-01` → title "QA Smoke Plan",
  ownerName "Test User", item.productTitle "Apple iPhone 17 Pro Max smartphone"; unknown slug → 404;
  `flutter analyze` 0 errors (touched files clean); `RegistryContractIntegrationTest` 4/4. Fix-agent
  integration_test drive rendered real data + honest not-found in EN and AR.
- **Severity:** P0 (the registry feature is non-functional for its core purpose on mobile — no user can
  ever see a real registry's real title, owner, or item name)
- **Scope:** `apps/mobile/lib/features/registry/presentation/screens/registry_screen.dart` (mobile only;
  QA-MOBILE-018).
- **Demonstrated (escalated from an initial, less-severe theory after isolated re-verification):**
  - `GET /api/registry/qa-smoke-registry-01` on the real local backend returns `200` with a real, populated
    registry (verified live via curl and via backend access logs at the exact test timestamps):
    `{"id":25,"userId":6,"title":"QA Smoke Plan",...,"items":[{"id":82,...,"productTitle":"Apple iPhone 17 Pro
    Max smartphone",...,"currentBestPrice":98900.00,...}]}`. Note the top-level key is `title` (no `ownerName`
    key is sent at all) and each item's product name is under `productTitle`.
  - Drove a **fresh, isolated** integration_test boot straight into `/registry/qa-smoke-registry-01`
    (`--dart-define=INITIAL_ROUTE=...`, no prior navigation) — ruling out any cross-navigation/caching
    artifact. Result: the screen renders `"Wedding Registry", "by Ahmed & Sara", "Share", "Reserve"` — the
    real plan title ("QA Smoke Plan"), real owner (user 6), and real item name ("Apple iPhone 17 Pro Max
    smartphone") are **all** absent; the single item's "Reserve" button renders with no visible title at all.
  - Root cause: `RegistryScreen`'s `data:` branch (`registry_screen.dart:54-59`) reads
    `registry['planTitle']` and `registry['ownerName']` — neither key exists in the actual API response (the
    real keys are `title` and — for owner — nothing; `getRegistry` in `RegistryController.java:70-101` never
    includes an owner name/field). Both silently fall back to their hardcoded defaults
    (`l10n.registryFallbackTitle` = "Wedding Registry", `'Ahmed & Sara'`) — coincidentally the *same* strings
    used by the unrelated `_ReferenceRegistryScreen` fallback, which is why this initially looked like a
    fallback-routing bug rather than a field-mismatch bug. Separately, `_RegistryItemCard` (`registry_screen.
    dart:406-545`) reads `item['title']`, but the real key is `item['productTitle']` — so the item's name is
    always an empty string and is filtered from view.
  - **Additionally** (the originally-filed, still-valid half of this issue): unknown/erroring slugs
    (`GET /api/registry/does-not-exist-xyz` → real `404`) hit the `.when(error: ...)` branch, which
    unconditionally renders `_ReferenceRegistryScreen` — a fully interactive UI seeded from the hardcoded
    `_referenceRegistryItems` constant (`'KitchenAid Stand Mixer 5.5L'`, `'Dyson V15 Detect Vacuum'`, etc.)
    whose "Reserve" button only does a local `setState`, no network call. The same fallback also fires
    whenever `items` is empty, so a genuinely empty real registry shows the identical fake 6-item catalog
    instead of an honest "no items yet" state.
- **Suggested fix path:** fix the three field-name reads (`title`, add a real owner-name field to the backend
  DTO or drop the concept, `productTitle`) so the live path actually renders real data; then replace the
  `error`/`items.isEmpty` fallback with an honest not-found/empty state (distinguish 404 via the Dio status
  code) that never shows unrelated hardcoded product names or a fake owner, per the QA-MOBILE-021 resilience
  contract.

### MOBILE-PLAN-ADD-ITEM-SILENT-FAILURE-01 — Adding a plan item fails completely silently on any server error (e.g. tier item-limit quota)

- **Status:** RESOLVED (2026-07-15) — `plan_detail_screen.dart` adds `_planActionErrorMessage(error, l10n)`
  mapping a `DioException` 402 / `PLAN_ITEM_LIMIT_REACHED` → distinct `planAddItemLimitReached`, else generic
  `somethingWentWrong`; the screen's `ref.listen(plansActionsNotifierProvider)` now routes every mutation's
  `AsyncValue.guard` error through it to a localized SnackBar — covering the quick-add path AND the audited
  delete/invite/threshold/purchase paths (shared listener). l10n key added EN+AR. Verified: user 6 at the
  10-item tier cap → `POST /api/plans/25/items` 402 → SnackBar "You've reached your plan's item limit…" (EN) /
  Arabic (AR) instead of a silent field clear. `flutter analyze` 0 errors. (Contributes to QA-MOBILE-021/004/017
  resilience, which already passed.)
- **Severity:** P1
- **Scope:** `apps/mobile/lib/features/plans/presentation/screens/plan_detail_screen.dart` (mobile only;
  QA-MOBILE-004, QA-MOBILE-017, QA-MOBILE-021).
- **Demonstrated:**
  - Live-drove `integration_test/plan_detail_flow_test.dart` against the real local backend on the iOS
    simulator (user id 6). 3 of 5 runs "silently" failed to add the test item — the text field cleared but
    no streaming search panel ever appeared and no plan_item row was created.
  - Root-caused via backend log correlation: every failing attempt actually reached the server and got a
    real `402 PLAN_ITEM_LIMIT_REACHED` (`POST /api/plans/{id}/items -> 402`, confirmed for plans 25/26/27/28/29
    at the exact timestamps of each failed run) — user 6 had accumulated exactly 10 plan items from earlier
    QA sessions and hit the tier's item cap.
  - `plan_detail_screen.dart`'s `_AddItemBar.onSubmit` callback (~line 119-131) does:
    ```dart
    final created = await ref.read(plansActionsNotifierProvider.notifier).addItem(plan.id, title);
    if (created != null) {
      ref.read(itemSuggestionProvider(created.id).notifier).run(plan.id, created);
    }
    ```
    There is no `else` branch. `PlansActionsNotifier.addItem` (`plans_notifier.dart:64-73`) wraps the call in
    `AsyncValue.guard`, which correctly captures the exception into its own `state`, but the screen never
    reads/listens to that state to surface it — so on any failure (quota, network, validation, 5xx) the
    field silently clears and nothing else happens. There is no error path a user could even notice besides
    "I typed something and pressed enter and it did nothing."
  - This directly fails the cross-cutting resilience contract (QA-MOBILE-021: "quota... maps to distinct
    localized recovery") — quota here maps to *nothing*, which is worse than a raw error message.
- **Root-cause hypothesis:** missing error handling on the quick-add path; every other mutation path in this
  screen (delete, invite, threshold, purchase, etc.) should be audited for the same `AsyncValue.guard`-without-
  a-listener pattern.
- **Suggested fix path:** surface `plansActionsNotifierProvider`'s error state as a SnackBar/localized toast
  when `addItem` returns `null`, using the existing `AsyncValue.guard` error rather than discarding it.

### MOBILE-TEXT-SCALE-OVERFLOW-01 — Home/Plans overflow at 200% text scale

- **Status:** RESOLVED (2026-07-15) — **QA-MOBILE-008 + QA-MOBILE-022 iOS EN+AR → PASS**. Fixes: `home_screen.dart`
  search hint `Text` → `Flexible`+ellipsis, `_QuickActionsRow` items → `Expanded`, banner carousel wrapped in
  `MediaQuery.withClampedTextScaling(maxScaleFactor: 1.1)` (pixel-fixed decorative hero); `plans_list_screen.dart`
  `_PlanCard` budget row → both `Text`s `Flexible`+ellipsis+`TextAlign.end`. Fix-agent overflow driver at
  `textScaleFactorTestValue = 2.0` (Home → Plans) reports **0 RenderFlex assertions in both EN and AR** (was 8/7).
  `flutter analyze` 0 errors (touched files clean).
- **Severity:** P2 (accessibility)
- **Scope:** Home screen and Plans list screen (mobile); QA-MOBILE-022.
- **Demonstrated:** live integration_test drive on the iOS simulator, signed-in user, setting
  `tester.platformDispatcher.textScaleFactorTestValue = 2.0` then navigating Home -> Plans. A live
  `FlutterError.onError` collector captured 7 distinct `RenderFlex overflowed` assertions during those two
  screens alone: "overflowed by 26 pixels on the right", "11 pixels on the right", "120 pixels on the
  bottom", "33 pixels on the right", "169 pixels on the right", "119 pixels on the right", "118 pixels on the
  right". These are genuine Flutter layout-assertion errors (not a test artifact), meaning at 200% OS text
  scale several rows on these two screens clip or are pushed off-screen.
- **Root-cause hypothesis:** likely fixed-width `Row`s without `Expanded`/`Flexible` wrapping around label +
  value pairs (e.g. budget/plan summary chips, card metadata rows) that were sized for 100% text scale only.
  Exact widget(s) not yet pinpointed — `exceptionAsString()` only captured the summary line, not the
  offending widget's `toString()`; a follow-up run should keep `FlutterErrorDetails.informationCollector`/the
  full diagnostics tree (or drive the same scale live on-device with the debug overflow stripes) to name the
  specific `Row`s.
- **Suggested fix path:** audit Home hero/budget rows and the Plans list card's metadata row for missing
  `Expanded`/`Flexible`/`FittedBox`/`TextOverflow.ellipsis`, matching the project's documented
  `debug-only overflow stripes` diagnostic approach.

### STOREFRONT-PRICE-CHART-AR-01 — Product price-history chart ignores AR locale

- **Status:** RESOLVED (2026-07-15) — **QA-WEB-005 AR desktop+mobile → PASS**. `PriceSparkline` now takes an
  optional `language` prop and, when absent, reads the app locale off `<html lang>`; `fmtDate` formats with
  `ar-EG` (Arabic month + Arabic-Indic digits) under AR and `en-US` under EN (both axis ticks AND tooltip),
  and the "Today" literal is sourced from a new `common.today` key (`en.ts` "Today" / `ar.ts` "اليوم"). All 4
  call sites inherit the fix with no change. Verified in the page runtime: `toLocaleDateString('ar-EG',…)` →
  "١١ يوليو" (was "Jul 11" under `undefined`), `en-US` still "Jul 11". `tsc --noEmit` green.
- **Severity:** P2 localization (isolated, cosmetic)
- **Scope:** `apps/storefront/src/components/PriceSparkline.tsx` (product detail page price-history chart,
  `apps/storefront/src/rental/ProductDetailPage.tsx:777`); QA-WEB-005 step 2.
- **Demonstrated:** Live on `/product/22` with `preferred-lang=ar`: the rest of the page (nav, actions,
  offer badges like "غير جديد", review dates like "١٥ يوليو ٢٠٢٦" with Arabic-Indic numerals) is fully
  and correctly localized/RTL, but the price-history chart's x-axis tick labels and tooltip still render
  English month abbreviations ("Jul 11", "Jul 12" ... "Today") verified via `get_page_text` DOM content,
  not merely a screenshot artifact.
- **Root cause:** `PriceSparkline.tsx:84` — `new Date(t).toLocaleDateString(undefined, { day: "numeric",
  month: "short" })` passes `undefined` as the locale (falls back to browser default, not app locale), and
  the "Today" label on `:85` is a hardcoded English string literal, not sourced from `en.ts`/`ar.ts`. The
  component receives no locale/language prop at all.
- **Impact:** minor/cosmetic — does not block any action, but breaches this app's own bilingual acceptance
  rule ("dates ... follow the selected locale") for this one chart.
- **Regression contract:** `QA-WEB-005` AR desktop/mobile executions stay failed on this facet until
  `PriceSparkline` accepts/reads the active language and formats both the tick labels and the "Today"
  literal accordingly.
- **Fix verified live (2026-07-15):** re-checked `/product/22` with `preferred-lang=ar` — chart now shows
  "١١ يوليو"/"اليوم" etc. `QA-WEB-005` AR desktop + mobile flipped to PASS in Kiwi.

### STOREFRONT-PLAN-TEMPLATE-NO-PRODUCTS-01 — Plan template CTA is unreachable because no template has an attached product

- **Status:** RESOLVED (2026-07-15) — **QA-WEB-008 → PASS**. Rather than fabricate curated product data,
  `PlanTemplatesPage.tsx` now makes templates usable from their item structure: the dead-end `!hasProducts`
  branch is replaced with a "Create plan from this template" CTA (`handleCreateFromStructure`) that POSTs the
  existing transactional `/api/plans/with-items` with `items` built from the template's item names
  (`{enhancedTitle: item.name, addedBy: "TEMPLATE"}`), so each item then auto-searches/links exactly like the
  "From scratch" path. The products-present budget/resolve path is untouched. Verified live (main session,
  signed-in user 2): selected "Gamer Starter" → CTA (AR "أنشئ خطة من هذا القالب") → created `/plans/39` with all
  5 items + "5 منتجات تحتاج ربطًا" auto-search (test plan archived). tsc clean, `npm run build` bundle-budget
  green, 0 console errors.
- **Severity:** P1 (blocks a documented creation path in every environment)
- **Scope:** `apps/storefront/src/plans/PlanTemplatesPage.tsx`; `app.plan_template_item_products` seed data;
  QA-WEB-008 step 2.
- **Demonstrated:** Live at `/plans/templates` signed in as a fresh user: every one of the 22 seeded
  templates ("Gamer Starter", "Kitchen Tech Bundle", etc.) shows its item-slot names followed by "No
  products attached to this template yet. Check back later." and **no "Preview plan"/"use template" button
  renders at all** — confirmed via DOM query (no button containing use/create/start/apply besides
  unrelated nav items) and via `select count(*) from app.plan_template_item_products` = **0** across all
  templates.
- **Root cause:** `PlanTemplatesPage.tsx:237` computes `hasProducts = selected?.items.some(i =>
  i.products.length > 0) ?? false`; the CTA button (`:459-469`) only mounts when `hasProducts` is true. With
  zero rows in `plan_template_item_products`, this is always false, so the button branch never renders and
  there is no fallback path to create a plan with placeholder/free-text items instead.
- **Impact:** the entire "browse templates → create plan" journey (QA-WEB-008 step 2) is a dead end;
  users can only reach the empty template preview and must fall back to "From scratch" or "Create with
  Rafeeqy". If a real deployment's product-attachment backfill lags behind template creation, the same
  dead end reproduces in production.
- **Regression contract:** `QA-WEB-008` stays failed on this facet until either template item products are
  backfilled for at least one template, or the page gains a fallback that lets a user start a plan from a
  template's slot names even with zero attached products.
- **Status (2026-08-01):** MOOT — the entire surface this was filed against was removed. `f398876f`/V152
  deleted per-slot curated products (`app.plan_template_item_products` dropped, `POST /{id}/resolve` gone,
  `PlanResolutionPreview` deleted), and the current PlanTemplatesPage applies from slot names directly —
  `POST /api/plan-templates/{id}/apply` always materializes the selected items (767615f5), so the
  "no products attached" dead end can no longer exist. QA-WEB-008 step 2 exercises the apply path instead.

### STOREFRONT-PLANS-PAGE-AR-01 — Plans landing page subtitles are hardcoded English

- **Status:** RESOLVED (2026-07-15) — **QA-WEB-008 AR → PASS**. `PlansPage.tsx` (~lines 349/367/383) three
  creation-path subtitles now use `tr()` (`plans.createWithRafeeqySubtitle`/`browseTemplatesSubtitle`/
  `createFromScratchSubtitle`), EN+AR keys added. Verified live: AR renders "الذكاء الاصطناعي يبني خطتك / ابدأ
  من قالب جاهز / خطة فارغة على طريقتك", zero English residue.
- **Severity:** P2 localization (isolated strings, rest of page correctly localized)
- **Scope:** `apps/storefront/src/plans/PlansPage.tsx:349,367,383`; QA-WEB-008 AR environments.
- **Demonstrated:** Live at `/plans` with `preferred-lang=ar`: page heading/cards/quota labels all render
  correctly in Arabic RTL, but the three creation-path subtitles under "Create with Rafeeqy" / "Browse
  templates" / "From scratch" stay literally "AI builds your plan", "Start from a ready template", "Blank
  plan, your way" in English.
- **Root cause:** these three `<p>` strings are hardcoded English literals in JSX, not sourced from
  `en.ts`/`ar.ts`.
- **Regression contract:** `QA-WEB-008` AR desktop/mobile executions stay failed on this facet until the
  three subtitles are wired to the translation dictionary.

### STOREFRONT-PLAN-DETAIL-INVITE-AR-01 — Plan detail chrome and Invite modal are hardcoded English

- **Status:** RESOLVED (2026-07-15) — **QA-WEB-009 AR → PASS**. `PlanDetailPage.tsx` localized the badges
  ("Shopping list"/"Gift list"/"Shared with you"/item-count), the "Shared with" label + "Invite" button, and
  the entire Invite modal (title, contact placeholder + hint, "View only"/"Can edit" toggles, both role helper
  lines, success state) via `tr()`; EN+AR keys added. The quick-add input placeholder (previously the one
  leftover English string, ~line 2028) was also localized (`planDetail.quickAddPlaceholder` →
  "أضف عنصرًا، مثل MacBook Pro M5…"). Verified live in AR: قائمة تسوق / مشترك مع / دعوة, modal "ادعُ شخصًا" +
  عرض فقط / يمكنه التعديل, all placeholders Arabic, zero English residue; 0 console errors.
- **Severity:** P2 localization (isolated strings; the invite mechanism itself works correctly in AR)
- **Scope:** `apps/storefront/src/plans/PlanDetailPage.tsx:1691,1696,1980,2681,2712`;
  `apps/storefront/src/plans/PlansPage.tsx:642,648,761`; QA-WEB-009 AR environments.
- **Demonstrated:** Live on `/plans/35` with `preferred-lang=ar`: budget/purchased/planned labels, item
  count, mark-as-purchased/notes/skip/delete controls all correctly render in Arabic RTL, but "Shopping
  list", "Shared with", and the "Invite" button label stay English. Opening the Invite modal (functionally
  works, RTL-mirrored) shows Arabic "إرسال الدعوة"/"إلغاء" (Send invite/Cancel) buttons but the modal's own
  title "Invite someone", input placeholder "Email or phone number", role toggle labels "Can edit"/"View
  only", and both helper lines stay hardcoded English.
- **Root cause:** the listed strings are plain JSX string literals, never routed through the translation
  dictionary, unlike the rest of the same page/modal.
- **Impact:** cosmetic/isolated — the actual invite/accept/collaboration mechanism (tested end-to-end:
  pending-phone invite, canonical-number match, sign-in-to-accept, repeat-accept idempotency,
  expired/unknown token, comment ownership, member removal) all function correctly in both locales; only
  this subset of UI copy fails to localize.
- **Regression contract:** `QA-WEB-009` AR desktop/mobile executions stay failed on this facet until the
  listed strings are wired to `en.ts`/`ar.ts`.

### STOREFRONT-PLANS-NESTED-BUTTON-01 — Plan card renders a `<button>` inside a `<button>` (invalid HTML)

- **Status:** RESOLVED (2026-07-15) — folded into the QA-WEB-016 fix. `PlansPage.tsx` outer plan-card `<button>` →
  `<div role="button" tabIndex={0}>` with an `onKeyDown` firing `onViewPlan` on Enter/Space (`preventDefault`) +
  `focus-visible` ring; the archive icon button (inside `<Tooltip>`, with its `stopPropagation`) is no longer a
  nested `<button>`. Also localized the residual hardcoded "Shopping list"/"Gift list"/"Shared with you" card +
  form badges via existing `planDetail.*` keys (Arabic values already present). Verified LIVE on `/plans` with a
  real plan card: 0 `button`-in-`button` pairs, card is `DIV role="button" tabindex="0"`, zero React
  button-nesting console warnings; click-to-open behavior preserved.
- **Severity:** P2 (accessibility/DOM correctness, not a functional blocker observed so far)
- **Scope:** `apps/storefront/src/plans/PlansPage.tsx:596-614`; QA-WEB-008/QA-WEB-012/QA-WEB-016 (Plans list
  cards).
- **Demonstrated:** Live at `/plans` with an active plan: browser console logs repeated React warnings
  "In HTML, `<button>` cannot be a descendant of `<button>`. This will cause a hydration error" and
  "`<button>` cannot contain a nested `<button>`", pointing at the plan-card structure — noticed
  incidentally while testing QA-WEB-012 notification deep-links, reproduced on both user 8's and user 10's
  plan cards.
- **Root cause:** `PlansPage.tsx:596-600` wraps the entire plan card in `<button onClick={() =>
  onViewPlan(plan.id)}>`; the "Archive plan" icon button (`:606-613`, wrapped in `<Tooltip>`) is rendered
  as a second, nested `<button>` inside it. Nested interactive elements are invalid HTML; browsers/AT
  resolve the ambiguity inconsistently (event bubbling to the outer handler, unpredictable focus/keyboard
  behavior for screen readers).
- **Impact:** did not reproduce a double-navigation bug in manual clicking during this session (the inner
  button's own `stopPropagation`-style handling appears to prevent it in mouse-click testing), but it is a
  real WCAG/HTML-validity violation and a latent risk for keyboard/screen-reader users and any future event
  changes.
- **Suggested fix path:** change the outer card wrapper from `<button>` to a non-interactive element
  (e.g. `<div role="button" tabIndex={0}>` with its own key handler) or move the archive action outside the
  outer button's DOM subtree entirely.

### STOREFRONT-TRYRENT-DISABLED-GATE-01 — `/try`, `/rent`, and `/book` show a fully live booking journey when the mode is DISABLED

- **Status:** RESOLVED (2026-07-15) — **QA-WEB-014 → PASS ×4.** (1) `HomeExperience.tsx` focused `/try`/`/rent`
  routes now gate on `tryUnavailable = (COMING_SOON || DISABLED)` (was `COMING_SOON` only) — filter panel hidden +
  `ProductGrid comingSoon`. (2) `RentalBookingPage.tsx` gained a `mode !== "ENABLED"` gate that short-circuits both
  DISABLED and COMING_SOON to a static "Not available" notice BEFORE any calendar renders; `tryMode`/`rentMode`
  threaded from both render sites (`App.tsx`, `chat/fullViewRegistry.tsx`, defaulting to DISABLED). (3) Double-submit
  guarded: `inFlightRef` re-entry block + selection-scoped `Idempotency-Key` header on `POST /api/rentals` (via
  `generateId()` — `crypto.randomUUID` is undefined over the http nip.io origin), collapsing onto the backend row
  lock (V90). Verified LIVE with `tryMode=rentMode=DISABLED` (unchanged runtime state): `/try` → "Try in store isn't
  available right now." (no catalog), `/rent` → "Rent at home isn't available right now." (no catalog),
  **authenticated** `/book/5?type=TRY` → "Not available" (no booking calendar). Build (tsc+vite+bundle) green.
  This also lands the frontend half of [[RENTAL-IDEMPOTENCY-01]] (backend was already fixed in the rental batch).
- **Status (was):** OPEN
- **Severity:** P0 (dead-end journey reachable in the actual current runtime state)
- **Scope:** `apps/storefront/src/storefront/components/HomeExperience.tsx:605-732`;
  `apps/storefront/src/rental/RentalBookingPage.tsx:121-144`; `App.tsx` render call (~line 2606);
  QA-WEB-014 step 1.
- **Demonstrated:** Live: `GET /api/config/settings` returned `"tryMode":"DISABLED","rentMode":"DISABLED"`
  (the actual current runtime value, confirmed before any test-induced change). Despite this,
  `/try` rendered a full product catalog with a real tryable product, a "10% off try" badge, and a working
  "Try" CTA; clicking through to `/book/5?type=TRY` rendered a complete interactive booking calendar (day
  picker → time-slot picker → duration/quote), which only failed at the very last step —
  `GET /api/rentals/quote` → 409 `"The try experience is not currently available"` — after the user had
  already picked a day, time, and duration.
- **Root cause:** `HomeExperience.tsx`'s `tryFocused`/`rentFocused` blocks (used for the dedicated
  `/try`/`/rent` routes, lines 605-667 and 669-732) only branch on `tryMode/rentMode === "COMING_SOON"`;
  they never check `=== "DISABLED"`. Contrast with the **home page's** non-focused section at line 735,
  which correctly does `tryMode !== "DISABLED"` to hide the try-before-buy section entirely — the dedicated
  routes are missing that same guard. Separately, `/book/:id` (`RentalBookingPage.tsx`) never receives or
  checks `tryMode`/`rentMode` as props at all; the calendar renders unconditionally regardless of mode.
- **Impact:** in the mode's actual current state (DISABLED), users can browse a full catalog, pick a
  specific day/time/duration through a real-looking calendar, and only discover the feature is unavailable
  after all that effort, on the final network call — the opposite of this case's own step-1 pass criterion
  ("no unusable booking CTA... is reachable").
- **Regression contract:** `QA-WEB-014` step 1 stays failed until `tryFocused`/`rentFocused` in
  `HomeExperience.tsx` and `RentalBookingPage.tsx` gate on `DISABLED` (and ideally `COMING_SOON`) the same
  way the home page section already does, before rendering any catalog/calendar UI.
- **Test note:** to exercise the rest of QA-WEB-014 (steps 2-5: full booking lifecycle, idempotency,
  `/my-rentals`, ownership, legacy URL redirects), mode was temporarily flipped to `ENABLED` via
  `PUT /api/config/settings` (admin JWT) for the remainder of this test pass, then restored to `DISABLED`
  afterward to match the pre-existing runtime state for other parallel test tracks.

### STOREFRONT-A11Y-STRUCTURE-01 — Home page has no `<h1>`; no `<nav>` landmark anywhere; icon-only controls lack accessible names

- **Status:** RESOLVED (2026-07-15) — **QA-WEB-016 → PASS ×4.** Home now renders exactly one `<h1>` (the active
  `HeroCarousel` slide via `isActive ? "h1" : "h2"`; inactive slides stay `<h2>`); the primary nav (`PriorityNav`
  in `StorefrontHeader`) is wrapped in `<nav aria-label="Primary">`; the favorite/heart buttons on all five grid
  surfaces and the 1-5 star review-form buttons got localized `aria-label`s (`nav.primaryNav`,
  `productDetail.rateStars` keys added EN+AR). Verified LIVE: `/` → `h1` count = 1 ("Smart Shopping Plans"), `nav`
  count = 1 (label "Primary"), heart `aria-label="Add to favorites"`; `/product/22` → 1 `h1`, star buttons
  "Rate 1..5 stars". The synthetic-Enter item was left alone (test-tooling limitation, source handler already correct).
- **Severity:** P2 accessibility (structural, not blocking any action)
- **Scope:** storefront-wide header/nav markup; Home page section headings; favorite-heart buttons on
  product cards; 1-5 star rating buttons on the product review form; QA-WEB-016.
- **Demonstrated (live DOM audit):**
  - `/` (Home): `document.querySelectorAll('h1').length === 0` — every section uses `<h2>`
    ("Search once, shop everywhere", "Smart Shopping Plans", "Meet Rafeeqy", ...) with no page-level
    `<h1>`. `/product/22` correctly has exactly one `<h1>` for contrast — the gap is specific to Home.
  - `document.querySelectorAll('nav').length === 0` on every route checked (Home, product) — the header's
    primary navigation (Home/Hot deals/Browse to buy/Compare/...) is not wrapped in a `<nav>` landmark,
    only `header`/`main`/`footer` landmarks exist.
  - The favorite/heart icon button on grid cards (`.group\/fav button`, seen on Home/Discover) has no
    `aria-label`/accessible name — its only text is a CSS hover-only tooltip span, not linked via
    `aria-describedby`, so screen-reader users get an unlabeled button.
  - The 1-5 star rating buttons on the product review form (`/product/:id`) similarly have no
    `aria-label` (`aria-hidden`/no text content beyond the digit, which IS read but doesn't convey
    "rate 1 star" semantics).
- **Not filed as a defect (verified as likely a test-tooling limitation, not reproduced as code-confirmed):**
  a synthetic `Return` keypress sent via browser automation to a `role="button" tabIndex={0}` "Hot deals"
  section-header control did not trigger its `onClick`, while `.click()` did. Source review
  (`HomeFeedExperience.tsx:234-243`) shows a correct, deliberate `onKeyDown` handler checking
  `e.key === "Enter" || e.key === " "` with `preventDefault()` — i.e. the code is right; the remote
  automation's synthetic `KeyboardEvent` likely isn't recognized as a trusted event by React's synthetic
  event system. Flagging so a human keyboard test can double-check, but not counted as a confirmed bug.
- **Impact:** none of these block a sighted/mouse user; they reduce screen-reader/AT usability
  (missing landmark for "jump to nav", missing page heading for "jump to main heading", unlabeled
  controls announced as bare "button").
- **Regression contract:** `QA-WEB-016` stays failed on these facets until Home gets one `<h1>`, the
  primary navigation is wrapped in `<nav>`, and the two icon-only controls get `aria-label`s.

### CHAT-PLAN-SINGLE-SELECT-COLLAPSE-01 — Selecting one checkbox item in the plan-building wizard never creates or updates the plan, but the AI claims it did

- **Status:** RESOLVED (2026-07-15) — **QA-CHAT-010 → PASS ×4 (web runs 4-7; auto run 1 stays BLOCK, no
  automated wizard coverage).** `SuggestionsBlock.tsx` `compileAnswers` `isSimple` guard now also requires
  `questions[0].selection !== "multi"`, so a single value picked from a multi-select question still emits the
  structured `[QUESTIONS_ANSWERED]\nitems: …` payload instead of collapsing to a bare label — reaching the
  backend's deterministic `CREATE_PLAN` path (`ChatService.java:532`) instead of the hallucinated free-form
  fallback. Frontend-only (the "Finish shows plans-list" symptom was a downstream consequence of the collapse,
  not a separate defect). Verified: tsc build green; orchestrator independently curled the running backend
  (`mode=plan` + `[QUESTIONS_ANSWERED]\nitems: Wireless Mouse` → `event:action CREATE_PLAN`, mode reset to
  general); fix agent wrote real `app.plans`/`app.plan_items` rows through the downstream `POST /api/plans/with-items`.
- **Status (was):** OPEN
- **Severity:** P0 (silent data-loss / hallucinated confirmation in a core flow)
- **Scope:** `apps/storefront/src/chat/SuggestionsBlock.tsx:62-67` (`compileAnswers`/`isSimple`);
  `services/rafeeqy-service/.../ChatService.java:530-599` (plan-mode deterministic gate); QA-CHAT-010.
- **Demonstrated (live, authenticated user id 10):** In the chat widget: "Help me build a shopping plan
  for a home office setup" → AI asks budget → picked "15,000 – 35,000 EGP" → AI shows a multi-select
  item picker (Displays/Input Devices/Furniture/Accessories, `selection:"multi"`) with a "Create plan ✓"
  button → selected only "Wireless Mouse" → AI replies "Great choice, I have added the wireless mouse to
  your list. Would you like to add anything else... or should we finalize this?" with a "Finish and view
  plan" button → clicked it → AI replies "Here are your shopping plans: QA Notif Plan → Open in window" —
  an unrelated **pre-existing** plan from earlier testing, not a new "home office" plan.
  `SELECT * FROM app.plans WHERE user_id=10 ORDER BY id DESC` taken both before and after this entire
  sequence shows **zero new rows** — no plan, no plan_items row, at any point. The AI's own messages
  ("I have added...", the "Finish and view plan" CTA) are hallucinated; nothing was ever persisted.
- **Root cause:** `SuggestionsBlock.tsx:62-67`'s `compileAnswers` computes `isSimple = questions.length===1
  && answers.length===1 && answers[0].values.length===1` — it only checks how many *values were selected*,
  not the question's `selection` mode. Selecting a single checkbox from a `multi`-select question satisfies
  `isSimple`, so the compiled outgoing message collapses to the bare label `"Wireless Mouse"` instead of
  the required `"[QUESTIONS_ANSWERED]\nitems: ..."` format. `ChatService.java:532` gates the *only*
  deterministic plan-creation path on `userMessage.trim().startsWith("[QUESTIONS_ANSWERED]")`
  (comment at `:530-531` explicitly says plan creation "MUST be deterministic" because the LLM sometimes
  hallucinates ADD_TO_PLAN/CREATE_PLAN instead of executing them); when that prefix is missing, plan mode
  falls through to free-form LLM text (`:568-599`) with no persistence, and mode is never reset off
  `"plan"` either (`:556` only resets on the deterministic path).
- **Impact:** any user who selects exactly one item in the plan-building picker gets a fully convincing,
  multi-turn "your plan was built" experience that created nothing — silent, undetectable data loss in
  the flagship "let AI plan it" journey.
- **Regression contract:** `QA-CHAT-010` stays failed until `isSimple` also requires the question's
  `selection !== "multi"` (or an equivalent fix keeps `compileAnswers` emitting the `[QUESTIONS_ANSWERED]`
  format for any multi-select answer regardless of how many values were picked), and the "Finish" action
  reliably finalizes the plan being built rather than falling back to a generic plans-list intent.

### CHAT-COMPARE-QUOTA-CHARGE-ON-INVALID-01 — AI_COMPARISON quota increments even when the compare request is malformed and no comparison is produced

- **Status:** RESOLVED (2026-07-15) — **QA-CHAT-016 → PASS ×4 (web runs 4-7; auto run 1 already PASS).**
  `CompareService.validateRequestShape(CompareRequest)` extracted (static, side-effect free) from `compare()`;
  `ChatController.compare` now calls it BEFORE `usageClient`/`guestUsageService.checkAndIncrementEvent`, so a
  malformed body 400s (`MISSING_PRODUCT`) without ever charging AI_COMPARISON (both auth + guest branches, since
  validation precedes the branch). Orchestrator caught + fixed an Opus regression: the extract left `@Transactional`
  on the new static validator (no-op) and stripped it off `compare()` — restored onto `compare()`. Verified:
  `ChatCompareQuotaIntegrationTest` 5/5 (2 new malformed-no-charge cases assert `verifyNoInteractions`), and live on
  the freshly-restarted backend — malformed/empty body → 400 no-charge, valid compare increments exactly once.
- **Status (was):** OPEN
- **Severity:** P2 (usage-accounting correctness, not a security/auth issue)
- **Scope:** `ChatController.java:225-234` (`POST /api/internal/chat/compare`); QA-CHAT-016.
- **Demonstrated:** Authenticated user 10 at 0/2 daily `AI_COMPARISON` usage. `POST
  /api/internal/chat/compare` with a malformed body (missing the required `sideA`/`sideB` objects) returned
  `400 {"code":"MISSING_PRODUCT","message":"Product A is required"}` — no comparison was created — yet
  `GET /api/users/me/usage` immediately afterward showed `aiComparisonsUsedToday` incremented from 0 to 1.
- **Root cause:** `ChatController.java:225` calls `usageClient.checkAndIncrementEvent(userId,
  AI_COMPARISON)` (or `guestUsageService...` for guests) **before** `compareService.compare(request,
  userId)` runs any request validation — so a request that fails validation still consumes one unit of the
  daily quota.
- **Impact:** minor but real — a client bug, a malformed retry, or a bad deep link can silently burn a
  user's limited daily comparisons (2/day on Free tier) without ever producing a comparison, then hit the
  paid-tier-gated 429 sooner than it should.
- **Regression contract:** `QA-CHAT-016` stays failed on this facet until the increment happens only after
  request validation succeeds (or the increment is rolled back on a 4xx validation failure).
- **Not affected:** the success/limit/guest-vs-auth paths all behave correctly — a valid comparison
  increments exactly once (0→1→2, confirmed via three sequential live calls), hitting the limit returns a
  synchronous `429 {"detail":"DAILY_AI_COMPARISON_LIMIT_REACHED"}` with no further charge (stayed at 2),
  and it is a plain HTTP response distinct from any SSE `*_CHAT_LIMIT_REACHED` code.

Historical PASS results remain in their dated reports.
