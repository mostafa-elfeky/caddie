# Rafeeqy Search — Test Plan (full scenario matrix)

[Scenario inventory](../scenario-inventory.md) · [Strategy](../strategy.md) ·
[Coverage traceability](../coverage-traceability.md) ·
[Detailed best-deal QA regression](scenarios/best-deal-regression.md) ·
[Full journey cases](scenarios/full-journey-cases.md) · [Issues](../issues.md)

Canonical scenario IDs use the `SEARCH-` prefix: table row `E5` is `SEARCH-E5`.

Authoritative test plan for the product-search pipeline. Grounded in
`InternalProductSearchController` (`POST /api/internal/ingestion/product-search`, SSE),
`ProductSearchService` (orchestration/cache/best-deal), `QueryEnrichmentService` (AI query
understanding + fallback), `ProviderPlanningService` (category routing, V80 general stores),
the Python scraper/classifier in `services/product_search` (combined
`/api/internal/scrape/search-and-classify` + rules relevance engine), and `config_store`
(per-store categories, `supports_arabic`, V76 bilingual candidates).

**Environment**
- Backend: `localhost:8080` (bootRun, log `/tmp/rafeeqy.log`). Restart required after Java changes
  AND after `config_store` edits (store config is read at search time but plan settings cache in
  `config_admin` refresh on admin mutation).
- Scraper + combined classifier: Docker `trynbuy-product-scraper` on `:8011` — **this is what the
  backend calls**. Deploy Python changes via `docker cp` + `docker restart trynbuy-product-scraper`
  (NOT the host uvicorn). Secondary container `trynbuy-product-search` on `:8010`.
- Standalone relevance service: host uvicorn on `:8081` (cwd `services/product_search`).
  **Must be started with `DATABASE_URL=postgresql://trynbuy:trynbuy@localhost:5432/trynbuy`** —
  without it, best-deal corrections and click feedback are silently dropped (`/health` shows
  `labeledSamples: 0` when the DB is missing).
- DB: container `basetah-postgres`, user `trynbuy`/`trynbuy`. Search understanding + candidates in
  DB `rafeeqy` schema `app` (`search_queries`, `scraped_search_requests`, `scraped_candidates`,
  `scraped_provider_runs`, `config_store`, `audit_ai_interactions`). ML feedback in DB `trynbuy`
  schema `ingestion` (`score_corrections`, `query_enrichment_signals`).
- Admin API: `POST /api/auth/admin/login` (`admin`/`admin-dev-password`) → Bearer token for
  `/api/admin/ai-settings` (global + per-plan models, `autoBestDealEnabled`, search timeouts).
- Guest quota is tracked by IP with DAILY and MONTHLY windows. Reset for local testing:
  `UPDATE app.user_guest_usage SET fresh_lite_searches_used=0, fresh_heavy_searches_used=0,
  searches_used=0 WHERE usage_date >= date_trunc('month', CURRENT_DATE);`
- Paid proxy: the retry only activates when `SCRAPE_PROXY_URL` is set on the scraper containers.

**Golden benchmark queries** (baselines captured 2026-07-14; compare against Google `hl=ar&gl=eg`
for the same query as the acceptance bar):
1. `غسالة توشيبا 10 كيلو` — HOME/HOME_APPLIANCES; real washers from Kenzz/Amazon/Jumia/BTech;
   El Araby returns Toshiba spare parts only (they no longer sell Toshiba-branded washers).
2. `موبايل سامسونج A55` — COMPUTING/COMPUTING_PHONES; accessory-heavy store results (cases) must
   classify ACCESSORY; A56 must not classify EXACT; 55" TVs must be UNRELATED.
3. `بوتاجاز فريش 5 شعلة` — HOME; 30–40 real Fresh cookers across Kenzz/2B/Amazon/Jumia/BTech
   (10,799–22,999 EGP at baseline) — our coverage beats Google here.

For every scenario record: SSE events (`provider-batch`, `phase1-complete`, `complete`, `error`),
relevant DB rows, and `/tmp/rafeeqy.log` lines (enrichment, classification, best-deal).

---

## A. Query understanding (enrichment)

| # | Scenario | Steps | Expected |
|---|----------|-------|----------|
| A1 | Healthy enrichment (AR) | Fresh Arabic query via SSE; check `app.search_queries` row | `normalized_query` stays Arabic (typo-fixed, ٠-٩→0-9), `normalized_query_en` is a real English rendering, `category_code`/`sub_category_code` valid per `product_search_categories`, `commonness_level` set, `enrichment_timed_out=f` |
| A2 | Native term never lost | Arabic query where the model over-translates | Backstop keeps `normalized_query` Arabic (`QueryEnrichmentService` isArabicQuery guard) |
| A3 | Primary timeout → fallback | Point primary enrichment at a slow/failing model (per-plan settings); fresh query | Fallback provider (`openai/gpt-4o-mini`) serves the enrichment within the extended budget; log line names the provider that served |
| A4 | Late-result persistence | Both primary slow and observe post-timeout completion | Late enrichment is persisted to `search_queries` (row healed: EN form + category present, `enrichment_timed_out` cleared); next identical search reuses it with zero AI calls |
| A5 | Enrichment reuse | Repeat the same query (any casing) | `Reused row enrichment` log; no QUERY_ENRICHMENT audit row added; same `query_id` reused (also matches via `enriched_query_ar` for the Arabic sibling of an English query) |
| A6 | Approved enrichment | Approve a queued enrichment in backoffice, re-search | Reused without AI; approval propagates to new searches |
| A7 | Budget parsing needs a cue | Search `iphone 16` then `لابتوب بحدود 20000` | "16" is NOT treated as max_price; explicit budget cue IS (check `scraped_search_requests.max_price`) |
| A8 | Degraded run flagged | Force enrichment failure (primary+fallback); fresh query | Search proceeds unenriched but request is marked `degraded_classification=true` (V87); labels from this run are NOT served from cache once the query row heals — re-classified on next serve |

## B. Store routing (category dispatch)

| # | Scenario | Steps | Expected |
|---|----------|-------|----------|
| B1 | HOME query routing | Golden query 1; check `scraped_provider_runs` | Only generals (Amazon/Noon/Kenzz) + HOME-scoped stores (BTech/2B/ElAraby/Jumia) dispatched; `selected_by_category` correct; NO computing-only stores (Geeks/AHW/MoreShopping/Ennap) |
| B2 | Phones query routing | Golden query 2 | Category COMPUTING/COMPUTING_PHONES; El Araby excluded; subcategory routing matches parent-category stores |
| B3 | No category (degraded) | Enrichment fully failed | All enabled stores dispatched (documented fallback — acceptable only in degraded mode) |
| B4 | Store-scoped search | `providerCode` set in request (backoffice pick flow) | Only that provider runs; result rows use the scoped canonical slot; never served to the public cache/feeds |
| B5 | Disabled store | Disable a store in `config_store`, search its category | Store not dispatched |
| B6 | Fetch limits by commonness | VERY_COMMON vs NICHE query | `fetch_limit_used` respects the per-store per-commonness limits |

## C. Per-store language & bilingual titles

| # | Scenario | Steps | Expected |
|---|----------|-------|----------|
| C1 | Arabic term to AR stores | Arabic query; check per-provider search terms (logs / provider runs) | `supports_arabic=true` stores (Amazon/Noon/BTech/2B/Kenzz/Jumia/ElAraby) searched with the native Arabic term; English-only stores get `normalized_query_en` |
| C2 | Titles land in the right column | Same search; check `scraped_candidates` | Arabic-scraped titles in `title_ar`... English in `title`; both survive on re-scrape of the other language |
| C3 | Bilingual cache backfill | Search EN first, then the same query AR | Cache hit; only AR-supporting stores missing `title_ar` are re-scraped (backfill), English-only stores not re-queried |
| C4 | English query | Any EN query | `storeQueryNative` null; all stores searched in English |

## D. Relevance classification (the Arabic-critical section)

Direct probe: `POST :8011 /api/internal/relevance/product-candidates` with
`{query, normalizedQuery, brand, productType, candidates:[{providerCode, providerProductRef, title}]}`.

| # | Scenario | Steps | Expected |
|---|----------|-------|----------|
| D1 | Arabic exact product | Query golden 1; Arabic washer titles (Amazon/Kenzz) | EXACT or LIKELY — never UNRELATED (score ≥ ~0.55) |
| D2 | Orthographic folding | Title with `غساله` vs query `غسالة` | Same score class as the canonical spelling |
| D3 | Cross-script brand match | `brand:"Toshiba"` + pure-Arabic title containing `توشيبا` | Brand MATCH (no mismatch penalty); same for فريش/Fresh, سامسونج/Samsung |
| D4 | Accessory guard (AR) | Query golden 2; `جراب ... لموبايل سامسونج جالاكسي A55` | ACCESSORY — never EXACT/LIKELY |
| D5 | Accessory guard (EN) | Query golden 1; `Filter TOSHIBA ... Washing Machine 10 Kg` (50 EGP) | ACCESSORY — never EXACT |
| D6 | Accessory query not self-blocked | Query `جراب ايفون 15` | Case titles classify normally (guard skipped when the query itself is an accessory) |
| D7 | Near-model discrimination | Golden 2; `Samsung Galaxy A56` titles | NOT EXACT (LIKELY/ALTERNATIVE acceptable) |
| D8 | Hard negatives | Golden 2; 55" TVs, pajamas with "a55" | UNRELATED |
| D9 | English regression | Any EN query vs EN titles | Scores unchanged or better vs pre-Arabic-fix baseline |
| D10 | No phantom ranking failures | Any search; check `audit_ai_interactions` CANDIDATE_RANKING | No FAILED rows for empty batches; genuine failures logged loudly. (Historical bug: 1,449 FAILED / 0 SUCCESS ever — corrections went to :8081 which had no candidates to score or no DB) |

## E. Best-deal & ML feedback loop

| # | Scenario | Steps | Expected |
|---|----------|-------|----------|
| E1 | Manual best-deal | `POST .../product-search/{requestId}/best-deal` | LLM re-buckets ALL candidates (matchTypes updated in `scraped_candidates`), `bestDealCandidateId` + runner-ups persisted; winner is a sane cheapest-exact (golden 1 baseline: Jumia 9,305 EGP) |
| E2 | Auto best-deal | Enable `autoBestDealEnabled` for the plan; fresh search | Best-deal fires automatically after phase 1 (log `AI best-deal analysis started`); disable again after testing — production enablement is a product decision |
| E3 | Corrections recorded | After E1/E2: `SELECT count(*), max(created_at) FROM ingestion.score_corrections` (DB `trynbuy`) | Count grows within seconds. If not: check `:8081/health` `labeledSamples` — 0 means DATABASE_URL missing and data is being silently dropped |
| E4 | Manual pick authoritative | Admin pick-offer, then re-run best-deal | Manual pick never recomputed/overwritten |
| E5 | Not-new exclusion, including an AI pick | Use a cheaper `is_new=false` renewed/refurb candidate and a pricier new candidate; make the AI return the renewed candidate as `bestDealCandidateId` | AI pick is rejected; the new candidate is selected and persisted; non-new candidates are absent from runner-ups and never receive the best-deal badge |

## F. Caching, dedup & canonical slots

| # | Scenario | Steps | Expected |
|---|----------|-------|----------|
| F1 | Cache hit | Repeat an identical recent query | Served from cache (`cached=true` batches), same `requestId` (canonical slot per `query_id`+`max_price`), popularity incremented |
| F2 | forceRefresh | Same query with `forceRefresh=true` | Re-scrape; stale candidates replaced; `lastUpdatedAt` bumped |
| F3 | Language not partitioned | EN then AR of the same query | One canonical row serves both (C3 backfill aside); one understanding row (`query_id`) shared |
| F4 | maxPrice keying | Same query ± `maxPrice` | Different cache slots (price is part of the unique key) |
| F5 | Degraded labels never cached-served | A8 flow | On next serve with healed enrichment, candidates re-classified before display |

## G. Blocked providers & deep search

| # | Scenario | Steps | Expected |
|---|----------|-------|----------|
| G1 | Blocked detection | Search while Noon is challenge-blocked | Provider run `FAILED` with note BLOCKED; provider listed in `incompleteProviderCodes` in the final SSE event; other stores unaffected |
| G2 | Paid retry is never a first attempt | Any search where the store answers directly, `SCRAPE_PROXY_URL` set | No "Paid proxy attempt" log line — the cost guard: a working store must cost nothing |
| G3 | Blocked store retried through the proxy | Search a store that is challenge-blocked, with `paid_scrape_fallback=true` on it and the shopper's plan group enabled | `Paid proxy attempt 1/N` then `SUCCEEDED — N bytes` or a `BLOCKED` note after the last attempt; with the URL unset, a clear "SCRAPE_PROXY_URL is unset — skipping" log and the note stays BLOCKED |
| G4 | No wasted bandwidth | A store with genuine NO_RESULTS | Proxy NOT engaged for that store (only BLOCKED classification triggers it) |
| G4b | Store gate is absolute | `paid_scrape_fallback=false`, nightly batch budget | No proxy attempt — batch waives the plan gate, never the store allowlist |
| G5 | In-container probe | `docker exec trynbuy-product-scraper python -c "from app.scrapers.search import noon; print(noon.search('toshiba', language='en', max_results=3, budget='realtime'))"` | Direct scraper behavior observable per store/budget |

## H. Quotas & errors

| # | Scenario | Steps | Expected |
|---|----------|-------|----------|
| H1 | Guest daily limit | Exhaust guest fresh-search quota | SSE `event:error` `data:DAILY_SEARCH_LIMIT_REACHED`; no partial scrape charged |
| H2 | Monthly limit | Daily reset but month exhausted | `MONTHLY_SEARCH_LIMIT_REACHED` |
| H3 | Quota identity | Spoof `userId` in request body | Ignored — identity comes from JWT (guests fall back to IP); `systemProduct`/`backgroundRefresh` reset for HTTP callers |
| H4 | Deep-search budget | search-more-stores on a plan without batch budget | Quota event enforced per plan |

## I. End-to-end benchmark run (release gate)

Run all three golden queries fresh (`forceRefresh=true`), then:
1. Diff per-store coverage + match labels against the recorded baselines (SSE captures under the
   session scratchpad or re-capture with `curl -sN`).
2. `POST .../best-deal` on each; sanity-check the winner (real product, sane price, not an accessory).
3. Open the same query on Google (`hl=ar&gl=eg`) and compare: we must show ≥ the same real products
   for covered stores, correctly grouped (exact matches on top, accessories demoted).
4. Check `audit_ai_interactions` for the three request ids: QUERY_ENRICHMENT SUCCESS,
   CANDIDATE_RANKING no phantom failures, BEST_DEAL SUCCESS.
