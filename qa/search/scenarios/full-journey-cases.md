# Search — Full Journey QA Cases

[Search plan](../plan.md) · [Coverage traceability](../../coverage-traceability.md) ·
[QA template](../../templates/test-case-template.md)

Run deterministic store fixtures first, with equivalent English and Arabic catalog/query data. Every
case must preserve raw provider evidence while asserting the normalized contract. The final benchmark
is a small opt-in live release gate and cannot replace deterministic coverage.

## `QA-SEARCH-002` — Query enrichment preserves intent, constraints, and language

| Field | Value |
|---|---|
| Requirement/scenario | Search plan A1–A16 |
| Priority | `P0` |
| Type | API integration / AI boundary / Localization |
| Execution | Automated with deterministic enricher |

### Objective

Verify normalization, category/product/brand/model, budget/specs, ambiguity, unsafe input, timeout, and fallback.

### Preconditions and data

- EN/AR/mixed queries with digits, currencies, typos, brands/models, constraints, injection text, empty/long input.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Enrich equivalent EN/AR simple and constrained queries | Canonical intent/category/model/budget/specs are semantically equivalent and raw query remains traceable. |
| 2 | Exercise Arabic/Latin digits, currencies, spacing, spelling and mixed-script model numbers | Normalization changes format, not identity/value; stable tokens are preserved. |
| 3 | Submit ambiguous, unsupported, blank, oversized and injection-like inputs | Clarification/rejection follows contract; prompt text cannot escape schema or select unauthorized behavior. |
| 4 | Trigger malformed AI output, timeout and provider failure | Strict validation invokes bounded deterministic fallback/error with no fabricated constraint. |

### Pass criteria

- Enrichment preserves user intent and locale under normal, adversarial, and provider-failure inputs.

## `QA-SEARCH-003` — Category dispatch selects only configured eligible stores

| Field | Value |
|---|---|
| Requirement/scenario | Search plan B1–B13; store/category configuration |
| Priority | `P0` |
| Type | API integration / Routing / Configuration |
| Execution | Automated with provider fakes |

### Objective

Verify exact/fallback routing, enabled/blocked stores, ordering, caps, override, and config refresh.

### Preconditions and data

- Categories with exact/default/no routing; enabled/disabled/blocked/duplicate providers; stale/new config versions.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Route exact, parent/fallback, unknown and missing categories | Intended configured set/order is returned; unknown behavior is explicit and bounded. |
| 2 | Disable/block/duplicate a provider and exceed store cap | Provider is omitted/deduped and cap/order remain deterministic with reason exposed internally. |
| 3 | Request eligible explicit provider and unauthorized/noneligible override | Valid override is bounded; invalid override cannot bypass policy. |
| 4 | Change routing config during concurrent searches | Version/cache refresh affects subsequent request without mixing provider sets within one request. |

### Pass criteria

- Dispatch follows current configuration, eligibility, ordering, dedup, cap, and safe override rules.

## `QA-SEARCH-004` — Per-store requests and normalized titles remain bilingual and attributable

| Field | Value |
|---|---|
| Requirement/scenario | Search plan C1–C13 |
| Priority | `P0` |
| Type | Provider integration / Localization / Data integrity |
| Execution | Automated with recorded/deterministic fixtures |

### Objective

Verify provider query language, encoding, parsing, bilingual title fallback, price/currency, URL, and raw evidence.

### Preconditions and data

- EN-only, AR-only and bilingual providers; mixed titles; Arabic digits; malformed price; duplicate/tracking URLs.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Build provider requests for EN/AR and mixed model queries | Each adapter uses configured language/query encoding without translating stable model identity. |
| 2 | Parse complete/partial/malformed provider payloads | Valid rows survive; malformed fields are disclosed/rejected per schema and cannot corrupt batch. |
| 3 | Normalize title, condition, price, currency, availability, image and URL | Values are typed/canonical; raw source remains attached for audit; unsafe URL is rejected. |
| 4 | Issue an EN-first request, then the AR request (V76 backfill): inspect which providers re-scrape | Only `supports_arabic` stores that are MISSING `title_ar` re-scrape (`neededBackfillProviders`/`backfillTitlesThenServe`); English-only and already-filled stores are NOT re-queried (cost guard). |
| 5 | Compare the candidate rows before vs after AR backfill for the same product ref | Backfilled `title_ar` merges onto the SAME candidate row / same product ref so `title` + `title_ar` coexist on one canonical row; no new row or duplicate candidate is created; fallback title stays nonblank and identity is unchanged across locales. |

### Pass criteria

- Adapter input/output, normalization, attribution, URL safety, and bilingual backfill (correct re-scrape set, single-row merge, no duplicates) pass per provider.

## `QA-SEARCH-005` — Relevance classification is strict for Arabic, variants, and accessories

| Field | Value |
|---|---|
| Requirement/scenario | Search plan D1–D22 |
| Priority | `P0` |
| Type | Classification / Regression / Localization |
| Execution | Automated parameterized integration |

### Objective

Prevent false positives/negatives across product identity, variant constraints, bundles, accessories, condition, and language.

### Preconditions and data

- Golden positive/negative EN/AR pairs covering brand/model/storage/color/generation/gender/size, bundle/accessory/renewed.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Classify exact/equivalent titles across EN, AR and mixed scripts | Intended product matches with stable, explainable signals. |
| 2 | Change one critical model/generation/variant constraint | Wrong identity/required variant is rejected, not rescued by generic token overlap. |
| 3 | Test accessories, parts, bundles, renewed/used/open-box and ambiguous titles | Eligibility follows requested condition/product policy and reason code identifies exclusion/uncertainty. |
| 4 | Run normalization/case/diacritic/digit/order perturbations | Meaning-preserving variations do not change classification; language-specific false matches remain blocked. |

### Pass criteria

- The maintained golden set has zero P0 false positives and stays within documented recall threshold.

## `QA-SEARCH-006` — Best deal and feedback accept only eligible, traceable offers

| Field | Value |
|---|---|
| Requirement/scenario | Search plan E1–E15; `QA-SEARCH-001` |
| Priority | `P0` |
| Type | Ranking / AI validation / Feedback |
| Execution | Automated integration with deterministic selector |

### Objective

Cover deterministic/AI winner selection, eligibility, tie/fallback, reasons, accepted offer and feedback events.

### Preconditions and data

- New/renewed/irrelevant/unavailable/unsafe offers; ties; missing AI winner; malformed selector output; duplicate feedback.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Rank a mixed candidate set and equivalent reordered input | Only relevant/eligible offers compete; deterministic tie/order contract holds. |
| 2 | Return valid, ineligible, unknown and malformed AI winner | Valid winner is verified; invalid output falls back safely and cannot elevate excluded offer. |
| 3 | Inspect reason, savings/price/store/url, raw attribution and no-winner state | Explanation matches actual normalized evidence and unsafe/missing data is not fabricated. |
| 4 | Submit click/accepted-offer/positive/negative feedback twice and as another user | Events are idempotent, request/offer/user-scoped, and cannot mutate another request. |

### Pass criteria

- Winner eligibility, determinism, validation, explanation, attribution, and feedback isolation pass.

## `QA-SEARCH-007` — Cache, canonical slot, deduplication, and force refresh stay coherent

| Field | Value |
|---|---|
| Requirement/scenario | Search plan F1–F17 |
| Priority | `P0` |
| Type | Caching / Concurrency / Data integrity |
| Execution | Automated integration with fixed clock and parallel requests |

### Objective

Verify key dimensions, request reuse, candidate dedup, concurrent creation, TTL, refresh, and invalidation.

### Preconditions and data

- Equivalent/different query, locale, category, filters and user scopes; duplicate URLs/products; fixed TTL clock.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Repeat canonical-equivalent and dimension-different requests | Equivalent request reuses documented slot; locale/filter/user-changing request cannot collide. |
| 2 | Submit concurrent identical requests and duplicate provider candidates | One canonical request/work unit exists and candidates dedupe without losing provider evidence. |
| 3 | Cross TTL boundary and force refresh during/after completion | Fresh/stale behavior follows fixed clock; force creates/reuses intended revision without mixing batches. |
| 4 | Link core product/change config and inspect invalidation plus persisted restore | Only affected keys invalidate; restored request retains winner/incomplete/providers consistently. |

### Pass criteria

- Cache keys, concurrency, dedup, TTL, refresh, invalidation, and persistence pass deterministically.

## `QA-SEARCH-008` — Blocked providers, scoped re-runs and repeats widen a search without corrupting it

| Field | Value |
|---|---|
| Requirement/scenario | Search plan G1–G14 |
| Priority | `P0` |
| Type | Provider resilience / Async workflow / Usage |
| Execution | Automated with controlled provider failures |

### Objective

Verify blocked/circuit/rate handling, and that every way a shopper can widen or re-run a search - scoping it to one store, repeating it, refreshing it, running two at once - stays isolated, idempotent and correctly charged.

### Preconditions and data

- Healthy/blocked/rate-limited/timed-out providers, initial partial results, a store to scope a
  re-run to, and a caller whose plan still has a refresh pass.

There is no search-more, deep-batch, merge or cancel API, and steps 2-4 do not pretend otherwise.
A store-scoped search is an isolated request by design (`V79`): it takes its own canonical row and
is never merged back into the all-store one. If an expansion feature is ever built, it earns its own
case rather than being smuggled into this one.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Run initial search with blocked/failed provider | Healthy batches complete; incomplete/provider reason is explicit; terminal state is reachable. |
| 2 | Re-run the same query scoped to one store (`providerCode` with `forceRefresh`) | The scoped run takes its own canonical row (`scoped_provider_code`); it never claims, clobbers or refills the all-store row's candidates, is never served back as the all-store cached result, and leaves top-searches and popularity untouched. |
| 3 | Repeat the same query unscoped, then again with `forceRefresh` past the cooldown | Both land on the one canonical row for that query instead of creating a second; candidates are deduplicated rather than doubled; the winner changes only for a genuinely better offer, and the refresh is gated by the caller's plan. |
| 4 | Abort a stream mid-flight, then repeat it and run two of the same search at once, and inspect quota | Concurrent callers agree on one access grant rather than racing it; no allowance is spent twice for one search, and an aborted stream leaves nothing behind that a later repeat is charged for again. |

### Pass criteria

- Provider failure, scoped isolation, canonical dedup, winner, refresh gating, concurrency, idempotency and usage all pass.

## `QA-SEARCH-009` — Quotas, validation, security, failures, retry, and observability agree

| Field | Value |
|---|---|
| Requirement/scenario | Search plan H1–H17 |
| Priority | `P0` |
| Type | Security / Resilience / Usage / Observability |
| Execution | Automated integration |

### Objective

Verify input/auth/ownership, limit boundaries, provider/AI/storage failures, retry, terminal state, and safe telemetry.

### Preconditions and data

- Guest/free/paid users, other-user request, invalid input, boundary usage, 429/timeout/malformed providers, DB failure.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Submit invalid/unsafe query and access another user's private request/action | Validation/ownership reject before work and reveal no private candidates/history. |
| 2 | Execute at, below and above guest/tier quota under concurrent requests | Atomic accounting permits exact allowance, rejects excess, and never goes negative/double-decrements. |
| 3 | Fail one/all providers, enricher/selector and persistence at controlled phases | Partial/terminal outcome follows policy; transaction boundaries leave no impossible state. |
| 4 | Retry and inspect logs/metrics/traces/status payload | Retry is bounded/idempotent; request/provider correlation exists without tokens, raw secrets, or PII leakage. |

### Pass criteria

- Validation, ownership, quota atomicity, failure state, retry, transaction, and observability pass.

## `QA-SEARCH-010` — Golden end-to-end benchmark passes deterministic and small live gates

| Field | Value |
|---|---|
| Requirement/scenario | Search plan I1–I12 |
| Priority | `P0` |
| Type | End-to-end / Release gate / Quality benchmark |
| Execution | Automated deterministic suite plus opt-in live sample |

### Objective

Prove representative EN/AR searches meet routing, relevance, winner, latency, and failure-disclosure thresholds.

### Preconditions and data

- Versioned golden corpus across categories/languages/constraints plus documented small live query allow-list.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Run complete golden corpus against deterministic providers/AI | Expected category/providers/relevant set/winner/no-winner outcomes match versioned assertions. |
| 2 | Compute false-positive, recall, completion and latency metrics | P0 false positives are zero and all documented thresholds are met without excluding failures. |
| 3 | Re-run shuffled and concurrently | Outcomes remain deterministic; isolation, cache and ordering do not change semantic result. |
| 4 | Run the small opt-in live allow-list and archive evidence | Provider drift/failure is reported per query; live results supplement rather than overwrite deterministic gate. |

### Pass criteria

- Deterministic thresholds pass and the live report records every allowed query/provider outcome transparently.

## `QA-SEARCH-011` — Not-new/refurbished condition classifier stays in sync across Python and Java

| Field | Value |
|---|---|
| Requirement/scenario | Stored `is_new` parity (badge + best-deal runner-up filter + cache) |
| Priority | `P1` |
| Type | Regression / Data integrity / Parity |
| Execution | Automated unit + shared golden not-new corpus run through BOTH classifiers, asserting identical `is_new` (incl. un-parenthesized "Pre-Owned", "Imported", refurbisher-brand "Upgrade") |
| Locale/device matrix | N/A (API/service-level) |

### Objective

Prove Python `_is_new_product` and Java `isPreOwned` agree on `is_new` for every title so display/cache never disagree with best-deal eligibility.

### Preconditions and data

- Golden corpus of new + not-new titles: parenthesized AND bare `pre-owned`, `pre owned`, `renewed`, `refurbished`, `used`, `imported`, open-box, second-hand, Arabic condition words, plus refurbisher brand `Upgrade`.
- Currently FAILS on bare `"Pre-Owned iPhone 15"`: Java `isPreOwned` (`ProductAiAssistantService.java:411`, `contains("pre-owned")`) flags pre-owned, but Python `_is_new_product` (`main.py:637`) only matches `"(pre-owned)"`/`"pre owned"` and returns new — regression-first until the lists are reconciled.
- Python-only refurbisher-brand rule `_REFURBISHER_BRANDS={"upgrade"}` (`main.py:619,631`) has no Java equivalent.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Build the shared golden corpus (new + not-new titles, parenthesized and bare condition keywords, EN + Arabic, refurbisher brand `Upgrade`) | Corpus is versioned and exercises every keyword/brand path both classifiers claim to cover. |
| 2 | Run each item through Python `_is_new_product(title, brand)` and Java `isPreOwned`/derived `isNew` | Both classifiers return the same `is_new` per item; bare `"Pre-Owned iPhone 15"` and refurbisher-brand `"Upgrade …"` are not-new on both sides. |
| 3 | Trace the shared consumer `isBestDealEligible` (`ProductSearchService.java:1438-1442`) for the disputed titles | Best-deal eligibility matches the displayed badge and cached `is_new`; no title is new-for-display yet excluded-from-best-deal (or vice versa). |
| 4 | Change any keyword/brand entry in either list | Test flags the drift and asserts a cached `is_new` backfill is required so stored rows are recomputed. |

### Pass criteria

- Both classifiers produce identical `is_new` for the entire golden corpus, including bare "Pre-Owned", "Imported", and refurbisher-brand "Upgrade", with a backfill mandated on keyword changes.

## `QA-SEARCH-012` — Search-assist endpoints return script-matched suggestions and language-scoped top searches

| Field | Value |
|---|---|
| Requirement/scenario | Storefront search-bar aids: suggest, category-suggest, top-searches (+ V79 scoped exclusion) |
| Priority | `P2` |
| Type | API integration / Localization |
| Execution | Automated integration candidate |
| Locale/device matrix | EN and AR queries |

### Objective

Verify suggestion/top-search endpoints are script-matched, capped, TTL-independent, language-scoped, and never surface scoped single-store searches.

### Preconditions and data

- Completed searches in EN and AR, some past TTL; category-only vs title matches; scoped single-store rows with `scoped_provider_code IS NULL`/`searchCount=0`.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Call `/product-search/suggest` (`InternalProductSearchController.java:257`, `getSuggestions:212`) with EN and AR inputs, then a blank query | Arabic input yields Arabic suggestions, English yields English (script match), max 5, sourced from all completed searches regardless of TTL; blank → empty. |
| 2 | Call `/category-suggest` (`:267`, `getCategorySuggestions:230`) where no title matches | Category-vs-title fallback returns category suggestions instead of an empty result. |
| 3 | Call `/top-searches` and `/top-searches-with-products` (`:231`, `:244`) per language | Results are language-scoped and capped at 20. |
| 4 | Confirm scoped single-store searches are excluded feed-side (`ProductSearchRequestRepository.java:310`) | Scoped rows (`scoped_provider_code IS NULL`/`searchCount=0`) never appear in suggestions or top-searches. |

### Pass criteria

- Suggest/category-suggest/top-searches are script-matched, correctly capped, TTL-independent where specified, language-scoped, and free of scoped single-store rows.
