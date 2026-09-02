# Store Hub — Merchant Portal and Design Editor

[Store Hub plan](../plan.md) · [Coverage traceability](../../coverage-traceability.md) ·
[QA template](../../templates/test-case-template.md)

Run every case once as `WEB-EN-DESKTOP` and once as `WEB-AR-DESKTOP`. The portal is a shop owner's
tool, so its acceptance bar is not the shopper's: every refusal must be a sentence a shop owner can
act on, and no refusal may name a class, a status code alone, or a stack frame.

Destructive steps run against `RAFEEQY_FIXTURE`. Never submit, pause or publish a real merchant's
store to satisfy a case.

## `QA-STOREHUB-001` — Connecting a shop refuses every bad shop, in the owner's words

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-A1`; `POST /api/merchant/stores/connect` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Functional / Security / Integration |
| Locale/device matrix | EN/LTR and AR/RTL desktop |

### Objective

Prove that a shop is only connected when it is real, reachable and unclaimed, and that each refusal
tells the merchant what to change.

### Preconditions and data

- Signed-in merchant account in good standing (not suspended).
- A reachable Shopify development shop with a valid Storefront API access token.
- `RAFEEQY_FIXTURE` already connected to a *different* merchant account, to trigger the claim conflict.

| Run | Shop address | Token | Expected refusal |
|---|---|---|---|
| A | valid | empty | "a Storefront API access token is required" |
| B | `https://` (no host) | valid | "shop address must be a valid http or https URL" |
| C | unreachable host, and `myshop.example` (no scheme) | valid | "we could not reach this shop: …" |
| D | reachable, password-protected | valid | the shop-is-closed sentence, verbatim from the server |
| E | valid | wrong token | the bad-token sentence, verbatim from the server |
| F | the shop already connected elsewhere | valid | "this shop is already connected to Rafeeky." |
| G | valid | valid | connected |

A scheme-less address is not a malformed one. `MerchantService.normalizeUrl` prepends `https://`
to anything the merchant types without a scheme, deliberately, so `myshop.example` is a shop we
go and knock on — it earns the unreachable sentence of run C, not a refusal about URL shape. The
shape sentence belongs to an address with no host at all, which is what run B now submits; a blank
address answers "shop address is required" instead.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Submit run A | Refusal shown verbatim; no store row is created; the form keeps what was typed |
| 2 | Submit runs B–E in turn | Each refusal is the server's own sentence, not a generic one; no partial store row survives any of them |
| 3 | Submit run F | The claim conflict is refused; the other merchant's store is unchanged and never named beyond its address |
| 4 | Force a 500 from the connect endpoint | The generic line appears instead; no status code, class name or stack text is shown |
| 5 | Submit run G | A store appears in the list as `DRAFT`, `partnerStatus=PENDING`, not published, not approved |
| 6 | Reload `/merchant` | The new store persists with the same code, name and logo read from the shop |

### Pass criteria

- Every refusal in the table appears verbatim and creates no store row.
- Only run G creates a store, and it is created invisible to shoppers (`DRAFT`).
- No console error, duplicate POST, or double-created store on a fast second click.

### Evidence to capture

- The `POST /stores/connect` request and response body for each run.
- `app.config_store` rows before and after run G.

### Cleanup

- Delete the store created by run G, or leave it `DRAFT` and note its code in the run.

## `QA-STOREHUB-002` — The Storefront token is write-only, forever

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-A2`; `MerchantStore.storefrontTokenSet` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Security / Regression |
| Locale/device matrix | EN/LTR desktop; `N/A` for the API assertions |

### Objective

Prove the merchant's Storefront API token never travels back to any client, in any shape, after it
is sent.

### Preconditions and data

- A store connected with a known token value.
- Network capture available for every `/api/merchant/**` response.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Connect a store with a known token | The response carries `storefrontTokenSet: true` and no field holding the token |
| 2 | Grep every `/api/merchant/**` response body in the session for the token substring | Zero matches |
| 3 | Read `GET /stores` and `GET /stores/{code}` | Neither carries a token, a masked token, or a suffix of one |
| 4 | Inspect the rendered portal for a reveal, copy or "show token" affordance | None exists |
| 5 | Attempt to connect the already-claimed shop again with a new token | The claim is refused before the new token is stored; neither token appears in the refusal or any later response. Token replacement is admin-only today; the merchant API has no update-token endpoint |
| 6 | Read the admin store detail in the backoffice | The token is absent there too |

### Pass criteria

- The token appears in exactly one direction: request only.
- A masked or truncated echo is a FAIL, not a partial pass.

### Evidence to capture

- A HAR of the session, and the grep result over it.

## `QA-STOREHUB-003` — Connect attempts are rationed by merchant and by shop

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-A3`; `assertConnectAllowance` |
| Lane | `Business` |
| Priority | `P1` |
| Type | Security / Functional |
| Locale/device matrix | EN/LTR and AR/RTL desktop |

### Objective

Prove that repeated connect attempts are refused before anything is spent, on both the merchant key
and the shop-host key, and that the merchant is told how long to wait.

### Preconditions and data

- Two merchant accounts, `M1` and `M2`; one shop host `H`.
- The configured connect allowance and window.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | From `M1`, exhaust the allowance against `H` with wrong tokens | Each attempt refuses on its own merits until the allowance is gone |
| 2 | Make one more attempt from `M1` against `H` | `429` with a `Retry-After`; the portal shows a wait in the merchant's language, not a raw code |
| 3 | From `M1`, attempt a *different* host immediately | Also refused — the merchant key is exhausted |
| 4 | From `M2`, attempt host `H` immediately | Also refused — the host key is exhausted |
| 5 | Confirm no shop request left the server during steps 2–4 | No outbound Shopify call is made for a refused attempt |
| 6 | Wait out `Retry-After` and retry with a valid token | Connect succeeds |

### Pass criteria

- Both keys refuse independently, the refusal costs no outbound call, and the wait is shown as time.

### Evidence to capture

- Response headers for the refused attempt; server log showing no outbound call.

## `QA-STOREHUB-004` — A merchant reaches only their own store

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-A4`; `requireOwnStore` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Security / Regression |
| Locale/device matrix | EN/LTR desktop; API-level assertions `N/A` |

### Objective

Prove the store code in the URL is never trusted: every merchant endpoint re-checks the link row.

### Preconditions and data

- Merchant `M1` owns `RAFEEQY_FIXTURE`. Merchant `M2` owns a different store.
- `M2`'s session token.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | As `M2`, open `/merchant/stores/RAFEEQY_FIXTURE` | The portal refuses; no name, logo, currency or product of `M1`'s store is rendered |
| 2 | As `M2`, open `/merchant/stores/RAFEEQY_FIXTURE/design` | The editor does not load a document; nothing of `M1`'s layout is drawn, not even briefly |
| 3 | As `M2`, call each of `GET /document`, `PUT /document`, `GET /collections`, `GET /catalog`, `GET /products/{h}`, `GET /products/{h}/recommendations`, `GET /layout/suggestion`, `PUT /plans`, `PUT /paused`, `POST /preview`, `POST /submit` for `RAFEEQY_FIXTURE` | Every one is refused; none mutates `M1`'s store |
| 4 | Re-read `M1`'s store as `M1` | Document hash, status, paused and approved flags are byte-identical to before step 3 |
| 5 | As `M2`, try a lowercase and a URL-encoded form of the code | Same refusal; case folding does not open a door |
| 6 | Sign out and repeat step 3 unauthenticated | Every endpoint refuses as unauthenticated |

### Pass criteria

- All eleven endpoints refuse for a non-owner, and `M1`'s store is provably unchanged.
- A refusal that renders any of the other store's content before refusing is a FAIL.

### Evidence to capture

- The status of each of the ten calls; `M1`'s document hash before and after.

## `QA-STOREHUB-005` — DRAFT, PREVIEW and LIVE each show a shopper the right thing

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-B1`; `StoreStatus`; `previewDeepLink` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Integration / Security |
| Locale/device matrix | EN/LTR and AR/RTL desktop, plus one device for the deep link |

### Objective

Prove a store is invisible until it is published, visible only with a token while previewing, and
public once LIVE — and that the preview link matches that.

### Preconditions and data

- `RAFEEQY_FIXTURE` under merchant control, movable through all three states.
- A signed-out app or a clean `GET /api/store-hub/stores` client.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | With the store `DRAFT`, read `GET /api/store-hub/stores` | The store is absent from the public list |
| 2 | Read its theme with no token | Refused; no sections, name or logo leak |
| 3 | Press *Preview* in the portal | Status becomes `PREVIEW`; a link with a `previewToken` and an expiry is shown |
| 4 | Open the preview deep link on a device | The store opens in the app with the draft layout |
| 5 | Read the theme with the token removed | Refused, while the same read with the token succeeds |
| 6 | Wait past `previewExpiresAt` (or expire the token) and reopen | Refused with a merchant-readable expiry message; a fresh preview issues a new token |
| 7 | Publish to `LIVE`, then read the theme with no token | Succeeds; `previewDeepLink` now returns the plain `rafeeqy:///store/{code}` with no token |
| 8 | Press *Preview* on the LIVE store | Refused with the "a live store is already visible" sentence; status stays `LIVE` |

### Pass criteria

- A `DRAFT` store is unreachable by any client without a token, including its name and logo.
- Preview is a status, not an overlay: the LIVE store cannot be pushed back into it.

### Evidence to capture

- Theme responses for each state; the two deep-link strings.

### Cleanup

- Return `RAFEEQY_FIXTURE` to the state the run started in.

## `QA-STOREHUB-006` — Sign-off pins what the merchant actually saw

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-B2`; `recordMerchantApproval` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Integration / Regression |
| Locale/device matrix | EN/LTR desktop |

### Objective

Prove the publish gate compares the published document to the exact one the merchant approved, so
nothing they did not sign off on can reach a shopper.

### Preconditions and data

- `RAFEEQY_FIXTURE` with a saved draft and a known document hash.
- Backoffice access to attempt the publish.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Save a draft, note its hash, press *Submit for review* | `approved` becomes true and the approval records the merchant's contact email as the signer |
| 2 | Read the store in the portal | It reports itself as approved and awaiting us |
| 3 | Edit one section and save | The store's saved document hash changes; the approval still points at the old hash |
| 4 | Attempt to publish from the backoffice | Publishing the *new* document is refused or requires re-approval; it cannot go LIVE on the strength of the old sign-off |
| 5 | Press *Submit for review* again | The approval re-pins to the current hash and publishing is now allowed |
| 6 | Publish, then edit and save again | The LIVE store keeps serving the published document; the new edit is a draft only |
| 7 | Sign off with a merchant whose contact email is blank | The signer is recorded as `merchant#<id>`, never blank |

### Pass criteria

- An edited-after-approval document cannot be published without a second sign-off.
- The published document a shopper reads never changes because a draft was saved.

### Evidence to capture

- The document hash and approval row at each step.

## `QA-STOREHUB-007` — Pausing closes the shop without demoting it

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-B3`; `paused` |
| Lane | `Business` |
| Priority | `P1` |
| Type | Functional / Integration |
| Locale/device matrix | EN/LTR and AR/RTL desktop, plus one device |

### Objective

Prove pause is a flag and not a status change: the store stays `LIVE` and stays approved, and
un-pausing needs no second publish.

### Preconditions and data

- A `LIVE`, approved, published store the merchant owns.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Toggle *Pause* on | `paused` is true; `status` is still `LIVE`; `approved` and `published` are unchanged |
| 2 | Open the store in the app | The shopper is told the shop is closed for now, in their language; no product, price or cart action is offered |
| 3 | Attempt to add to cart or reach checkout while paused | Refused; no cart is created |
| 4 | Toggle *Pause* off | The shop is immediately browsable again with no re-publish and no new approval |
| 5 | Confirm the document hash across steps 1–4 | Unchanged throughout |
| 6 | Read the public store list while paused | The store is either absent or marked closed — never listed as open and then broken on entry |

### Pass criteria

- Pause never changes status, approval or the document, and never requires re-publishing.

### Evidence to capture

- Store row before/after; the app screen while paused.

## `QA-STOREHUB-008` — The editor loads, edits, saves and re-reads one document

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-C1`; `/merchant/stores/:code/design` |
| Lane | `Functional` |
| Priority | `P0` |
| Type | Functional / Integration |
| Locale/device matrix | EN/LTR and AR/RTL desktop |

### Objective

Prove the design editor round-trips a store document: what is saved is what re-opens, on every page
of the store.

### Preconditions and data

- `RAFEEQY_FIXTURE` with collections and products available for the pickers.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open `/merchant/stores/RAFEEQY_FIXTURE/design` | The document loads once; the page tabs are Home, Collection, Product, Search and Pages |
| 2 | Add a section on Home, choose its collection, reorder it, change one option | The preview updates to match; no request is sent per keystroke |
| 3 | Save | One `PUT /document`; a success state; no duplicate save on a fast second click |
| 4 | Reload the page | Every change survives, in the same order, with the same options |
| 5 | Repeat steps 2–4 on the Collection, Product and Search tabs | Each page's own sections persist and do not appear on another page |
| 6 | Save with the network refused | The failure is a merchant-readable sentence; the editor keeps the unsaved work rather than clearing it |
| 7 | Open the same store in a second tab, save from the first, then save from the second | The second save does not silently discard the first without saying so |

### Pass criteria

- Save → reload is lossless on all five pages, and a failed save never loses work.

### Evidence to capture

- The `PUT /document` body; the document read back after reload.

## `QA-STOREHUB-009` — A block offers only the controls the app reads

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-C2`; `pages.ts` `pageBlocks()` |
| Lane | `Business` |
| Priority | `P1` |
| Type | Functional / Regression |
| Locale/device matrix | EN/LTR desktop |

### Objective

Prove the editor never offers a merchant a control that changes nothing — the rule that a block
earns a control back the day the app reads it, and not before.

### Preconditions and data

- The full built-in block list from `apps/shared/store-builder/src/pages.ts`.
- A device or simulator able to open the same store.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Enumerate every control the editor offers across all five page tabs | Each control's option key is named in the block definition |
| 2 | For each control, change it and save | The corresponding app screen changes in a way a shopper can see |
| 3 | For each control that changes nothing on the app screen | FAIL, recorded with the block key and option name |
| 4 | Enumerate every block marked locked | Its lock line explains why in the merchant's words, and offers no dead toggle beside it |
| 5 | Check a block that has two shapes | Both shapes render distinctly in the app, and the picker's labels match what appears |
| 6 | Re-run step 2 after a fresh app launch (not a hot reload) | The change survives a cold start, so it is stored and not local editor state |

### Pass criteria

- Every offered control has an observable effect in the app; the count of dead controls is zero.

### Evidence to capture

- A table of block key → option → the app screenshot before and after.

## `QA-STOREHUB-010` — The editor in Arabic is entirely Arabic

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-C3`; `editorCopy.ts` `blockText` |
| Lane | `UX` |
| Priority | `P0` |
| Type | Localization / UI / Regression |
| Locale/device matrix | AR/RTL desktop, with EN/LTR as the control |

### Objective

Prove no English survives in the Arabic portal, including the app's own block names, details, notes,
lock lines, control labels and shape names.

### Preconditions and data

- The Arabic portal at `/merchant/stores/RAFEEQY_FIXTURE/design`.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open every page tab in Arabic and read all visible text | No Latin-script UI string appears. Store codes, product handles, model numbers and URLs are the only exceptions and stay logically LTR |
| 2 | Expand every block and every control | Title, detail, note, lock line, each control label and each shape name are Arabic |
| 3 | Compare the block count in Arabic and English | Identical; no block is hidden because it has no Arabic entry |
| 4 | Empty the `blockText` table and reload English | English still renders from the block definitions — the table is an override, not the source |
| 5 | Inspect direction on every row | Layout mirrors; no mixed-direction line and no reversed number, code or percentage |
| 6 | Open the same editor in the English-only backoffice | Unaffected: still English, no missing-key placeholder |

### Pass criteria

- Zero untranslated UI strings in Arabic, and English still works with an empty override table.

### Evidence to capture

- Full-page screenshots of all five tabs in Arabic.

## `QA-STOREHUB-011` — The editor is controls, not prose

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-C4`; editor copy economy |
| Lane | `UX` |
| Priority | `P2` |
| Type | UI |
| Locale/device matrix | EN/LTR and AR/RTL desktop at 1280×800 |

### Objective

Prove the editor's chrome does not push the merchant's own controls off the screen.

### Preconditions and data

- A store with no merchant-added sections yet, and one with several.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open each page tab at 1280×800 | The first interactive control on the page is above the fold on every tab |
| 2 | Count standalone explanatory paragraphs per tab | At most two muted lines; explanation otherwise lives on the block it describes |
| 3 | Measure the longest block detail | It is one line at this width, not a wrapped paragraph |
| 4 | Open a store with no merchant sections | The empty state is a single muted line, not a card |
| 5 | Check the checkboxes and shape pickers | They are drawn in the product's own accent, not the browser default blue |
| 6 | Repeat in Arabic | Same measurements hold; Arabic does not wrap a one-line detail into three |

### Pass criteria

- Every tab's first control is above the fold and no tab carries more than two chrome paragraphs.

### Evidence to capture

- Screenshots at 1280×800 for all five tabs in both languages.

## `QA-STOREHUB-012` — A suggested layout merges by job and never replaces

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-C5`; `suggestLayout`, `mergeSuggestion.ts` |
| Lane | `Business` |
| Priority | `P1` |
| Type | Functional / Integration |
| Locale/device matrix | EN/LTR and AR/RTL desktop |

### Objective

Prove the layout suggestion is a proposal merged into the merchant's document, never a replacement
of it.

### Preconditions and data

- A store with several merchant-authored sections in a deliberate order.
- The document saved and its hash noted.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Note every existing section, its job and its order | Recorded |
| 2 | Request a layout suggestion | A proposal is shown before anything is applied; nothing is saved yet |
| 3 | Apply it | Existing sections are kept; a suggestion for a job that already exists updates that section rather than adding a second one |
| 4 | Count sections by job afterwards | No job appears twice |
| 5 | Decline a suggestion | The document is byte-identical to before the request |
| 6 | Request a suggestion for a shop with no products | An empty or minimal proposal; no crash, and no section referencing a collection the shop does not have |
| 7 | Request it in Arabic | Section labels come back in Arabic; the merged document is otherwise identical to the English merge |

### Pass criteria

- No merchant section is lost or duplicated by a merge, and declining changes nothing.

### Evidence to capture

- The suggestion response; the document before and after the merge.

## `QA-STOREHUB-013` — The phone preview matches what the app draws

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-C6`; `StoreHomePreview.tsx` vs `store_section_registry.dart` |
| Lane | `UX` |
| Priority | `P1` |
| Type | UI / Compatibility |
| Locale/device matrix | EN/LTR and AR/RTL desktop, against iOS EN and AR |

### Objective

Prove the preview a merchant signs off on is the screen a shopper gets, section for section.

### Preconditions and data

- One store with every supported section type present at least once.
- A simulator able to open the same store with a preview token.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Screenshot the editor preview for Home | Recorded |
| 2 | Open the same store on the device with the preview token | Section order, count and type match the preview one-for-one |
| 3 | Compare each section's shape, frame, label and panel | Each option resolves to the same visual decision on both sides |
| 4 | Compare product cards | Price shape, availability wording, discount and vendor visibility agree |
| 5 | Find any section the preview draws that the app does not, or the reverse | FAIL, recorded per section type |
| 6 | Repeat in Arabic | Mirroring matches on both sides |

### Pass criteria

- No section renders in one surface and not the other; per-section option decisions agree.

### Evidence to capture

- Paired screenshots, preview beside device, per page.

## `QA-STOREHUB-014` — Admin store list, publish and deep link

| Field | Value |
|---|---|
| Requirement/scenario | `HUB-D1`; Backoffice `mobile-app`; `StoreHubAdminController` |
| Lane | `Functional` |
| Priority | `P1` |
| Type | Functional / Integration |
| Locale/device matrix | Backoffice desktop only — responsive coverage is `N/A` |

### Objective

Prove the admin side of Store Hub lists stores truthfully and publishes only what may be published.

### Preconditions and data

- Backoffice admin session; `RAFEEQY_FIXTURE` plus at least one `DRAFT` and one `LIVE` store.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open the `mobile-app` page | Every store is listed with its true status; a store with no document reads "No store has a mobile app yet" rather than an empty layout |
| 2 | Open a store with an unpublished draft | It is marked as an unpublished draft, distinct from "not serving" |
| 3 | Use *Open preview* and the preview deep link | Both open the draft; the link carries a token for a non-LIVE store and none for a LIVE one |
| 4 | Publish a store the merchant has signed off on | It goes LIVE and appears in the public store list |
| 5 | Publish a store whose document changed after sign-off | Refused, per `QA-STOREHUB-006` |
| 6 | Open a store with no featured collections configured | The stated empty line appears; no blank panel |
| 7 | Edit a store's layout here, then open it in the merchant portal | The same document — there is no second admin-only layout |

### Pass criteria

- Admin and merchant read one document; publishing respects the sign-off gate.

### Evidence to capture

- The store list; the publish attempt in step 5.
