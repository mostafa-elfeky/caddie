# Rafeeqy Mobile — Integration Test Plan

[Scenario inventory](../scenario-inventory.md) · [Strategy](../strategy.md) ·
[Coverage traceability](../coverage-traceability.md) ·
[Detailed remaining QA cases](scenarios/remaining-cases.md) ·
[EN/AR route cases](scenarios/en-ar-route-cases.md) · [Issues](../issues.md)

Canonical scenario IDs use the `MOBILE-` prefix: table row `B2` is `MOBILE-B2`.

Authoritative plan for `apps/mobile`. It verifies mobile-specific navigation, secure session handling,
Chat/Search rendering, plan interaction, push/deep links, localization, and device behavior without
duplicating backend contracts already protected by Java/Python integration tests.

## Environment

- Flutter SDK compatible with `apps/mobile/pubspec.yaml` and an Android emulator or iOS simulator.
- Deterministic widget tests must mock repositories/network boundaries.
- Live integration tests require the backend on `:8080`; the plan-detail flow also needs the scraper
  stack and a JWT supplied through `--dart-define=TEST_JWT=...`.
- Test both English/LTR and Arabic/RTL. Use a small phone viewport and at least one modern device size.
- Never commit a JWT, OTP, Firebase secret, or device token.

Statuses:

- `AUTOMATED` — deterministic default-suite evidence exists.
- `LIVE AUTOMATED` — executable automation exists but requires external local services/device state.
- `PLANNED` — valuable default-suite automation is missing.
- `MANUAL` — device/platform behavior is deliberately checked in the small release gate.

## A. Startup, authentication, and routing

| ID | Status | Scenario | Steps | Expected |
|---|---|---|---|---|
| A1 | PLANNED | Cold-start session restore | Start with no secure token, then with valid/expired tokens | Guest reaches public home; valid session restores once; expired session returns to sign-in without a loop |
| A2 | PLANNED | Protected deep link | Open `/plans/{id}`, `/favorites`, or `/notifications` while signed out, then sign in | Sign-in is required and the intended destination resumes once |
| A3 | PLANNED | Profile completion guard | Sign in with an incomplete profile, complete it, restart | Completion screen appears only when required and saved profile survives restart |
| A4 | PLANNED | API 401 recovery | Make an authenticated repository call return 401 | Secure token is cleared, concurrent failures do not create repeated dialogs/navigation, sign-in is reachable |

## B. Chat and Search parity

| ID | Status | Scenario | Steps | Expected |
|---|---|---|---|---|
| B1 | AUTOMATED | Radial quick-action gesture contract | Open, slide, return to center, release, and reopen the radial menu | Geometry, highlight, dismiss arming, and pointer ownership remain stable; `radial_menu_test.dart` |
| B2 | PLANNED | Controlled Chat stream | Mock a greeting, clarification, token sequence, action, state, and done event | No duplicated text; state/actions persist; internal `[SIGNAL=…]` markers never render |
| B3 | PLANNED | Chat quota/error policy | Inject guest/authenticated canonical quota codes, unknown error, and disconnect | Friendly localized recovery appears; guest gets sign-in action; composer never remains stuck |
| B4 | PLANNED | Search stream and product navigation | Mock provider batches, partial failure, best deal, and completion | Results update incrementally, best deal is stable, incomplete provider is disclosed, product detail opens once |
| B5 | MANUAL | Real Arabic Chat/Search | Run one Chat-assisted Arabic search on device | Egyptian Arabic/RTL is correct, keyboard/composer remain usable, and live integration completes |

## C. Plans and collaboration

| ID | Status | Scenario | Steps | Expected |
|---|---|---|---|---|
| C1 | LIVE AUTOMATED | Plan-detail parity flow | Add item, await search, compare stores, track another offer, add/pin/delete notes, change alert, purchase/unpurchase, skip/resume | Complete flow succeeds against local backend; `integration_test/plan_detail_flow_test.dart` |
| C2 | PLANNED | Plan list/create offline contract | Mock empty/list/error states, create plan, retry after failure | Empty/loading/error states recover; one tap creates exactly one plan |
| C3 | PLANNED | Invite deep link | Open valid, expired, unknown, and already-used invite links | Correct plan/member state or localized error; no unauthorized plan data leaks |
| C4 | PLANNED | Concurrent plan refresh | Update plan remotely while detail is open, then refresh | Item/member/note state reconciles without duplicate or lost local actions |

## D. Favorites, notifications, and push

| ID | Status | Scenario | Steps | Expected |
|---|---|---|---|---|
| D1 | PLANNED | Favorite lifecycle | Favorite from product detail, open favorites, remove, restart | Optimistic UI rolls back on failure and persisted state is user-scoped |
| D2 | PLANNED | Notification read lifecycle | Load, mark one/all read, paginate, retry error | Badge and list counts agree; another user's rows never appear |
| D3 | MANUAL | Push foreground/background/terminated | Deliver a price-drop push in all three app states and tap it | One notification is shown and the correct product/plan deep link opens after auth restore |
| D4 | MANUAL | Permission denial/re-enable | Deny push, continue using app, then enable in system settings | No crash or repeated nagging; subscription recovers after permission is granted |

## E. Localization, accessibility, and resilience

| ID | Status | Scenario | Steps | Expected |
|---|---|---|---|---|
| E1 | PLANNED | EN/AR widget matrix | Pump core screens under English and Arabic locales | No missing localization keys; direction, numbers, price/currency, and back affordances are correct |
| E2 | MANUAL | Small screen and text scaling | Use a small phone with 1.3–1.5× text | Primary actions remain reachable; no clipped composer/cards or horizontal overflow |
| E3 | MANUAL | Offline/slow recovery | Launch offline, reconnect, and retry representative reads/mutations | Clear retry state; no destructive mutation is duplicated after reconnect |
| E4 | MANUAL | Lifecycle interruption | Background during stream/upload/navigation, then resume | No set-state-after-dispose crash, duplicate request, or lost destination |

## Missing deterministic flows to add next

Keep the next additions small and repository-driven:

1. `MOBILE-AUTH-01`: secure-session restore + 401/router guard test.
2. `MOBILE-CHAT-01`: controlled SSE parser/presenter widget test including partial internal markers.
3. `MOBILE-SEARCH-01`: controlled provider-batch → best-deal → completion navigation test.

Do not reproduce Java CRUD matrices in Flutter. Mobile tests should prove client state, rendering,
navigation, lifecycle safety, and retry behavior.

## Commands

```bash
cd apps/mobile
flutter analyze
flutter test test

# Opt-in live/device flow
flutter test integration_test/plan_detail_flow_test.dart \
  -d <simulator-udid> \
  --dart-define=TEST_JWT=<jwt> \
  --dart-define=API_BASE_URL=http://localhost:8080
```

## Small mobile release gate

1. Cold-start signed out, sign in, background/resume, then sign out.
2. Run one English and one Arabic Chat-assisted search.
3. Favorite one result and open it from favorites after restart.
4. Create/open a plan and complete the item/search/track/status path.
5. Deliver and tap one real price-drop push.
6. Check the chat head/radial menu and primary screens on a small viewport with larger text.
