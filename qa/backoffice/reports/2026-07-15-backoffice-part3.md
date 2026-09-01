# Backoffice — execution report, part 3 (unblock pass)

Date: 2026-07-15. Authenticated local admin (`admin`) + rentals-role (`rentals`, credentials set
locally for the role-boundary checks) against backend `:8080`, backoffice `:5174`, storefront
`192.168.1.13.nip.io:5173`. Kiwi run 14 updated per case with evidence comments. Disposable fixtures
carried an obvious `qa-` prefix and were removed in cleanup; real-looking data was restored exactly.

This pass took the 19 Backoffice cases that were BLOCKED (read-only observation only) and actually ran
their create/edit/delete, validation, role-restriction, session-expiry, moderation, and error matrices.

## Per-case disposition

| Case | Status | One-line reason |
|---|---|---|
| QA-BACKOFFICE-001 | PASS | Bad/valid login, reload-restore, logout, rentals nav restriction, direct-route fallback, concurrent-401 single clean recovery all verified; server-side rentals boundary re-verified after fix. |
| QA-BACKOFFICE-002 | PASS | starter_hint EN/AR round trip, cache invalidated instantly, live on storefront both locales, restored; double-save suppressed client-side. |
| QA-BACKOFFICE-003 | PASS | Store enable/disable + category remap round trip (API+DB); routing logic proven by `ProviderPlanningServiceTest` (green). No live search dispatched. |
| QA-BACKOFFICE-004 | PASS | Plan-scoped AI model override correctly grouped/isolated; tier-limit change propagates to public API; validation + rentals-denial hold; restored. |
| QA-BACKOFFICE-005 | PASS | All 4 moderation queues: approve/reject/retry-idempotent/not-found-explicit; found narrow P3 null-user defect. |
| QA-BACKOFFICE-006 | FAIL | Direct/reload/history all correct except nonexistent rental detail spins forever instead of not-found (`BACKOFFICE-RENTAL-DETAIL-404-SPIN-01`). |
| QA-BACKOFFICE-007 | PASS | Tag/template CRUD + rentals rental-transitions correct; the coupon anon-write P0 that originally failed this is now fixed and re-verified (anon → 401). |
| QA-BACKOFFICE-008 | FAIL | Pre-existing lint/bundle gates (`BACKOFFICE-LINT-01`/`BACKOFFICE-BUNDLE-01`); unchanged this pass. |
| QA-BACKOFFICE-009 | PASS | Product CRUD: blank-title → 400 (no partial persist), dup-title safe slug, delete + idempotent 404 retry, rentals denied. |
| QA-BACKOFFICE-010 | PASS | Shorts: unsafe scheme → 400, valid link, idempotent replace, clear, anon → 401, rentals → 403, not-found → 404. |
| QA-BACKOFFICE-011 | PASS | Tag/category/store reference CRUD, duplicate-code → specific 400, in-use category soft-delete safe + restored. |
| QA-BACKOFFICE-012 | PASS | Location/hours/duration-pricing round trips + rental lifecycle transitions with 409 on invalid/skipped; config reachable by ADMIN+RENTALS. |
| QA-BACKOFFICE-013 | PASS | Superset of 005 + edit-before-approve atomic; no queue requires a reason server-side (case-consistent). |
| QA-BACKOFFICE-014 | PASS | Nested template→item→product CRUD, public propagation, reorder-preserves-nesting, archive removes from both lists, rentals denied. |
| QA-BACKOFFICE-015 | PASS | Tier assign (invalid 404/valid/idempotent), Special override set/remove, ban + invalid-status 400, rentals-denied, cross-user isolation; all restored. |
| QA-BACKOFFICE-016 | PASS | Secret-safe reads, training-sample review with If-Match optimistic-conflict 409, relevance-rule validation, rentals denied; restored. |
| QA-BACKOFFICE-017 | FAIL | Health/cache truthful, but pending-price-refresh create/approve/reject all 500 on a jsonb binding bug (`PENDING-PRICE-REFRESH-JSONB-01`). |
| QA-BACKOFFICE-018 | FAIL | Security controls (magic-byte 415, SSRF 400, anon 401, owner-scoped listing) all pass, but every backoffice upload 500s on an `uploaded_by` FK regression (`FILE-UPLOAD-ADMIN-FK-01`). |
| QA-BACKOFFICE-019 | FAIL | Pre-existing `BACKOFFICE-ROUTE-01` (`/chat-config` direct reload → Products); reproduced, unchanged. |
| QA-BACKOFFICE-020 | BLOCKED | Full controlled 401/403/404/409/422/429/5xx + stale-abort matrix needs a request-interception rig; partial live evidence + one confirmed defect recorded. Bypass: Lane B Playwright `page.route()` suite. |
| QA-BACKOFFICE-021 | BLOCKED | Keyboard/screen-reader/contrast/zoom/reduced-motion need AT tooling + reliable synthetic focus; partial 768px responsive evidence recorded. Bypass: Lane C axe-core + manual AT pass. |
| QA-BACKOFFICE-022 | FAIL | Store routing/localization/delivery round trips pass, but duplicate store code → bare 500 instead of a specific conflict (`STORE-DUPLICATE-CODE-500-01`). |
| QA-BACKOFFICE-023 | FAIL | Pre-existing `BACKOFFICE-ROUTE-01` direct-entry defect; also cited new `BACKOFFICE-CHATCONFIG-VALIDATION-01` against its "validated CRUD" criterion. |

Totals: **14 PASS, 7 FAIL, 2 BLOCKED**. Both BLOCKED cases carry a concrete Lane bypass in their Kiwi
comment. No case is BLOCKED without a bypass. Of the 7 FAILs, 3 are pre-existing known defects
(008 lint/bundle, 019 + 023 route-01) and 4 are new product defects found this pass (006, 017, 018, 022).

## New defects filed this pass (`tools/console/qa/issues.md`)

| ID | Severity | Status | Summary |
|---|---|---|---|
| BACKOFFICE-RENTALS-ROLE-01 | P0 | CLOSED (fixed + re-verified same session) | Rentals login minted an identical ADMIN JWT; role was UI-only. Now mints a distinct `RENTALS` claim; rentals token → 403 on `/api/admin/**`, 200 on rental endpoints. |
| COUPON-ANON-WRITE-01 | P0 | RESOLVED (by main session) | Coupon POST/PUT/DELETE had zero auth (anon 201/200/204); now gated to ADMIN, anon → 401. Re-verified live. |
| FILE-UPLOAD-ADMIN-FK-01 | P1 | OPEN | Every backoffice upload 500s: `uploaded_by = sub 0` (synthetic admin) violates the `app.users` FK. Regression from the FILE-OWNERSHIP-01 fix. Breaks all admin media upload. |
| PENDING-PRICE-REFRESH-JSONB-01 | P2 | OPEN | `offersPayload` String↔jsonb has no `@JdbcTypeCode`; create/approve/reject all fail on the jsonb bind — feature non-functional end-to-end. |
| BACKOFFICE-RENTAL-DETAIL-404-SPIN-01 | P2 | OPEN | `RentalDetailPage` reads only `isLoading` (not `isError`); a 404 detail spins on the skeleton forever. |
| BACKOFFICE-CHATCONFIG-VALIDATION-01 | P2 | OPEN | Chat-config option/question CRUD has no server-side `@Valid`; a blank required label persists (200). |
| STORE-DUPLICATE-CODE-500-01 | P3 | OPEN | Duplicate store `providerCode` → bare 500 (unique-constraint leak) instead of a specific 400/409; no data corruption. |
| BACKOFFICE-REVIEW-MODERATION-NULL-USER-01 | P3 | OPEN | Video-review `moderate()` calls `findById(null)` when `user_id` is null → 400; no currently-affected row. |

## Method notes

- Rentals-role boundary was tested at the API level with a rentals-minted token (`RENTALS_USERNAME`/
  `RENTALS_PASSWORD` set locally), across six admin endpoint families (users, ai-settings, product-tags,
  tier-plans, enrichments, product-reviews) plus catalog/template/cache/refresh — all 403 after the fix,
  while rental-scoped endpoints (`/api/rentals`, `/api/rental-requests`, `/api/config/**`) correctly work
  for the rentals operator.
- No paid ScraperAPI / live-store / comparison-AI calls were made. Provider-routing and best-deal
  effects were verified via config persistence + existing green integration tests
  (`ProviderPlanningServiceTest`, and the resolved `RentalLifecycleContractIntegrationTest`).
- The backend was restarted several times by a concurrent session during this pass; token/state were
  re-confirmed after each restart before continuing.
