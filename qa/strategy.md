# Integration-first test strategy

This is the maintained verification strategy for TrynBuy. It intentionally favors a small set of
high-value, deterministic integration tests that one developer can keep healthy. The detailed
manual matrices remain useful as exploratory checklists, but they are not all expected to become
browser automation.

The [coverage traceability matrix](coverage-traceability.md) and 111 detailed `QA-*` cases define the
complete executable catalog across Web EN/AR, mobile EN/AR, Backoffice, and backend contracts. A
catalog case is not automatically a default-suite test and is never evidence of PASS by itself;
execution results live in Kiwi TCMS. This strategy decides which cases earn long-lived automation.

## Goals

1. Catch broken user journeys and cross-component contracts before release.
2. Reproduce failures without depending on live AI output or live store markup.
3. Exercise real persistence, migrations, orchestration, SSE serialization, quotas, and security.
4. Keep browser automation small and reserve live providers for canary/release verification.
5. Add a regression case whenever an important production defect is fixed.

## Test portfolio

| Portfolio | Target share | Runs | What is real | What is controlled |
|---|---:|---|---|---|
| API/service integration | ~70% | Every change | Spring context, PostgreSQL, Flyway, repositories, orchestration, SSE payloads | AI and scraper/provider responses |
| Client contract/smoke | ~20% | Every affected UI change | Storefront/mobile/backoffice behavior and critical rendered journeys | Network responses and seeded state |
| Focused unit tests | ~10% | Every change | Pure production logic | Inputs and clocks where applicable |
| Live canaries | Small release gate | Before release and after provider/prompt changes | AI providers, scraper containers, selected live stores | Golden queries and acceptance invariants |

The percentages are guidance, not coverage targets. A behavior belongs in the cheapest test that can
prove it across the relevant boundary.

## Rules that keep the suite maintainable

- Assert protocol, state, actions, persistence, and invariants; do not assert exact AI prose.
- Use PostgreSQL Testcontainers for Java integration tests. Do not replace production PostgreSQL
  behavior with H2.
- Stub AI and scraper clients at their network boundary, not repositories or the service under test.
- Store relevance and parser regressions as named fixtures close to the Python tests.
- Do not call the paid scrape proxy or live stores from the default test command.
- Avoid sleeps. Use completion signals or bounded polling for asynchronous work.
- A skipped test must name an open issue in `issues.md`; untracked skips are not allowed.
- Live failures must be classified as `BLOCKED`, `NO_RESULTS`, parser failure, timeout, or internal
  failure. "Provider failed" is not sufficiently diagnostic.

## Core automated scenarios

These are the minimum release-protection scenarios. Every row below now has deterministic automation;
live-provider behavior remains the separate release gate.

### Chat core

| ID | Scenario | Automated evidence |
|---|---|---|
| CHAT-01 | Greeting returns canonical intent suggestions | `ChatFlowIntegrationTest.greetingUsesCanonicalIntentBlockRegardlessOfAiSuggestions` |
| CHAT-02 | Wizard history forces product-search actions | `ChatFlowIntegrationTest.wizardHistoryForcesSearchAndPersistsSearchSlots` plus browser wizard smoke |
| CHAT-03 | Search slots survive a refinement | `ChatFlowIntegrationTest.refinementReusesPersistedSearchSlots` |
| CHAT-04 | A new product topic resets old slots without exposing internal signals | `ChatFlowIntegrationTest.newProductSignalClearsOldSlotsAndSeedsTheNewTopic` and partial-marker cases in `StreamingJsonTextExtractorTest` |
| CHAT-05 | Plan selection creates exactly one plan action and exits plan mode | `ChatFlowIntegrationTest.planSelectionCreatesOneActionAndReturnsToGeneralMode` plus browser plan smoke |
| CHAT-06 | Guest quota returns a canonical code understood by the storefront | `ChatFlowIntegrationTest.deniedGuestQuotaUsesCanonicalCodeWithoutCallingAi`, `chatErrorPolicy.test.ts`, and browser quota smoke |
| CHAT-07 | Authenticated quota returns friendly non-retry behavior | `UsageCostEventWireCodeTest` and `chatErrorPolicy.test.ts` |
| CHAT-08 | Sessions are isolated, capped, resumable, and owner-guarded | `RafeeqySessionControllerTest`, `SecurityIntegrationTest`, and authenticated browser resume/isolation smoke |

### Search core

| ID | Scenario | Automated evidence |
|---|---|---|
| SEARCH-01 | Healthy Arabic understanding preserves native and English forms | `SearchOrchestrationIntegrationTest.arabicCapableStoreGetsNativeTermWhileEnglishOnlyStoreGetsEnglishTerm` |
| SEARCH-02 | Failed understanding marks a degraded run and heals before cache serve | `SearchOrchestrationIntegrationTest.degradedRunIsFlaggedAndAHealthyRefreshClearsTheFlag` |
| SEARCH-03 | Category routes only eligible stores | `ProviderPlanningServiceTest` and orchestration provider-run assertions |
| SEARCH-04 | Arabic-capable stores receive Arabic; English-only stores receive English | Captured scraper calls in `SearchOrchestrationIntegrationTest` |
| SEARCH-05 | Arabic and English accessories cannot rank as exact products | `services/product_search/tests/test_search_engine.py` bilingual regressions |
| SEARCH-06 | A55/A56 and other near-models are discriminated | Python search-engine model-token regressions |
| SEARCH-07 | Cross-script brands match without substring collisions | Python bilingual/transliteration regressions |
| SEARCH-08 | Cache hit, force refresh, and canonical request identity are correct | `SearchOrchestrationIntegrationTest.cacheIdentityIncludesMaxPriceAndForceRefreshReusesCanonicalSlot` |
| SEARCH-09 | `maxPrice` partitions cache identity | Same cache-identity integration test |
| SEARCH-10 | A blocked provider yields partial completion without harming others | `SearchOrchestrationIntegrationTest.blockedProviderIsReportedWithoutDiscardingHealthyStoreResults` |
| SEARCH-11 | Best deal persists and excludes accessories/non-new offers | `SearchFlowIntegrationTest.aiCannotCrownExplicitlyNonNewCandidate` and enabled `BestDealRankingTest` regressions |
| SEARCH-12 | Guest quota returns canonical error and starts no scrape | `SearchOrchestrationIntegrationTest.deniedGuestQuotaReturnsCanonicalSseErrorAndStartsNoScrape` |

### Platform core

These flows are detailed in `platform/plan.md` and protect the non-Chat/Search product
boundaries without adding a browser test for every API operation.

| ID | Scenario | Automated evidence |
|---|---|---|
| PLATFORM-01 | Public, authenticated, admin, internal-secret, and ownership boundaries hold | `SecurityIntegrationTest` |
| PLATFORM-02 | Catalog reads are public and filters/404 behavior are stable | `ProductCatalogApiTest` |
| PLATFORM-03 | Favorites are authenticated, idempotent, and user-scoped | `FavoritesApiTest` |
| PLATFORM-04 | Plans enforce CRUD/item/member ownership and validation | `ShoppingPlanApiTest` |
| PLATFORM-05 | Savings snapshots are correct and owner-scoped | `SavingsIntegrationTest` |
| PLATFORM-06 | Price drops create deduplicated, preference-aware in-app/push notifications | `PriceTrackingIntegrationTest` |
| PLATFORM-07 | Notification, push, coupon, rental, and usage APIs preserve their contracts | Their focused `*ApiTest` integration suites |
| PLATFORM-08 | Storefront lint, type/build, chunk budget, unit tests, and critical browser smoke pass | Storefront `lint`, `build`, `test`, and `test:e2e` scripts |

## Next deterministic additions

The first two cross-platform gaps below are the smallest additions to the default gate. The broader
API, mobile, and Backoffice case sets are automation candidates; promote them in risk order when a
changed boundary or demonstrated defect makes their maintenance cost worthwhile.

| ID | Priority | Missing proof | Intended test |
|---|---:|---|---|
| PLATFORM-UI-01 | P2 | Direct navigation can load representative lazy route groups without a chunk error | One Playwright route-matrix smoke with mocked APIs for public, authenticated, map, and chart routes |
| PLATFORM-PY-01 | P3 | FastAPI lifespan startup/shutdown behavior itself is invoked exactly once | A `with TestClient(app)` test that controls `DATABASE_URL` and verifies schema setup/connection-pool cleanup |

Mobile and backoffice gaps and release checks are intentionally kept in their own concise plans:
`mobile/plan.md` and `backoffice/plan.md`.

The additional contract catalogs are:

- [Platform API gaps](platform/scenarios/api-gap-cases.md) — ten controller-family integration cases.
- [Mobile EN/AR routes](mobile/scenarios/en-ar-route-cases.md) — every shipped route on Android/iOS.
- [Backoffice pages](backoffice/scenarios/page-contract-cases.md) — all 18 pages and cross-page quality.

## Storefront smoke scenarios

Only behavior that cannot be proven below the UI belongs here:

1. Guest opens Chat and receives a rendered response.
2. Selecting wizard answers results in a search action/results transition.
3. A fresh-search redirect minimizes the floating widget.
4. A quota event renders the sign-in action for a guest.
5. An authenticated session can be resumed.
6. Arabic Chat uses RTL layout and localized controls.
7. Plan creation completes and opens the plan surface.
8. The full-page Chat is usable at a 375 px viewport without horizontal overflow.

The browser suite should intercept AI/store calls where possible. A separate manual live pass proves
that the deployed integrations still work.

## Live release gate

Run after the deterministic suites pass:

1. Exercise the critical Chat journeys as guest and authenticated user in English and Arabic.
2. Run the three Search golden queries from `search/plan.md` with `forceRefresh=true`.
3. Check store coverage, match labels, best deal, SSE completion, DB rows, and AI audit records.
4. Compare live-store coverage with Google Egypt as described in the Search plan.
5. Record environment revision, date, evidence, and any provider-specific degradation.

Live AI checks assert language, schema, actions, policy safety, and state—not exact wording.

## Commands

```bash
# Java unit + PostgreSQL integration tests
./gradlew :services:rafeeqy-service:test

# Deterministic Python classifier, API, and scraper fixture tests
cd services/product_search
.venv/bin/pytest -q -m "not live"

# Storefront type/build gate (component tests are added to the storefront test script)
pnpm --dir apps/storefront test
pnpm --dir apps/storefront lint
pnpm --dir apps/storefront build
pnpm --dir apps/storefront test:e2e
```

The live marker is opt-in:

```bash
cd services/product_search
RUN_LIVE_SCRAPER_TESTS=1 .venv/bin/pytest -q -m live
```

## Issue workflow

1. Capture a reproducible failing test or exact manual evidence.
2. Add the finding to `issues.md` with severity, scope, and evidence.
3. Identify the violated contract and shared root cause.
4. Add or unskip the regression test before changing production code.
5. Apply the fix, run the focused suite, then its neighboring core scenarios.
6. Move the finding to `Resolved — live retest pending` until the appropriate live gate passes.
7. Close it only when the deterministic regression and required live evidence both pass.
