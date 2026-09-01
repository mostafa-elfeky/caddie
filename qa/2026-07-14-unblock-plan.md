# TrynBuy / Rafeeqy blocked-case unblock plan — 2026-07-14

This plan is derived from the current Kiwi state after pass 2. It assigns every uniquely BLOCKED case to one primary lane. A lane is an execution strategy, not a status: no case moves from BLOCKED until every declared step is exercised and observed.

| Lane | Cases | Exit rule |
|---|---:|---|
| A — automatable now | 74 | Deterministic test covers every declared step and produces PASS/FAIL evidence. |
| B — controlled local harness | 3 | Disposable seeded stack plus simulator/AVD run completes the declared workflow. |
| C — manual/live | 12 | Named physical device/live setup is run and archived; automation evidence alone is insufficient. |
| **Baseline total** | **89** | **Immutable input inventory; later dispositions are recorded separately.** |

Execution update: `QA-CHAT-016` and `QA-API-012` moved to PASS; `QA-PLATFORM-004`, `QA-API-001`,
`QA-API-002`, `QA-API-003`, `QA-API-004` and `QA-API-005` moved to FAIL after complete Lane A runs.
`QA-API-006`, `QA-API-007` and `QA-API-008` also moved to FAIL after their complete Lane A billing,
file and AI-policy runs. The remaining unique BLOCKED count is 78; see
`2026-07-14-unblock-execution.md`.

**Scope note (Android descoped, 2026-07-14):** the Android EN/AR environments are intentionally OUT OF
SCOPE at the user's direction. The two Android TestRuns (15, 16) and their 48 execution records are frozen
as-is; do not treat them as outstanding work. Mobile cases still
reach a verdict on their declared **iOS EN/AR** environments, which are NOT skipped. Re-scope Android only
when the SDK/AVD is available on the target machine.

## Backoffice

| Case | Lane | Exact unblock mechanism / fixture |
|---|:---:|---|
| QA-BACKOFFICE-001 | A | MockMvc + Playwright with guest/admin/rentals JWTs, expired token and concurrent 401 fixture; assert UI recovery and server role matrix. |
| QA-BACKOFFICE-002 | A | Testcontainers CRUD of Chat config plus mocked Chat consumer; assert cache propagation, versioning and restore. |
| QA-BACKOFFICE-003 | A | Seed store/category routing in Testcontainers, run provider planner with network stubs, mutate config, and assert only subsequent searches change. |
| QA-BACKOFFICE-004 | A | Seed global/plan AI settings and tiers, stub AI, and assert precedence, isolation, audit and rollback. |
| QA-BACKOFFICE-005 | A | Seed moderation queue; exercise approve/reject/retry concurrently through real controller and assert one audit/state transition. |
| QA-BACKOFFICE-006 | A | Playwright route/history suite with heavy-page API fixtures, delayed responses and state assertions. |
| QA-BACKOFFICE-007 | A | Testcontainers/MockMvc isolated product, coupon/template and rental CRUD with cross-entity diffs and cleanup. |
| QA-BACKOFFICE-009 | A | Full catalog lifecycle integration test with image fixture, validation, optimistic locking, status transitions and public readback. |
| QA-BACKOFFICE-010 | A | Multipart media fixtures plus moderation/link integration; reject unsafe media and verify upload cleanup/ownership. |
| QA-BACKOFFICE-011 | A | Reference-integrity integration matrix for tags/categories/stores, duplicates, in-use deletes and public propagation. |
| QA-BACKOFFICE-012 | A | Fixed-clock rental configuration/lifecycle integration using locations, hours, closures and duration tiers. |
| QA-BACKOFFICE-013 | A | Parameterized moderation controller test for every queue, reason, actor, target and idempotent retry. |
| QA-BACKOFFICE-014 | A | Nested plan-template CRUD/resolve/public-cache integration with draft/published and rollback fixtures. |
| QA-BACKOFFICE-015 | A | Admin user/tier/override/usage/status role matrix with two users and effective-policy assertions. |
| QA-BACKOFFICE-016 | A | Deterministic AI provider boundary plus settings/training/relevance/cost CRUD, timeout and secret-redaction assertions. |
| QA-BACKOFFICE-017 | A | Controlled health/cache/inspection/refresh job test with fixed clock, duplicate queueing and provider failures. |
| QA-BACKOFFICE-018 | A | Local HTTP fixture for file upload/import SSRF/content/ownership/delete atomicity; no external network. |
| QA-BACKOFFICE-020 | A | Playwright + MockMvc fault matrix for loading, partial, 409/429/5xx, cancellation and retry idempotency. |
| QA-BACKOFFICE-021 | C | Manual desktop gate at 1280/768 widths with keyboard-only, VoiceOver, 200% zoom, high contrast and destructive-dialog focus evidence. |
| QA-BACKOFFICE-022 | A | Testcontainers store-routing/Arabic-support mutations plus recorded provider fixtures; assert subsequent EN/AR search plan and restore. |

## Chat

| Case | Lane | Exact unblock mechanism / fixture |
|---|:---:|---|
| QA-CHAT-007 | A | Spring SSE integration plus Playwright entry/context/config fixtures for guest/user, EN/AR, delayed locale switch and every basic intent. |
| QA-CHAT-008 | A | Parameterized deterministic wizard corpus through real ChatService and both web renderers; validate Back/Skip/Edit/Cancel and one normalized search. |
| QA-CHAT-009 | A | Controlled SSE action corpus with malformed/unknown payloads, cancel/retry, double click and URL allow-list assertions. |
| QA-CHAT-010 | A | Testcontainers plan-state machine with owner/editor/viewer/outsider, version conflicts, budget boundary and confirmation/idempotency. |
| QA-CHAT-013 | A | Fault/quota/feedback integration matrix for 400/401/403/404/409/429/5xx, disconnect, retry accounting and audit-row ownership. |
| QA-CHAT-014 | C | Manual keyboard/VoiceOver/reduced-motion/200%-zoom/long-stream performance gate on widget, full page and mobile; deterministic build/lint stays automated evidence. |
| QA-CHAT-016 | A | Implemented `ChatCompareQuotaIntegrationTest`: authenticated success/limit, guest-IP limit, exactly-one AI_COMPARISON charge and plain HTTP 429. |

## Mobile

| Case | Lane | Exact unblock mechanism / fixture |
|---|:---:|---|
| QA-MOBILE-001 | A | Flutter integration rig injects empty/valid/expired secure storage before main; controlled auth API verifies safe deep-link resume and no private flash on iOS and AVD. |
| QA-MOBILE-002 | A | Widget/integration stream fixture emits chunk-split signals, authoritative replacement, quota and disconnect in EN/AR; assert no internal marker. |
| QA-MOBILE-003 | A | Controlled Search stream batches, blocked provider and duplicate taps; assert merge/ranking/one navigation in EN/AR. |
| QA-MOBILE-004 | A | Run maintained plan-detail integration against disposable backend/JWT with cached search fixtures and cleanup. |
| QA-MOBILE-005 | A | Two-user invite/remote-refresh Flutter integration with valid/expired/used tokens, access removal and reconciliation. |
| QA-MOBILE-006 | A | Repository-controlled widget tests for optimistic favorite/notification success, rollback, paging, retry and user switch. |
| QA-MOBILE-007 | C | Physical Android+iOS with configured FCM/APNs; capture foreground/background/terminated delivery, permission denial/recovery and one deep-link handling path. |
| QA-MOBILE-008 | C | Small physical phone in EN/AR at 150% text with offline proxy, background/resume and reconnect; capture overflow, accessibility and duplicate-mutation evidence. |
| QA-MOBILE-009 | B | Run clean/warm installs on iOS simulator and Android AVD against seeded home partial-failure fixture; navigate full shell and verify persisted locale. |
| QA-MOBILE-010 | A | Flutter integration with guest/incomplete/complete/expired/two-user auth fixtures, safe/unsafe return URLs, profile persistence and concurrent 401s. |
| QA-MOBILE-011 | A | Recorded discovery API fixture for category/deal/pick/coupon routes, redirect, filter/paging/favorite and partial retry in EN/AR. |
| QA-MOBILE-012 | A | Full Chat integration using controlled SSE wizard/actions/plan/quota/disconnect/background fixtures on iOS simulator and AVD. |
| QA-MOBILE-013 | A | Search integration with cached/fresh/persisted/partial/quota streams, deep search, stale cancellation and locale change. |
| QA-MOBILE-014 | A | Product-detail integration fixtures for known/unknown, media/offers/history/reviews and all mutations with safe external URL capture. |
| QA-MOBILE-015 | A | Compare integration with distinct/same product, deep link, optional failure, side identity, share and locale switch. |
| QA-MOBILE-016 | C | Physical Android+iOS media gate for active-player ownership, horizontal panels, lock/background/audio interruption, rotation and screen-reader controls. |
| QA-MOBILE-017 | B | Seed owner/editor/viewer/outsider, templates and linked products in disposable DB; run complete plan/collaboration workflow on iOS simulator and AVD. |
| QA-MOBILE-018 | B | Seed public/private registries and two guest identities; run API-assisted concurrent reservation plus save/share/isolation on both simulators. |
| QA-MOBILE-019 | C | Two physical devices/accounts with FCM/APNs and token rotation; exercise favorites, notification paging and valid/invalid push in all app states. |
| QA-MOBILE-020 | A | Flutter route/widget integration for localized pricing/contact/legal actions and controlled offline document failure. |
| QA-MOBILE-021 | A | Fault-proxy integration parameterizes slow/empty/partial/offline/401/403/404/409/429/5xx across shipped data routes and retries. |
| QA-MOBILE-022 | C | Smallest supported phone plus large phone/tablet, EN/AR, 200% text, VoiceOver/TalkBack, reduced motion, high contrast, rotation and restore across every route. |
| QA-MOBILE-023 | C | Physical Android+iOS raw-pointer gate: tap, 600ms long press, five radial actions both firing modes, drag/snap persistence, hidden routes and RTL mirroring. |
| QA-MOBILE-024 | C | Physical Android+iOS animation/lifecycle gate for panel/page continuity, keyboard inset, minimize snapshot, nav flight, results nudge and Search pick bubble. |

## Platform and Storefront

| Case | Lane | Exact unblock mechanism / fixture |
|---|:---:|---|
| QA-API-001 | A | Implemented `IdentityLifecycleContractIntegrationTest` with controlled Google/SMS boundaries; definitive FAIL covers profile email mass assignment, missing token lifecycle, and rentals ADMIN privilege after all four sections ran. |
| QA-API-002 | A | Implemented `PublicCatalogConsistencyIntegrationTest`; definitive FAIL covers publication/localization, OG script/privacy and sitemap paging/canonicalization after all four sections ran. |
| QA-API-003 | A | Implemented `ProductAggregateContractIntegrationTest`; definitive FAIL covers inactive detail, child identity, review uniqueness/delete, anonymous/unsafe media mutation and lost-update concurrency after all four sections ran. |
| QA-API-004 | A | Implemented `RegistryContractIntegrationTest` with a reusable repository fixture boundary; definitive FAIL covers reservation concurrency/ownership and public/private OG rendering. |
| QA-API-005 | A | Implemented `RentalLifecycleContractIntegrationTest`; definitive FAIL covers global mode gating, booking idempotency, authorization/state transitions, cancellation, request dedupe/isolation and populated aggregation after all four sections ran. |
| QA-API-006 | A | Implemented `BillingLifecycleContractIntegrationTest`; definitive FAIL covers absent user checkout/webhook boundaries, non-idempotent retry errors, stale/post-cancel event ordering, anonymous authentication handling, provider-reference minimization, and effective Chat/Search usage after all four sections ran. |
| QA-API-007 | A | Implemented `FileLifecycleContractIntegrationTest`; definitive FAIL covers byte/size validation, orphan cleanup, ownership/list privacy, delete idempotency and filesystem/database compensation; controlled remote import and safe serving headers passed. |
| QA-API-008 | A | Implemented `AiPolicyContractIntegrationTest`; definitive FAIL covers settings/review versioning, numeric bounds, per-plan isolation, relevance-rule CRUD, async training dedupe and populated cost projection; controlled Chat/Search selection, timeout/fallback, one usage charge and one audit row passed. |
| QA-API-009 | A | MockServer provider batches and fixed clock for async state, dedup feedback, link/unlink, refresh/retry and terminal monotonicity. |
| QA-API-010 | A | Parameterized admin CRUD role/validation/conflict/cache/audit integration across stores, hours, locations, coupons, templates, tags and moderation. |
| QA-API-012 | A | Implemented default-hidden and explicitly-enabled OTP Spring contexts plus controlled SMS/email invite, E.164 signup, pending discovery and malformed/cross-channel isolation; definitive PASS. |
| QA-PLATFORM-001 | A | Production-preview Playwright suite over pricing/coupons/plans/product history/profile map with stable APIs and resource/pageerror assertions. |
| QA-PLATFORM-003 | A | Stateful Playwright auth/profile fixture with safe return URL, one PATCH, reload persistence, concurrent 401 and sign-out cache isolation. |
| QA-PLATFORM-004 | A | Implemented stateful Playwright matrix; definitive FAIL covers rapid duplicate, reload/list/remove/detail, navigation and controlled 503 rollback. |
| QA-PLATFORM-005 | A | Stateful Playwright plan fixture plus Testcontainers ownership check; one create/item/status/note, reload, outsider denial and cleanup. |
| QA-PLATFORM-006 | A | Playwright controlled settings/Chat fixtures for DISABLED and COMING_SOON, route/product CTA audit and zero rental mutations. |
| QA-PLATFORM-007 | A | Disposable enabled-mode booking fixture with validation, rapid double confirm, list/detail identity, cleanup and API persistence assertion. |
| QA-PLATFORM-008 | C | Physical/browser push permission with valid VAPID/service worker and seeded tracked product; trigger real local price-drop job, click push, verify read/dedup/re-alert. |
| QA-WEB-001 | A | Four-project Playwright locale shell with delayed home feeds, signed-in preference persistence, history/scroll and stale-response cancellation. |
| QA-WEB-004 | A | Controlled Search SSE Playwright corpus for direct/persisted/deep/refresh, delayed locale switch, quota/no-results/error and one usage charge. |
| QA-WEB-005 | A | Product Playwright fixture with full aggregate, optional failure, favorite/plan/Chat/review and external-link opener/tracking assertions. |
| QA-WEB-006 | A | Compare Playwright fixture for selection/deep link/partial optional data/saved slug/share/unknown/locale identity. |
| QA-WEB-007 | A | Recorded media Playwright test for paging/active player, linked actions, background failure, keyboard and reduced motion in four projects. |
| QA-WEB-008 | A | Stateful plan lifecycle Playwright with template/manual create, mutations/reload/delete cancel-confirm and outsider privacy. |
| QA-WEB-009 | A | Two-user invite/member/comment/revocation Playwright plus backend concurrency fixture, including phone canonicalization. |
| QA-WEB-011 | A | Stateful favorite Playwright across card/detail/list/reload/failure rollback and two-user cache isolation. |
| QA-WEB-012 | A | Stateful notification Playwright for badge/paging/read-all/failure rollback/deep links, locale and user switch. |
| QA-WEB-014 | A | Playwright settings matrix for disabled/coming-soon/enabled Try/Rent, booking validation/double-submit/list/detail and legacy URLs. |
| QA-WEB-016 | C | Manual four-viewport audit with keyboard, VoiceOver, 200% zoom, high contrast and reduced motion; archive focus order and overflow evidence. |

## Search

| Case | Lane | Exact unblock mechanism / fixture |
|---|:---:|---|
| QA-SEARCH-002 | A | Deterministic enricher contract corpus for EN/AR/mixed digits/currency/constraints/adversarial input plus malformed/timeout/failure fallback. |
| QA-SEARCH-003 | A | Provider planner integration with exact/fallback routes, enabled/blocked/dedup/cap/override and concurrent config-version refresh. |
| QA-SEARCH-004 | A | Recorded per-store adapter fixtures for encoding/parsing/URL safety and V76 Arabic backfill cost guard/same-row merge. |
| QA-SEARCH-005 | A | Versioned EN/AR golden relevance corpus covering identity/variants/accessories/condition and perturbation thresholds. |
| QA-SEARCH-006 | A | Deterministic/AI ranking integration plus malformed winner, explanation/raw attribution and idempotent user-scoped feedback. |
| QA-SEARCH-007 | A | Fixed-clock/parallel Testcontainers test for cache dimensions, canonical creation, candidate dedup, TTL/force refresh and invalidation restore. |
| QA-SEARCH-008 | A | Controlled provider failure/deep-search stream with eligible/exhausted providers, duplicate merge, cancellation and atomic usage. |
| QA-SEARCH-009 | A | Guest/free/paid security/quota/failure transaction matrix with concurrent limits and sanitized logs/metrics/correlation assertions. |
| QA-SEARCH-010 | C | Run deterministic golden corpus first, then an explicitly approved small live-store allow-list; archive every query/provider result and latency without hiding failures. |

## Evidence and status rules

- Lane A tests must use real application boundaries where the case requires them: Spring context/security/migrations/PostgreSQL, browser/mobile renderer, or controlled SSE/network boundaries.
- Lane B data must live only in the disposable QA database; the seeder must refuse production-like targets and emit a fixture manifest with IDs/tokens and cleanup ownership.
- Lane C executions must name OS/device versions and archive screenshots/video, accessibility settings, logs and provider results as applicable.
- A failing assertion is a definitive FAIL only after later steps are still exercised or independently proven; an early crash that prevents the remaining matrix stays BLOCKED.
- Per-environment Kiwi executions stay BLOCKED when only another environment ran. Unique-case PASS/FAIL does not silently upgrade unexecuted Android, locale, viewport or physical-device variants.
