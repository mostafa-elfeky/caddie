# Web Storefront — EN/AR Executable QA Cases

[Platform plan](../plan.md) · [Coverage traceability](../../coverage-traceability.md) ·
[QA template](../../templates/test-case-template.md)

Run every case once as `WEB-EN-DESKTOP` and once as `WEB-AR-DESKTOP`. Cases that mention responsive
behavior also run as `WEB-EN-MOBILE` and `WEB-AR-MOBILE` at 375×812. Start each variant from clean
storage unless persistence is the behavior being tested.

Universal bilingual acceptance rules:

- English uses `lang=en` and LTR; Arabic uses `lang=ar` and RTL at the document root.
- Navigation, headings, actions, validation, loading/empty/error copy, dates, numbers, and EGP prices
  follow the selected locale without raw keys or mixed direction.
- Stable protocol values, IDs, URLs, store codes, model numbers, email addresses, and phone numbers are
  not translated or visually reversed.
- When Arabic content is absent, the documented English fallback remains non-empty and does not display
  `null`, `undefined`, or a localization key.

## `QA-WEB-001` — Locale, shell, home feed, and navigation persist correctly

| Field | Value |
|---|---|
| Requirement/scenario | Web shell; `PLATFORM-F6`; locale persistence |
| Priority | `P0` |
| Type | Functional / Localization / Regression |
| Execution | Manual; Playwright candidate |
| Locale/device matrix | EN/LTR and AR/RTL on desktop and 375×812 |

### Objective

Prove that the storefront starts, switches locale, persists it, and keeps global navigation coherent.

### Preconditions and data

- Controlled successful home-feed/category/settings responses with one bilingual and one EN-only item.
- Clean guest storage, then a signed-in user whose preferred language can be updated.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open `/` with clean storage | Home renders once with no console/page error and the default locale is internally consistent. |
| 2 | Switch EN→AR, inspect `<html>`, body, header, search, cards, footer, and semantic icons | `lang/dir` change immediately; layout mirrors without reversing model numbers, prices, or media. |
| 3 | Navigate Home → category → Home → profile and use browser Back/Forward | URL, selected navigation item, scroll/loading state, and visible surface agree after every transition. |
| 4 | Reload, open a direct route, then close/reopen the browser | Locale survives through `preferred-lang`; signed-in preferred language is best-effort persisted server-side. |
| 5 | Switch back to EN while an earlier locale-dependent request is delayed | Stale AR data cannot overwrite the newer EN response. |

### Pass criteria

- All four shell variants have no horizontal overflow, untranslated key, duplicate request/mutation, or locale reset.

## `QA-WEB-002` — Sign-in, return URL, profile completion, validation, and sign-out

| Field | Value |
|---|---|
| Requirement/scenario | `PLATFORM-A5`; `/sign-in`; `/edit-profile` |
| Priority | `P0` |
| Type | Functional / Security / Localization |
| Execution | Manual; controlled browser automation candidate |
| Locale/device matrix | EN/LTR and AR/RTL desktop |

### Objective

Prove authentication and profile state across protected navigation without an open redirect or data leak.

### Preconditions and data

- Guest, complete user, incomplete user, expired token, invalid OTP, and valid OTP fixtures.
- Safe return URL `/favorites` and unsafe values `https://evil.example` and `//evil.example`.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open a protected route signed out, choose phone/Google sign-in, submit invalid then valid input | Localized validation appears; invalid auth changes no session; valid auth creates one session. |
| 2 | Complete sign-in from `/favorites` | The safe intended route resumes exactly once; unsafe return URLs are rejected for an internal fallback. |
| 3 | Sign in as incomplete user, fill name/phone/address/location, then reload `/edit-profile` | Required fields are localized, persisted values return, and address/map controls remain directionally usable. |
| 4 | Make two authenticated requests return 401 concurrently | Stored auth clears once and one sign-in surface appears without notification or navigation storms. |
| 5 | Sign out, use Back, and direct-open a protected route | Private content is unavailable and no prior user's cached profile/favorites/plans flash. |

### Pass criteria

- Authentication, profile persistence, safe redirects, expiry recovery, and isolation pass in both locales.

## `QA-WEB-003` — Discovery, category, deals, picks, and coupons remain coherent

| Field | Value |
|---|---|
| Requirement/scenario | `/discover`; `/category/:id`; `/hot-deals`; `/picks`; `/coupons` |
| Priority | `P1` |
| Type | Functional / Localization / Integration |
| Execution | Manual; Playwright candidate |
| Locale/device matrix | EN/LTR and AR/RTL desktop |

### Objective

Verify public discovery surfaces, filters, product actions, and bilingual content fallback.

### Preconditions and data

- Categories with bilingual labels, active/expired coupons, price-drop products, picks, an empty category,
  and one partial home-feed failure.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open Home, `/discover`, and a direct `/category/{id}` | Correct feed/filter is selected; direct reload preserves category; unknown category has a safe empty state. |
| 2 | Open `/hot-deals`, `/picks`, and `/coupons` | Each route has localized title/content, deterministic ordering, and only active/eligible records. |
| 3 | Filter/sort, favorite one item, add one item to a plan, and open product detail | One action produces one mutation; state remains consistent across cards and destination. |
| 4 | Return partial failure for one feed while other feeds succeed, then retry | Healthy content stays visible, failed section is disclosed, and retry does not duplicate cards. |
| 5 | Render an EN-only record in AR | Documented English fallback is legible and the surrounding UI stays RTL. |

### Pass criteria

- All discovery routes and their primary actions work without stale filters, duplicates, or empty untranslated content.

## `QA-WEB-004` — Direct Search, persisted Search, history, refresh, and deep search

| Field | Value |
|---|---|
| Requirement/scenario | `/search`; `SEARCH-F1`–`F5`; `SEARCH-G3`–`G5` |
| Priority | `P0` |
| Type | Functional / Streaming / Localization |
| Execution | Manual; controlled Playwright candidate |
| Locale/device matrix | English and Arabic queries in their matching UI locales |

### Objective

Prove the user-visible Search route around the deeper Search contracts in the dedicated plan.

### Preconditions and data

- Controlled SSE fixtures for cached, fresh, partial-provider, failed, persisted-request, and quota responses.
- Queries `Samsung A55 256GB` and `سامسونج A55 ٢٥٦ جيجا`.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Direct-open `/search?q=...&language=<locale>` | Query/locale hydrate once and results stream without an extra clarification when `direct=1`. |
| 2 | Open a URL containing `requestId`, reload, then use Back/Forward | Persisted batches, winner, incomplete providers, query, and URL restore without starting a new scrape. |
| 3 | Switch provider, run deep search, then refresh | Provider state is explicit; usage decrements once; force refresh reuses the canonical slot without mixing old results. |
| 4 | Delay an AR suggestion response, switch to EN, and type a new query | The stale response is aborted/ignored; suggestions and labels match the active locale. |
| 5 | Inject no-results, quota, and terminal error responses | Each has localized recovery; quota starts no scrape; retry is possible only when policy allows it. |

### Pass criteria

- Search URL/state, SSE completion, locale, retry and usage remain mutually consistent.

## `QA-WEB-005` — Product detail exposes complete, safe, synchronized actions

| Field | Value |
|---|---|
| Requirement/scenario | `/product/:id`; catalog, offers, history, reviews, favorite, plan actions |
| Priority | `P0` |
| Type | Functional / Integration / Localization |
| Execution | Manual; controlled browser candidate |
| Locale/device matrix | EN/LTR and AR/RTL desktop |

### Objective

Verify product identity and every user-facing product action without cross-product or cross-user state.

### Preconditions and data

- Known product with images/video, multiple provider offers, price history, availability, AI summaries,
  reviews and Try/Rent flags; unknown product; product with missing Arabic title/media.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Direct-open known and unknown product IDs | Known identity/media/price/store data agree; unknown ID shows localized not-found without a crash. |
| 2 | Open gallery/video, offer list, best deal, price chart, review summary and availability | Lazy modules load once; failed optional module does not blank the page; units/dates/prices are localized. |
| 3 | Favorite/unfavorite, add to a chosen plan, and ask Rafeeqy | Each action targets the displayed product once and persists after reload. |
| 4 | Submit/edit a review with valid and invalid data | Localized validation holds; successful review belongs to the current user/product and awaits the documented moderation state. |
| 5 | Follow an external store offer | URL is allow-listed HTTP(S), opens safely with no opener access, and click tracking failure cannot block navigation. |

### Pass criteria

- Product ID, actions, optional modules, locale fallback and external-link safety pass without duplicated mutations.

## `QA-WEB-006` — Compare creation, saved comparison, reviews, and sharing

| Field | Value |
|---|---|
| Requirement/scenario | `/compare`; `/compare/:slug`; Chat `COMPARE` action |
| Priority | `P1` |
| Type | Functional / Localization / SEO |
| Execution | Manual; browser automation candidate |
| Locale/device matrix | EN/LTR and AR/RTL desktop |

### Objective

Prove compare selection, result identity, saved URLs, optional content and bilingual sharing.

### Preconditions and data

- Two resolvable products, ambiguous suggestion fixture, saved comparison slug, unknown slug, reviews and videos.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open blank Compare and select both products through suggestions | Sides stay distinct; ambiguous input requires selection; same-product comparison is prevented. |
| 2 | Open `/compare?a=...&b=...` from Chat | Both sides prefill once and comparison executes without losing locale. |
| 3 | Inspect specs, verdict, prices, reviews and videos under success/partial failure | Identity never swaps; unavailable optional sections disclose failure while core comparison remains. |
| 4 | Save/open `/compare/{slug}`, reload, share, and open an unknown slug | Saved comparison is stable/localized; metadata names both products; unknown slug has a safe not-found state. |
| 5 | Switch locale on the saved comparison | Content refetches/falls back correctly while slug and canonical identity remain unchanged. |

### Pass criteria

- Compare identity, saved deep links, optional content, locale and share metadata are correct.

## `QA-WEB-007` — Reviews and Shorts connect media to the correct product/comparison

| Field | Value |
|---|---|
| Requirement/scenario | `/reviews`; `/shorts`; review/video feed |
| Priority | `P1` |
| Type | Functional / Media / Localization |
| Execution | Manual |
| Locale/device matrix | EN/LTR and AR/RTL desktop and mobile web |

### Objective

Verify feed paging, media lifecycle, captions and linked actions without playing or navigating twice.

### Preconditions and data

- Product review video, comparison video, invalid/removed media, empty page and next-page fixtures.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open `/reviews` then legacy `/shorts` | Both resolve to the maintained feed and preserve locale/search intent. |
| 2 | Scroll through product/comparison items | Active media plays once; off-screen media pauses; paging appends without duplicates. |
| 3 | Open product panel, comparison, and external video source | Each action targets the visible item and safe-link rules hold. |
| 4 | Background/foreground the tab and simulate media failure | Playback state recovers without stacked audio; localized retry/placeholder is reachable. |
| 5 | Use keyboard controls and reduced motion | Focus, pause/play, mute and navigation are operable without relying on hover or animation. |

### Pass criteria

- Media, identity, paging, lifecycle, actions and accessibility pass in both directions.

## `QA-WEB-008` — Plan list, templates, creation, and detail lifecycle

| Field | Value |
|---|---|
| Requirement/scenario | `/plans`; `/plans/templates`; `/plans/:id`; `PLATFORM-C1`–`C5` |
| Priority | `P0` |
| Type | Functional / Integration / Localization |
| Execution | Manual; browser candidate |
| Locale/device matrix | EN/LTR and AR/RTL desktop |

### Objective

Prove the direct plan journey from empty state through a persisted, correctly owned plan.

### Preconditions and data

- Owner and outsider accounts; empty owner; seeded template; product and free-text items.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open `/plans` signed out, then sign in as empty owner | Auth resumes the route; localized empty state offers manual, template and Rafeeqy creation paths. |
| 2 | Resolve a template, edit title/budget/items and submit once | Exactly one plan with intended items is created and detail route opens. |
| 3 | Add free-text/product items; link/unlink an offer; change status/alert; reload | Order, links, status, alert, totals and savings persist without duplicate actions. |
| 4 | Delete an item and then the disposable plan with cancel/confirm paths | Cancel is non-destructive; confirm removes only the owned target and returns safely. |
| 5 | Direct-open the plan as outsider | No private title, items, members, notes, prices or existence detail leaks. |

### Pass criteria

- Creation paths, ownership, mutation idempotency, persistence and localization pass.

## `QA-WEB-009` — Plan collaboration, invites, members, and comments are isolated

| Field | Value |
|---|---|
| Requirement/scenario | `/plans/invite/accept`; members/comments contracts |
| Priority | `P0` |
| Type | Functional / Security / Concurrency |
| Execution | Manual |
| Locale/device matrix | EN/LTR and AR/RTL desktop |

### Objective

Verify invite and collaboration state under valid, invalid, repeated and concurrent use.

### Preconditions and data

- Owner, invited user and outsider; valid, expired, unknown and already-used tokens; seeded plan item.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Invite by email and by phone number, and inspect pending/member state | One invite per contact is created; the pending phone invite shows the canonical number; the invite link/SMS path is exercised (no-op delivery locally); invalid/duplicate contact has localized validation. |
| 2 | Open invite signed out, authenticate (for the phone invite, sign in with the same phone in a different format), and accept | Intended token/phone survives auth; the recipient sees the pending invite via canonicalization match and joins once; repeated acceptance is harmless and explicit. |
| 3 | Try expired/unknown token and outsider direct plan access | Localized error reveals no plan data or member list. |
| 4 | Add/delete comments as allowed users and attempt foreign deletion | Ordering/author/timestamps persist; only authorized deletion succeeds. |
| 5 | Owner removes member while member has the plan open, then member refreshes | Access is revoked cleanly without retaining private cached mutations. |

### Pass criteria

- Token handling, authentication resume, membership, comments and revocation are secure and idempotent.

## `QA-WEB-010` — Public registry and user profile reservation lifecycle

| Field | Value |
|---|---|
| Requirement/scenario | `/registry/:slug`; `/u/:id`; registry API/OG behavior |
| Priority | `P0` |
| Type | Functional / Security / Localization / SEO |
| Execution | Manual; integration candidate |
| Locale/device matrix | EN/LTR and AR/RTL desktop |

### Objective

Prove public sharing, reservation privacy, save/unsave, ready state and concurrent reservation safety.

### Preconditions and data

- Public registry with available/reserved/ready items; owner, guest, signed-in viewer and two concurrent viewers.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open registry and public profile as guest in both locales | Only public fields render; localized titles/fallback and canonical share metadata are correct. |
| 2 | Reserve an item as viewer A while viewer B submits concurrently | At most one active reservation wins; loser gets a recoverable localized conflict. |
| 3 | Mark ready/cancel using allowed and disallowed identities | Only permitted identity changes reservation; private contact/token data never renders. |
| 4 | Save/unsave registry, reload saved list and repeat actions | State is user-scoped and idempotent. |
| 5 | Open unknown/private/deleted slug and product link | Safe not-found/privacy response; valid product link targets the registry item. |

### Pass criteria

- Public/private fields, concurrency, reservation authorization, saved state and metadata pass.

## `QA-WEB-011` — Favorite state is synchronized across all entry points

| Field | Value |
|---|---|
| Requirement/scenario | `/favorites`; `PLATFORM-B2`, `B4` |
| Priority | `P1` |
| Type | Functional / Regression / Localization |
| Execution | Manual; browser candidate |
| Locale/device matrix | EN/LTR and AR/RTL desktop |

### Objective

Verify empty, add, remove, optimistic rollback, restart and user isolation behavior.

### Preconditions and data

- Users A/B, two products, successful and failed add/remove responses.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open `/favorites` signed out and after sign-in with an empty account | Auth policy is intentional; localized empty state appears for signed-in user. |
| 2 | Favorite from Home, discovery and product detail | All visible copies update once and `/favorites` contains one record per product. |
| 3 | Fail an add and fail a remove | Optimistic state rolls back with localized recovery and no phantom persisted row. |
| 4 | Remove successfully, reload and restart session | Product remains absent and counts agree. |
| 5 | Switch to user B | User A's items never flash or appear in B's state. |

### Pass criteria

- Favorite identity, idempotency, rollback, persistence and isolation pass in both locales.

## `QA-WEB-012` — Notification badge, read state, localized copy, and deep links agree

| Field | Value |
|---|---|
| Requirement/scenario | `/notifications`; `PLATFORM-E1`–`E5` |
| Priority | `P0` |
| Type | Functional / Push / Localization / Security |
| Execution | Manual live plus controlled browser |
| Locale/device matrix | EN/LTR and AR/RTL desktop |

### Objective

Prove in-app and push notification presentation, read state, permission recovery and safe navigation.

### Preconditions and data

- Price-drop/product/plan notifications for users A/B; valid and unsafe deep links; push-capable browser.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Load paginated notifications and compare header badge | Only current-user rows appear; unread count equals unread records without page double-counting. |
| 2 | Open one notification then mark all read | Destination opens once and DB/list/badge state agree after reload. |
| 3 | Deliver EN and AR pushes according to saved preference | Title/body use selected locale, price/model remain correct, and notification is not duplicated. |
| 4 | Deny permission, continue browsing, then grant in settings and resubscribe | No crash/repeated nagging; one active subscription recovers. |
| 5 | Open malformed/external/unauthorized deep links | Client allows only safe intended destinations and reveals no foreign data. |

### Pass criteria

- Copy, counts, read state, permission lifecycle, subscription and deep-link safety pass.

## `QA-WEB-013` — Pricing, contact, privacy, and terms are complete in both locales

| Field | Value |
|---|---|
| Requirement/scenario | `/pricing`; `/contact-us`; `/privacy-policy`; `/terms-of-use`; billing visibility |
| Priority | `P1` |
| Type | Functional / Localization / Content / Accessibility |
| Execution | Manual |
| Locale/device matrix | EN/LTR and AR/RTL desktop and mobile web |

### Objective

Verify public informational pages, plan facts, links and forms without stale or contradictory copy.

### Preconditions and data

- Current tier configuration, signed-out and subscribed user, valid/invalid contact data.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open all four direct routes and reload | Correct route/heading renders without application-shell reset or console error. |
| 2 | Compare pricing limits/features with public tier API and signed-in usage | Displayed values match current configuration; current plan/cancellation state is unambiguous. |
| 3 | Submit empty, malformed and valid contact data | Localized field errors are associated with controls; one valid submission has one acknowledgement. |
| 4 | Follow every internal/external legal/contact link | No broken, unsafe or wrong-locale destination; mail/phone links retain canonical values. |
| 5 | Inspect headings, landmarks, focus order and text zoom | Content remains readable and navigable at 200% zoom. |

### Pass criteria

- Public copy, configuration facts, validation, links and accessibility pass in both locales.

## `QA-WEB-014` — Try/Rent modes, booking, list, detail, and legacy URLs behave safely

| Field | Value |
|---|---|
| Requirement/scenario | `/try`; `/rent`; `/book/:id`; `/my-rentals`; `/rentals/:id`; legacy `/try-rent` |
| Priority | `P0` |
| Type | Functional / Integration / Localization |
| Execution | Manual live with controlled mode fixtures |
| Locale/device matrix | EN/LTR and AR/RTL desktop |

### Objective

Prove every configured service mode and the full enabled booking lifecycle.

### Preconditions and data

- `DISABLED`, `COMING_SOON`, and `ENABLED` mode fixtures; eligible/ineligible product; complete/incomplete address;
  availability, quote and existing Try/Rent records.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open Try/Rent entry points under disabled and coming-soon modes | Copy matches mode; no unusable booking CTA or hidden API mutation is reachable. |
| 2 | Under enabled mode, open product and `/book/{id}?type=TRY|RENT` signed out/incomplete/complete | Auth and address resume correctly; invalid type/product/date is localized and non-mutating. |
| 3 | Select dates/options, inspect quote, double-click confirmation | Price/duration/availability agree and exactly one correctly typed rental is created. |
| 4 | Open `/my-rentals` and `/rentals/{id}`; inspect tabs/status; attempt foreign ID | New record appears once; detail is owned; foreign/unknown IDs reveal nothing. |
| 5 | Open legacy `/try-rent` variants and use Back/Forward/reload | Canonical `/try` or `/rent` replacement is correct and does not loop. |

### Pass criteria

- Mode gating, auth/address continuation, quote, idempotent booking, ownership and legacy navigation pass.

## `QA-WEB-015` — Route, loading, empty, error, offline, and recovery matrix

| Field | Value |
|---|---|
| Requirement/scenario | All direct storefront routes; resilience |
| Priority | `P0` |
| Type | Resilience / Routing / Localization |
| Execution | Manual; parameterized Playwright candidate |
| Locale/device matrix | EN/LTR and AR/RTL desktop |

### Objective

Ensure every shipped route fails safely and recovers without stale or duplicated state.

### Preconditions and data

- Route list from `coverage-traceability.md`; controlled slow, empty, 400, 401, 403, 404, 409, 429 and 500 responses;
  offline/online network control.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Direct-open and reload every route with its minimum valid fixture | Correct surface loads; no lazy chunk, page, console or failed-script error. |
| 2 | Exercise loading and empty responses | Stable skeleton/progress and localized empty action appear without layout jumps or endless spinners. |
| 3 | Inject each status class into representative read/mutation routes | Recovery matches policy; 401 signs in once; 403/404 do not leak; 409 preserves state; 429 does not auto-retry mutation. |
| 4 | Go offline during read, streaming operation and mutation; reconnect/retry | UI never hangs; safe reads retry; destructive mutation is not duplicated. |
| 5 | Open malformed/unknown path and rapid Back/Forward transitions | Safe not-found/home policy applies and stale async responses cannot replace the active route. |

### Pass criteria

- All route groups have observable localized loading/empty/error/recovery behavior and no duplicate mutation.

## `QA-WEB-016` — Responsive, keyboard, screen-reader, zoom, contrast, and motion audit

| Field | Value |
|---|---|
| Requirement/scenario | Storefront accessibility and compatibility |
| Priority | `P1` |
| Type | Accessibility / UI / Compatibility |
| Execution | Manual plus automated accessibility scan |
| Locale/device matrix | EN/LTR and AR/RTL at 375×812, tablet, desktop; 200% zoom |

### Objective

Prove critical journeys remain perceivable and operable across locale, viewport and assistive settings.

### Preconditions and data

- Keyboard-only input, VoiceOver or equivalent, reduced motion, high contrast, 200% zoom and long localized strings.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Traverse header, search, cards, dialogs, Chat, forms and footer by keyboard | Visible logical focus; no trap except modal containment; Escape/restoration work. |
| 2 | Inspect landmarks, headings, labels, names, errors, live streaming/status announcements | Semantic structure is unique and announcements are useful without excessive repetition. |
| 3 | Run home → search → product → favorite/plan in all viewport/locale variants | No horizontal page overflow, clipped primary action or unreachable fixed overlay. |
| 4 | Set 200% zoom/large text and longest EN/AR content | Content reflows; controls retain target size and names; cards/dialogs remain scrollable. |
| 5 | Enable reduced motion/high contrast/dark preference where supported | Essential state is not conveyed only by animation/color and contrast remains sufficient. |

### Pass criteria

- No P0/P1 accessibility blocker, focus loss, overflow, unreadable contrast, or direction-dependent action failure remains.
