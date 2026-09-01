# Chat — Full Journey QA Cases

[Chat plan](../plan.md) · [Coverage traceability](../../coverage-traceability.md) ·
[QA template](../../templates/test-case-template.md)

These cases turn every section of the Chat matrix into an executable QA journey. Run each on the
floating Web widget and full `/rafeeqy` page in EN/LTR and AR/RTL, then on mobile `/chat` where the
behavior exists. Use deterministic streamed fixtures before the small live release gate.

## `QA-CHAT-007` — Entry, seeding, configuration, greeting, intent, and FAQ are coherent

| Field | Value |
|---|---|
| Requirement/scenario | Chat plan A–B |
| Priority | `P0` |
| Type | Functional / Configuration / Localization |
| Execution | Manual with controlled API; automation candidate |
| Locale/device matrix | Web widget/page and mobile, EN/LTR and AR/RTL |

### Objective

Verify every entry point initializes one correctly configured conversation and routes basic intents.

### Preconditions and data

- Clean/returning guest, signed-in user, product/search/plan seed, EN/AR config, greeting/FAQ/off-topic inputs.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open each surface from clean and returning state | One session/greeting is created or restored according to policy; config loads once per locale. |
| 2 | Enter from product, Search result, comparison, and plan context | Visible context matches source exactly and is not duplicated into the first message. |
| 3 | Send greeting, thanks, FAQ, supported intent, off-topic, and ambiguous input | Each gets the intended localized path; ambiguity asks rather than guessing destructive context. |
| 4 | Change locale/config while an earlier request is delayed | New locale/config wins and stale response cannot overwrite UI. |

### Pass criteria

- Entry, seed, config, greeting, FAQ, intent routing, and bilingual state agree across surfaces.

## `QA-CHAT-008` — Clarification wizard variants preserve answers and escape routes

| Field | Value |
|---|---|
| Requirement/scenario | Chat plan C1–C13 |
| Priority | `P0` |
| Type | Functional / State machine / Localization |
| Execution | Manual with deterministic wizard fixtures |
| Locale/device matrix | Web widget/page and mobile, EN/LTR and AR/RTL |

### Objective

Cover category-dependent questions, validation, Back/Skip/Edit/Cancel, progress, and search transition.

### Preconditions and data

- Phone, appliance, fashion, generic and unknown-category intents; optional/required questions; invalid values.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Start each category and inspect question/options/progress | Correct localized schema appears with stable answer values and no irrelevant question. |
| 2 | Enter invalid then valid free text/single/multiple choice | Invalid answer stays local with usable error; valid answer advances once. |
| 3 | Back, edit, skip optional, attempt skip required, then resume | Prior values restore; required rule holds; downstream dependent answers are intentionally retained/reset. |
| 4 | Cancel/topic-change and separately finish wizard | Cancel leaves no hidden search; finish submits one normalized request with explicit locale/answers. |

### Pass criteria

- All wizard variants and navigation paths produce deterministic state and one correct search request.

## `QA-CHAT-009` — Search execution, streamed results, and every action type are safe

| Field | Value |
|---|---|
| Requirement/scenario | Chat plan D1–D12 and E1–E12 |
| Priority | `P0` |
| Type | Streaming / Functional / Security |
| Execution | Manual with controlled SSE; automation candidate |
| Locale/device matrix | Web widget/page and mobile, EN/LTR and AR/RTL |

### Objective

Verify search state and renderer/handler parity for every server action type.

### Preconditions and data

- Cached/fresh/partial/no-result/error streams and payloads for product, compare, URL, sign-in, plan, retry actions.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Run cached and fresh searches with progress, batches, winner and terminal events | Events render monotonically; provider/result identity never swaps; one request consumes usage once. |
| 2 | Exercise partial, empty, disconnect, cancel, retry and new-topic during stream | State clearly terminates; stale events are ignored; retry/new topic cannot merge streams. |
| 3 | Render every documented action type with valid, missing, unknown and malformed payload | Known valid action is enabled; malformed/unknown action degrades safely without crash or raw payload. |
| 4 | Trigger each action twice rapidly | Destination/mutation occurs at most once; IDs/query/locale are validated and external URLs are allow-listed. |

### Pass criteria

- Streaming state and all action render/execute contracts are complete, safe, and idempotent.

## `QA-CHAT-010` — Plan mode follows the server-side state machine and permissions

| Field | Value |
|---|---|
| Requirement/scenario | Chat plan F1–F13 |
| Priority | `P0` |
| Type | Functional / State machine / Authorization |
| Execution | Manual against integration stack |
| Locale/device matrix | Web widget/page and mobile, EN/LTR and AR/RTL |

### Objective

Verify enter/resume/exit plan mode, item resolution, mutations, confirmation, budgets, and roles.

### Preconditions and data

- Owner/editor/viewer/outsider, blank/template plan, ambiguous product, budget boundary, stale plan version.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Enter with/without plan, choose/create one, leave and resume | Active plan/mode is explicit and belongs to current user/session; no phantom plan is created. |
| 2 | Add ambiguous/resolved item, update quantity/status/note, remove with cancel/confirm | Clarification and confirmation hold; one server mutation updates intended item once. |
| 3 | Exceed budget and attempt operations as editor/viewer/outsider | Budget policy is explicit; server permissions match actions and visible controls. |
| 4 | Apply concurrent update/delete, retry, then exit mode | Conflict/deletion recovers without lost/duplicate state; ordinary Chat resumes cleanly. |

### Pass criteria

- Plan state, identity, confirmation, budget, authorization, concurrency, and exit behavior pass.

## `QA-CHAT-011` — Language selection and RTL remain correct through mixed content and switching

| Field | Value |
|---|---|
| Requirement/scenario | Chat plan G1–G10 |
| Priority | `P0` |
| Type | Localization / RTL / Accessibility |
| Execution | Manual |
| Locale/device matrix | Web widget/page and mobile, EN/LTR and AR/RTL |

### Objective

Verify language negotiation, persistence, localized server/UI content, direction, and stable tokens.

### Preconditions and data

- Equivalent EN/AR prompts, mixed Arabic/Latin model/URL/price, missing translation/fallback, delayed response.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Start with app locale, explicit language, and returning-session preference | Document/request/session language precedence is deterministic and consistent. |
| 2 | Exercise greeting, wizard, progress, results, actions, errors, quota and feedback in each locale | All visible generated/static copy follows active language with no raw key. |
| 3 | Inspect bubbles/cards/forms with mixed model numbers, EGP prices, URLs and email | RTL layout mirrors semantically while stable tokens remain readable/copyable. |
| 4 | Switch locale mid-stream and render missing Arabic content | Old-language stream is cancelled/contained; fallback is nonblank and surrounding UI remains RTL. |

### Pass criteria

- Language precedence, server requests, full-state localization, direction, tokens, and fallback pass.

## `QA-CHAT-012` — Stateless protocol and session boundaries prevent duplication and leakage

| Field | Value |
|---|---|
| Requirement/scenario | Chat plan H1–H10 |
| Priority | `P0` |
| Type | Protocol / Security / Concurrency |
| Execution | Automated integration plus manual multi-tab/device |
| Locale/device matrix | Web widget/page and mobile where supported |

### Objective

Verify request/session/message identifiers, history, idempotency, resume, reset, tabs/devices, and accounts.

### Preconditions and data

- Guest/auth users, two accounts, two tabs/devices, duplicate/out-of-order events, expired/unknown session.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Send same client message/idempotency key twice and reorder/duplicate stream events | One logical user/assistant exchange exists and terminal state is monotonic. |
| 2 | Reload/resume known, expired and unknown sessions | Known history restores once; invalid session starts safe new state without leaking existence/details. |
| 3 | Use widget/full page concurrently, then two devices | Documented shared/independent state is consistent and cannot overwrite newer revision silently. |
| 4 | Sign out/reset and sign in as another user | Guest/private histories follow policy and previous account content never appears. |

### Pass criteria

- Protocol idempotency, order, resume/reset, multi-surface concurrency, and isolation pass.

## `QA-CHAT-013` — Limits, provider failures, retry policy, and feedback have one truthful outcome

| Field | Value |
|---|---|
| Requirement/scenario | Chat plan I1–I12 and J1–J8; `QA-CHAT-002`–`004` |
| Priority | `P0` |
| Type | Resilience / Usage / Feedback |
| Execution | Manual with deterministic faults; integration candidate |
| Locale/device matrix | Web widget/page and mobile, EN/LTR and AR/RTL |

### Objective

Cover validation, auth, quota, timeout/rate/error, retry accounting, recovery, and feedback lifecycle.

### Preconditions and data

- Guest/free/paid boundaries; blank/long input; 400/401/403/404/409/429/5xx; timeout/disconnect; feedback fixtures.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Send blank/oversized/unsafe input and trigger each status class | Input/status maps to distinct localized safe state; no stack trace, secret, or internal routing signal. |
| 2 | Reach guest/auth quotas and attempt retry/new request | Limit source/CTA/reset policy is truthful; rejected work starts no search and decrements nothing. |
| 3 | Fail before/after partial output, retry under allowed/disallowed policy | Partial state is disclosed; retry is bounded/idempotent; usage/cost reflect one charge per contracted unit. |
| 4 | Submit rating outside {1,-1}; then valid +1/-1 with `messageText`; duplicate; other-user/stale/no-match | Out-of-range rating returns silent 204 with no write; valid rating sets rating once on the newest matching `ai_reply` row; duplicate re-sets the same row idempotently; other-user/stale/no-match yields silent 204 without leaking. |

### Pass criteria

- Error taxonomy, quota, retry, usage, recovery, feedback ownership, and bilingual messaging pass.

## `QA-CHAT-014` — Chat surfaces meet keyboard, focus, responsive, performance, and static gates

| Field | Value |
|---|---|
| Requirement/scenario | Chat plan K1–K15 and L1–L10 |
| Priority | `P0` |
| Type | Accessibility / UX / Performance / Static analysis |
| Execution | Manual plus deterministic build/lint/unit/e2e gates |
| Locale/device matrix | Widget/page at desktop and 375×812, mobile EN/AR; 200% text/zoom |

### Objective

Prove both Web surfaces and mobile remain operable, stable, and free from forbidden implementation regressions.

### Preconditions and data

- Keyboard/screen reader/reduced motion; long conversation/results; slow stream; smallest supported viewport.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Operate launcher, dialog/page, messages, wizard, actions, forms and close/back by keyboard/screen reader | Focus enters/returns correctly; names/roles/live status are announced; no trap. |
| 2 | Test EN/AR at desktop, 375×812, 200% zoom/text and keyboard-open mobile | Primary input/actions stay visible; no unintended horizontal scroll or covered control. |
| 3 | Stream/scroll a long conversation, minimize/restore, navigate away/back and use reduced motion | Scroll ownership and performance remain stable; state restores without stacked animation/request. |
| 4 | Run Chat unit/e2e/build/lint plus static searches defined in plan L | Gates pass; forbidden raw signals/duplicate protocol logic/unlocalized copy patterns are absent. |

### Pass criteria

- Accessibility, responsive behavior, focus, performance, lifecycle, and every maintained static gate pass.

## `QA-CHAT-015` — Guest plan intent is redirected to sign-in without entering plan mode

| Field | Value |
|---|---|
| Requirement/scenario | Chat plan F; guest plan authorization |
| Priority | `P1` |
| Type | Functional / Authorization / Localization |
| Execution | Automated integration candidate (`ChatFlowIntegrationTest`) plus Live |
| Locale/device matrix | Web widget and full page at desktop and 375×812, and mobile app; EN/LTR and AR/RTL |

### Objective

Verify an anonymous plan intent is refused into sign-in and never enters plan mode or creates plan state.

### Preconditions and data

- Anonymous session (no JWT); signed-in user for contrast; plan/multi-item intents in EN and AR.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | As guest (no JWT), send a plan/multi-item intent | `ChatService` guard (`ChatService.java:681`) skips plan mode; localized "you need to sign in to create a plan" message plus NAVIGATE action to `/sign-in?returnTo=/rafeeqy` (`signInRequiredForPlan`, `ChatService.java:942`). |
| 2 | Inspect the returned state and any plan side effects | `mode` stays `general`; no planTopic/planBudgetEgp captured; no plan row created; returnTo is the safe allow-listed path. |
| 3 | Repeat the guest plan intent in AR/RTL | Message and CTA are localized Arabic; same NAVIGATE target; mode unchanged. |
| 4 | Contrast: authenticated user sends the same intent; then guest replays plan mutations directly | Signed-in user enters plan mode normally; guest cannot reach plan mutations by replaying. |

### Pass criteria

- Guest plan intent always redirects to sign-in, keeps mode `general`, creates no plan state, and stays localized; only authenticated users enter plan mode.

## `QA-CHAT-016` — Compare chat action enforces its own AI_COMPARISON quota

| Field | Value |
|---|---|
| Requirement/scenario | Chat plan E/I; compare usage gate |
| Priority | `P2` |
| Type | API integration / Usage / Security |
| Execution | Automated plus Live |
| Locale/device matrix | Web widget and full page at desktop and 375×812, and mobile app; EN/LTR and AR/RTL |

### Objective

Verify `POST /api/internal/chat/compare` enforces a standalone `AI_COMPARISON` quota via a synchronous 429.

### Preconditions and data

- Authenticated user under and at the AI_COMPARISON limit; guest by IP; SSE chat/search quotas held separate.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Authenticated user under limit calls compare | Comparison succeeds; `usageClient.checkAndIncrementEvent(userId, AI_COMPARISON)` increments AI_COMPARISON exactly once (`ChatController.java:225-235`). |
| 2 | Same user at the AI_COMPARISON limit calls compare | Synchronous HTTP 429 TOO_MANY_REQUESTS carrying `check.reason()`; no comparison produced and no double charge. |
| 3 | Guest at IP limit calls compare | Gated via `guestUsageService.checkAndIncrementEvent(ip, AI_COMPARISON)` on the same event; denial returns the same 429. |
| 4 | Compare the denial to SSE chat/search flows | 429 is a plain HTTP response, not an SSE error event, and is distinct from `*_CHAT_LIMIT_REACHED` codes. |

### Pass criteria

- Compare gates the AI_COMPARISON event independently, increments once on success, returns a 429 with reason at the limit, and never double charges or leaks into SSE limit codes.
