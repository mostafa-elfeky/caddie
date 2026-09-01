# Platform blocked-case execution — 2026-07-16

Executor: QA agent (browser + live local stack). Backend rafeeqy-service on localhost:8080 was
NOT restarted at any point. DB: docker `basetah-postgres`, db `rafeeqy`, schema `app`.

| Case | Verdict | Notes |
|---|---|---|
| QA-PLATFORM-001 | **PASS** | All 5 route groups + resource audit clean on a production build |
| QA-PLATFORM-008 | **PASS (in-app scope)** | All declared in-app steps pass; web-push delivery sub-step DEFERRED — VAPID unset in the running backend, needs the orchestrator's restart window |

---

## QA-PLATFORM-001 — Representative lazy routes load without chunk failures

### Environment / fixture substitution

- Production build: `npm run build --prefix apps/storefront` (vite 6.4.2, tsc clean; bundle-size
  budget check passed — largest chunk `index-*.js` 327.17 kB).
- Served via `vite preview` from `apps/storefront/dist` on `http://192.168.1.13.nip.io:5173`
  (dev server temporarily stopped to free the approved origin; restored afterwards).
- **Substitution noted per the case's "API fixtures" precondition:** instead of intercepted
  `/api/**` fixtures, a temporary `preview.proxy` block (mirror of `server.proxy`) forwarded
  `/api`, `/og`, `/core-api` to the live local backend serving real data. Every fixture row the
  case requires existed as real data (below). The temporary vite.config.ts block was reverted
  after the run (`git diff` clean).
- Auth: HS256 JWT minted with the dev secret for existing user id=5
  (`+201000000077@phone.invalid`), claims `sub="5"`, `role="USER"`, fresh `jti`, 6h `exp`;
  installed as `localStorage.rafeeqy_token` + `trynbuy_user` (the `/api/auth/me` response).
- Real data used per route group:
  - `/pricing` — pricing surface (public)
  - `/coupons` — 1 active coupon (`RAFEEKY15`, 15%)
  - `/plans` — user 5's active plan "Sim Parity 45654"
  - `/product/5` — Logitech MX Keys S Combo, 31 price-history rows (chart data)
  - `/edit-profile` — user 5 seeded with coordinates (30.0444, 31.2357, Cairo) for the map

### Steps (each a direct fresh load)

| Step | Route | Result |
|---:|---|---|
| 1 | `/pricing` | PASS — title "Pricing — Rafeeqy", pricing tiers rendered; JS resources loaded: `PricingPage-*.js` + shared vendors only. **No `maps-vendor` / `charts-vendor` chunk requested.** |
| 2 | `/coupons` | PASS — "Coupons & Deals", "1 Active coupons", RAFEEKY15 card rendered once; only `StorefrontCouponsPage-*.js` route chunk; no map/chart chunks. |
| 3 | `/plans` (authenticated) | PASS — "Shopping Plans — Rafeeqy", signed-in surface with quota card and "Your Plans: 1 active plan / Sim Parity 45654" — no redirect loop; only `PlansPage-*.js`; no map/chart chunks. |
| 4 | `/product/5` (price history) | PASS — product title + "Price history" section with date axis rendered; **`charts-vendor-BTs0tlO2.js` present on this route (on demand)**, `maps-vendor` absent. |
| 5 | `/edit-profile` (authenticated, coordinates) | PASS — "Edit Profile — Rafeeqy" with Personal/Location tabs; **`maps-vendor-jwceQHyt.js` + `maps-vendor-CIGW-MKW.css` loaded on this route only**, charts-vendor absent before opening product routes. |
| 6 | Resource/error audit | PASS — Performance-API audit of all JS/CSS resource entries: zero entries with HTTP status >= 400; no ErrorBoundary fallback text ("Something went wrong · حدث خطأ ما") on any route; each page rendered real content (no blank shell). |

### Lazy-loading isolation summary

- chart chunk (`charts-vendor`): only on `/product/{id}` — not on pricing/coupons/plans/edit-profile.
- map chunk (`maps-vendor` JS+CSS): only on `/edit-profile` — not on the other four routes.

**Verdict: PASS.**

---

## QA-PLATFORM-008 — Price-drop notification opens correct destination and read state

### Pipeline understanding (code refs)

- Detection is synchronous in `PriceTrackingService.trackPrice(...)`
  (`services/rafeeqy-service/src/main/java/com/rafeeqy/domain/product/PriceTrackingService.java:65-127`):
  each recorded price snapshot is compared to a reference price found by walking back the
  `app.product_price_history` series inside the lookback window (default 7 days).
- Notifications are tied to **plan items only** (`app.plan_items`), never favorites.
  `notifyPlanUsers` (`PriceTrackingService.java:151-202`) → `NotificationService.notifyItemPriceDrop`
  (`domain/notification/NotificationService.java:63-137`) inserts one row into
  `app.user_notifications` (type `PRICE_ALERT` when the new price <= `price_when_added` target,
  else `PRICE_DROP`); deep link is `payload.url = /plans/{planId}?item={itemId}`.
- Dedup/re-alert is application-level in `shouldAlert` (`PriceTrackingService.java:210-214`):
  suppress unless (a) never alerted, (b) new price strictly below `last_alerted_price`
  (deeper drop always re-alerts), or (c) cooldown (default 7 days) elapsed.
- Manual trigger: `POST /api/admin/products/{id}/track` (ADMIN JWT via
  `POST /api/auth/admin/login`) — no `/internal/**` X-Internal-Secret endpoint exists for this
  path (`AdminPriceRefreshController.java:31-44`).

### Seed

- User 5 (existing) — `notify_price_drops_inapp=true`, `notify_price_drops_push=true`, `preferred_language=en`.
- Plan item id **117** inserted into plan 23 (owned by user 5): product 5, status TRACKING,
  `alert_threshold_type=ANY_DROP`, `price_when_added=13499.00`.
- Reference price row inserted into `app.product_price_history`: id 274, 14999.00 EGP
  (live store price for product 5 is stable at 13499.00, so the inflated reference makes the
  next real scrape a qualifying ~10% drop).

### Steps and results

| Step | Action | Result |
|---:|---|---|
| 1 | `POST /api/admin/products/5/track` (admin JWT) — live scrape recorded 13499 vs ref 14999 | PASS — **exactly one** row in `app.user_notifications` (id 83, user 5, type `PRICE_ALERT`, unread), payload `{url: "/plans/23?item=117", dropPercent: 10.00, oldPrice: 14999, newPrice: 13499, targetPrice: 13499, ...}`; `plan_items.last_alerted_price=13499` set. Push channel skipped (VAPID unset — see below). |
| 2 | Open `/notifications` signed in as user 5 (production preview build) | PASS — header bell badge "1", center header "1 new", card "Price hit your target / Logitech MX Keys S Combo Keyboard - Black / EGP 13,499 / Target: EGP 13,499". |
| 2b | Localization: switch UI to العربية | PASS — `html[lang=ar][dir=rtl]`, card renders "السعر وصل لهدفك", "13,499 جنيه", "هدفك: 13,499 جنيه". (Note: in-app rows store one JSON payload; EN/AR copy is client-side per `useAppNotifications.ts:125-184`, mirroring the backend's push copy. Server-side EN/AR strings apply to push title/body at send time — exercised only when push runs.) |
| 3 | Click the notification | PASS — navigated to `/plans/23?item=117`; plan "Sim Parity 45654" belongs to user 5 and shows the Logitech item at EGP 13,499. |
| 4 | Return to notification center + `GET /api/notifications` | PASS — API row `read: true`; UI shows the row without the unread highlight and no "new" badge. |
| 5a | Dedup: re-trigger track at the same price (13499 recorded again, drop vs 14999 re-detected) | PASS — notification count for user 5 stayed at **1**; `last_alerted_*` unchanged. |
| 5b | Re-alert on deeper drop | PASS — since the live store price cannot be lowered on demand, the "previously alerted at a higher price" state was simulated by setting `plan_items.last_alerted_price=14000`, then re-tracking: recorded 13499 < 14000 hit the deeper-drop branch (`PriceTrackingService.java:212`) and created a **second** notification (id 84, unread) despite the active 7-day cooldown; `last_alerted_price` advanced to 13499. Badge showed "1 new" again with both rows listed (new unread above old read) — counts agree. |

Note on flakiness: two of the five track calls returned `unreachable:1` (live moreshopping.com
scrape) and recorded nothing; each was retried once and succeeded. Unreachable attempts create no
side effects.

### Web-push sub-step — DEFERRED

`GET /api/push/vapid-public-key` on the running backend returns `{"key": ""}` — `VAPID_PUBLIC_KEY`
/ `VAPID_PRIVATE_KEY` are unset in the running process, so `PushNotificationService.sendToUser`
short-circuits (logs "VAPID keys not configured — skipping push"). Exercising push delivery
requires setting the env vars and restarting rafeeqy-service, which was explicitly out of scope
for this run (another agent depends on the running instance). **Deferred to the orchestrator's
restart window**: set VAPID keys, restart, then use the localhost secure-context + seeded
subscription approach (see memory `project_web_push_bc_provider`). Everything else in the case
ran and passed.

### Cleanup (verified)

- Deleted notifications 83, 84; plan item 117; price-history rows 274–277 (all 4 test-window rows).
- `products` id 5: `price_drop_percent` / `price_drop_detected_at` reset to null (pre-test state —
  price was flat, no drop flag existed).
- `users` id 5: `address` / `address_lat` / `address_lng` / `address_city` reset to null
  (coordinates had been seeded for the PLATFORM-001 map route).
- Browser localStorage session cleared; `vite preview` stopped; storefront dev server restored on
  5173; temporary `preview.proxy` block reverted from `apps/storefront/vite.config.ts`.
- Post-cleanup checks: 0 notifications for user 5, plan item 117 gone, latest price-history row
  for product 5 is the 2026-07-14 nightly snapshot (pre-test state).
