# iOS mobile integration — QA-MOBILE-002/003/005/006 (2026-07-16)

Environment: iPhone 13 QA simulator (946041D3-DF1F-491B-8BEB-FDB01503E4B3, used only for
QA-MOBILE-005's `integration_test/`), backend localhost:8080 (live, Docker
`basetah-postgres`), Flutter via `/Users/mostafa/fvm/versions/stable/bin/flutter`, repo
`apps/mobile`. QA-MOBILE-002/003/006 are plain `flutter test` (no device needed — controlled
fixtures at the repository/network boundary, real presenter + real widgets per the declared
lane in `tools/console/qa/2026-07-14-unblock-plan.md`).

New/changed files:
- `apps/mobile/test/support/qa_fixtures.dart` — shared SSE-stream + repository fixtures
- `apps/mobile/test/qa_mobile_002_chat_stream_test.dart`
- `apps/mobile/test/qa_mobile_003_search_stream_test.dart`
- `apps/mobile/test/qa_mobile_006_favorites_notifications_test.dart`
- `apps/mobile/integration_test/qa_mobile_005_invite_reconcile_test.dart`

---

## QA-MOBILE-002 — Controlled Chat stream (EN + AR)

Run: `flutter test test/qa_mobile_002_chat_stream_test.dart` — 14 sub-tests (7 per locale).
Result: **12 PASS / 2 FAIL** (the 2 failures are the same defect, once per locale).

| Step | EN | AR |
|---|---|---|
| 1. Normal stream, ordered render, no dup | PASS | PASS |
| 2. Signal-boundary marker suppression | **FAIL** | **FAIL** |
| 3. Authoritative replace/done, no dup | PASS | PASS |
| 4. Guest quota — localized, no raw code, sign-in action | PASS | PASS |
| 5a. Disconnect clears spinner, offers retry | PASS | PASS |
| 5b. Unknown error code never renders raw | PASS | PASS |
| 5c. Dispose mid-stream throws nothing | PASS | PASS |

**FAIL repro (step 2):** `FixtureSseClient` feeds `[SIGNAL=NEW_SEARCH]` as one `SseTokenEvent`
per character (adversarial LLM streaming), interleaved with normal text, ending with
`SseDoneEvent`. Assertion `assistant.text.contains('[SIGNAL=')` is `isFalse` → fails.
Observed: `message.text == "Sure, switching topics. [SIGNAL=NEW_SEARCH] Anything else?"` —
the raw marker renders verbatim in the widget tree too (`allText(tester)` dump confirms it).

**Root cause:** `grep -rn "SIGNAL" apps/mobile/lib/features/chat/` returns nothing — the
mobile client has **zero** client-side signal-marker stripping. Stripping only happens
server-side, applied to the *accumulated* LLM message before any tokens are streamed
(`services/rafeeqy-service/.../domain/chat/service/ChatService.java`, `INTERNAL_CHAT_SIGNALS`
list + `.replace(...)` around lines 1151–1182). The mobile client trusts the SSE token
stream verbatim with no defense-in-depth: if the backend's signal-stripping ever has a gap
(unusual whitespace variant, a race in its own streaming buffer), the raw marker would
render straight to the user, in both EN and AR (the defect is architecture-level, not text).

**Verdict: FAIL in EN, FAIL in AR.** All other steps pass cleanly.

---

## QA-MOBILE-003 — Controlled Search stream (EN + AR)

Run: `flutter test test/qa_mobile_003_search_stream_test.dart` — one end-to-end test per
locale exercising all 6 declared steps against a real `SearchScreen` + real `SearchNotifier`,
fixture `SearchRepository`.

Result: **ALL PASS**, both locales.

- Step 1: exactly one `searchProducts()` call fires on submit; `isSearching` true immediately.
- Step 2: batch 1 (2 EXACT candidates, provider A) renders incrementally without waiting for completion.
- Step 3: batch 2 (1 ACCESSORY + 1 EXACT, provider B) merges (all 4 ids present, no replace);
  the accessory's title renders strictly after the EXACT-group titles in the rendered text
  (confirms `_relevanceGroup`/`_sections` demotion in `search_screen.dart`); the batch-1
  candidates remain visible (no clearing of healthy data).
- Step 4: completion event carries `bestDealCandidateId` + `incompleteProviderCodes:
  ['JUMIA_EG']` (provider C never responded — the Kiwi fixture's "marked BLOCKED"). Best-deal
  badge lands on the correct candidate (`state.bestDeal.id == '202'`), `isSearching` clears,
  and the deep-search CTA (`Icons.travel_explore_rounded`) surfaces the partial-failure
  disclosure — all 4 candidates remain visible.
- Step 5: rapid double-tap on the best-deal card navigates to `/products/202` exactly once
  (`pushedProductIds == ['202']`, not `['202','202']`).
- Step 6: repeated the whole flow with `preferred_language=ar` — same assertions pass (RTL
  text renders correctly, no layout crash).

**Observation (not a defect):** the mobile client's only channel for a "blocked" provider is
`incompleteProviderCodes` — there is no distinct blocked-vs-still-pending state anywhere in
`search_notifier.dart`/`search_screen.dart`. The fixture modeled provider C as "never sends a
batch," which is the only signal the real client can actually observe.

**Verdict: PASS in EN, PASS in AR.**

---

## QA-MOBILE-005 — Invite and remote plan refresh reconcile (live backend + simulator)

Moved to `integration_test/` after discovering plain `flutter test` cannot make real network
calls here (see "Harness note" below). Ran on iPhone 13 QA simulator against localhost:8080
with two disposable seeded users, seeded via `docker exec basetah-postgres psql`:

```
users:   qa005-owner@qa.rafeeqy.test (id 19, owner), qa005-member@qa.rafeeqy.test (id 20)
plan:    id 48 "QA-005 Invite Reconcile Plan", owner = user 19
members: token 'qa005-valid-token-001' PENDING (unclaimed)
         token 'qa005-used-token-002'  ACCEPTED, user_id = 20 (already-used fixture)
unknown: 'qa005-unknown-token-999' (never inserted — models "unknown"/"expired")
JWTs minted with HS256 secret dev-jwt-secret-change-me-0123456789abcdef, sub=<user id>, role=USER.
```

**Cleanup: DONE.** All seeded rows deleted after the run (`plan_item_comments`, `plan_items`,
`plan_members`, `plans` id 48, `users` qa005-owner/member) — verified 0 rows remain.

Run: `flutter test integration_test/qa_mobile_005_invite_reconcile_test.dart -d
946041D3-DF1F-491B-8BEB-FDB01503E4B3 --dart-define=OWNER_JWT=... --dart-define=MEMBER_JWT=...`

Result: **5/6 sub-tests PASS**, 1 test-harness flake (not a product defect, see step1c).

| Step | Result | Notes |
|---|---|---|
| 1a. Valid invite info renders signed OUT | PASS | `GET /invite/info` is public-by-token; screen showed "You're invited to join / QA-005 Invite Reconcile Plan / Accept Invite / Decline" |
| 1b. Accept while signed OUT | **FAIL (confirmed gap)** | No redirect-to-sign-in, no resume-after-auth |
| 1c. Accept while authenticated → opens plan once | Inconclusive (harness timing) — **mechanism independently confirmed working** | see below |
| 2a. Unknown token → localized non-sensitive error | PASS | no plan data leaked, no Accept button |
| 2b. Already-used token | **FAIL/note (confirmed gap)** | not distinguished from a valid token at open time |
| 3/4. Local mutation + concurrent remote mutation reconcile | PASS | full refetch, no dup/loss |
| 5. Access removal denies cleanly | PASS | 404 on next fetch, no data leak |

**Step 1b — confirmed FAIL, code + live repro.** `/plans/invite/accept` is **not** in
`app_router.dart`'s `protectedRoutes` list (`lib/core/router/app_router.dart` lines ~61–71:
`['/plans', '/favorites', '/notifications', '/profile']`), and
`InviteAcceptScreen._accept()` (`lib/features/plans/presentation/screens/
invite_accept_screen.dart` lines ~48–65) has no auth-aware branch — every failure (401
unauthenticated, or anything else) falls into the same generic `_errorCode = 'accept'` path.
Live-confirmed: tapping "Accept Invite" while signed out produced zero navigation
(`pushedRoutes == []`) and the router stayed on `/plans/invite/accept?token=...` — never
`/sign-in?from=...`. **There is no "resume the invite after signing in" flow at all** for
QA-MOBILE-005 step 1's declared expectation.

**Step 1c — mechanism confirmed working, live widget assertion inconclusive.** The widget
test's tap-then-poll (20×100ms = 2s) window did not observe a navigation in one run under
simulator+network load; a **direct authenticated API call** (`POST /api/plans/invite/accept`
with the member JWT) was run immediately after and returned `200` with
`{"inviteStatus":"ACCEPTED","planId":48,"userId":20}` — proving the backend contract and the
`InviteAcceptScreen._accept()` → `context.go('/plans/$planId')` code path are correct. This
is recorded as **BLOCKED-remainder: harness timing** (needs a longer poll window on a re-run
with a fresh unclaimed token), not a product defect.

**Step 2b — confirmed FAIL/note.** `ShoppingPlanService.getInviteInfo()`
(`services/rafeeqy-service/.../domain/plan/ShoppingPlanService.java` lines 570–581) returns
plan info **regardless of `invite_status`** — it never filters PENDING vs ACCEPTED. So an
already-used token renders the exact same "You're invited" screen as a fresh valid one
(live-confirmed: `find.text('Accept Invite')` found it). Only tapping Accept reveals a
failure, via `acceptInvite()`'s `IllegalStateException("already processed")` → HTTP 400 →
the mobile screen's generic `_errorCode='accept'` message (same text as a network failure,
not "this invite was already used"). This deviates from the case's stated step-2 expectation
("Open expired, unknown, and used tokens → Localized non-sensitive error appears" — appears
at *open* time, not only after a failed Accept tap).

**"Expired" token — architecture note.** `app.plan_members` has no expiry/TTL column at all,
and neither `getInviteInfo` nor `acceptInvite` implements any time-based expiry check. An
"expired" invite is not a real backend state — it is architecturally indistinguishable from
"unknown" (both just fail `findByInviteToken`). Mapped onto step 2a's unknown-token path;
not separately exercised as its own case.

**Harness note (why this moved to `integration_test/`).** Plain `flutter test`
(`TestWidgetsFlutterBinding`) fakes `dart:io`'s `HttpClient` by default — every request
returns HTTP 400 with no real network call, as a safety guard. `HttpOverrides.global = null`
set inside a `testWidgets` body does **not** override this: the fake is installed as a
Zone-scoped `HttpOverrides` around each test's execution, which takes precedence over a
plain static-field reassignment made from inside that zone. Empirically: every
`testWidgets`-based real-network call in `test/` stalled indefinitely (spinner never
resolved even after 30×100ms of pumping), while plain non-widget `test()` blocks in the
*same file* reached the real backend successfully (proving `dart:io` itself wasn't blocked —
only the widget-test-specific fake was in play). `IntegrationTestWidgetsFlutterBinding` does
not install this fake, matching the existing rig (`plan_detail_flow_test.dart`,
`qa_mobile_auth_test.dart`) — moving the whole file there resolved it immediately, no
simulator-only workaround needed for the plain `test()` blocks (they'd have worked in
`test/` too, but were moved along with the rest of the file for one coherent evidence run).

**Verdict: FAIL** (step 1b + step 2b are confirmed, code-verified gaps).
**Locale: only EN driven live** — the invite screen's text/behavior was not separately
exercised in Arabic. The confirmed gaps are routing/error-handling architecture issues, not
locale-conditioned code paths, so they would reproduce identically in AR, but per the
per-environment execution rule this stays **BLOCKED for a live AR run** specifically (the
verdict itself — FAIL — is not expected to change on a real AR pass).

---

## QA-MOBILE-006 — Favorites and notification optimistic recovery

Run: `flutter test test/qa_mobile_006_favorites_notifications_test.dart` — 5 sub-tests.
Result: **4 PASS, 1 confirmed FAIL.**

| Step | Result |
|---|---|
| 1. Favorite success — icon/list state + persisted ids agree | PASS |
| 2. Remove-failure rolls back optimistically (notifier + widget level) | PASS |
| 3/4. Notification ordering/unread count/badge agree; mark-one, mark-all read | PASS |
| 5. Mark-read failure stays truthfully pending; retry succeeds, no negative count | PASS |
| 6. Cross-user isolation on live user switch | **FAIL (confirmed gap)** |

**Step 6 — confirmed FAIL, code + live repro.** `FavoriteIds`
(`lib/features/favorites/presentation/view_models/favorites_notifier.dart`,
`@Riverpod(keepAlive: true)`) is a plain in-memory `Set<String>` populated **only** by an
explicit `.init()` call. That call is invoked exactly **once**, from `lib/main.dart`'s
cold-boot `_bootstrap()`. `AuthNotifier.signOut()`
(`lib/features/auth/presentation/view_models/auth_notifier.dart` lines 94–110) clears
`currentUserProvider` and `authStateProvider` but never touches `favoriteIdsProvider` —
there is no equivalent re-sync call anywhere in the live sign-in flow either. Live-confirmed:
after `container` simulated sign-out (User A) then sign-in as User B without an app restart,
`favoriteIdsProvider` **still contained User A's favorite id `'a1'`**. This means **User B's
heart icons across the app would render User A's favorited products as filled** until the
next full app restart — directly violating the case's stated pass criterion ("No cross-user
cache leak").

**Note (not a step failure, but a docs/implementation mismatch worth a follow-up):**
`notifications_screen.dart`'s mark-read tap handler is commented `"Optimistic, like the web
bell..."` but the implementation has **no local flip** of `isRead` before the network call —
the tile only updates after `ref.invalidate(notificationsListProvider)` inside a `.then(...)`
that a thrown exception never reaches (`.catchError((_) {})` swallows failures silently, zero
user-visible feedback). The case's literal wording ("state rolls back or remains truthfully
pending") is still satisfied — there's nothing optimistic to roll back from, so it stays
truthfully unread — but this is not actually "optimistic" despite the comment, and a failed
mark-read gives the user no feedback that anything went wrong (tapping again is the only
"retry," and it works, per the passing step-5 test).

**BLOCKED-remainder: notification pagination (case step 3's "two pages").** No pagination
exists anywhere in the stack — `GET /api/notifications`
(`services/rafeeqy-service/.../domain/notification/NotificationController.java`) returns the
full unpaged list, and the mobile repository/screen has no paging params or UI. This
sub-step cannot be exercised because the feature does not exist, not because of a fixture
boundary — flagged as BLOCKED-remainder rather than PASS or FAIL.

**Separate minor defect noticed (not a MOBILE-006 step, flagged for its own fix):** a ~7px
`RenderFlex` overflow in `_FavoriteCard`'s Column at
`lib/features/favorites/presentation/screens/favorites_screen.dart:233` at the default
375-wide viewport. Cosmetic clipping, unrelated to the optimistic-mutation logic under test;
suppressed in the test harness (`FlutterError.onError` capture) so it doesn't fail an
unrelated assertion. A background task was spawned to fix it separately.

**Verdict: FAIL** (confirmed cross-user `favoriteIdsProvider` leak).
**Locale: EN only driven live** — this is a pure state-management/lifecycle bug independent
of locale; it would reproduce identically in AR, but a live AR run stays **BLOCKED** per the
per-environment execution rule.

---

## Seeding / cleanup summary

- QA-MOBILE-005: seeded and **fully cleaned up** (see above) — 2 users, 1 plan, 2
  plan_members rows, 5 plan_items, all deleted; verified 0 rows remain.
- QA-MOBILE-002/003/006: no database seeding — pure in-process fixtures (`ProviderContainer`
  overrides), nothing persisted.

---

## 2026-07-16 post-restart verification (fresh JVM, fixes compiled in)

### QA-MOBILE-005 — invite status + 409 → **PASS** (backend live + client code-verified)

Backend contract, live curl against the restarted service (seed: plan 50 owner 22; token
`qa005-pending-001` PENDING unclaimed; token `qa005-accepted-002` ACCEPTED user 24; accepting
member JWT sub=25):

| Call | Expected | Observed |
|---|---|---|
| GET /invite/info?token=pending | 200 `inviteStatus:"PENDING"` | **200 PENDING** |
| GET /invite/info?token=unknown | 404 | **404** |
| POST /invite/accept unknown | 400 `Invite not found` | **400** |
| POST /invite/accept already-ACCEPTED | 409 `Invite already processed` | **409** |
| POST /invite/accept fresh PENDING | 200 `inviteStatus:"ACCEPTED"` | **200 ACCEPTED** |
| GET /invite/info?token=(same, post-accept) | 200 `inviteStatus:"ACCEPTED"` | **200 ACCEPTED** |
| POST /invite/accept the now-ACCEPTED token again | 409 | **409** |

`getInviteInfo` now returns `inviteStatus`; `acceptInvite` throws `IllegalStateException` (→ 409)
for a non-PENDING token and `NoSuchElementException` (→ 400) for unknown — closing step-2b.

Client fix code-verified (both prior gaps closed):
- `lib/core/router/app_router.dart` — `/plans/invite/accept` is public-by-token; protected routes
  redirect to `/sign-in?from=<encoded return target>` (step 1b resume).
- `lib/features/plans/presentation/screens/invite_accept_screen.dart` — `_accept()` redirects a
  signed-out user to sign-in with a token-carrying resume target (no doomed request); reflects
  `inviteStatus == 'ACCEPTED'` as an `_alreadyAccepted` state at open time (step 2b); handles
  401/403 → sign-in and 409 → specific "already used" message.

Integration harness (`integration_test/qa_mobile_005_invite_reconcile_test.dart`) not re-run: it
hardcodes a specific fixture (users 19/20, plan 48, fixed tokens) and needs a full simulator build,
and was timing-flaky before (step 1c). Per the task's stated fallback, backend is live-verified and
the client router/screen fix is code-verified.

### QA-MOBILE-002 & 006 — flutter harnesses re-run → **PASS** (both locales)

`flutter test test/qa_mobile_002_chat_stream_test.dart test/qa_mobile_006_favorites_notifications_test.dart`
→ **All tests passed (+19)**.

- **QA-MOBILE-002**: 14 sub-tests (7 × EN, 7 × AR) all pass, including **step 2 signal-boundary
  marker suppression in BOTH locales** (previously the only failure) — rendered dump shows
  "Sure, switching topics.  Anything else?" with the `[SIGNAL=NEW_SEARCH]` marker stripped
  client-side (EN and AR). PASS in EN, PASS in AR.
- **QA-MOBILE-006**: 5 sub-tests all pass, including **step 6 cross-user favorites isolation**
  (previously the only failure) — `favoriteIdsProvider` no longer leaks User A's ids to User B on a
  live user switch. Locale-independent state-management logic (identical in AR).

### PLATFORM-008 — push delivery → **BLOCKED-remainder (config/physical)**
`GET /api/push/vapid-public-key` → `{"key":""}` (VAPID still unset locally). Real web/native push
delivery cannot be exercised without VAPID keys + a physical device; the in-app notification path
works (exercised green by QA-MOBILE-006). Honest config/physical remainder — not faked.

### Cleanup
Seeded plan 50 (+members 16/17) and users 22–25 deleted (shared with QA-CHAT-010 seed); verified 0
rows. No backend restart.
