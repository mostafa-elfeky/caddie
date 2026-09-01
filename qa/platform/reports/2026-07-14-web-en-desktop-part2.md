# Platform — Web EN desktop report, pass 2

Date: 2026-07-14. Viewport: 1280×720. All 33 traced paths were opened.

| Cases | Status | Observation |
|---|---|---|
| QA-WEB-001,002,004…012,014,016 | BLOCKED | Route/locale/no-overflow coverage ran, but the complete persistence, auth lifecycle, controlled SSE, mutation, collaboration, push, offline and accessibility fixtures did not. |
| QA-WEB-003 | FAIL | Direct `/hot-deals` resets to Home instead of preserving the discovery destination. |
| QA-WEB-013 | FAIL | Contact renders an Arabic lead paragraph in EN, and legal pages expose visible draft-placeholder copy. |
| QA-WEB-015 | FAIL | The declared direct `/hot-deals` route falls back to Home in the error/deep-link inventory. |

Evidence: `web-en-hot-deals-falls-home.png`, `web-en-contact-arabic-copy.png`, `web-en-privacy-draft.png`.
