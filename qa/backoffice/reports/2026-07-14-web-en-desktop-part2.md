# Backoffice — Web EN desktop report, pass 2

Date: 2026-07-14. Viewport: 1280×720. Authenticated local admin session.

| Cases | Status | Observation |
|---|---|---|
| QA-BACKOFFICE-001…007 | BLOCKED | Admin sign-in and primary data pages were observed, but rentals-role, disposable mutation, validation, session-expiry and concurrent-401 fixtures were unavailable. |
| QA-BACKOFFICE-009…018 | BLOCKED | Shorts, tags, categories, rentals, moderation, catalog health, templates, users, deals and stores all direct-loaded. Their full create/edit/delete, failure and permission matrices were not run. |
| QA-BACKOFFICE-019 | FAIL | Direct `/chat-config` again retained the URL while rendering Products (`BACKOFFICE-ROUTE-01`). |
| QA-BACKOFFICE-020…022 | BLOCKED | Coupons, comparisons, locations, enrichments, AI and settings were inspected read-only. The 768 px/200%/screen-reader and controlled failure/mutation requirements remain incomplete. |
| QA-BACKOFFICE-023 | FAIL | Seventeen registered routes restored correctly through direct entry/history; `/chat-config` still restored the wrong page. |

Additional evidence: Products search for `Lenovo` returned two rows; pagination advanced from rows 1–8 to 9–16 of 29; browser Back/Forward restored Catalog Health and AI. Evidence: `backoffice-chat-config-direct-pass2.png`, `backoffice-enrichments-overflow.png`.
