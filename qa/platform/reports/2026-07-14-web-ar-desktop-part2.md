# Platform — Web AR desktop report, pass 2

Date: 2026-07-14. Viewport: 1280×720. All 33 traced paths were opened with `lang=ar` and RTL.

| Cases | Status | Observation |
|---|---|---|
| QA-WEB-001,004…009,011,012,014,016 | BLOCKED | Route/RTL/no-overflow coverage ran; controlled persistence, mutation, streaming, collaboration, push, offline and accessibility matrices remain incomplete. |
| QA-WEB-002 | FAIL | `/sign-in` is hardcoded English under AR. |
| QA-WEB-003,015 | FAIL | Direct `/hot-deals` resets to Home. |
| QA-WEB-010 | FAIL | Invalid registry recovery copy is hardcoded English under AR. |
| QA-WEB-013 | FAIL | Privacy/terms are English-only under AR and expose visible draft-placeholder copy. |

Evidence: `web-ar-sign-in-english.png`, `web-ar-registry-error-english.png`, `web-ar-privacy-english-draft.png`.
