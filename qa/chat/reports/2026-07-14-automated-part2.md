# Chat — automated report, pass 2

Date: 2026-07-14. Deterministic local boundaries only.

Focused Java gate: **31/31 passed** (`ChatFlowIntegrationTest` 7, stateless derivation 8, streaming extractor 13, quota wire codes 3).

`QA-CHAT-009,010,011,013,014,016` remain **BLOCKED** because their full action-payload, role/concurrency, bilingual UI, fault/quota/feedback, accessibility/performance and independent AI-comparison usage matrices are broader than the focused gate. No paid comparison or live-store request was made.

## Scoped unblock addendum

`QA-CHAT-016` is now **PASS** for its definitive API contract. The new
`ChatCompareQuotaIntegrationTest` ran 3/3 green through the real Spring MVC/security boundary and
proved authenticated success charges `AI_COMPARISON` exactly once, authenticated denial returns a
plain HTTP 429 without comparison, and the guest-IP limit follows the same independent event path.
The four web-environment executions remain BLOCKED because this API run did not exercise their UI
matrices. No paid comparison or live-store request was made. JUnit evidence is attached to Kiwi
execution 241.
