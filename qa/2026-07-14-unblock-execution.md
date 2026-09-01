# TrynBuy / Rafeeqy blocked-case unblock execution — 2026-07-14

This report records only cases that moved from BLOCKED after every declared step was exercised. The
full 89-case Lane A/B/C assignment is in `2026-07-14-unblock-plan.md`.

| Case | Lane | Definitive result | Evidence |
|---|:---:|:---:|---|
| QA-CHAT-016 | A | PASS | `ChatCompareQuotaIntegrationTest`: 3/3; JUnit XML attached to Kiwi execution 241. |
| QA-PLATFORM-004 | A | FAIL | Stateful Playwright expected-failure probe completed all six steps; failure context attached to Kiwi execution 85. |
| QA-API-004 | A | FAIL | `RegistryContractIntegrationTest`: all four methods/declared steps completed; JUnit XML attached to Kiwi execution 25. |
| QA-API-002 | A | FAIL | `PublicCatalogConsistencyIntegrationTest`: all four declared sections completed; JUnit XML attached to Kiwi execution 23. |
| QA-API-012 | A | PASS | Default-hidden and explicitly-enabled OTP contexts plus invite/canonicalization contract passed; two JUnit XML files attached to Kiwi execution 33. |
| QA-API-001 | A | FAIL | `IdentityLifecycleContractIntegrationTest`: all four credential/profile/session/role sections completed; JUnit XML attached to Kiwi execution 22. |
| QA-API-003 | A | FAIL | `ProductAggregateContractIntegrationTest`: all four list/detail, child/read, review-lifecycle, and unsafe/concurrent-mutation sections completed; JUnit XML attached to Kiwi execution 24. |
| QA-API-005 | A | FAIL | `RentalLifecycleContractIntegrationTest`: all four pricing/availability, overlap/idempotency, role/state, and request-separation sections completed; JUnit XML attached to Kiwi execution 26. |
| QA-API-006 | A | FAIL | `BillingLifecycleContractIntegrationTest`: all four checkout/idempotency, callback authenticity/order, renewal/cancel, and entitlement/usage/isolation sections completed; JUnit XML attached to Kiwi execution 27. |
| QA-API-007 | A | FAIL | `FileLifecycleContractIntegrationTest`: all four multipart/content, remote-import, read/list/header, and delete/compensation sections completed; JUnit XML attached to Kiwi execution 28. |
| QA-API-008 | A | FAIL | `AiPolicyContractIntegrationTest`: all four settings/versioning, training/relevance, scoped-consumer, and timeout/fallback/cost sections completed; JUnit XML attached to Kiwi execution 29. |

## Kiwi disposition after this tranche

| Unit | PASS | FAIL | BLOCKED | Total |
|---|---:|---:|---:|---:|
| Unique cases | 10 | 23 | 78 | 111 |
| Executions | 10 | 35 | 219 | 264 |

`QA-CHAT-016` also has four web-environment executions that remain BLOCKED; the service execution does
not upgrade those environments. No other blocked execution was modified.

## Reproduction commands

```bash
./gradlew :services:rafeeqy-service:test \
  --tests 'com.rafeeqy.domain.chat.ChatCompareQuotaIntegrationTest' --console=plain

pnpm --dir apps/storefront exec playwright test \
  e2e/platform-blocked-contracts.spec.ts --reporter=line

./gradlew :services:rafeeqy-service:test \
  --tests 'com.rafeeqy.domain.plan.RegistryContractIntegrationTest' --console=plain

./gradlew :services:rafeeqy-service:test \
  --tests 'com.rafeeqy.domain.home.PublicCatalogConsistencyIntegrationTest' --console=plain

./gradlew :services:rafeeqy-service:test \
  --tests 'com.rafeeqy.domain.plan.InviteDeliveryContractIntegrationTest' \
  --tests 'com.rafeeqy.domain.auth.OtpExposureEnabledIntegrationTest' --console=plain

./gradlew :services:rafeeqy-service:test \
  --tests 'com.rafeeqy.domain.auth.IdentityLifecycleContractIntegrationTest' --console=plain

./gradlew :services:rafeeqy-service:test \
  --tests 'com.rafeeqy.domain.product.ProductAggregateContractIntegrationTest' --console=plain

./gradlew :services:rafeeqy-service:test \
  --tests 'com.rafeeqy.domain.rental.RentalLifecycleContractIntegrationTest' --console=plain

./gradlew :services:rafeeqy-service:test \
  --tests 'com.rafeeqy.domain.billing.BillingLifecycleContractIntegrationTest' \
  --no-build-cache --console=plain

./gradlew :services:rafeeqy-service:test \
  --tests 'com.rafeeqy.domain.files.FileLifecycleContractIntegrationTest' \
  --no-build-cache --console=plain

./gradlew :services:rafeeqy-service:test \
  --tests 'com.rafeeqy.domain.ai.AiPolicyContractIntegrationTest' \
  --no-build-cache --console=plain
```

The Playwright command exits successfully because the currently demonstrated product defect is declared
with `test.fail()`; an unexpected pass is the signal to remove that marker after reviewing the fix.

## Lane B harness state

The disposable harness under `infra/qa/harness/` is operational:

- PostgreSQL 16 started healthy on loopback-only port 55432 with tmpfs database `rafeeqy_qa`.
- `seed_fixtures.py` created the owned fixture registry and emitted ten guest/user/role identities,
  bilingual products with offers/history/reviews/media, public/private plans and registries,
  draft/published templates, active/expired coupons, pending moderation, rental, invite and partial-home
  data. Its non-QA database refusal was also exercised successfully.
- `stub_server.py` passed controlled `success`, `partial-provider`, `no-results`, `rate-limit` (429),
  `server-error` (503), `timeout` and malformed-response probes; the SSE probe retained healthy results
  while disclosing the failed provider.
- Android command-line tools, API 36/build-tools 36 and accepted licenses now pass Flutter's Android
  doctor check. The API 35 arm64 AOSP ATD `trynbuy_qa_api35` was created, reached ADB `device`, reported
  `sys.boot_completed=1`, and appeared in `flutter devices` as Android 15 / API 35.

This is infrastructure evidence, not a result for `QA-MOBILE-009`, `017` or `018`. Those three cases
remain BLOCKED until the complete iOS+Android, EN+AR workflows run.

## Lane C residual

The exact hardware, push/media/accessibility/live-provider setup and required artifacts for all 12 Lane C
cases are specified in `2026-07-14-lane-c-setup.md`. None changed status.

## Residual BLOCKED inventory

Every residual ID and its exact unblock mechanism remains in `2026-07-14-unblock-plan.md`; the only rows
to exclude are the eleven definitive executions at the top of this report. This leaves 63 Lane A, 3 Lane B
and 12 Lane C cases:

| Surface | Lane A | Lane B | Lane C | Still BLOCKED |
|---|---:|---:|---:|---:|
| Backoffice | 19 | 0 | 1 | 20 |
| Chat | 5 | 0 | 1 | 6 |
| Mobile | 14 | 3 | 7 | 24 |
| Platform / Storefront | 17 | 0 | 2 | 19 |
| Search | 8 | 0 | 1 | 9 |
| **Total** | **63** | **3** | **12** | **78** |

Lane A residuals are blocked on not-yet-implemented deterministic coverage, not external access. Lane B
residuals now have fixtures/stubs/database but still need their full simulator automation. Lane C
residuals require the named physical/accessibility/push/live release setup.

## Highest-value next investment

Extend the repository-owned `QaFixtureSeeder`, now covering registry and bilingual catalog/SEO graphs,
into administrative aggregates and test-boundary AI/scraper clients with deterministic fault switches.
It directly serves the largest residual group (Backoffice/API/Platform/Search authorization, persistence,
fault and concurrency matrices), and Playwright/mobile can reuse the stable seeded IDs.
