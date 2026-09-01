# Platform API — Missing Integration Contract Cases

[Platform plan](../plan.md) · [Coverage traceability](../../coverage-traceability.md) ·
[QA template](../../templates/test-case-template.md)

These are integration-first cases for controller families not fully represented by the existing automated
suite. Execute against the real Spring context, PostgreSQL/Testcontainers, security filters, migrations,
and deterministic fakes for external providers. Assert status, schema, persisted state, authorization,
idempotency, isolation, and observable side effects—not only mocked method calls.

## `QA-API-001` — Authentication and identity contracts resist replay and privilege escape

| Field | Value |
|---|---|
| Requirement/scenario | `AuthController`; identity/profile/admin role boundaries |
| Priority | `P0` |
| Type | API integration / Security |
| Execution | Automated integration candidate |

### Objective

Cover phone/OTP, Google, refresh/session, profile completion, admin login, expiry, and account isolation.

### Preconditions and data

- Real security filters/database; deterministic OTP/Google verifier; guest, two users, admin, rentals operator.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Submit malformed, expired, wrong, replayed, then valid OTP/Google credentials | Failures create no account/session; valid verification creates/links the intended identity once. |
| 2 | Complete/update profile and attempt immutable/other-user fields | Allowed values persist; mass assignment and cross-user update are rejected. |
| 3 | Exercise expiry/refresh/revocation/sign-out and concurrent expired requests | Revoked/expired credentials stay invalid; one recovery path cannot resurrect old session. |
| 4 | Call user/admin/rentals endpoints under each role | Every endpoint enforces server-side least privilege with no sensitive error body. |

### Pass criteria

- Identity creation/linking, replay defense, profile ownership, lifecycle, and role matrix pass transactionally.

## `QA-API-002` — Home, feeds, taxonomy, SEO, and sitemaps expose consistent public catalog data

| Field | Value |
|---|---|
| Requirement/scenario | Home/StorefrontHome/StorefrontFeed/Brand/Product/SearchCategory/SEO/Sitemap controllers |
| Priority | `P0` |
| Type | API integration / Localization / SEO |
| Execution | Automated integration candidate |

### Objective

Verify public lists, eligibility, ordering, bilingual fallback, cache behavior, OG metadata, and sitemap safety.

### Preconditions and data

- Active/inactive products, brands/categories, EN/AR/missing translations, deals/picks, private records, stale cache.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Request home/feed/brand/category/deal/pick data in EN and AR with paging/filtering | Only eligible records appear once in deterministic order; locale/fallback contract holds. |
| 2 | Mutate source status/price/category and test cached/fresh reads | Cache key includes relevant locale/query and invalidation prevents stale visibility past policy. |
| 3 | Request product/comparison/registry OG data for public/private/unknown identities | Public metadata is escaped/canonical; private/unknown data is not leaked. |
| 4 | Generate sitemap indexes/pages at boundaries | URLs are canonical, unique, escaped, paged, and exclude private/inactive/query routes. |

### Pass criteria

- Public discovery, cache, locale, eligibility, metadata, and sitemap datasets are mutually consistent.

## `QA-API-003` — Product detail, offers, history, availability, reviews, and media share one identity

| Field | Value |
|---|---|
| Requirement/scenario | `ProductController`; review/video/preview/best-deal/price APIs |
| Priority | `P0` |
| Type | API integration / Data integrity / Security |
| Execution | Automated integration candidate |

### Objective

Cover extended product contracts beyond basic catalog CRUD and Search linking.

### Preconditions and data

- Product with stores/offers/history/media/reviews/flags; inactive/unknown product; two users; invalid URLs/content.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Read list/detail/preview with filters, locale, unknown/inactive IDs | Schema/identity/eligibility are consistent and inaccessible items do not leak. |
| 2 | Read offers, best deal, history, availability, flags, review summary and videos | Every child references requested product; price/time units and winner eligibility are correct. |
| 3 | Create/edit/delete review under invalid, duplicate, other-user and moderation states | Validation/ownership/one-review policy holds; aggregates update transactionally. |
| 4 | Submit unsafe offer/media URL and concurrent status/update requests | Unsafe content is rejected; optimistic/version conflict cannot leave partial child state. |

### Pass criteria

- Product aggregate identity, eligibility, ownership, moderation, concurrency, and derived values pass.

## `QA-API-004` — Registry visibility, reservation concurrency, saving, and OG data are isolated

| Field | Value |
|---|---|
| Requirement/scenario | `RegistryController`; `RegistryOgController`; Shopping Plan registry state |
| Priority | `P0` |
| Type | API integration / Security / Concurrency |
| Execution | Automated integration with parallel requests |

### Objective

Verify public/private data boundaries and one-winner reservation semantics.

### Preconditions and data

- Public/private plans, owner/member/outsider/guest, available/reserved items, two competing guest tokens.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Read public/private/unknown slugs with each identity | Only intended public projection is anonymous; membership/private fields remain protected. |
| 2 | Submit concurrent reserve/unreserve operations for one item | Transaction/constraint yields one valid final reservation and explicit conflict, without double count. |
| 3 | Save/unsave registry as two users and retry requests | Association is idempotent and user-scoped; source plan ownership is unchanged. |
| 4 | Request OG metadata before/after visibility/reservation changes | Cache/invalidation follows policy and never exposes reserver/private data. |

### Pass criteria

- Visibility, concurrency, token handling, saved-registry isolation, and metadata pass.

## `QA-API-005` — Rental availability, quote, booking, delivery, return, and requests are atomic

| Field | Value |
|---|---|
| Requirement/scenario | `RentalController`; `RentalRequestController`; duration/try pricing; hours/locations |
| Priority | `P0` |
| Type | API integration / State machine / Concurrency |
| Execution | Automated integration with fixed clock |

### Objective

Cover full rental lifecycle and distinguish booking records from coming-soon rental requests.

### Preconditions and data

- Fixed clock; enabled/disabled modes; product/location/hours/closures/pricing; two users; overlapping dates.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Query availability/quote across boundaries, closures, invalid duration and mode | Eligibility and price derive from active configuration; invalid input persists nothing. |
| 2 | Submit concurrent overlapping booking and repeated idempotency key | At most one conflicting booking succeeds; repeat returns same result without double inventory/charge. |
| 3 | Perform allowed/invalid deliver, return, cancel transitions under user/admin/rentals roles | State machine and role rules hold; timestamps/availability update atomically. |
| 4 | Submit/dedupe/list rental request while booking is disabled and inspect user isolation | Request is not a booking; duplicate is bounded; users see only their records. |

### Pass criteria

- Pricing, hours, availability, concurrency, idempotency, roles, states, and request/booking separation pass.

## `QA-API-006` — Admin-reconciliation billing lifecycle and usage effects are idempotent and user-scoped

| Field | Value |
|---|---|
| Requirement/scenario | `AdminBillingController`; `BillingController`; tier/usage controllers |
| Priority | `P0` |
| Type | API integration / Billing / Security |
| Execution | Automated (`BillingLifecycleContractIntegrationTest`); no real charges |

### Objective

Verify the admin-gated subscription lifecycle (start/activation, payment succeeded/failed reconciliation, renewal, cancel) and the resulting usage entitlement without real charges. Provider-specific checkout and provider webhooks are intentionally outside this layer (`docs/features/billing-subscriptions.md`): user-facing APIs must not directly activate paid access, so activation flows only through the ADMIN reconciliation surface. User self-serve checkout / signed provider webhooks are tracked as a separate backlog feature, not gated here.

### Preconditions and data

- Two users; a default free tier and a paid tier; an `Idempotency-Key` for the admin start; provider references for success/failure/duplicate reconciliation events; deterministic billing clock via seeded period boundaries.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Admin `POST /users/{id}/subscriptions` with missing tier, unknown tier, then a valid start replayed under the same `Idempotency-Key` | Missing tier → 400, unknown tier → 404 (neither creates a subscription/attempt/entitlement); valid start → 200; replay returns the SAME subscription id and yields exactly one subscription, one provider attempt, and one entitlement assignment. |
| 2 | Admin `payment-succeeded`/`payment-failed` reconciliation: anonymous, non-admin user token, admin; a duplicate success (same providerReference); an out-of-order failure after a settled success; a failed renewal charge | Anonymous → 401, non-admin → 403, admin → 200; first success extends exactly one period; duplicate does not extend again and produces one attempt; out-of-order failure → 409 with status unchanged (ACTIVE); a failure against an in-flight renewal charge → 200 with `PAST_DUE`. |
| 3 | `process-renewals` at/after period boundaries with a pending retry, recovery, user cancel-at-period-end, admin cancel-now, then a delayed success after cancel | Renewal creates one pending charge; a retry while pending does not duplicate it; recovery reactivates and extends; cancel paths downgrade to the default tier; a delayed success on a CANCELED subscription → 409 with status unchanged. |
| 4 | User `GET /api/billing/subscriptions` (self, other user, anonymous) and `/attempts` (cross-user); admin `GET /users/{id}/subscriptions`; Chat/Search usage before/after transitions | User sees only own subscriptions with provider secrets (customer id, payment-method ref) omitted; other user cannot enumerate; cross-user attempts → 404; anonymous → 401; admin read retains provider references; usage tier/limits follow the effective subscription exactly (free → paid → free on cancel). |

### Pass criteria

- Admin-start validation and idempotency, reconciliation authorization + event-order + duplicate idempotency, renewal boundaries, cancel/reactivation entitlement, user/admin read isolation, and usage entitlement all pass.

## `QA-API-007` — File upload, remote import, retrieval, listing, and deletion are hardened

| Field | Value |
|---|---|
| Requirement/scenario | `FileController` |
| Priority | `P0` |
| Type | API integration / Security |
| Execution | Automated integration with local HTTP fixture |

### Objective

Verify content validation, bounded remote fetch, names/paths, ownership, headers, and cleanup.

### Preconditions and data

- Valid image/video; oversized/polyglot/executable; traversal/unicode names; redirect/private/slow HTTP endpoints.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Multipart-upload valid and malicious variants | Content/size/name policy uses actual bytes; rejected upload leaves no DB/blob orphan. |
| 2 | Import safe URL and private/redirect-loop/oversized/slow URLs | SSRF, redirect, size and timeout policies stop unsafe fetch with no partial file. |
| 3 | Retrieve/list as owner, other user, admin, and anonymous; inspect headers | Authorization is consistent; type/disposition/cache headers prevent execution/sniffing. |
| 4 | Delete concurrently/repeatedly and simulate storage/DB failure | Delete is idempotent and compensation prevents dangling metadata or unrelated removal. |

### Pass criteria

- Upload/import/read/list/delete pass content, SSRF, ownership, header, atomicity, and cleanup gates.

## `QA-API-008` — AI settings, overrides, training, relevance, timeout, and cost are deterministic

| Field | Value |
|---|---|
| Requirement/scenario | AI settings/training/relevance controllers; Chat/Search consumers |
| Priority | `P0` |
| Type | API integration / Configuration / Resilience |
| Execution | Automated with deterministic AI provider |

### Objective

Prove configuration validation/versioning/secret safety and scoped behavioral propagation.

### Preconditions and data

- Global/plan settings, provider/models, masked secret, sample/rule, fixed AI responses/usage/timeout.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Read/write invalid and valid settings under user/admin roles | Only admin writes; bounds/enums/version hold; secrets never return or enter logs. |
| 2 | CRUD training samples/relevance rules with stale versions and duplicates | Validation/optimistic locking/uniqueness prevent lost updates. |
| 3 | Execute equivalent Chat/Search under global and plan override | Resolved provider/model/prompt/limit follows precedence and affects only intended scope. |
| 4 | Trigger provider timeout/error/fallback and inspect cost/usage | Bounded retry/fallback and status mapping hold; token/cost attribution is singular and correct. |

### Pass criteria

- Configuration is authorized, validated, versioned, secret-safe, scoped, resilient, and observable.

## `QA-API-009` — Ingestion queues, inspection, feedback, exports, links, and refresh stay coherent

| Field | Value |
|---|---|
| Requirement/scenario | Internal product search, pending refresh, inspection, preview, accepted-offer/feedback APIs |
| Priority | `P0` |
| Type | API integration / Async workflow / Data integrity |
| Execution | Automated with MockServer and fixed clock |

### Objective

Cover async Search operations beyond the dedicated relevance/best-deal matrix.

### Preconditions and data

- Known request/candidates/providers, duplicate callbacks, link target, refresh queue, accepted/rejected offer data.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Create request, poll/stream candidates, inspect/export under valid/invalid roles | Request identity/state is monotonic; internal detail/export is admin-only and escaped. |
| 2 | Submit duplicate provider batches/click/feedback/accepted-offer events | Dedup/idempotency gives one logical side effect and preserves raw attribution. |
| 3 | Link/unlink core product and recompute preview/best deal | Canonical identity changes intentionally, winner remains eligible, unrelated request is unchanged. |
| 4 | Queue/search-more/price-refresh concurrently, fail/retry provider, and reach terminal state | Work is bounded; blocked/failed provider is disclosed; retry cannot reset completed data or double usage. |

### Pass criteria

- Async identity, monotonic state, access, dedup, linking, feedback, refresh, and terminal behavior pass.

## `QA-API-010` — Admin configuration and content APIs enforce validation, roles, cache propagation, and audit

| Field | Value |
|---|---|
| Requirement/scenario | Chat config, stores/hours/locations, coupons, templates, tags/categories, comparison/review/deal admin APIs |
| Priority | `P0` |
| Type | API integration / Authorization / Configuration |
| Execution | Automated integration candidate |

### Objective

Apply a uniform contract to remaining admin CRUD and moderation controller families.

### Preconditions and data

- Admin/rentals/user; valid/invalid/duplicate/in-use records; stale versions; relevant public cache/consumer.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Submit anonymous and non-admin list/get/create/update/status/delete against stores/hours/locations/coupons/templates/tags (not only an admin run, which would pass while hiding the `SecurityConfig` `permitAll` fall-through) | Anonymous/non-admin writes return `401`/`403` with no persistence; admin succeeds; schema and not-found behavior are consistent (cross-reference `QA-API-011`/`CONFIG-AUTH-01`). |
| 2 | Submit invalid bounds, duplicate identity, stale version, in-use delete, and repeated retry | Validation/conflict is atomic; idempotency prevents duplicate/lost updates and unsafe cascades. |
| 3 | Verify Chat/Search/Storefront/rental consumer after accepted change | Cache/invalidation/refresh propagates only intended effective configuration/content. |
| 4 | Restore baseline and inspect audit/log/error output | Reversal succeeds; actor/time/version exist where supported; secrets/payload internals are absent. |

### Pass criteria

- All grouped admin APIs meet authorization, validation, versioning, retry, propagation, and audit contracts.

## `QA-API-011` — Configuration-mutation endpoints enforce admin authorization

| Field | Value |
|---|---|
| Requirement/scenario | `SecurityConfig`; `/api/config/**` and `/api/stores` write endpoints; issue `CONFIG-AUTH-01` |
| Priority | `P0` |
| Type | API integration / Security / Authorization |
| Execution | Automated API integration (role matrix) |

### Objective

Prove every configuration and store write endpoint rejects anonymous and non-admin callers server-side.

### Preconditions and data

- Anonymous, non-admin user, and admin identities against a real security filter chain and PostgreSQL.
- This case is currently EXPECTED TO FAIL: `SecurityConfig.java` gates only `PUT /api/config/settings` with
  `hasRole("ADMIN")` (line 76) then `.anyRequest().permitAll()` (line 80), so config/store writes are reachable
  anonymously. Confirmed live: anonymous `PUT /api/config/try-pricing` (and rental-duration-pricing, price-suggestion-tiers,
  store-hours) return `400` (past auth, at body validation) while control `PUT /api/config/settings` returns `401`.
- It must stay failing until `SecurityConfig` gates `/api/config/**` and `/api/stores` writes to `ADMIN` (`CONFIG-AUTH-01`).

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | As anonymous, submit `PUT /api/config/rental-duration-pricing`, `PUT /api/config/price-suggestion-tiers`, `PUT /api/config/price-suggestion-tiers/{serviceType}`, `PUT /api/config/try-pricing`, `PUT /api/config/store-hours`, `POST`/`PUT`/`DELETE /api/config/locations`, `POST`/`PUT /api/stores` | Target contract: each returns `401`/`403` and persists nothing. Current defect: endpoints accept the request (e.g. `400` at body validation), so this step fails until `CONFIG-AUTH-01` lands. Use only routes/verbs the controllers expose — an unsupported verb yields `405`, which is a routing failure, not authorization evidence. |
| 2 | Repeat every write above as a non-admin authenticated user | All are rejected with `401`/`403`; tiers/hours/locations/store rows are unchanged. |
| 3 | Submit the control `PUT /api/config/settings` anonymously and as non-admin | Both are rejected (`401`/`403`); confirms the admin gate that the other endpoints must match. |
| 4 | Submit each write as admin with valid payload, then read back and diff persisted state | Admin writes succeed and persist exactly the intended tiers/hours/locations/store change. |

### Pass criteria

- Every `/api/config/**` and `/api/stores` write is admin-only and server-side, with no anonymous or non-admin mutation.

## `QA-API-012` — Phone/email invite delivery and E.164 canonicalization link signup and plan invites

| Field | Value |
|---|---|
| Requirement/scenario | `ShoppingPlanService` invite/delivery; `AuthController` OTP; `PhoneNumbers`; SMS/Email senders (V89) |
| Priority | `P1` |
| Type | API integration / Identity / Delivery |
| Execution | Automated API integration (delivery no-op fake + canonical matching) |

### Objective

Prove phone/email invites and OTP signup deliver correctly and share one canonical E.164 identity for discovery.

### Preconditions and data

- Real security/database; `TwilioSmsSender` unconfigured so `send(...)` is a logging no-op (`TwilioSmsSender.java:56-69`);
  `LoggingEmailSender` stub; `OTP_EXPOSE_IN_RESPONSE`/`exposeOtpInResponse` toggled per step (`AuthController.java:108,119`).
- Owner plan; a phone in two raw formats that canonicalize to the same E.164 (`PhoneNumbers.canonicalize`); an email; a malformed phone.
- Column `invited_phone` (migration `V89__plan_member_invited_phone.sql`); repo `findByInvitedPhoneAndInviteStatus`.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Invite a member by phone (raw format) via `inviteMember` | `PhoneNumbers.isPhone` routes to phone; `invitedPhone` stored canonical E.164 (`ShoppingPlanService.java:412,~422-445`); `smsSender.send(...)` invoked as a no-op with no error when unconfigured. |
| 2 | Invite a member by email | `emailSender.send(...)` invoked (stub); no phone column set; email and phone channels do not cross-match. |
| 3 | Request OTP via `AuthController.requestOtp`→`generateOtp` with the flag off, then on | SMS delivery no-op when unconfigured; code echoed in the response only when `OTP_EXPOSE_IN_RESPONSE` is set. |
| 4 | Sign up/authenticate with the same phone in a different raw format, then `GET /api/plans/invite/pending?phone=` | Controller re-canonicalizes (`ShoppingPlanController.java:374`); `getPendingInvites(email,phone)` matches the stored canonical invite (`ShoppingPlanService.java:539`) so the pending invite resolves. |
| 5 | Request pending discovery with a malformed phone | Malformed input is rejected/normalized to no match; no unrelated invite leaks. |

### Pass criteria

- Phone and email invites deliver (no-op safe when unconfigured), OTP exposure is flag-gated, and phone signup and phone invite canonicalize to the same E.164 so pending-by-phone discovery matches without cross-channel bleed.
