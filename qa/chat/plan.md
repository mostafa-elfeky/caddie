# Rafeeqy Chat — Web Test Plan (full scenario matrix)

[Scenario inventory](../scenario-inventory.md) · [Strategy](../strategy.md) ·
[Coverage traceability](../coverage-traceability.md) ·
[Detailed QA regressions](scenarios/release-regressions.md) ·
[Full journey cases](scenarios/full-journey-cases.md) · [Issues](../issues.md) ·
[Latest report](reports/2026-07-12-web.md)

Canonical scenario IDs use the `CHAT-` prefix: table row `C8` is `CHAT-C8`.

Authoritative test plan for the storefront chat experience. Grounded in
`services/rafeeqy-service/src/main/java/com/rafeeqy/domain/chat/PROTOCOL.md` (wire contract),
`ChatConfigService` (V84 DB-backed UI config), and the two web surfaces:

- **Floating widget** — `apps/storefront/src/chat/ChatWidget.tsx`, present on every page.
- **Full page** — `/rafeeqy` (`apps/storefront/src/chat/RafeeqyChatPage.tsx`); deep link `/rafeeqy?new=1&mode=plan`.

**Environment**
- Storefront: `http://192.168.1.13.nip.io:5173/` (only this host).
- Backend: `localhost:8080` (bootRun, log `/tmp/rafeeqy.log`), `X-Internal-Secret: dev-internal-secret` for direct API calls.
- Backoffice chat config editor: `http://localhost:5174/chat-config` (admin / admin-dev-password).
- Signed-in session: restart backend with `OTP_EXPOSE_IN_RESPONSE=1`; `POST /api/auth/phone/request` echoes the OTP; `POST /api/auth/phone/verify` returns `{token,user}`; set BOTH localStorage keys `rafeeqy_token` and `trynbuy_user` on the storefront origin.
- Guest session: clear localStorage (both keys) + new sessionId; guest quota is tracked by IP (reset via `app.user_guest_usage` in DB `rafeeqy`, container `basetah-postgres`, user `trynbuy`/`trynbuy`).

For every scenario record: expected vs actual, console errors, relevant network requests
(`POST /api/internal/chat` SSE events, config fetches), and a screenshot when visual.

---

## A. Entry, seeding & config-driven UI

| # | Scenario | Steps | Expected |
|---|----------|-------|----------|
| A1 | Widget opens anywhere | From home + a product page, open the floating chat widget | Widget opens, greeting renders, no console errors |
| A2 | Full page | Navigate to `/rafeeqy` | Full chat page with session side nav |
| A3 | Plan deep link | `/rafeeqy?new=1&mode=plan` | New session starting in plan flow |
| A4 | Config fetch | Open chat fresh; inspect network | `GET /api/internal/chat/config?language=en` fetched once per language; starter hints, clarification hints, quick actions all come from the response (match backoffice values), NOT hardcoded |
| A5 | Config edit round-trip | In backoffice `/chat-config` change a starter hint, save, hard-reload storefront | New value appears (server cache refreshes on admin mutation) |
| A6 | Config fetch failure | Block `/api/internal/chat/config` (devtools offline for that request) | Chat still seeds with fallback hints; no crash |
| A7 | Quick-actions menu | Open the discover/quick-actions menu | Groups shop/compare/plan/rentals/help render with icons; `requiresAuth` items hidden or gated for guests; `nav` items navigate, `prompt` items send the prompt text |

## B. Greeting, intent & FAQ

| # | Scenario | Steps | Expected |
|---|----------|-------|----------|
| B1 | Greeting intent block | New session, say "hi" | Greeting + intent suggestions; options with `description` render as a vertical list (one per line), not chips |
| B2 | FAQ short-circuit (EN) | Send "help" / "Help & FAQ" / "faq" | Deterministic closed single-select `faq` block with 6 chips; `allowMore` absent/false → no "Suggest more" |
| B3 | FAQ short-circuit (AR) | Send "مساعدة" | Same block localized in Egyptian Arabic, RTL |
| B4 | FAQ answer | Pick an FAQ chip | Model answers from vetted knowledge; no invented prices/policies |
| B5 | FAQ suppressed in plan flow | Enter plan mode, then send "help" | No FAQ short-circuit mid-plan |

## C. Pre-search clarification wizard

| # | Scenario | Steps | Expected |
|---|----------|-------|----------|
| C1 | Electronics wizard | Send "gaming laptop" | Use/budget/brand questions (electronics variant, from `chat_wizard_question` config); chips + "Other…" free text where `allowFreeText` |
| C2 | Generic wizard | Send e.g. "blender" | Generic variant: free-text "what exactly" + broad budget; NO electronics use/brand chips |
| C3 | Fashion wizard | Send "running shoes" or similar | Fashion variant questions |
| C4 | Multi-select compile | Answer a `multi` question with 2+ chips | Next user message compiles `key: val1, val2` |
| C5 | Forced search after wizard | Complete the wizard | `SEARCH_PRODUCTS` action(s) emitted (query enriched with answers; `maxPrice` when budget picked); wizard answer always forces a search (requires client echoing `suggestionKeys`/`actions` in history) |
| C6 | Suggest more | Click "Suggest more" on an open question | `POST /api/internal/chat/suggest-more`; new deduped options merged; cap of 2 expansions; NOT shown on closed questions (intent/category/budget/topic) |
| C7 | Slot persistence | After a search, refine ("what about HP?") | use/budget/brand slots reused from echoed state — NOT re-asked |
| C8 | Topic change resets without leaking signals | After C7, ask for a different product ("wireless earbuds"); inspect every `token`, `replace`, and `done` event | Slots reset and wizard/clarification may re-run; `[SIGNAL=NEW_SEARCH]` and partial prefixes such as `[SIGNAL=` never appear in user-visible events |
| C9 | Clarification hints | When clarification asked, check hint chips | Hints come from config (`clarificationHints`), localized |

## D. Search execution & results

| # | Scenario | Steps | Expected |
|---|----------|-------|----------|
| D1 | Cached + best-deal ready | Search a query known cached (run once via `/search` first) | Inline results in chat; winner badged #1 |
| D2 | Fresh query | Search a brand-new query | Redirect to `/search?...` and widget minimizes (minimize animation only on chat-driven redirects) |
| D3 | Budget in query | "laptop under 30000" | `maxPrice: 30000` in SEARCH_PRODUCTS params / search URL |
| D4 | Multiple model suggestions | Broad query after wizard | 2–3 SEARCH_PRODUCTS actions, best-fit first, each with an exact model-name query |
| D5 | Search quota (guest) | Exhaust guest search quota | `DAILY_SEARCH_LIMIT_REACHED` error event → client renders sign-in prompt + NAVIGATE `/sign-in` |

## E. Actions (each `type` renders and executes)

| # | Action | Trigger idea | Expected client behavior |
|---|--------|--------------|--------------------------|
| E1 | `COMPARE` | "compare iPhone 16 vs Samsung S25" | Embedded ComparePage opens with both sides; calls `POST /api/internal/chat/compare` |
| E2 | `REVIEWS` | "show me reviews for AirPods" | Reviews page opens pre-searched; empty query → popular feed |
| E3 | `NAVIGATE` componentized | "show me coupons" / "hot deals" / "rafeeqy picks" | `/coupons`, `/hot-deals`, `/picks` open as full-view windows, chat stays open |
| E4 | `NAVIGATE` normal | "show pricing" | `/pricing` navigates normally |
| E5 | `SHOW_PANEL` | "browse products to buy" | browse-to-buy panel opens |
| E6 | `SHOW_BOOKINGS` | "my try bookings" (signed in) | bookings view kind=try |
| E7 | `VIEW_PLAN` | "show my plans" | Plans page; `createGift:true` opens gift-registry dialog |
| E8 | `VIEW_PRICE_HISTORY` | From a tracked product context | Price-history chart |
| E9 | `BROWSE_RENTALS` | "rent a camera" (respect rentalMode config) | Rental browse — or COMING_SOON/DISABLED behavior per config |
| E10 | `ADD_TO_PLAN` | In plan context "add a mouse to my plan" | Item added to plan |

## F. Plan mode (server-side state machine)

| # | Scenario | Steps | Expected |
|---|----------|-------|----------|
| F1 | Enter plan mode | "I want to set up a gaming room" | `mode: plan` (event + done); no ENTER_PLAN_MODE action |
| F2 | Templates | No topic yet | `SHOW_PLAN_TEMPLATES` action → template picker |
| F3 | Budget step | Topic known | `budget` single-select suggestions (EGP ranges) |
| F4 | Item discovery | Budget confirmed | `terminal: true` items question |
| F5 | Deterministic CREATE_PLAN | Select items, submit | Client sends `[QUESTIONS_ANSWERED]\nitems: ...`; server synthesizes ONE `CREATE_PLAN` (title/budget/itemList), mode back to general; plan renders inline (PlanDetailChatPanel) + link-product CTA |
| F6 | Exit plan mode | Mid-plan say "cancel" / "خلاص" | Back to general mode, no EXIT action |
| F7 | Plan state echo | Inspect `state` events during plan | `planTopic`/`planBudgetEgp` populated in plan mode, null outside |
| F8 | Stale state (10 min) | Echo a `state` with `stateAt` >10 min old (curl) | Plan progress discarded, falls back to general |
| F9 | Plan item enrich | After creation flow | `POST /api/internal/chat/plan-items/enrich` returns enriched titles/prices |

## G. Language & RTL

| # | Scenario | Steps | Expected |
|---|----------|-------|----------|
| G1 | Arabic session | Send "عايز لابتوب للألعاب" | Reply in Egyptian colloquial Arabic; chips/labels Arabic; `option.value`/`question.key`/action `type` stay English; containers `dir="rtl"` |
| G2 | Language stickiness | In an AR session answer with digits only ("30000") | Stays Arabic (falls back to `state.language`) |
| G3 | Mid-session switch | Switch EN→AR mid-session | Language follows the user's script; config hints refetched for `ar` |
| G4 | AR config | Compare `GET /chat/config?language=ar` with rendered hints | Arabic values from config |

## H. Stateless protocol & sessions

| # | Scenario | Steps | Expected |
|---|----------|-------|----------|
| H1 | History echo | Inspect request payloads on turn 2+ | Last ≤3 turns, assistant entries carry `suggestionKeys` + `actions`; `state` echoed verbatim |
| H2 | Session history | Signed in, create several sessions | Sessions summary list; 10-cap soft delete (11th pushes oldest out) |
| H3 | Resume session | Reopen an old session | History replays; next turn works with restored state |
| H4 | New session | "New chat" button | Fresh sessionId, clean state; debounced save of previous session flushed |
| H5 | Guest sessions | As guest | No server session persistence expected; local behavior sane |

## I. Limits & error handling

| # | Scenario | Steps | Expected |
|---|----------|-------|----------|
| I1 | Guest chat limit | As guest send 4+ messages | Limit error → sign-in prompt + NAVIGATE `/sign-in` (guest gets 3) |
| I2 | User daily chat limit | Simulate via DB/usage or curl error injection | `DAILY_CHAT_LIMIT_REACHED` rendered as friendly limit message (no raw code) |
| I3 | Unknown error code | curl-level: send error data unrecognized (or force 500) | Generic "something went wrong"; UI recovers, input re-enabled |
| I4 | Mid-stream disconnect | Kill network mid-stream (devtools offline) | No hung spinner; error state; retry possible |
| I5 | `replace` event | Trigger guardrail correction (if reproducible) | Streamed text replaced wholesale, no duplication |

## J. Feedback

| # | Scenario | Steps | Expected |
|---|----------|-------|----------|
| J1 | Thumbs up/down | Rate an assistant reply | `POST /api/internal/chat/feedback` → 204; `rating` set on newest matching `app.audit_chat_log` row; UI reflects selection |

## K. UI/UX quality (both surfaces, EN + AR)

| # | Scenario | Expected |
|---|----------|----------|
| K1 | Streaming | Tokens type live; final text matches `done.message`; no internal `[SIGNAL=…]` marker is visible at any chunk boundary |
| K2 | Scroll | Opens scrolled to newest; tall last message pins its top |
| K3 | Minimize animation | Only on chat-driven redirects |
| K4 | Responsive | Mobile viewport (375px): widget + `/rafeeqy` usable, no overflow |
| K5 | Dark mode | Both surfaces legible |
| K6 | Empty/edge inputs | Empty send blocked; very long message truncation server-side (~4000 chars) doesn't break UI; emoji-only message |
| K7 | Double-send guard | Rapid double-click send → one request |

## L. Static audits (code, not browser)

1. **No hardcoded values in UI** — sweep `apps/storefront/src/chat/*` for: user-visible strings that duplicate config (starter/clarification hints, quick-action labels/urls, wizard chips), hardcoded prices/limits/currency amounts, hardcoded guest message-limit counts, hardcoded FAQ text. The `FALLBACK` in `useChatConfig.ts` is an accepted degraded-mode safety net; everything else should come from `GET /api/internal/chat/config`, the SSE payloads, or i18n resources.
2. **Config-vs-AI boundary review** — for each thing editable at `/chat-config` (starter hints, clarification hints, quick actions, wizard questions/options per variant), assess: should it remain static config, or should it be AI-generated per context (e.g. clarification hints that reflect the actual query, starter hints personalized by history)? And the inverse: is anything currently AI-generated that should be pinned config for determinism (e.g. budget ranges, intent options)? Deliver a recommendation table.
3. **Protocol conformance** — client sends `suggestionKeys` + `actions` in assistant history entries; echoes `state` verbatim; treats `done` as authoritative.

---

## Reporting format (per scenario)

```
ID: C5
Status: PASS | FAIL | PARTIAL | BLOCKED
Observed: ...
Expected: ...
Evidence: network payload / console error / screenshot ref
Severity (if fail): P0 crash/data-loss | P1 broken flow | P2 wrong-but-recoverable | P3 polish
Suspected cause + file pointer (best effort)
```
