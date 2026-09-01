# Chat — Automated verification report

Date: 2026-07-14. Environment: local working tree, deterministic services only.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| Storefront Vitest | PASS — 11/11 | Two test files, including Chat config/error policy |
| Storefront Playwright | PASS — 8/8 | Guest Chat, wizard, widget minimize, quota, session, AR RTL, plan action, 375×812 |
| Storefront lint/build | PASS | 0 lint errors (114 warnings); largest JS chunk 311.92 kB, below 500 kB |
| Java service suite | FAIL — 198/199 | `SearchFlowIntegrationTest.aiCannotCrownExplicitlyNonNewCandidate`; focused rerun passes |

## Case disposition

| Case | Status | Basis |
|---|---|---|
| QA-CHAT-001 | PASS | Marker suppression regressions and new-search integration pass. |
| QA-CHAT-002 | PASS | Canonical guest quota recovery passes wire/controller, error-policy, and browser smoke coverage. |
| QA-CHAT-003 | PASS | Authenticated quota code and friendly non-retry policy pass deterministic coverage. |
| QA-CHAT-005 | PASS | Concurrent config consumers share one request per language. |
| QA-CHAT-006 | PASS | Controlled fresh-search browser smoke minimizes the widget once. |
| QA-CHAT-008 | BLOCKED | Wizard mechanics passed, but the full catalog of variants/escape paths was not executed in this run. |
| QA-CHAT-010 | BLOCKED | Plan-mode integration coverage passed; the complete permissions and persistence matrix was not executed. |
| QA-CHAT-012 | PASS | Guest/auth session partition, replay, resume, and capped history regressions pass. |
| QA-CHAT-014 | BLOCKED | Static and 375×812 gates passed; full keyboard/screen-reader/performance case remains unexecuted. |

No live store or paid ScraperAPI call was made.
