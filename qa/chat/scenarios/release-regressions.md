# Chat — Detailed QA Regression Scenarios

[Chat plan](../plan.md) · [Scenario inventory](../../scenario-inventory.md) ·
[Test-case template](../../templates/test-case-template.md)

## `QA-CHAT-001` — Internal routing signal is never visible during a topic change

| Field | Value |
|---|---|
| Requirement/scenario | `CHAT-C8`, `CHAT-K1` |
| Priority | P2 |
| Type | Integration, regression, SSE/UI |
| Execution | Automated + live retest |
| Existing automation | `ChatFlowIntegrationTest.newProductSignalClearsOldSlotsAndSeedsTheNewTopic`; `StreamingJsonTextExtractorTest` |

### Objective

Verify that a new-product topic resets search state without exposing complete or partial internal
`[SIGNAL=…]` directives in streamed user-visible text.

### Preconditions

1. Backend and storefront use the revision containing internal-signal suppression.
2. Start a new Chat session with empty state.
3. Capture raw SSE events and observe the rendered message simultaneously.

### Test data

| Name | Value |
|---|---|
| First topic | `gaming laptop under 30000` |
| Refinement | `what about HP?` |
| New topic | `wireless earbuds` |
| Forbidden visible fragments | `[SIGNAL=`, `NEW_SEARCH`, `ENTER_PLAN_MODE`, `EXIT_PLAN_MODE` |

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Send the first topic and complete any clarification | Search state contains the first topic and its collected slots |
| 2 | Send the refinement | Existing topic/slots are reused; the wizard does not restart unnecessarily |
| 3 | Send the new topic while recording every `token`, `replace`, `state`, and `done` event | State changes to the new topic and old slots are cleared |
| 4 | Search the concatenated token payloads and every individual event for forbidden fragments | No complete marker or partial marker prefix is present |
| 5 | Inspect the rendered transcript before and after completion | No marker flashes; final visible text equals the authoritative clean message |

### Pass criteria

- Topic and slots reset correctly.
- No forbidden fragment appears in any user-visible event or rendered frame.
- Stream completes without duplicated or missing surrounding text.

### Evidence to capture

- Raw SSE capture with event order.
- Screenshot/video of the streamed message.
- Final echoed state.

## `QA-CHAT-002` — Guest Chat quota produces a canonical sign-in recovery

| Field | Value |
|---|---|
| Requirement/scenario | `CHAT-I1` |
| Priority | P1 |
| Type | Integration, regression, quota |
| Execution | Automated + live retest |
| Existing automation | `ChatFlowIntegrationTest.deniedGuestQuotaUsesCanonicalCodeWithoutCallingAi`; Playwright guest quota smoke |

### Objective

Verify that an exhausted guest receives the canonical quota code, no AI request is made, and the UI
offers sign-in without an invalid retry action.

### Preconditions

1. Clear storefront authentication and create a new guest session.
2. Set guest usage to its configured daily Chat limit for the test IP.
3. Enable backend AI-call audit/log capture.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open Chat as guest | Composer and current guest-limit context load normally |
| 2 | Send one message after the quota is exhausted | SSE returns `DAILY_CHAT_LIMIT_REACHED` and no token stream starts |
| 3 | Inspect backend audit/logs | No AI provider call or usage charge is created for the denied turn |
| 4 | Inspect the UI | Friendly localized limit text and a sign-in action appear; raw code is hidden; no retry action appears |
| 5 | Activate sign-in | User reaches the sign-in flow once |

### Pass criteria

- Canonical code, zero AI work, zero extra usage, and correct recovery UI all pass.

### Cleanup

- Restore/reset the guest usage fixture.

## `QA-CHAT-003` — Authenticated daily quota is friendly and non-retryable

| Field | Value |
|---|---|
| Requirement/scenario | `CHAT-I2` |
| Priority | P1 |
| Type | Integration, regression, quota |
| Execution | Automated contract + live retest |
| Existing automation | `UsageCostEventWireCodeTest`; `chatErrorPolicy.test.ts` |

### Objective

Verify an authenticated daily-limit denial starts no AI work, consumes no usage, and remains non-retryable.

### Preconditions

1. Sign in as a disposable user on a known tier.
2. Set daily Chat usage to the tier limit while leaving the account otherwise active.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Reload Chat and send a message | Server returns `DAILY_CHAT_LIMIT_REACHED` |
| 2 | Inspect usage and AI audit | Denied turn does not increment usage and does not invoke AI |
| 3 | Inspect UI in English | Friendly daily-limit text appears; input recovers; raw code and retry action are absent |
| 4 | Repeat with Arabic locale | Equivalent localized RTL behavior appears |

### Pass criteria

- Both locales handle the authenticated limit without raw protocol leakage or a retry loop.

### Cleanup

- Restore the user's usage counters.

## `QA-CHAT-004` — FAQ free-tier limits come from current configuration

| Field | Value |
|---|---|
| Requirement/scenario | `CHAT-B4` |
| Priority | P2 |
| Type | Functional, regression, configuration |
| Execution | Live retest |

### Objective

Verify that FAQ answers never quote stale hardcoded limits.

### Preconditions

1. Record the current free-tier limits.
2. Change one harmless limit in the local/test backoffice and confirm save/cache invalidation.
3. Start a new Chat session after the change.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Ask `What are the free plan limits?` | Response uses the changed current value or a safe no-number fallback |
| 2 | Ask the equivalent Arabic question | Same policy holds in Arabic; no stale historical number appears |
| 3 | Inspect prompt/audit context | Resolved configuration, not a UI hardcoded constant, supplied the limit context |
| 4 | Restore the original limit and start another session | Restored value is reflected after cache invalidation |

### Pass criteria

- No stale or invented quota number appears in either locale.

### Cleanup

- Restore every modified tier value.

## `QA-CHAT-005` — Concurrent Chat surfaces share one config request per language

| Field | Value |
|---|---|
| Requirement/scenario | `CHAT-A4` |
| Priority | P3 |
| Type | Integration, performance, regression |
| Execution | Automated + live retest |
| Existing automation | `useChatConfig.test.ts` |

### Objective

Verify concurrent Chat consumers share one in-flight configuration request per language and fallback.

### Preconditions

1. Clear page state/cache and open browser network recording.
2. Use a page where the floating widget can coexist with navigation to full Chat.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open the floating widget and full Chat close together in English | At most one in-flight `chat/config?language=en` request is created; both surfaces render the same values |
| 2 | Switch to Arabic | At most one Arabic request is created; Arabic values render on all active consumers |
| 3 | Repeat while forcing the config request to fail | Consumers share the failure and both render safe fallback values without crashing |

### Pass criteria

- One request per language/in-flight window and consistent consumer results.

## `QA-CHAT-006` — Fresh Chat search minimizes the floating widget exactly once

| Field | Value |
|---|---|
| Requirement/scenario | `CHAT-D2`, `CHAT-K3` |
| Priority | P3 |
| Type | UI integration, regression |
| Execution | Automated + live retest |
| Existing automation | Playwright fresh-search widget smoke |

### Objective

Verify a fresh Chat Search transition reaches the correct URL and minimizes the widget exactly once.

### Preconditions

1. Use a query not present in the recent Search cache.
2. Open the floating Chat widget from a non-search page.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Complete the Chat search flow for the uncached query | One Search navigation/action is produced |
| 2 | Observe route transition | Browser reaches `/search` with the intended query/budget parameters |
| 3 | Observe widget state and animation | Widget minimizes once and does not reopen or replay the animation |
| 4 | Refresh the Search page directly | Widget does not perform a chat-driven minimize animation |

### Pass criteria

- Correct URL and exactly one chat-driven minimize transition.
