# Store Hub — App Store Screens

[Store Hub plan](../plan.md) · [Coverage traceability](../../coverage-traceability.md) ·
[QA template](../../templates/test-case-template.md)

These are the shopper's screens inside a merchant's shop: `/store/:code` and its collection,
products, search, page, product, cart and orders children. Run every case on `MOBILE-EN-IOS` and
`MOBILE-AR-IOS`; Android is descoped for this suite.

A shop the merchant did not author is not a bug to route around. Where a section, a price or a
purchase path is missing, the case says what the shopper must see instead — never a blank panel.

## `QA-STOREHUB-020` — Store home renders the document in order, and skips what it cannot draw

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-E1`; `/store/:code`; `store_section_registry.dart` |
| Lane | `Functional` |
| Priority | `P0` |
| Type | Functional / Integration |
| Locale/device matrix | iOS EN and AR |

### Objective

Prove the app draws exactly the sections the merchant saved, in their order, and degrades safely on
anything it does not understand.

### Preconditions and data

- A store whose document contains: a hero, a product row, a collection grid, a content block, and
  one section with a `type` the app has never seen.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open `/store/:code` cold | The theme is fetched once; sections appear in document order |
| 2 | Compare against the saved document | Every known section is present exactly once |
| 3 | Find the unknown section | It is skipped with no gap, no error card and no console exception |
| 4 | Scroll to the end | Nothing is drawn under the home indicator, in any scroller or pinned bar |
| 5 | Pull to refresh | One re-fetch; the list does not flicker to empty and back |
| 6 | Open with the network refused | A recoverable error state with a retry; the shop's name is still shown if it was cached |
| 7 | Rotate or change text size mid-scroll | Position is kept and no section collapses to zero height |

### Pass criteria

- Section order and count match the document; an unknown type never produces a visible artefact.

### Evidence to capture

- The theme response; a full-length screenshot of the rendered home.

## `QA-STOREHUB-021` — Collection screen: header, count, filter and empty

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-E2`; `/store/:code/collection/:handle` |
| Lane | `Functional` |
| Priority | `P1` |
| Type | Functional |
| Locale/device matrix | iOS EN and AR |

### Objective

Prove a collection opens with its own name, an honest product count, working filter and sort, and a
useful empty state.

### Preconditions and data

- One collection with many products, one with a single product, one empty.
- A collection with merchant-authored copy, and one without.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open a full collection | Name, product count and the filter control appear; the count matches the number of products reachable by scrolling |
| 2 | Apply a filter, then a sort | The grid re-queries once per change and the header reflects the new count |
| 3 | Clear filters | The original set returns without a full screen reload |
| 4 | Open the single-product collection | The count reads as one, not as a plural |
| 5 | Open the empty collection | An empty line the merchant would accept; no spinner that never resolves and no "0 products" beside a filter that cannot help |
| 6 | Open a collection with merchant copy | The copy renders under the grid; a collection without it shows no empty heading |
| 7 | Scroll to the end of a long collection | Paging loads without duplicating a product; the last row is not clipped by the home indicator |

### Pass criteria

- Count, filter, sort and empty state all agree with what is actually in the collection.

## `QA-STOREHUB-022` — Store search: idle, results, no results

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-E3`; `/store/:code/search`; `GET /api/store-hub/stores/{code}/search` |
| Lane | `Functional` |
| Priority | `P1` |
| Type | Functional / Localization |
| Locale/device matrix | iOS EN and AR |

### Objective

Prove the store's own search finds the merchant's products and that an empty field still goes
somewhere.

### Preconditions and data

- A store with products whose titles exist in English; note whether the shop publishes Arabic titles.
- One query with results, one with none.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open Search with an empty field | The store's collections stand in for results, so the screen is never blank |
| 2 | Add a section to the Search page in the editor and reopen | The merchant's sections stand in place of the default collections |
| 3 | Search a term with results | Results are this shop's products only; no other store's product appears |
| 4 | Search a term with no results | A no-results line that offers a way back to browsing |
| 5 | Search in Arabic on a shop with English-only titles | The documented fallback behaviour holds; nothing renders `null` or a localization key |
| 6 | Type quickly, then clear | One in-flight request wins; a stale response cannot overwrite a newer one |
| 7 | Open a result | The product screen opens once, for the tapped handle |

### Pass criteria

- No blank idle state, no cross-store leakage, no stale-response overwrite.

## `QA-STOREHUB-023` — The product screen prices honestly

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-E4`; `/store/:code/product/:handle` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Functional / Regression |
| Locale/device matrix | iOS EN and AR |

### Objective

Prove no shopper is shown a price the shop is not charging: from-pricing where variants differ, no
`EGP 0`, and availability outranking promotion.

### Preconditions and data

| Product | Shape |
|---|---|
| P1 | One variant, in stock, plain price |
| P2 | Several variants at different prices |
| P3 | Price absent or zero from the shop |
| P4 | Discounted **and** out of stock |
| P5 | In stock, discounted |

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open P1 | The single price is shown as a price, with no "from" |
| 2 | Open P2 | The price reads as a from-price and matches the cheapest available variant |
| 3 | Open P3 | No `EGP 0` anywhere; the absence is stated or the price is omitted |
| 4 | Open P4 | Out of stock is what the shopper sees first; the discount does not headline an item they cannot buy |
| 5 | Open P5 | The discount shows with the original price, both current |
| 6 | Change variant on P2 | The price updates to that variant's own price |
| 7 | Read every price in Arabic | Digits, currency and any `−%` read correctly in RTL and are not reversed |

### Pass criteria

- Every displayed price is one the shop would actually charge for a purchasable variant.

### Evidence to capture

- Screenshots of P1–P5 in both languages; the catalog response for each.

## `QA-STOREHUB-024` — A shop with no cart still offers a way to buy

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-E5`; `cartEnabled`; `StoreWebPage` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Functional / Regression |
| Locale/device matrix | iOS EN and AR |

### Objective

Prove a shopper always has a purchase path, including in the majority case where the shop has no
Storefront API token and `cartEnabled` is false.

### Preconditions and data

- A LIVE store with `cartEnabled=false` (no Storefront token) — the state every real Shopify store
  is in today.
- The same store's own product URL template.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open a product in a `cartEnabled=false` store | A purchase path is offered — the merchant's own product page — instead of no bottom bar at all |
| 2 | Follow it | The merchant's page for *that* product opens, not their homepage |
| 3 | Return | The app returns to the product screen, not to the store home |
| 4 | Open a product in a `cartEnabled=true` store | The add-to-cart bar is offered instead; the two paths never both appear |
| 5 | Check the collection and search screens of the same store | Neither offers an add-to-cart affordance that will not work |
| 6 | Read the wording in Arabic | The purchase action reads as the merchant's shop, not as a generic "open link" |

### Pass criteria

- Every product screen in a LIVE store offers exactly one working way to buy.
- A product screen with no purchase path at all is a FAIL.

### Evidence to capture

- Screenshots of the product screen in both store shapes; the resolved outbound URL.

## `QA-STOREHUB-025` — Cart lines: add, change, and zero removes

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-F1`; `/cart`; `POST|PUT /api/store-hub/stores/{code}/cart/lines` |
| Lane | `Functional` |
| Priority | `P1` |
| Type | Functional / Integration |
| Locale/device matrix | iOS EN and AR |

### Objective

Prove the cart is the merchant's, the app keeps only its id, and quantity changes behave.

### Preconditions and data

- A store with `cartEnabled=true` and at least two purchasable products.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Add a product | A cart is created once; its id is stored, and no line data is persisted locally as the source of truth |
| 2 | Add a second product, then the first again | Lines merge or add per the shop's own rule; totals match the server's response, never a local sum |
| 3 | Raise a quantity | The line and the total update from the response |
| 4 | Set a quantity to zero | The line is removed |
| 5 | Kill and relaunch the app | The cart is recovered from its id; contents match what the shop holds |
| 6 | Add from two stores | The cart screen groups by store; no store's lines appear under another |
| 7 | Add a product that sells out between adding and re-reading | The shopper is told, and the unavailable line cannot proceed to checkout silently |

### Pass criteria

- The server's cart is the only source of truth, and zero removes.

## `QA-STOREHUB-026` — Checkout hands off to the merchant and keeps nothing

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-F2`; `PUT /cart/buyer`; Shopify permalink checkout |
| Lane | `Business` |
| Priority | `P0` |
| Type | Security / Integration |
| Locale/device matrix | iOS EN and AR |

### Objective

Prove checkout opens the merchant's own checkout carrying the cart, and that the buyer's details are
forwarded rather than stored by us.

### Preconditions and data

- A cart with two lines in a `cartEnabled=true` store.
- A signed-in shopper with a name, phone and address on file.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Proceed to checkout | The merchant's checkout opens with the same lines and the same totals |
| 2 | Inspect the request that set the buyer identity | It is sent at checkout time; no buyer row is written to our database |
| 3 | Search our database for the forwarded address and phone | Absent, except where the shopper's own profile already held them |
| 4 | Abandon the checkout and return | The cart survives; nothing is marked ordered |
| 5 | Inspect the checkout URL | It carries no token, no internal id and no personal data in the query string |
| 6 | Check out from a paused or unpublished store | Refused before any checkout opens |
| 7 | Open `/orders` | It states honestly what we can and cannot see of the merchant's orders — no fabricated order list |

### Pass criteria

- Nothing personal is persisted by us at checkout, and the URL carries no personal data.

### Evidence to capture

- The buyer-identity request; the resolved checkout URL; a database search for the forwarded values.

## `QA-STOREHUB-027` — The merchant's own pages

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-G1`; `/store/:code/page/:handle`; `GET /stores/{code}/pages` |
| Lane | `Functional` |
| Priority | `P2` |
| Type | Functional / Localization |
| Locale/device matrix | iOS EN and AR |

### Objective

Prove a merchant's content pages open natively, and that a store reporting none shows no entry
point at all.

### Preconditions and data

- `RAFEEQY_FIXTURE`, whose fixture carries a test links row.
- A store that reports no pages.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open a store that reports pages | The page entries appear where the document places them |
| 2 | Open one | It renders natively — the merchant's content in the phone's own form, not a web frame with breadcrumbs and a site footer |
| 3 | Open a page whose handle contains a slash | It resolves; the route does not truncate at the first segment |
| 4 | Open a store reporting no pages | No empty pages entry and no dead tap target |
| 5 | Open a page with no Arabic version while reading Arabic | The documented fallback renders and is non-empty |
| 6 | Follow a link inside a page | It opens where a shopper would expect and can be returned from |

### Pass criteria

- Pages render natively, missing pages produce no entry point, and nested handles resolve.

## `QA-STOREHUB-028` — A preview token reaches every screen, and no other store

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-G2`; `storePreviewTokenProvider` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Security / Integration |
| Locale/device matrix | iOS EN and AR |

### Objective

Prove the preview token follows the shopper through every store screen of the store it was issued
for, and is never attached to a different store's request.

### Preconditions and data

- A `PREVIEW` store with a valid token, and a second, unrelated store.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open the preview deep link | The store opens |
| 2 | Navigate home → collection → product → search → page → cart | Every request for this store carries the token; none is refused |
| 3 | Navigate to the second store from within the app | Its requests carry no token |
| 4 | Deep-link into the second store with the first store's token in the URL | The token is not honoured for it |
| 5 | Background the app for longer than the token's life and resume | The refusal is a readable "this preview has expired", not a blank screen |
| 6 | Open the preview store while signed out | Preview still works; it is a token, not a session |

### Pass criteria

- Token presence is per-store and complete; no screen of the previewed store is refused.

## `QA-STOREHUB-029` — Theme ETag, 304 and app-version vary

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-G3`; `GET /stores/{code}/theme` |
| Lane | `Functional` |
| Priority | `P2` |
| Type | Performance / Integration |
| Locale/device matrix | `N/A` — API level |

### Objective

Prove the theme is cacheable, revalidates correctly, and does not serve one app version's answer to
another.

### Preconditions and data

- A published store; the ability to send `X-App-Version` and `If-None-Match`.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Read the theme | `200` with an `ETag` and `Vary: X-App-Version` |
| 2 | Re-read with `If-None-Match` set to that ETag | `304` with no body |
| 3 | Re-read with the same ETag but a different `X-App-Version` | Not served from the first version's cache |
| 4 | Save a new document and re-read with the old ETag | `200` with a new ETag |
| 5 | Toggle `cartEnabled` and re-read | The ETag changes — cart availability is part of what is cached |
| 6 | Read with a malformed ETag | `200`, not an error |

### Pass criteria

- The ETag changes whenever the served answer changes, including on `cartEnabled`.

## `QA-STOREHUB-030` — Entering a store from outside the app

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-G4`; external entry; `storeLinkLocation` |
| Lane | `Functional` |
| Priority | `P1` |
| Type | Navigation / Compatibility |
| Locale/device matrix | iOS EN and AR |

### Objective

Prove a store link opens the right screen whether the app was already running or cold-launched.

### Preconditions and data

- A LIVE store; its deep link and its shared web link.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open the deep link with the app already running | The store opens; the previous screen is still behind it |
| 2 | Open it after a cold launch | The store opens directly; not home first and then the store |
| 3 | Open a deep link to a collection and to a product | Each lands on that screen, not on the store home |
| 4 | Open a deep link for an unknown store code | A readable not-found, not a blank store shell |
| 5 | Share a store from inside the app | The shared link is the merchant's own web address, by design |
| 6 | Open the app normally afterwards | The store entry did not leave the app stuck inside that store |

### Pass criteria

- Cold and warm entry land on the same screen; unknown codes fail readably.

## `QA-STOREHUB-031` — The pinned page names the shop, not us

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-G5`; `StorePinController`; `/store/{code}`, its manifest and icon |
| Lane | `Business` |
| Priority | `P2` |
| Type | Functional / Compatibility |
| Locale/device matrix | Mobile Safari and Chrome, EN and AR |

### Objective

Prove that adding a store to the home screen produces the merchant's name and mark, because
browsers read those off the wire and not the DOM.

### Preconditions and data

- A LIVE store with a name and logo; a `DRAFT` store.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Request `/store/{code}` for a LIVE store | Server-rendered HTML naming the shop, with its manifest and icon linked |
| 2 | Fetch the manifest | Its name and icon are the merchant's, not Rafeeky's |
| 3 | Fetch the icon | A real PNG of the merchant's mark, at the size the manifest declares |
| 4 | Add to home screen on iOS and Android | The tile carries the merchant's name and mark |
| 5 | Open the tile | It opens the store, not the app's home |
| 6 | Request `/store/{code}` for a `DRAFT` store | Refused; the draft's name and logo are not served |
| 7 | Request an unknown code | A not-found page, not a shell naming an empty shop |

### Pass criteria

- The pinned identity is the merchant's, and a draft store is not pinnable.

### Evidence to capture

- The raw HTML, the manifest JSON, and a photo of the home-screen tile.

## `QA-STOREHUB-032` — Arabic and large text across every store screen

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-H1`; RTL conventions; text scaling |
| Lane | `UX` |
| Priority | `P1` |
| Type | Localization / UI |
| Locale/device matrix | iOS AR at default and largest text size, with iOS EN as the control |

### Objective

Prove every store screen survives Arabic and the largest text size without clipping, overlap or a
mirrored glyph that now points the wrong way.

### Preconditions and data

- A store with long product titles, a discount, a variant count and a vendor name.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open home, collection, search, product, page, cart and orders in Arabic | Layout mirrors; no horizontal overflow on any screen |
| 2 | Inspect every directional icon | Back, chevrons and carousels point the way the shopper is going |
| 3 | Inspect prices, counts and `−%` | Digits and signs read correctly and are not reversed by the surrounding Arabic |
| 4 | Raise text size to the largest setting | No title, price or button label is clipped or truncated mid-word; rows grow instead |
| 5 | Check every pinned bar and the last row of every scroller | Nothing is drawn under the home indicator |
| 6 | Check tap targets on the product and cart screens | Each is at least 44pt |
| 7 | Look for untranslated strings | None, including empty, loading and error states |

### Pass criteria

- No clipping, no overflow, no untranslated string, nothing under the home indicator, at either text size.

### Evidence to capture

- Screenshots of all seven screens at both text sizes in Arabic.

## `QA-STOREHUB-033` — A section a merchant can select must draw something

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-H2`; `LOGO_BAR`; `_LogoHero`, `_willRender` |
| Lane | `Business` |
| Priority | `P1` |
| Type | Regression |
| Locale/device matrix | iOS EN and AR |

### Objective

Prove no section type can be chosen in the editor and then render nothing in the app.

### Preconditions and data

- A store where `LOGO_BAR` can be selected.
- The list of section types the editor offers, and the list `_willRender` accepts.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Diff the section types the editor offers against those the app will render | The two lists are equal |
| 2 | Select `LOGO_BAR` on a store's home and save | It appears in the saved document |
| 3 | Open that store in the app | Something is drawn for it — the merchant's mark — and not an empty space |
| 4 | Check the two LIVE stores that already have it selected | Both draw it |
| 5 | Repeat steps 2–3 for every other offered section type | Each draws something |
| 6 | Compare against the editor preview | The preview and the app agree about whether it draws |

### Pass criteria

- Every selectable section type renders in the app.

### Automation note

Step 1 is a deterministic test over the two lists and should be automated once the defect is fixed;
it is the cheapest guard against this class of bug returning.
