# Platform API — Controllers Without a Case

[Platform plan](../plan.md) · [Coverage traceability](../../coverage-traceability.md) ·
[QA template](../../templates/test-case-template.md)

Thirteen Spring controllers shipped without a QA case. These are API-level cases: the locale/device
matrix is `N/A` except where a response carries copy a shopper reads, which is called out per case.

Internal endpoints need `X-Internal-Secret`. A case that reaches one without it, and is served, is a
FAIL on that step regardless of the rest of the case.

## `QA-API-013` — Search by image or barcode, never both, and refunded only when it fails

| Field | Value |
|---|---|
| Requirement/scenario | `ImageSearchController` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Functional / Security / Integration |
| Locale/device matrix | `N/A` — API level |

### Objective

Prove an image search costs the caller once, is refunded only when the provider fails to produce an
answer, and cannot be sent an image and a barcode at the same time. A completed lookup keeps its
charge even when it cannot identify the product.

### Preconditions and data

- An account with a known remaining allowance.
- A photograph that resolves to a product, one that resolves to nothing, and a valid barcode.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Submit an image and a barcode in one request | Refused; nothing is charged |
| 2 | Submit the resolving image | One charge; results returned |
| 3 | Submit the same image again | Charged again only if the search actually ran; a cached answer does not charge twice |
| 4 | Submit the non-resolving image | If the provider completed, the charge is kept even when confidence is zero; if the provider failed, the charge is refunded |
| 5 | Force a mid-flight failure | The allowance is restored; the caller is not billed for our outage |
| 6 | Exhaust the allowance and submit again | Refused with the remaining-allowance reason, before any upload is processed |
| 7 | Submit an oversized or non-image file | Refused with a readable reason; nothing is charged |

### Pass criteria

- The allowance ledger after every step equals the number of searches that actually ran under the
  documented refund rule.

### Evidence to capture

- The allowance value before and after each step.

## `QA-API-014` — Typeahead answers fast and leaks nothing

| Field | Value |
|---|---|
| Requirement/scenario | `ProductTypeaheadController` |
| Lane | `Functional` |
| Priority | `P2` |
| Type | Functional / Performance |
| Locale/device matrix | `N/A` — API level, with EN/AR query strings |

### Objective

Prove suggestions come back quickly, in the caller's language, and contain nothing an anonymous
caller should not see.

### Preconditions and data

- A prefix with many matches, one with none, and one in Arabic.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Query a common prefix | Suggestions return within the documented budget |
| 2 | Query in Arabic | Arabic titles come back where the product has them; no `null` and no key |
| 3 | Query a prefix with no matches | An empty list, not an error |
| 4 | Query with one character, and with a very long string | Both handled; no unbounded scan |
| 5 | Query with SQL and regex metacharacters | Treated as text; no error and no injected behaviour |
| 6 | Inspect a suggestion payload | It carries only what a suggestion needs — no internal id a caller could not otherwise obtain, no unpublished product |
| 7 | Fire many queries in quick succession | Rate limiting or debouncing bounds it; the service stays responsive |

### Pass criteria

- No unpublished data in a suggestion, no error on any input, and the latency budget holds.

## `QA-API-015` — Dupe Finder: reading is free, scanning costs, and the floor holds

| Field | Value |
|---|---|
| Requirement/scenario | `DupeController`; `GET /api/products/{id}/dupes`, `POST /dupes/refresh` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Functional / Security / Integration |
| Locale/device matrix | `N/A` — API level |

### Objective

Prove a cached dupe scan is public and free, a fresh scan is authenticated and quota-gated on both
windows, and no "dupe" is offered that barely saves anything.

### Preconditions and data

- A product with a cached scan, and one without.
- An account with known daily and monthly fresh-scan allowances.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Read a cached scan as a guest | Served, free, and the hit count increments |
| 2 | Request a fresh scan as a guest | Refused as unauthenticated; nothing is scanned |
| 3 | Request a fresh scan signed in | Runs; one unit is spent |
| 4 | Exhaust the daily allowance, then request again | Refused, and the reason names the daily window |
| 5 | Exhaust the monthly allowance while the daily one still has room | Refused, and the reason names the monthly window — both are checked independently |
| 6 | Inspect every returned dupe | Each is in the same product type pool, and each saves at least the documented 3% floor; a candidate under the floor is not returned |
| 7 | Compare a fresh scan with the cached one it replaced | The cache is updated, not duplicated |

### Pass criteria

- Free reads never spend quota, both allowance windows refuse independently, and no returned dupe is
  under the floor.

## `QA-API-016` — Running Cost traces stored readings through one tariff

| Field | Value |
|---|---|
| Requirement/scenario | `EnergyAdminController` |
| Lane | `Business` |
| Priority | `P1` |
| Type | Functional / Integration |
| Locale/device matrix | `N/A` — API level |

### Objective

Prove the administered value is the one EGP/kWh tariff, while appliance readings stay on the
product with their extraction method and evidence; changing the tariff changes only the derived
money figure.

### Preconditions and data

- The current electricity tariff and a product with stored energy attributes.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Read `GET /api/admin/energy/rate` | One positive `rateEgpPerKwh` and its version are returned |
| 2 | Save a valid new rate with the current version | The rate changes; an affected product's kWh stays fixed and its derived EGP figure changes by the same ratio |
| 3 | Inspect a product with extracted energy attributes | The stored reading carries its method/evidence and the shopper response labels the figure as an estimate |
| 4 | Inspect a product with no usable energy attributes | `runningCost` is absent; no number is invented |
| 5 | Save a zero, negative or above-maximum tariff | Refused |
| 6 | Call the admin endpoints without admin rights | Refused; nothing is written |
| 7 | Compare the shopper-side running cost with the stored annual kWh and saved tariff | `egpPerYear = kwhYear × rateEgpPerKwh`, with the displayed monthly rounding derived from it |

### Pass criteria

- Every displayed running cost traces to stored energy attributes and the one saved tariff; nothing is invented.

### Cleanup

- Restore the tariff edited in step 2.

## `QA-API-017` — The price verdict is rendered verbatim and tolerates 2%

| Field | Value |
|---|---|
| Requirement/scenario | `PriceVerdictController`; `GET /api/products/{id}/price-verdict` |
| Lane | `Business` |
| Priority | `P1` |
| Type | Functional / Regression |
| Locale/device matrix | `N/A` for the API; EN/AR on the mobile in-store screen |

### Objective

Prove the verdict line a shopper reads on a shop floor is the server's own sentence, computed from
price history with the documented 2% tolerance.

### Preconditions and data

- A product whose current price is the lowest it has been.
- One within 2% of its lowest, one clearly above, and one with no history.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Read the verdict for the lowest-price product | The lowest-price sentence is returned |
| 2 | Read the one within 2% of its lowest | Still treated as lowest — the tolerance is applied |
| 3 | Read the one clearly above | A sentence that does not claim a low price |
| 4 | Read the one with no history | A sentence that says so; no verdict is fabricated from a single point |
| 5 | Read it signed out | Served — this is a public read, like the price history behind it |
| 6 | Render the verdict on the in-store screen | The server's `text` is shown verbatim; the client does not re-word or re-compute it |
| 7 | Read it in Arabic | The Arabic sentence comes from the server, and no percentage is reversed in RTL |

### Pass criteria

- The client never composes its own verdict, and the tolerance boundary behaves at 2%.

## `QA-API-018` — A rewarded refresh pass is granted once and is bounded

| Field | Value |
|---|---|
| Requirement/scenario | `SearchRefreshGrantController`; `POST|GET /api/internal/search/refresh-grant` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Security / Functional |
| Locale/device matrix | `N/A` — API level |

### Objective

Prove the current authenticated-client trust boundary is bounded: one ad transaction mints at most
one pass, the rolling-day cap holds, and the cooldown wall it lifts closes again afterwards.

### Preconditions and data

- An account at its search-refresh cooldown.
- An authenticated disposable account; the configured daily grant ceiling.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Call the grant endpoint signed out | Refused; no grant row is written |
| 2 | Call it as the authenticated account with a unique `adTransactionId` | One grant is written; the account may refresh once |
| 3 | Use the pass | The refresh runs and the grant is consumed, not left spendable |
| 4 | Replay the identical `adTransactionId` | Reported as a duplicate; no second row or spendable pass is created |
| 5 | Submit unique transaction ids until one exceeds the ceiling | `capped: true`; record exactly how many passes the authenticated client obtained and compare with the configured ceiling |
| 6 | Read the grant state | It reports what is actually spendable now, matching the rows |
| 7 | Wait out the cooldown without a grant | The refresh becomes available on its own; a grant is not required to ever search again |

### Pass criteria

- No pass can be spent twice, and the daily total an unmodified client can obtain never exceeds the
  configured ceiling.

### Automation note

Step 4 documents a known trust boundary — the client's word triggers the grant today. Record the
observed ceiling as the case's number; do not treat "it is bounded" as a pass without it.

## `QA-API-019` — Comparison candidates and backfill produce no fabricated pair

| Field | Value |
|---|---|
| Requirement/scenario | `ComparisonPairCandidateController`, `ComparisonBackfillController` |
| Lane | `Business` |
| Priority | `P1` |
| Type | Functional / Integration |
| Locale/device matrix | `N/A` — API level |

### Objective

Prove imported candidate pairs are distinct comparable names, reverse-order imports collapse onto
one review row, and backfilling an approved pair does not create a duplicate comparison.

### Preconditions and data

- Two comparable product names and usable product URLs; the current candidate and comparison row counts.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Import a pair whose two names are distinct and comparable | One `PENDING` review row is returned with both names and its category |
| 2 | Import the same names in reverse order | The same row is updated; the candidate row count does not increase |
| 3 | Import a self-pair, blank name, blank category or more than 500 pairs | Refused; nothing is written |
| 4 | Approve the row and run `/internal/comparisons/backfill` for its two product inputs | One comparison is created and both stored languages are populated |
| 5 | Run the identical backfill again | The existing comparison is reused; the comparison row count does not move |
| 6 | Inspect the candidate after generation is marked | It references the generated comparison and cannot produce a second review row for `(B,A)` |
| 7 | Call the admin review endpoints without admin rights, and the internal endpoints without the internal secret | Refused; nothing is written |

### Pass criteria

- Reverse-order imports and repeated backfills are idempotent, and invalid/self pairs are refused.

## `QA-API-020` — The AI model catalogue is the allow-list

| Field | Value |
|---|---|
| Requirement/scenario | `AiModelAdminController`; `app.ai_models` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Security / Integration |
| Locale/device matrix | `N/A` — API level |

### Objective

Prove no model outside the catalogue can be used, and that each area's own temperature and model
selection take effect.

### Preconditions and data

- The current `app.ai_models` rows and per-area assignments, recorded for restoration.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Read the catalogue | Every enabled model is listed with its real cost |
| 2 | Assign a catalogued model to one area and save | Requests for that area use it; other areas are unaffected |
| 3 | Assign a model that is not in the catalogue | Refused; the assignment does not persist |
| 4 | Disable a model that is currently assigned | Either the assignment is refused or it falls back to a stated model — never to an unlisted one |
| 5 | Change one area's temperature | Only that area's requests change |
| 6 | Call the admin endpoints without admin rights | Refused |
| 7 | Compare the reported cost with the provider's own | They agree for a completed request |

### Pass criteria

- Every request that reaches a provider names a model that is enabled in the catalogue.

### Cleanup

- Restore every model assignment and temperature recorded in the preconditions.

## `QA-API-021` — Saving a store does not erase what it already had

| Field | Value |
|---|---|
| Requirement/scenario | `StoreConfigAdminController`, `StoreConfigController`; `PUT /api/stores/{id}` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Regression / Integration |
| Locale/device matrix | `N/A` — API level; Backoffice `stores` page for the UI step |

### Objective

Prove that saving a store from the backoffice preserves every field the form does not show. The
endpoint has mixed update semantics: most nulls mean "leave unchanged", while delivery, logo and
market-segment fields are nullable replacements, so the UI must round-trip them.

### Preconditions and data

- A store with a logo, an Arabic name, category routing and flags the edit form does not display.
- A full dump of its row before the edit.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Dump the store row | Recorded |
| 2 | Edit one visible field in the backoffice and save | Only that field changes |
| 3 | Diff the row against step 1 | The logo, Arabic name, routing and every unshown flag are intact |
| 4 | Repeat for a store whose logo was uploaded rather than linked | Still intact |
| 5 | Send a `PUT` omitting one nullable-replacement field and one null-means-unchanged field | The nullable-replacement field clears; the null-means-unchanged field survives, matching `StoreConfigService.update` |
| 6 | Toggle a store flag the form does not expose, then save from the UI again | The toggle survives |
| 7 | Check the store on the shopper side | Logo and name still render |

### Pass criteria

- A UI save changes exactly the fields the admin edited, and nothing else in the row moves.

### Evidence to capture

- The row dump before and after each save.

## `QA-API-022` — Tracking runs and source queries report what actually ran

| Field | Value |
|---|---|
| Requirement/scenario | `AdminPriceTrackingRunsController`, `AdminProductSourceQueryController` |
| Lane | `Functional` |
| Priority | `P2` |
| Type | Functional / Integration |
| Locale/device matrix | `N/A` — API level |

### Objective

Prove the tracking-run and source-query views describe real runs, including their failures.

### Preconditions and data

- A recent tracking run with non-zero outcome counters, and a product with a known source query.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | List recent runs | Each has its true `trigger`, start/end timestamps and aggregate counters; no nonexistent per-provider or outcome field is expected |
| 2 | Inspect a run with unreachable or rejected work | The failure counter is non-zero and is not folded into `recorded` or `confirmedUnchanged` |
| 3 | Reconcile counters for the trigger kind | Sweep counters match their targets; for `SEARCH_TOPUP`, `checked = recorded + confirmedUnchanged + rejected` |
| 4 | Open a product's source query | It names the one query row that produced it; a hand-created product returns `sourceQueryId: null` rather than a fabricated query |
| 5 | Trigger a run and watch it | Its state advances to a terminal state; a run does not stay "running" after the process ends |
| 6 | Call either endpoint without admin rights | Refused |

### Pass criteria

- No run reports a success it did not have, and counts reconcile with written rows.

## `QA-API-023` — The Stripe webhook trusts only the signature

| Field | Value |
|---|---|
| Requirement/scenario | `StripeWebhookController`; `POST /api/billing/stripe/webhook` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Security / Integration / Regression |
| Locale/device matrix | `N/A` — API level |

### Objective

Prove a payment becomes an entitlement only on a correctly signed callback, verified over the exact
bytes Stripe sent, and that a replay grants nothing twice.

### Preconditions and data

- A test-mode Stripe signing secret and a captured raw event body with its `Stripe-Signature`.
- An account with no active subscription.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Post the event with no signature header | `400`; nothing is written to `billing_subscriptions` or `billing_payment_attempts` |
| 2 | Post it with a signature from a different secret | `400`; nothing is written |
| 3 | Alter one byte of the body, keeping the original signature | `400`; nothing is written |
| 4 | Re-serialize the same JSON — same fields, different bytes — and keep the signature | `400`; nothing is written, proving the raw body is what is verified |
| 5 | Post the correctly signed event | The entitlement is granted and both tables are written |
| 6 | Replay the identical signed event | No second grant, no second payment attempt row |
| 7 | Post a correctly signed event of an unhandled type | Accepted without error and without changing an entitlement |
| 8 | Post a correctly signed event with an old timestamp | Refused per the tolerance window |

### Pass criteria

- Only steps 5 and 7 are accepted, and step 5 grants exactly once however many times it is replayed.

### Evidence to capture

- The two billing tables before and after each step.
