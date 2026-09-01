# Backoffice — Web EN desktop report

Date: 2026-07-14. Viewport: 1280×720. Local admin account.

| Case | Status | Observation |
|---|---|---|
| QA-BACKOFFICE-001 | BLOCKED | Admin login and authenticated shell passed; roles, expiry and recovery matrix was not executed. |
| QA-BACKOFFICE-008 | FAIL | Lint exits 2 because ESLint 9 has no flat config; build passes but emits a 1,359.66 kB JS chunk warning. |
| QA-BACKOFFICE-019 | FAIL | 17/18 direct routes rendered correctly; direct `/chat-config` rendered Products. |
| QA-BACKOFFICE-023 | FAIL | Direct-entry/reload contract fails, while in-app Chat Config navigation renders the correct page. |

Evidence: `backoffice-products-authenticated.png`, `backoffice-chat-config-direct-falls-back-products.png`, `backoffice-chat-config-in-app.png`.
