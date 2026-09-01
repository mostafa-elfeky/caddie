# TrynBuy / Rafeeqy QA execution summary — 2026-07-14

Kiwi TCMS is the result system of record. This file is the repository-side index for TestRuns 1–14.
No paid ScraperAPI or live-store request was made.

## Outcome by executed environment

`Completed` below means a definitive PASS or FAIL. BLOCKED means the case was started or its supporting
gate ran, but one or more declared steps could not be completed; it is never counted as PASS.

| Surface / environment | PASS | FAIL | BLOCKED | Total records |
|---|---:|---:|---:|---:|
| Chat — automated deterministic | 6 | 0 | 3 | 9 |
| Search — deterministic service | 0 | 2 | 10 | 12 |
| Platform — API EN + AR | 0 | 1 | 11 | 12 |
| Chat — Web EN Desktop | 1 | 0 | 3 | 4 |
| Chat — Web AR Desktop | 0 | 0 | 3 | 3 |
| Chat — Web EN 375×812 | 0 | 1 | 1 | 2 |
| Chat — Web AR 375×812 | 0 | 1 | 2 | 3 |
| Platform — Web EN Desktop | 0 | 0 | 2 | 2 |
| Platform — Web AR Desktop | 0 | 0 | 2 | 2 |
| Platform — Web EN 375×812 | 0 | 0 | 2 | 2 |
| Platform — Web AR 375×812 | 0 | 0 | 2 | 2 |
| Mobile — iOS EN | 0 | 0 | 3 | 3 |
| Mobile — iOS AR | 0 | 0 | 2 | 2 |
| Backoffice — Web EN Desktop | 0 | 3 | 1 | 4 |
| **Total execution records** | **7** | **8** | **47** | **62** |

Android EN/AR were not run because no Android target was available. They have no TestRun and are not
represented as PASS or BLOCKED execution records.

## Catalog coverage

| Surface | Catalog cases | Cases represented in ≥1 run | IDLE / not run |
|---|---:|---:|---:|
| Chat | 16 | 13 | 3 |
| Search | 12 | 12 | 0 |
| Platform and Storefront | 36 | 14 | 22 |
| Mobile | 24 | 3 | 21 |
| Backoffice | 23 | 4 | 19 |
| **Total** | **111** | **46** | **65** |

The 46 represented case IDs have 7 PASS, 7 FAIL, and 32 BLOCKED unique-case dispositions. One failed
case (`QA-CHAT-015`) failed in two locale environments, which is why Kiwi has 8 failed executions.

## Gate results

- Product-search Python: 77 passed; 5 live tests deselected.
- Storefront: 11 unit tests and 8 Playwright tests passed; lint passed with 0 errors; build passed.
- Java service: 198/199 passed twice; the sole order-dependent failure passes in isolation.
- Flutter unit/widget: 13/13 passed.
- Backoffice: build passed; lint failed because no ESLint flat config; bundle warning reproduced.

## New defects, ranked

1. **P1 `CHAT-GUEST-PLAN-01`** — anonymous EN and AR plan intent enters plan mode instead of sign-in.
2. **P2 `SEARCH-BESTDEAL-TEST-01`** — best-deal integration regression is order-dependent and makes the
   complete Java release gate red.
3. **P2 `QA-CATALOG-API-01`** — `QA-API-011` names an unsupported POST route and can misclassify 405 as
   authorization evidence.

Known `CONFIG-AUTH-01`, `SEARCH-CLASSIFIER-01`, and `BACKOFFICE-ROUTE-01` were reproduced and updated,
not duplicated. `CHAT-FAQ-01` was closed after its live response matched current configured limits.

## Pass 2 — scoped remaining-case execution

Pass 2 extended TestRuns 1–14 and created only the required Android EN/AR TestRuns 15–16. It added
202 execution records, represented all 65 formerly IDLE case IDs, revisited the 32 BLOCKED-only IDs,
and re-confirmed `QA-CHAT-015`, `QA-API-011`, and `QA-SEARCH-011`. No paid ScraperAPI, comparison-AI,
or live-store request was made.

### Newly represented catalog cases

| Surface | Newly executed unique cases | Still IDLE |
|---|---:|---:|
| Chat | 3 | 0 |
| Search | 0 | 0 |
| Platform and Storefront | 22 | 0 |
| Mobile | 21 | 0 |
| Backoffice | 19 | 0 |
| **Total** | **65** | **0** |

All 111 catalog IDs now have at least one Kiwi execution. Unique-case disposition after pass 2 is
8 PASS, 14 FAIL, and 89 BLOCKED. BLOCKED remains a truthful incomplete/precondition result, never PASS.

### Pass-2 execution records by environment

`New records` is the increment added in pass 2; the status columns are cumulative run totals after
the update.

| TestRun / environment | New records | PASS | FAIL | BLOCKED | Cumulative |
|---|---:|---:|---:|---:|---:|
| 1 Chat — automated deterministic | 5 | 6 | 0 | 8 | 14 |
| 2 Search — deterministic service | 0 | 0 | 3 | 9 | 12 |
| 3 Platform — API EN + AR | 8 | 1 | 1 | 18 | 20 |
| 4 Chat — Web EN Desktop | 5 | 1 | 0 | 8 | 9 |
| 5 Chat — Web AR Desktop | 5 | 0 | 0 | 8 | 8 |
| 6 Chat — Web EN 375×812 | 7 | 0 | 1 | 8 | 9 |
| 7 Chat — Web AR 375×812 | 6 | 0 | 2 | 7 | 9 |
| 8 Platform — Web EN Desktop | 14 | 0 | 3 | 13 | 16 |
| 9 Platform — Web AR Desktop | 14 | 0 | 5 | 11 | 16 |
| 10 Platform — Web EN 375×812 | 14 | 0 | 3 | 13 | 16 |
| 11 Platform — Web AR 375×812 | 14 | 0 | 5 | 11 | 16 |
| 12 Mobile — iOS EN | 21 | 0 | 0 | 24 | 24 |
| 13 Mobile — iOS AR | 22 | 0 | 0 | 24 | 24 |
| 14 Backoffice — Web EN Desktop | 19 | 0 | 3 | 20 | 23 |
| 15 Mobile — Android EN | 24 | 0 | 0 | 24 | 24 |
| 16 Mobile — Android AR | 24 | 0 | 0 | 24 | 24 |
| **Cumulative Kiwi total** | **202** | **8** | **26** | **230** | **264** |

Android's 48 records are all blocked at precondition: the Android SDK cannot be located and no
emulator source exists. iOS cases remain blocked where their acceptance criteria require physical-device,
push, controlled fault, destructive disposable-data, or full accessibility coverage; the partial Chat
panel/radial evidence is recorded without inflating status.

### Pass-2 gates and findings

- PASS: `QA-PLATFORM-002` exact FastAPI lifespan lifecycle across no-DB, configured-DB, and init-failure branches.
- PASS: 31/31 focused Chat/stateless/stream/wire-code tests and 13/13 focused Flutter radial/widget tests.
- FAIL: five Storefront case IDs (`QA-WEB-002`, `003`, `010`, `013`, `015`) across affected locales.
- FAIL: `QA-CHAT-011` in AR because plan-template content is English-only.
- FAIL: `QA-SEARCH-012` because the top-search view does not exclude provider-scoped primary rows.
- Reconfirmed failures: `QA-CHAT-015`, `QA-API-011`, `QA-SEARCH-011`, `QA-BACKOFFICE-019/023`.

Six new defects were filed: `STOREFRONT-HOT-DEALS-ROUTE-01`, `STOREFRONT-CONTACT-LOCALE-01`,
`STOREFRONT-AR-LOCALIZATION-01`, `STOREFRONT-LEGAL-DRAFT-01`, `PLAN-TEMPLATE-AR-01`, and
`SEARCH-SCOPED-FEED-01`. `QA-CATALOG-API-01` is CLOSED after the corrected scenario was re-imported
and both supported PUT routes were executed. Pass-2 reports are the dated `-part2` files under each
surface's `reports/` directory; Kiwi executions include pass-2 comments and run/evidence attachments.

## Blocked-case unblock mission — current progress

Eleven of the 89 pass-2 BLOCKED cases now have definitive full-case results: 2 PASS and 9 FAIL. The latest
execution, `QA-API-008`, completed all four AI-policy sections and moved Kiwi execution 29 from
BLOCKED to FAIL with sanitized JUnit evidence attached. Authoritative Kiwi disposition is now:

| Unit | PASS | FAIL | BLOCKED | Total |
|---|---:|---:|---:|---:|
| Unique cases | 10 | 23 | 78 | 111 |
| Executions | 10 | 35 | 219 | 264 |

The 78-case residual is 63 Lane A, 3 Lane B, and 12 Lane C. `QA-API-008` added five new issue entries:
`AI-CONFIG-VERSIONING-01`, `AI-CONFIG-BOUNDS-01`, `AI-POLICY-SCOPE-01`,
`AI-TRAINING-RELEVANCE-01`, and `AI-COST-REPORT-01`. Android remains intentionally unchanged and out of
the current execution scope at the user's direction.
