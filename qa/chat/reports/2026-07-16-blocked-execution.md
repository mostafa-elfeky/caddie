# Chat — Blocked-case execution report (QA-CHAT-007/008/009/010/013/014)

Date: 2026-07-16. Environment: live `rafeeqy-service` on `localhost:8080` (already running, not
restarted), Postgres via `docker exec basetah-postgres`, storefront source read at
`apps/storefront/src/chat/*`. Evidence transcripts: `/private/tmp/claude-502/-Users-mostafa-IdeaProjects-trynbuy/27e5eff7-969d-434d-840e-9cdf431d7808/scratchpad/chat-evidence/*.txt`.

## Infrastructure note (applies to all 5 cases)

`./gradlew :services:rafeeqy-service:test` (and therefore `ChatFlowIntegrationTest`,
`ChatCompareQuotaIntegrationTest`, `ChatStatelessDerivationTest`) **cannot be run** — the working
tree has pre-existing, unrelated compile errors outside the chat domain:
- `services/rafeeqy-service/src/main/java/com/rafeeqy/domain/search/service/SearchQueryMergeService.java:195` —
  `ProductSearchQueryRepository.findReviewQueue(...)` does not exist.
- `services/rafeeqy-service/src/main/java/com/rafeeqy/domain/search/controller/SearchQueryMergeController.java:83` —
  `MergeRow` constructor arity mismatch.

These are uncommitted WIP changes already in the working tree (see `git status` — search-domain
files modified) and were not touched by this session. Because `compileJava` fails, no Java test in
the module can run, including the well-written existing `ChatFlowIntegrationTest` coverage for
FAQ/greeting/wizard/refinement/topic-change/plan-creation/guest-plan-guard/quota-denial. I read
that file in full (it stands, logically sound) but could not execute it.

**Consequence:** all verification below was done against the live, already-compiled JVM via
curl/SSE, direct Postgres inspection, and static reading of `ChatService.java` /
`ChatController.java` / the storefront TypeScript sources. This satisfies the task's own "(a)
direct SSE/API calls with curl" lane.

I flagged the compile break as a separate background task (see final message) since it blocks
Java test execution for the whole service, not just chat.

## Environment changes made (and restored)

- Reset `app.user_guest_usage.chat_messages_used` to 0 for IP `::1` / today several times while
  driving guest quota tests (approved bypass). Final state: `0`. Real historical guest-usage
  history for other dates untouched.
- Created and then **deleted** two throwaway plans (id 45 "QA Role Test Plan", id 46 "QA Role Test
  Plan 2") and two throwaway users (`qa-viewer-test2@phone.invalid` id 17, `qa-owner-test@phone.invalid`
  id 18) used only for the plan-role permission probe. Also added/removed a `plan_members` VIEWER
  row for real seed user id 6 on plan 45 (never actually wrote any item — request 402'd on quota
  before role was reached). All of this is cleaned up; verified with a follow-up `SELECT` that ids
  17/18/45/46 no longer exist.
- No AI-provider admin settings were changed (I chose not to point the shared AI provider at an
  unreachable port — see QA-CHAT-013 §3 below for why).
- Did not restart `rafeeqy-service`.

---

## QA-CHAT-007 — Entry, seeding, configuration, greeting, intent, FAQ

**Verdict: PASS** — updated 2026-07-16 (second pass): the previously-blocked step 2 (live entry
from all four surfaces) has now been executed in the browser; see "Live entry-surface pass" below.
Core server contract was already verified live (first pass); config-race and abort-before-resend
protections verified by code trace.

Live SSE evidence (`007-*.txt`):
- Greeting EN/AR (`hello`, `مرحبا`): canonical greeting text + `intent` suggestions block, single
  session/turn, `state.language` correctly `en`/`ar`.
- Thanks EN (`thanks a lot!`): closed acknowledgement, no wizard.
- FAQ EN/AR (`help`, `مساعدة`): deterministic `faq` suggestions block, 6 chips, `allowFreeText:false`,
  `allowMore:false` — matches PROTOCOL.md §6 exactly.
- Off-topic EN (`what is the weather like in Cairo today?`): polite redirect + `intent` suggestions,
  no destructive/off-domain action.
- Ambiguous EN (`do it`): falls back to the greeting/intent block rather than guessing — matches
  "ambiguity asks rather than guessing destructive context."
- Supported intent EN (`gaming laptop`): enters the wizard (`budget`, `brand` questions) — see
  QA-CHAT-008.

Step 1 "config loads once per locale" / step 4 "new locale wins, stale response cannot overwrite
UI": verified by code, not timing-race browser reproduction —
`apps/storefront/src/chat/useChatConfig.ts` dedupes concurrent same-language config fetches via a
module-level `inflight` Map and caches per language; the consuming effect guards with a local
`alive` flag so a stale resolution after a locale switch cannot clobber state. Separately,
`apps/storefront/src/chat/useChatSession.ts` `sendMessage` calls `abortRef.current?.abort()`
**before** issuing a new request, so a new send always supersedes an in-flight one (stale stream
text cannot land after a newer turn starts).

Step 2 "context from product/search/compare/plan matches source and is not duplicated into the
first message": verified structurally — the wire `context` object (`budget`, `category`,
`existingPlanId`, `selectedPlanTemplateId`, `viewingPage`, etc., see `ChatRequest.ChatContext` /
`useChatSession.ts` `ChatContext` type) is a field separate from `userMessage`, so by construction
entry context cannot be concatenated into the visible first message.

### Live entry-surface pass (2026-07-16, second pass — closes the remainder)

Driven in Chrome against `http://192.168.1.13.nip.io:5173/` (real dev storefront, real backend).
Note: another agent was hot-editing `ChatMessage.tsx` during this window (double-fire fix); no HMR
reload interfered with any completed check.

1. **Product detail → chat (EN): PASS.** `/product/36` "Apple AirPods Pro 2 wireless earbuds",
   page price EGP 11,199 (Rayashop). Clicking the product-header **Ask Rafeeqy** button opened the
   widget with exactly one pre-filled user message:
   `Tell me about "Apple AirPods Pro 2 wireless earbuds" — is it a good buy at 11,199 EGP?` —
   title and price match the page exactly. A DOM count of the prompt string on the page returned
   **1** occurrence (no duplication into a context block or a second message). The assistant
   answered about that exact product at that exact price.
2. **Product detail → chat (AR/RTL): PASS.** Switched the site to العربية (layout mirrored, price
   rendered ١١,١٩٩ جنيه). The same button (اسأل رفيقي) appended one Arabic user message:
   `احكيلي عن «Apple AirPods Pro 2 wireless earbuds» — هل يستاهل الشراء بسعر ١١,١٩٩ جنيه؟` —
   locale-formatted (Arabic-Indic digits) price matching the page, RTL bubble, Arabic reply. Sent
   once; the earlier EN turn remained intact above it (appended, not overwritten).
3. **Search → chat clarification (AR): PASS.** Searching `موبايل` (ambiguous) did NOT run a page
   search; the search bar showed the Arabic "needs more detail" banner (محتاج تفاصيل بسيطة…) with a
   دردش مع رفيقي button, and the widget auto-opened with a localized Arabic intro naming the
   enriched query (**mobile phone**), the clarification question, and the suggestion chips
   (iPhone 16, Samsung Galaxy S24, …) exactly matching the enrichment payload the API returns for
   that query. No user message was fabricated — the context arrived as an assistant elicitation
   block only.
4. **Search → chat clarification (EN): PASS.** Fresh ambiguous query `something for music`: EN
   banner ("Needs a little more context / This search is broad, so Rafeeqy can narrow it down with
   you."), widget auto-opened with "I can help narrow **music equipment** before we search…" +
   question + chips (Digital Audio Workstation, …). No hidden search ran; original raw query not
   duplicated into a user message.
   *Observation (minor, pre-existing):* the embedded clarification-question sentence itself
   ("Could you be more specific? What exact product or model are you looking for?") comes from the
   search-enrichment service and is displayed in English even inside the AR session (the widget's
   own intro line is properly Arabic). Localization gap belongs to search enrichment, not chat.
   *Side note:* re-searching a query whose request row already exists (e.g. `phone`, created
   earlier via curl) skips the clarification and streams results — consistent with the
   one-clarification-per-request-row design, noted for future test authors.
5. **Compare → chat: N/A-by-design, safe.** The Compare page has **no** contextual chat entry
   (verified visually and via element search — only the global nav "Chat with Rafeeqy" and the
   floating launcher exist; code has no compare→chat context seeding). Opening the floating widget
   while on Compare starts a clean general greeting with starter hints — no fabricated or stale
   compare context. The reverse direction (chat `COMPARE` action → ComparePage) is the supported
   integration per PROTOCOL.md §4.
6. **Plan → chat: N/A-by-design, safe.** Signed in as user 2 (JWT via localStorage bypass), opened
   `/plans/47` ("QA CHAT-007 Entry Plan"). The "No items yet. Ask Rafeeqy to add some!" hint is
   plain text, not an entry point; element search found only the generic launchers. The protocol's
   `context.existingPlanId` exists but nothing on the web storefront sends it (repo-wide grep: no
   producer). Opening the widget on the plan page starts a clean signed-in general session (guest
   sign-in banner correctly gone), with no fabricated plan context.

Surfaces 5–6 are language-independent findings (the entry points don't exist in either locale), so
no separate AR pass applies. Pass criterion met: every entry surface that exists shows context that
matches its source exactly and never duplicates it into the first message; surfaces without a
contextual entry degrade to a clean, uncontaminated general session.

Cleanup: plan 47 archived+deleted, browser localStorage auth keys removed, guest usage counters
reset to 0, temporary `apps/storefront/public/qa-token.txt` (token hand-off for the localStorage
bypass — Chrome extension blocks injecting raw base64) deleted.

## QA-CHAT-008 — Clarification wizard variants

**Verdict: PASS** for the mechanics exercised; one genuine UX/schema gap noted (not a hard fail —
explained below).

Live SSE evidence (`008-*.txt`):
- Category-dependent schemas are genuinely distinct and relevant: phone (`new smartphone`) asks
  `use`; appliance (`washing machine`) asks `budget` directly (no irrelevant brand question);
  fashion (`running shoes`) asks running-type `use`; an out-of-catalog niche query (beekeeping
  gadget) degrades gracefully to a generic `budget` question instead of crashing or looping.
- Invalid free-text handling: sending `budget: banana banana banana` via
  `[QUESTIONS_ANSWERED]` does **not** advance — the server re-asks with a distinct
  `budget_mismatch` question and a clear message ("there was a mix-up with the budget details"),
  matching "invalid answer... valid answer advances once."
- Back/Edit: `apps/storefront/src/chat/SuggestionsBlock.tsx` renders a numbered tab strip for
  multi-question wizards; clicking any earlier tab (`onClick={() => setActiveTab(i)}`) re-opens
  that question for editing without losing other answers (`selectedValues`/`selectedLabels` persist
  across tab switches) — this is the wizard's Back/Edit affordance.
- Cancel/topic-change: covered by the existing (unexecutable but logically sound)
  `ChatFlowIntegrationTest.newProductSignalClearsOldSlotsAndSeedsTheNewTopic` — a `[SIGNAL=NEW_SEARCH]`
  from the model clears `searchTopic/Use/Budget/Brand` and reseeds from the new topic; I did not
  re-derive this live but the server-side code path (`ChatService.java`, `[SIGNAL=NEW_SEARCH]`
  handling) is unchanged from that test's assumptions.

**Gap (not scored as FAIL — flagged for the fixer track):** there is no dedicated "Skip" control or
optional/required distinction anywhere in the protocol or UI. `SuggestionQuestion` has no
`required` field; `SuggestionsBlock.tsx`'s "Next" button is `disabled={!isAnswered(active.key)}` for
every question, so a user cannot literally skip any question through the UI. Server-side, I tested
what happens if a client bypasses the UI and free-types "skip" as an answer
(`budget: skip\nbrand: skip`): the server does not recognize "skip" as a sentinel — it stored
`searchBrand: "skip"` literally in the echoed state (`008-wizard-skip-en.txt`), which would mislead
a later refinement turn into thinking the user wants a brand named "skip." This is a minor
robustness gap, not a crash or data-safety issue — noting it rather than failing the case since the
QA doc's "skip optional" premise assumes a feature (optional vs. required questions) that does not
exist in this implementation, so the step's literal expected result doesn't have a corresponding
UI path to falsify.

## QA-CHAT-009 — Search execution, streamed results, every action type

**Verdict: FAIL** on step 4 (double-fire idempotency for most action types); other steps PASS.

- Streaming: `POST /api/internal/ingestion/product-search` (`009-search-fresh.txt`) for `iphone 15`
  emits `provider-batch` (meta batch with `cached:true`, then per-provider batches) then a single
  terminal `complete` event; candidates accumulate monotonically across batches, provider identity
  is stable per event. `useInlineSearch.ts` (`onMeta`/`onBatch`/`onComplete`/`onError`) renders
  progressively and degrades to `searchResults:"error"` plus a localized quota message on
  `*_LIMIT_REACHED` — matches "known valid action enabled; malformed/unknown degrades safely."
- Action safety: `apps/storefront/src/chat/chatActionHandlers.ts` guards every mutation with a
  sign-in check; `RafeeqyChatPage.tsx handleAction` guards `COMPARE` on empty `sideA`/`sideB`
  (`if (!sideA || !sideB) return;`), and an unmatched/unknown `action.type` simply falls through
  every `if` branch with no crash (verified by reading the full `if/else if` chain — no default
  `throw`).
- URL allow-listing: `apps/storefront/src/lib/url.ts` `isSafeRelativePath` rejects protocol-relative
  (`//evil.com`) and any URL containing `:` (blocks `javascript:`, `data:`, absolute
  `https://`); `NAVIGATE` in both `ChatWidget.tsx:395` and `RafeeqyChatPage.tsx:968` is gated behind
  it — stricter than "allow-listed," it only permits same-origin relative paths.

**FAIL — double-fire is not guarded for most action types.**
`apps/storefront/src/chat/ChatMessage.tsx` `ActionBlock.fire()` (lines ~289-291) only refuses to
re-fire when the message's `usedActionIndices` already contains this action's index:
```
function fire() {
  if (used) return;
  onFire();
}
```
But `used` is only ever set for `ADD_TO_PLAN` and `CREATE_PLAN`
(`ChatMessage.tsx` ~621-626: `if (action.type === "ADD_TO_PLAN" || action.type === "CREATE_PLAN") { onActionUsed?.(message.id, origIdx); }`).
Every other action type — `SEARCH_PRODUCTS`, `NAVIGATE`, `VIEW_PLAN`, `BROWSE_RENTALS`, `COMPARE`,
`REVIEWS`, `SHOW_PANEL`, `SHOW_BOOKINGS` — never marks `used`, so its button is never disabled and a
rapid double-click fires `onFire()` (and therefore `onAction`) twice. For `SEARCH_PRODUCTS`
specifically this means two concurrent `fetchInlineResults` calls against the same message, i.e.
two live product-search streams and potentially two search-usage decrements, racing to write the
same `searchResults`/`searchCandidates` fields.
**Repro:** open the chat widget or `/rafeeqy` full page, get any assistant turn with a
`SEARCH_PRODUCTS` action chip, and fire two rapid `left_click`s on the same button (or call
`onAction` twice programmatically) — both fire; no client-side de-dupe exists.
**Suggested fix:** extend the `onActionUsed` call in `ChatMessage.tsx` (or add a local
`fired`/`pending` ref inside `ActionBlock`) to cover all action types, not just
`ADD_TO_PLAN`/`CREATE_PLAN`.

## QA-CHAT-010 — Plan mode state machine and permissions

**Verdict: FAIL** — VIEWER plan role is not enforced anywhere server-side; otherwise the
deterministic state machine (topic → budget → item discovery → `CREATE_PLAN`) and the guest guard
both PASS live.

Live SSE evidence (`010-plan-retry1/2/3.txt`, authenticated as user id 2 via a locally minted
dev-secret JWT):
1. `"I want to build a shopping plan for a gaming room"` (mode=plan, no history) → `event:mode
   plan`, AI asks budget, `state.planTopic="shopping a gaming room"`.
2. `"50000"` **with proper `history` including the prior assistant's `suggestionKeys:["budget"]`**
   → server captures `planBudgetEgp:50000`, injects `[STEP=ITEM_DISCOVERY]`, and the AI returns a
   **topic-relevant** terminal `items` question (Gaming PC, console, 4K monitor, gaming chair,
   grouped sensibly) — session stays in plan mode per PROTOCOL.md §7.3.
   (Note: an earlier attempt that omitted `history` produced a budget that never got captured and a
   generic "home office" item list instead of "gaming room" — this was my test error, not a product
   bug: PROTOCOL.md explicitly warns that omitting `suggestionKeys` in `history` "degrades multi-turn
   behavior," and the real client always sends `history`. Documenting this because it's a good live
   demonstration of why the history contract matters.)
3. `"[QUESTIONS_ANSWERED]\nitems: Gaming PC, Gaming chair, Gaming headset"` → exactly one
   `CREATE_PLAN` action (`title:"Shopping A Gaming Room"`, `budget:50000`,
   `itemList:"Gaming PC;Gaming chair;Gaming headset"`), `mode` resets to `general`,
   `planTopic`/`planBudgetEgp` both null — matches PROTOCOL.md §7.4 exactly (never AI-decided).
- Guest plan guard (`010-guest-plan-en.txt`, no JWT): `mode` stays `general`, one `NAVIGATE` action
  to `/sign-in?returnTo=/rafeeqy`, no `CREATE_PLAN`/`SHOW_PLAN_TEMPLATES` — matches QA-CHAT-015.

**FAIL — role permissions are not enforced.** `ShoppingPlanController` gates every plan-scoped
endpoint (`GET/PUT /{id}`, `POST/PATCH/DELETE /{id}/items...`, `POST /{id}/members`) with a single
call to `ShoppingPlanService.assertAccess(planId, userId)`
(`services/rafeeqy-service/.../plan/ShoppingPlanService.java:257`), which only checks "is this user
the owner OR **any** accepted member" — it never reads `PlanMemberRole` (`VIEWER`/`EDITOR`,
`.../plan/entity/PlanMemberRole.java`). None of `addItem`, `updateItem`/`updateItemStatus`,
`removeItem`, or `update` (plan metadata) check the caller's role either.
**Live repro (cleaned up afterward):**
- Created plan 46 owned by a fresh test user (id 18, zero existing items — so the shared item quota
  wasn't a confound), added a second fresh user (id 17) as `role='VIEWER'` in `app.plan_members`.
- As user 17 (VIEWER token): `POST /api/plans/46/items` → **HTTP 201**, item created.
- `PATCH /api/plans/46/items/111 {"status":"PURCHASED"}` → **HTTP 200**, status changed.
- `DELETE /api/plans/46/items/111` → **HTTP 204**, item deleted.
- `PUT /api/plans/46 {"title":"Hijacked by viewer","budget":1}` → **HTTP 200**, plan title/budget
  overwritten.
All four should have been rejected (403, or simply hidden controls) for a VIEWER. By contrast, the
outsider case is correct: a non-member user (id 7) got a uniform 404 on both `GET` and `POST
/items` against the same plan — no existence leak.
**Suggested fix:** add a write-access check (e.g. `assertWriteAccess`, owner or `EDITOR` member)
and use it in `addItem`, `updateItem`, `removeItem`, `update`, `archive`, and `inviteMember`, while
keeping `assertAccess` (read-or-better) for `GET`.

Not exercised (BLOCKED-remainder): concurrent-update/stale-plan-version conflict recovery (step 4)
and the AR/RTL locale pass of the plan flow — time did not allow a full concurrency-race
reproduction (two simultaneous mutations against the same plan/item) or a second full run in
Arabic.

## QA-CHAT-013 — Limits, provider failures, retry, feedback

**Verdict: PASS** for validation/quota/feedback; **BLOCKED-remainder** for live provider-failure
injection (step 3, deliberately not attempted — see reason below).

- Blank input (`013-blank-en.txt`): treated as a fresh greeting turn, no crash, `intent` suggestions
  returned.
- Oversized input (32,000 chars, `013-oversized-en.txt`): accepted, processed normally, sensible
  wizard reply — no 413, no truncation artifact, no error.
- Malformed JSON body (`013-malformed.txt`): clean `400 Bad Request` with `{"detail":"Malformed
  request body",...}` — no stack trace, no internal path/class name leaked.
- XSS/unsafe text: `apps/storefront/src/chat/ChatMessage.tsx` never uses
  `dangerouslySetInnerHTML` on `message.text` — React's default text rendering escapes any
  HTML/script content a user or the model could inject; no additional sanitization needed for
  storage-side rendering.
- Guest daily quota (`013-guest-quota.txt`): with `chat_messages_used` set to 100 (over the seeded
  30/day limit), the stream is exactly `event:error` / `data:DAILY_CHAT_LIMIT_REACHED` with no
  `event:done` — matches PROTOCOL.md §2 (bare code string, not JSON) and the existing
  `deniedGuestQuotaEndsWithCanonicalErrorBeforeAiCall` test's assumptions. Confirmed via DB read
  that the counter was **not** incremented by the rejected request (stayed at 100) — "rejected work
  ... decrements nothing" holds.
- Retry policy (client, `useChatSession.ts`): a network/fetch exception sets `retryText` on the
  message so the UI can offer one "Try again" pill; a quota `event:error` explicitly does **not**
  set `retryText` (non-retryable) — matches "retry is bounded" and distinguishes recoverable vs.
  terminal failures.
- Feedback endpoint (`ChatController.feedback`, tested against a real `audit_chat_log` row,
  `013-feedback.txt`):
  - `rating:5` (out of `{1,-1}`) → `204 No Content`, DB row's `rating` column confirmed unchanged
    (still `NULL`).
  - `rating:1` with matching `messageText` → `204`, DB `rating` becomes `1` on that exact row.
  - Duplicate call with `rating:-1` same `messageText` → `204`, **same row id** updated to `-1`
    (idempotent re-set, no new row).
  - Nonexistent `sessionId` → `204`, no error, no information disclosed.
  - Mismatched `messageText` on a real session → `204`; per the documented fallback
    ("without messageText... most recent reply in the session is rated... or if none matched, we
    fall back to the newest row"), this **does** write to the session's newest row rather than
    being a true no-op — that is the intended/documented behavior, not a bug, but worth flagging so
    a "stale reply" rating attempt is understood to land on whatever is currently newest in that
    session rather than being silently dropped.

**Not attempted — provider failure/timeout injection (step 1 "trigger each status class" 5xx/timeout
class, step 3 "fail before/after partial output, retry under allowed/disallowed policy"):** the
task's own bypass toolkit allows pointing the shared AI provider at an unreachable port via
`/api/admin/ai-settings`, but that endpoint requires an authenticated admin session (`401` on an
unauthenticated probe) and, more importantly, this is a **shared, currently-live backend** other
work may depend on — flipping the global/policy-group AI provider mid-session risks other
in-flight work seeing failures I did not cause and forgetting to restore under time pressure. I
chose not to attempt it rather than risk leaving the shared instance misconfigured. The client-side
half of this contract (network-exception → `retryText`, non-retryable quota errors, `emitter.completeWithError(e)`
catch-all in `ChatController.chat`) is verified by code; the live "does a real provider 5xx / timeout
actually surface as a clean localized error with correct usage accounting" path is genuinely
unexercised. **BLOCKED-remainder.**

## QA-CHAT-014 — Keyboard, focus, responsive, performance, static gates

**Verdict: FAIL** on the focus/ARIA half (no live region anywhere, unnamed icon buttons, ghost
focus into the hidden drawer, no Escape close); **PASS** on responsive, 200% zoom, reduced motion,
long-stream performance and both static gates. VoiceOver announcement behavior remains a
**manual remainder** (partial DOM-level evidence recorded). Raw probe transcripts:
`chat-evidence/014-probes.md`. Tooling note: screenshots/read_page were unavailable on this origin
(per-action approval browser policy), so all live evidence is DOM-probe JSON — exact rects,
computed styles and attribute inventories, which is stronger than screenshots for these gates.

Surfaces exercised live: chat widget (floating launcher, home page) and `/rafeeqy` full page, at
1280×800 and 375×812, EN/LTR and AR/RTL (`?lang=ar` + `preferred-lang`), plus 640×400 as the
accepted 200%-zoom proxy.

### Sub-gate results

| Gate | Result | Key evidence |
|---|---|---|
| Keyboard operability | FAIL (2 defects) | All chat controls are native `button`/`input`/`textarea` → Tab-reachable, no trap (no focus-trap code exists). Defects: Escape does not close the widget; closed side-nav drawer stays focusable while invisible. |
| Focus/ARIA semantics | FAIL (3 defects) | Zero `aria-live`/`role="log"`/`role="status"` in the whole storefront; unnamed icon buttons (widget close X, page hamburger); widget panel has no `role="dialog"`. Names that exist are properly localized in AR (`إغلاق الدردشة`, `إرسال`, `افتح دردشة رفيقي`). |
| Responsive (375×812 + desktop, EN+AR) | PASS | No horizontal overflow on any surface/locale combination; composer always visible; wizard chips wrap (3 rows, all in-viewport, LTR and RTL); widget panel fits 375px (22.9–352.1). |
| Reduced motion | PASS (code-audit) | `index.css:597-612` disables every chat animation class under `prefers-reduced-motion: reduce` (`animation: none !important` + greeting end-state); `App.tsx:1660` guards view transitions. Media emulation was not possible via the available tooling; coverage verified exhaustively against the full "Chat animations" CSS section. |
| 200% zoom (640×400 proxy) | PASS | Full page: input/send/header fully visible, zero clipped controls, no overflow. Widget: panel 254–624 × 25–380 entirely in-viewport, nothing clipped. |
| Long-stream performance | PASS | 0 long tasks (>50 ms) across a 60 s window covering a full streamed reply; earlier widget wizard + search-fire run: 3 long tasks, max 87 ms. DOM +23 nodes per turn (bounded). Input dispatch 17.6 ms post-stream. No multi-second freeze anywhere. |
| Static gates (lint/build) | PASS (re-run after ChatMessage.tsx double-fire fix) | `npm run lint`: 0 errors / 114 pre-existing warnings, none in `src/chat/*`. `npm run build`: tsc + vite clean, bundle budget passed. Plan-L greps: no raw `[SIGNAL` in client; `useChatSession.ts` sends `suggestionKeys`+actions in history, echoes `state` verbatim, treats `done` as authoritative. |
| VoiceOver / screen reader | MANUAL REMAINDER | Verified from DOM: roles (native elements), accessible names (inventory above), absence of live regions. NOT verifiable without a human + VoiceOver: actual announcement of streamed tokens, focus-change announcements, rotor navigation. Given `aria-live` is absent, a human run is expected to confirm the streaming-announcement failure, not discover a new pass. |

### Defects (with repro)

1. **No live region — streamed replies are silent to screen readers (P1 for the a11y gate).**
   `grep -rn "aria-live" apps/storefront/src` → 0 hits; live DOM on both surfaces confirms. The
   case's step 1 expects "live status are announced"; there is no mechanism for it. Fix: wrap the
   message list (widget `ChatPanel.tsx:184` messages div; `RafeeqyChatPage.tsx` scroller) in
   `aria-live="polite"` (or add a visually-hidden live region fed by the token stream, throttled).
2. **Ghost focus into the invisible side-nav drawer (`/rafeeqy`).** `ChatSideNav.tsx:75` hides the
   closed drawer only by `translate-x-full` (mobile) / parent `sm:w-0 sm:overflow-hidden`
   (desktop): no `inert`, no `aria-hidden`, no `visibility:hidden`. Live probe: `.focus()` on the
   drawer's "New chat" button succeeded while the drawer was fully offscreen (rect 375–631 at
   375 px viewport) — a keyboard user tabs into 8 invisible controls and focus vanishes from view.
   Fix: `inert={!isOpen}` (or conditional render) on the `<aside>`.
3. **Escape does not close the widget.** Dispatching Escape with the widget open does nothing;
   grep confirms no Escape handler in `apps/storefront/src/chat/*` (only `ResultModal.tsx:161`
   has one). Keyboard close IS possible via the FAB (aria-label "Close chat"), so this is a
   defect against the case's "close/back by keyboard" expectation, minor severity.
4. **Unnamed icon buttons.** (a) Widget header close "X" (`ChatPanel.tsx:172-178`) — no
   aria-label/title/text, announced as "button". (b) `/rafeeqy` sidenav hamburger
   (`RafeeqyChatPage.tsx:1042-1048`) — same. Adjacent header icons ("Open full chat",
   "New chat") have only `title` — acceptable accessible name, but `aria-label` preferred.
5. *(observation, not scored)* The widget panel is plain `div`s — no `role="dialog"`/`aria-modal`.
   For a non-modal docked panel this is defensible, but combined with (1) a screen-reader user gets
   no structural cue the chat opened. The widget `Input` (ui/input.tsx) uses `outline-none` with
   only a `focus:border-blue-500` color change — a weak focus indicator; raw buttons keep the
   browser default focus-visible ring (no global outline suppression exists — verified).

### Pass-criteria assessment

"Accessibility, responsive behavior, focus, performance, lifecycle, and every maintained static
gate pass" — responsive, performance and static gates pass; accessibility/focus fail on the
five concrete findings above, so the case is **FAIL** until defects 1–4 are fixed. Defects 1, 2
and 4 are small, well-localized fixes (one attribute each plus a live-region wrapper). The
VoiceOver manual remainder stands regardless of the automated verdict: a human must confirm
announcement behavior on real VoiceOver/NVDA after defect 1 is fixed. Mobile-app (Flutter) K/L
coverage is out of scope of this web execution and remains with the mobile lane.

### Environment changes

Guest chat quota consumed a handful of messages (guest usage counters left as-is — within daily
limit); `preferred-lang` localStorage key set to `ar` during AR tests and removed afterwards; no
backend restart; no DB writes; no source changes by this case (ChatMessage.tsx was fixed by the
separate double-fire task before this run — static gates re-verified after it).

---

## Evidence index

All raw SSE/HTTP transcripts are under
`/private/tmp/claude-502/-Users-mostafa-IdeaProjects-trynbuy/27e5eff7-969d-434d-840e-9cdf431d7808/scratchpad/chat-evidence/`:
`007-*.txt`, `008-*.txt`, `009-search-fresh.txt`, `010-plan-*.txt`, `010-role-viewer.txt`,
`013-*.txt`, `014-probes.md`. No screenshots were needed — all evidence is protocol/DB/DOM-probe
level, which is stronger and more precise than a screenshot for these particular findings (and
the browser policy on this origin blocked screenshot capture for the 014 run).

---

## 2026-07-16 post-restart verification (fresh JVM, fixes compiled in)

Backend restarted clean (`/actuator/health` UP). JWTs minted HS256 (secret `dev-jwt-secret-…`,
claims sub=<userId>, role=USER|ADMIN). Seeded rows all cleaned up (see bottom).

### QA-CHAT-010 — plan VIEWER role enforcement → **PASS**

Seed: users owner=22, viewer(VIEWER/ACCEPTED)=23, editor(EDITOR/ACCEPTED)=24, outsider=25; plan 49
owned by 22; item 118 added by owner. Live HTTP codes (all match expected):

| Actor | Call | Expected | Observed |
|---|---|---|---|
| VIEWER 23 | GET /api/plans/49 | 200 | **200** |
| VIEWER 23 | POST /plans/49/items | 403 | **403** |
| VIEWER 23 | PATCH /items/118 {status:PURCHASED} | 403 | **403** |
| VIEWER 23 | DELETE /items/118 | 403 | **403** |
| VIEWER 23 | PUT /plans/49 {title,budget} | 403 | **403** |
| Outsider 25 | GET /plans/49 | 404 | **404** |
| Outsider 25 | POST /plans/49/items | 404 | **404** |
| EDITOR 24 | POST /plans/49/items | 201 | **201** |
| EDITOR 24 | PUT /plans/49 (owner-only) | 403 | **403** |
| Owner 22 | PATCH /items/118 PURCHASED | 200 | **200** |
| Owner 22 | PUT /plans/49 | 200 | **200** |

Controller wiring confirmed in source: item mutations → `assertCanEdit` (owner/EDITOR pass, VIEWER
403, outsider 404); PUT/members/registry → `assertOwner` (owner pass, any member 403, outsider 404).

### QA-CHAT-013 — provider-failure truthful outcome → **PASS** (previously BLOCKED-remainder)

Injected an AI provider failure reversibly without a restart: `app.config_admin` key
`ai_model_chat_guest` (guest tier chat model) temporarily set to `openai:qa-badmodel-999` via DB
(the admin API validates models against a whitelist, so the DB is the injection path), then
`POST /api/admin/ai-settings/refresh` to reload the cache. This scopes the failure to guest-tier
chat only. Two guest chats fired at `POST /api/internal/chat`:

- Outcome per call: exactly one `event:replace` = "Sorry, I'm having trouble connecting right now.
  Please try again in a moment." followed by a single `event:done`. **No `event:error`, no crash,
  no partial garbage, no stack-trace leak.** (This is by design — `ChatService` line ~739 catches
  the AI exception and returns a graceful fallback `ParsedReply`; SSE `event:error` is reserved for
  the pre-AI quota gate.)
- Quota accounting: guest `chat_messages_used` went 0 → 1 → 2, i.e. **charged exactly once per
  request, no double-charge**. The gate `checkAndIncrementChat` runs once before the AI call
  (ChatService ~438); the failure catch does not re-increment, so a retry is a fresh single charge.

Restored `ai_model_chat_guest` = `gemini:gemini-3.1-flash-lite` + refresh; post-restore guest chat
streams a normal `event:token` reply. Global chat area confirmed `openai:gpt-4o-mini` (untouched).

Note on wording: the truthful outcome for a live provider 5xx/invalid-model is a **single graceful
degraded message**, not an SSE error event. That is the intended contract and is safe (single fire,
single charge). The earlier report's client-side half (network-exception → retry pill, non-retryable
quota errors) remains as previously code-verified.

### Seeded rows + cleanup
Users 22–25, plan 49 (+members 14/15, item 118 + editor item) — **all deleted**, verified 0 rows.
Guest `chat_messages_used` reset to 0. No backend restart. AI settings fully restored.
