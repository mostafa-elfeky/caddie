# iOS live execution — Lane-C blocked mobile cases (QA-MOBILE-007 / 023 / 024)

- **Date:** 2026-07-16
- **Device:** iPhone 13 QA simulator (UDID `946041D3-DF1F-491B-8BEB-FDB01503E4B3`), iOS 26.5
- **Build:** `flutter build ios --debug --simulator` from the working tree at run start; installed via `simctl install`, driven with `simctl launch` + CGEvent synthesizer (Swift `synth`) over the Simulator window; ground-truth screenshots via `simctl io screenshot`.
- **Backend:** local `rafeeqy-service` on :8080; disposable signed-in session = persisted Keychain user **"Test User" (+201000000777, app.users id 6)**. A fresh disposable QA user (app.users **id 21**, `+201099990241`) was also minted + JWT verified via `/api/auth/me`, but the installed non-rig build restored its own persisted session, so testing ran as id 6.
- **Approved bypass:** simulator + `simctl push` in place of a physical device; genuinely physical-only sub-steps documented as **manual-remainder**, not faked.
- **Evidence dir:** `/private/tmp/claude-502/-Users-mostafa-IdeaProjects-trynbuy/27e5eff7-969d-434d-840e-9cdf431d7808/scratchpad/mobile-live-evidence/`

---

## QA-MOBILE-007 — Push deep link works in all application states

**Root finding (blocker):** `firebase_messaging` never obtains an APNS token on the iOS simulator.
App log (process Runner):
`flutter: [FCM] Token unavailable: [firebase_messaging/apns-token-not-set] APNS token has not been set yet.`
Firebase's remote-notification proxy/swizzling is enabled, but without an APNS token the plugin cannot map incoming APNs pushes to Flutter `RemoteMessage` events. Therefore `onMessage` (foreground), `onMessageOpenedApp` (background tap) and `getInitialMessage` (terminated) never fire, and the deep-link handler (`push_notification_service.dart` `_handleDeepLink` → `router.push(message.data['path'])`) is never reached — in **any** lifecycle state. iOS still delivers and displays the raw push.

| Step | Action (payloads: `push-notifications.apns` → `/notifications`, `push-product.apns` → `/products/32`) | Expected | Observed on simulator | Evidence |
|---|---|---|---|---|
| 1 | `simctl push` while **foregrounded** (Profile) | Foreground handler opens destination (SnackBar w/ View → route) | Push delivered (`UIWillPresentNotificationAction` reached Runner) but **no SnackBar, no route** — `onMessage` did not fire | `07-fg-push.png` |
| 2 | `simctl push` while **backgrounded**, tap banner | Resume + open destination once | OS banner displayed + tappable; tap **resumed app to prior screen (Home), did NOT route to `/notifications`** | `11-bg-push-banner.png`, `13-bg-tap2.png` |
| 3 | `simctl push` while **terminated**, tap notification | Restore auth then open destination, no stale protected content | Cold-launched, **restored authenticated session, landed on Home (not `/products/32`)**, no crash, no stale protected flash | `14-terminated-tap.png` |
| 4 | Deny permission + relaunch | Usable, no nag/crash | Permission request is wrapped in try/catch and called once per authenticated init (no nag loop by design); app already runs cleanly with token unavailable. `simctl privacy … notifications` is unsupported (`Operation not permitted`), so a full OS-settings toggle cycle was not completed | — |
| 5 | Re-enable permission, reopen; later push works | Subscription recovers, push works | "Later push works" = deep-link routing = same APNS-token blocker | — |

**Verdict — EN: MANUAL-REMAINDER (physical-only).** Simulator confirms push **delivery + display + no-crash + auth-restore + no-stale-content** in all three states, but the pass criteria ("every lifecycle state opens the intended authorized destination once") **cannot be verified on the simulator** — it requires a real APNs token (physical device / real FCM).
**Verdict — AR: MANUAL-REMAINDER (physical-only).** The push path is native and locale-independent; the only localized element (the foreground SnackBar "View" label) never renders on the sim because `onMessage` doesn't fire. No separate AR behavior to observe on-device-sim.

---

## QA-MOBILE-023 — Global chat head: tap panel, long-press radial, edge snap

Radial ids/labels confirmed in `radial_menu.dart`: `full_chat, reviews, hot_deals, compare, search`.

### EN — PASS (Steps 1–3 fully; Step 4 partial, see notes)
| Step | Observed | Evidence |
|---|---|---|
| 1 tap head | Nav-slot head tap opened the compact **ChatPanelSheet** ("Rafeeqy AI / Shopping assistant", expand+new-chat+close), **not** the `/chat` route; scrim/`×` dismiss it | `17-head-tap-panel.png`, `33-panel-dismiss.png` |
| 1 long-press ~600ms | Charge ring completes → **radial ring blooms up** from nav slot, 5 localized bubbles + `×` dismiss center | `19-radial-open.png`, `23b-ring-tapmode.png` |
| 2 fire 5 actions, both modes | **slide-release:** Search→`/search`, Reviews→`/shorts`. **lift-then-tap:** Hot Deals→`/hot-deals`, Compare→`/compare`, Chat(full_chat)→`/chat`. All routed correctly | `21-slide-search.png`, `22-slide-reviews.png`, `24-tap-hotdeals.png`, `27-tap-compare.png`, `28-tap-chat.png` |
| 3 drag → snap → persist | Floating head dragged bottom-right → **snapped to left (start) edge**; **persisted** across nav (still left on `/shorts`) | `35-drag-left.png`, `36-persist-shorts.png` |
| 4 hidden routes | Head **hidden on `/chat`** (verified live). `/sign-in` & `/profile/complete` not reachable live (authenticated session redirects away) — hidden by same `_sideOf` hidden-set; asserted in `qa_mobile_smoke_test.dart` | `28-tap-chat.png` |

Notes: `×` dismiss-center is present and rendered in every ring capture; a clean isolated `×`-tap-closes was not cleanly captured (long-press open is Simulator-focus-flaky), but the control is verified present and the scrim/`×` close path exercised.

### AR — PASS (localization + mirroring), with one observation
| Item | Observed | Evidence |
|---|---|---|
| RTL UI + nav mirror | Full Arabic UI; nav bar mirrored (الرئيسية/Home right-most, الملف الشخصي/Profile left-most; reverse of EN) | `38-ar-profile.png`, `48-ar-home-flight.png` |
| radial localized | Ring blooms with Arabic labels **دردشة/التقييمات/عروض ساخنة/مقارنة/بحث** + `×` center | `39-ar-radial.png` |
| head hidden `/chat` | Hidden on `/chat` in AR too | `46-ar-expand-chat.png` |
| boundary transition | Head flew floating(`/search`)→nav-center-slot(Home) | `43-ar-search-route.png` → `48-ar-home-flight.png` |
| **observation** | After the EN→AR switch, the **floating head kept its LTR pixel position (physical left)** on `/search` rather than re-mirroring to the RTL start-edge (physical right). Live drag position is retained across locale change. Nav bar + panel + fan mirror correctly; only the retained floating-head pixel spot did not flip. Needs a clean controlled snap-in-AR re-test to classify as intended-live-retention vs. minor RTL bug | `42/44-ar-floating-head.png` |

---

## QA-MOBILE-024 — Chat panel continuity & cross-route choreography

### Verified (EN + AR)
- **Panel opens as ~75% modal, not the route**, sharing the conversation (same greeting/chips). Expand/new-chat/close controls present. `17-…`, `45-ar-panel.png`.
- **Expand → `/chat` continuity:** panel expand button pushed the full-screen `/chat` route showing the **same session** (identical greeting + suggestion chips, no message loss). Full route is distinct from the modal panel. `46-ar-expand-chat.png`.
- **Head hidden on `/chat`**, reappears on leaving. `28-…`, `47-ar-leave-chat.png`.
- **nav↔floating boundary:** head occupies nav-center slot on shell routes (`/`,`/plans`,`/profile`) and floats elsewhere; transition across the boundary verified (floating `/search` → nav slot Home). `48-ar-home-flight.png`.
- **AR RTL variants** of panel + `/chat` route mirror correctly (header right, controls left, send arrow left). `45/46-ar-…`.

### Not fully exercised (state/animation-dependent)
- Minimize **snapshot shrinking into the head** on leaving `/chat` with an **active** session (no user messages were sent, so no active-session snapshot was triggered).
- Boundary-**flight tween** frames (endpoints verified; 320 ms animation not frame-captured).
- **Results-ready nudge pill** and Search **"Get Rafeeqy's pick"** assistant bubble → collapse to "•••" → re-expand on new id.
- **New-chat** starting a fresh session (control present, not exercised).

**Verdict — EN & AR: CORE PASS / choreography remainder not verified.** Panel↔page continuity, expand, head-hide, and the nav↔floating boundary all pass in both locales; the minimize-snapshot / flight-tween / results-nudge / Search-pick-bubble sub-steps were not exercised (require a live active session + completed search flow). Case cannot take a clean full PASS until those are driven.

---

## Environment changes & cleanup
- Built + installed the app once on the QA simulator (binary copied aside to scratchpad `Runner-qa.app`).
- Minted disposable QA user **app.users id 21** (`+201099990241`) — left in DB (disposable; delete if desired: `DELETE FROM app.users WHERE id=21;`).
- Notification permission for `com.rafeeqy.rafeeqy` is **granted** (banner rendered). `simctl privacy … notifications` revoke is unsupported on this sim.
- App locale toggled EN→AR→**restored to EN**.
- Chat-head floating position was dragged to the **start (left) edge** and persisted (`chatHeadPositionProvider`); will restore to default on a fresh install.
- Simulator window repositioned; app backgrounded/relaunched several times. **SpringBoard was accidentally restarted once** (via `launchctl stop`) and recovered fully — avoid `launchctl stop com.apple.SpringBoard`; use Device▸Home menu instead.
- iPhone 17 simulator (other agent's) was left untouched.
