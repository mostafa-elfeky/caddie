# Mobile — Routes and Regressions Without a Case

[Mobile plan](../plan.md) · [Coverage traceability](../../coverage-traceability.md) ·
[QA template](../../templates/test-case-template.md)

Three shipped routes had no case of their own — `/deals`, `/plan` and `/plans/templates/:id` — and
three regressions the app has already paid for once had no case at all. Run every case on
`MOBILE-EN-IOS` and `MOBILE-AR-IOS`; Android is descoped for this suite.

The Store Hub screens are covered separately in
[the Store Hub surface](../../store-hub/scenarios/app-store-cases.md).

## `QA-MOBILE-025` — The deals tab is one screen with three doors

| Field | Value |
|---|---|
| Requirement/scenario | `/deals`, `/price-drops`, `/hot-deals`; `MOBILE-B5` |
| Lane | `Functional` |
| Priority | `P1` |
| Type | Functional / Navigation / Regression |
| Locale/device matrix | iOS EN and AR |

### Objective

Prove the price-drop tab and its two compatibility routes land on the same screen with the same
feed, and that the tab bar agrees about where the shopper is.

### Preconditions and data

- A feed with at least one tracked price drop and one hot deal.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open the deals tab from the nav bar | The price-drop feed loads once; the deals tab is selected |
| 2 | Deep-link to `/price-drops` | It redirects to `/deals`; the deals tab is selected, not left on the previous tab |
| 3 | Deep-link to `/hot-deals` | Same destination and same selected tab |
| 4 | Compare the feed here with the storefront's price-drop feed | Same items — this is one feed, not two |
| 5 | Open a deal, then use the system back gesture | Returns to the deals tab with its scroll position kept |
| 6 | Pull to refresh with the network refused | A recoverable error; the previously loaded deals are not cleared |
| 7 | Read the screen in Arabic | Percentages and prices are correct and not reversed; the empty state is translated |

### Pass criteria

- All three routes reach one screen, the tab selection follows, and no feed is fetched twice.

## `QA-MOBILE-026` — Plan status tells the shopper what their plan actually allows

| Field | Value |
|---|---|
| Requirement/scenario | `/plan`; `PlanStatusScreen` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Functional / Integration |
| Locale/device matrix | iOS EN and AR |

### Objective

Prove the plan screen states the shopper's real tier and real remaining allowances, and never a
limit the live configuration does not grant.

### Preconditions and data

- A Free account and a Pro account, with known daily search, AI-tool and tracked-item allowances.
- Backoffice access to change a tier limit.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open `/plan` on the Free account | The tier and every allowance shown match `/api/usage/tier-plans` and the account's real usage |
| 2 | Spend one search, return | The remaining count falls by one; it is not a cached figure from launch |
| 3 | Exhaust the daily allowance | The screen says so, and offers the documented way forward rather than a dead end |
| 4 | Change a Free limit in the backoffice, reopen the screen | The new limit is shown; nothing on this screen is hardcoded |
| 5 | Open it on the Pro account | Pro's own allowances are shown; no Free copy leaks through |
| 6 | Open it signed out | Sign-in is offered; no other account's numbers appear, not even briefly |
| 7 | Read it in Arabic | Tier and plan wording follows the project's naming — باقة for tier, خطة for plan — and no "#1" construction appears in RTL |

### Pass criteria

- Every number on the screen traces to live configuration and live usage.

## `QA-MOBILE-027` — A plan template opens, previews and creates once

| Field | Value |
|---|---|
| Requirement/scenario | `/plans/templates/:id`; `PlanTemplateDetailScreen` |
| Lane | `Functional` |
| Priority | `P1` |
| Type | Functional / Integration |
| Locale/device matrix | iOS EN and AR |

### Objective

Prove a template's detail screen shows its real sections and items and creates exactly one plan.

### Preconditions and data

- A template with several sections and budget weights; a signed-in account with no plan from it.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open a template from the template list | Its sections, items and budget split render, matching the template endpoint |
| 2 | Compare the budget shares with the endpoint's weights | Each share is weight over total weight; the shares sum to the whole |
| 3 | Deep-link to `/plans/templates/:id` directly | The same screen opens without going through the list first |
| 4 | Deep-link with an unparseable id | A safe not-found, not a screen for template `0` |
| 5 | Create a plan from it, tapping twice quickly | Exactly one plan is created; the app opens it once |
| 6 | Open the created plan | Its items match the template's, in the template's order |
| 7 | Read the screen in Arabic | Section and item names come from the Arabic columns; no English fallback where Arabic exists |

### Pass criteria

- One tap creates one plan, and every figure on the screen matches the template endpoint.

## `QA-MOBILE-028` — One companion on screen, on every route that draws a bar

| Field | Value |
|---|---|
| Requirement/scenario | `_navShellRoutes`; chat head vs the shopping bar |
| Lane | `UX` |
| Priority | `P0` |
| Type | Regression / UI |
| Locale/device matrix | iOS EN and AR |

### Objective

Prove that no route ever shows two chat heads — the drifting bug this list exists to prevent, which
has already happened twice.

### Preconditions and data

- The route set in `_navShellRoutes` and the list of routes that draw a bottom bar of their own
  (the nav shell's tabs, plus Cart and Orders, which are pushed over whatever was open).

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Enumerate every route that draws a bottom bar, and diff it against `_navShellRoutes` | The two lists are equal; any bar-drawing route missing from the set is a FAIL recorded by name |
| 2 | Visit each nav-shell route in turn | Exactly one companion is visible, in the nav centre slot |
| 3 | Push Cart from a tab, then Orders | The floating head stands down on both; the shopping bar owns the slot; there is never a second head |
| 4 | Return from Cart to the tab it was pushed over | The head returns to the nav slot once, not twice |
| 5 | Visit a route where the companion is hidden entirely | No head, no slot occupant, and no gap where one was |
| 6 | Rotate and change text size on a bar-drawing route | The bar and the companion stay in one slot; neither is drawn under the home indicator |
| 7 | Repeat the whole pass in Arabic | The head anchors on the mirrored side and still appears exactly once |

### Pass criteria

- Exactly one companion is visible on every route, and step 1's two lists are equal.

### Automation note

Step 1 is a deterministic test over the two route lists and should be automated — it is the only
cheap guard against this drifting a third time.

## `QA-MOBILE-029` — Every image we host resolves

| Field | Value |
|---|---|
| Requirement/scenario | `hostedFileUrl`; comparison, catalogue, coupon and logo images |
| Lane | `Business` |
| Priority | `P0` |
| Type | Regression / Integration |
| Locale/device matrix | iOS EN and AR |

### Objective

Prove that an image stored as a path onto our own file endpoint is drawn, and never silently
replaced by an initials monogram — a failure that is invisible because a card with no picture looks
exactly the same.

### Preconditions and data

- A comparison whose image an admin picked, stored as `/api/files/comparison-images/<id>`.
- A comparison with an absolute image URL, and a row written when the endpoint was `/core-api/`.
- A catalogue product, a coupon and a store logo with hosted paths.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open a comparison whose sides are hosted paths | Both photographs render; no monogram |
| 2 | Open one with absolute URLs | Still renders — absolute URLs are left alone |
| 3 | Open the Home popular-comparison shelf | Every card with a hosted path draws its photograph |
| 4 | Open the saved-comparisons list and then one of its entries | The same product draws the same photograph in both places |
| 5 | Open a row written when the endpoint was `/core-api/` | It resolves; the old prefix is rewritten |
| 6 | Check catalogue images, coupon art and store logos | Each hosted path resolves |
| 7 | Point the app at a different API origin and repeat step 1 | The images follow the origin; nothing is hardcoded to one host |
| 8 | Watch the network while doing steps 1–6 | No request is made to a bare `/api/files/...` with no origin |

### Pass criteria

- Zero monograms where a hosted image exists, and no origin-less image request in the whole pass.

### Automation note

A widget test that parses a fixture carrying a hosted path and asserts the resolved URL begins with
the API origin covers the class of bug without a device.

## `QA-MOBILE-030` — The app's own screens survive Arabic and the largest text

| Field | Value |
|---|---|
| Requirement/scenario | `MOBILE-A3`; RTL conventions; text scaling |
| Lane | `UX` |
| Priority | `P1` |
| Type | Localization / UI |
| Locale/device matrix | iOS AR at default and largest text size, with iOS EN as the control |

### Objective

Prove the app's own screens — not the merchant's, which `QA-STOREHUB-032` covers — hold up in
Arabic at the largest text size.

### Preconditions and data

- An account with a plan, favourites, notifications and a comparison, so no screen is empty.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Visit Home, Search, Browse, Deals, Plans, Plan detail, Compare, Favorites, Notifications, Profile and Plan status in Arabic | Layout mirrors; no horizontal overflow on any screen |
| 2 | Raise text size to the largest setting and repeat | No label, price or button text is clipped or truncated mid-word; rows grow instead |
| 3 | Inspect every directional icon | Back and chevrons point the way the shopper is going; a self-mirroring glyph is not double-mirrored |
| 4 | Inspect every `−%`, price and count | Correct in RTL, with the sign on the right side of the number |
| 5 | Check the last row of every scroller and every pinned bar | Nothing is drawn under the home indicator |
| 6 | Look for untranslated strings, including empty, loading and error states | None |
| 7 | Check the drawer and the nav bar at the largest text size | Labels fit or wrap; no item disappears |

### Pass criteria

- No clipping, no overflow, no untranslated string and nothing under the home indicator, at either
  text size.

### Evidence to capture

- Screenshots of all eleven screens at both text sizes in Arabic.
