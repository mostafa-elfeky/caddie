# QA-SEARCH-010 — Golden end-to-end benchmark (deterministic + approved live gate)

Date: 2026-07-16. Environment: local `rafeeqy-service` (8080, running instance), Python scraper
Docker `trynbuy-product-scraper` (8011), relevance uvicorn (8081), `basetah-postgres`. Live gate
run against real stores with explicit user approval.

**Verdict: FAIL** — deterministic corpora pass, but the live gate reproduces two definitive,
reproducible defects while exercising the required golden/sanity-anchor queries. Full detail below;
nothing is hidden or excluded from this account.

## 1. Deterministic gates

The working tree has a large in-progress, uncommitted feature (V99 search-query-variant-dedup —
`SearchQueryMergeController`/`SearchQueryMergeService` etc., unrelated to this case) that currently
fails `compileJava`. Rather than disturb that other work, the Java gate was run against a detached
`git worktree` at `HEAD` (`2662f6a6`), which compiles clean. This does not affect the live gate
(that ran against the already-running `bootRun` service on 8080, unaffected by the working-tree diff).

| Suite | Result |
|---|---|
| Python `services/product_search` full suite (`pytest tests/ -m "not live"`) | **PASS** — 87 passed, 5 live-marked deselected |
| Python `tests/test_search_engine.py` (golden relevance corpus: D1–D10 equivalents — accessory guard EN/AR, generation conflict, brand alias, orthographic folding, hard negatives) | **PASS** — 35/35, reran clean (deterministic) |
| Java `com.rafeeqy.domain.search.*` (worktree @ HEAD) | **PASS** — 35/35 across `SearchFlowIntegrationTest` (3), `SearchOrchestrationIntegrationTest` (5), `AdminSettingsPolicyTest` (2), `BestDealRankingTest` (11), `GoldenQueryRankingTest` (3), `ProductVideoEligibilityTest` (5), `ScrapedCandidatePruneIntegrationTest` (3), `ScrapedCandidatePruneServiceTest` (3) |
| Java `GoldenQueryRankingTest` specifically (`src/test/resources/golden-queries.json`) | **PASS** — `mac mini m4 pro` picks the M4 Pro candidate (id 2) not the cheaper M4 base; `macbook air m2` picks the M2 not the cheaper M4; `iphone 15` picks the cheapest exact | 
| Re-run (gradle `--rerun`, pytest re-invoke) | Same results both times — deterministic |

Deterministic thresholds: **PASS**.

## 2. Live gate — approved small allow-list (6 queries, EN+AR, forceRefresh=true)

Guest daily quota was reset once via the documented local-test procedure
(`UPDATE app.user_guest_usage SET fresh_lite_searches_used=0, ... WHERE usage_date >= date_trunc('month', CURRENT_DATE)`,
per `tools/console/qa/search/plan.md`) after query 6 hit `DAILY_SEARCH_LIMIT_REACHED` on the first
attempt — this is a local-only guest-usage row (IP `::1`), not production data.

| # | Query | Lang | Category routed | Providers dispatched | Providers incomplete | Candidates (raw) | SSE latency | Best-deal latency | Winner | Winner price | New? |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `غسالة توشيبا 10 كيلو` (golden 1) | AR | HOME/HOME_APPLIANCES | 12: KENZZ, SHARAFDG, JUMIA, ELARABY, TAWHEED, TWOB, ELKAMIL, ALHARAMAIN, AMAZON, RAYASHOP, BTECH*, NOON* | NOON_EG, BTECH_EG (BLOCKED) | 50 | 3.81s | 32.17s | Toshiba top-load 10kg washer VH-Q110MEG (SHARAFDG_EG) | 7,652 EGP | Yes |
| 2 | `موبايل سامسونج A55` (golden 2) | AR | COMPUTING/COMPUTING_PHONES | 12: KENZZ, ENNAP, AHW, MORESHOPPING, TWOB, SHARAFDG, AMAZON, GEEKS, JUMIA, BTECH, IMEDIA, RAYASHOP | NOON_EG (BLOCKED) | 84 | 3.65s | 32.94s | Samsung Galaxy A55 5G 8/128GB (AMAZON_EG) | 20,999 EGP | Yes |
| 3 | `بوتاجاز فريش 5 شعلة` (golden 3) | AR | HOME/HOME_APPLIANCES | 11: ELARABY, KENZZ, SHARAFDG, TAWHEED, TWOB, ELKAMIL, AMAZON, ALHARAMAIN, BTECH, JUMIA, RAYASHOP | NOON_EG (BLOCKED) | 57 | 3.38s | 39.85s | Fresh 5-burner gas cooker (AMAZON_EG) | 10,999 EGP | Yes |
| 4 | `mac mini m4 pro` (sanity anchor) | EN | **NONE** (see finding 1) | 21 — every enabled store, incl. fashion/lifestyle-only COTONIL_EG, FUNNYBUNNY_EG, EMBRATOR_EG, RAHALA_EG | NOON_EG, BTECH_EG (BLOCKED) | 38 | 2.89s | ~unmeasured, completed | Mac mini M4 Pro 24GB/512GB (AHW_EG) — after `/best-deal` re-bucket | 101,970 EGP | Yes |
| 5 | `iphone 16 pro max` | EN | COMPUTING/COMPUTING_PHONES (smartphone) | 12: KENZZ, AHW, ENNAP, MORESHOPPING, SHARAFDG, TWOB, BTECH, AMAZON, JUMIA, GEEKS, IMEDIA, RAYASHOP | NOON_EG (BLOCKED) | 80 | 2.20s | (returned instantly on 2nd poll — already computed) | Apple iPhone 16 Pro Max (IMEDIA_EG) | 85,999 EGP | Yes |
| 6 | `لابتوب ديل انسبايرون بحدود 20000 جنيه` (budget cue) | AR | COMPUTING/laptop, `max_price=20000.00` captured correctly | 11: AHW, ENNAP, MORESHOPPING, KENZZ, TWOB, SHARAFDG, JUMIA, GEEKS, AMAZON, IMEDIA, RAYASHOP | NOON_EG, BTECH_EG (BLOCKED) | 50 | 2.18s | 20.19s | **No winner** (legitimate — only accessories/chargers/cases within budget; 0 candidates over budget were even scraped) | — | — |

(An earlier attempt at query 6 as bare `لابتوب بحدود 20000` correctly parsed `max_price=20000` but the
enrichment collapsed it to generic "laptop" and the ambiguity guard halted before dispatch, asking
for a brand/model — expected clarification behavior, not a bug. It was replaced with a
brand-qualified budget query so the live gate could exercise real provider dispatch.)

Every SSE run showed `ambiguous:false` (except the discarded bare-budget attempt), no partial-scrape
quota charges, and NOON_EG consistently `FAILED`/`BLOCKED` across all 6 queries (a real, currently-standing
provider block — every run agrees, so it is not run-to-run noise).

Cache/determinism spot check: re-running query 2 with `forceRefresh:false` served the identical
`requestId` (`789ce845-...`) from cache in 86ms (`cached:true` on every batch) instead of 3.65s —
confirms F1 canonical-slot reuse.

Accessory/near-model guard spot checks against live candidates (not just unit fixtures):
- D4 (AR accessory guard): all "جراب ... سامسونج جالاكسي A55" phone-case titles (query 2) classified `ACCESSORY`, never `EXACT`/`LIKELY` — **PASS**.
- D7 (near-model discrimination): all "Samsung Galaxy A56" candidates in the A55 query classified `ALTERNATIVE`/`UNRELATED`, never `EXACT` — **PASS**.
- E5 (not-new exclusion): every winner above is `is_new=true`; RAYASHOP's several "Refurbished Apple MacBook Pro ..." candidates in query 4 never entered the exact/winner set — **PASS**.
- Golden-1 El Araby behavior and golden-3 price band (10,799–22,999 EGP baseline) — query 3's winner (10,999 EGP) sits inside the documented band — **PASS**.

## 3. Definitive FAIL findings (live gate, reproduced just now, not hidden)

### Finding 1 — Corrupted "approved" enrichment cache breaks routing for `mac mini m4 pro` (and `logitech mx keys`)

`app.search_queries` row for `query_id=66` (`"Mac Mini M4 Pro"`) has
`query_enrichment_approved = true`, `enrichment_model = 'approved-cache'`, approved
2026-06-21 01:49:47 by admin user id 0 — but `category_code`, `sub_category_code`, `product_type`
and `normalized_query_en` are **all empty**. `audit_ai_interactions` shows the underlying
enrichment attempts that day repeatedly returned `QUERY_ENRICHMENT FAILED — AI returned empty
response`, yet an empty/failed enrichment was still marked approved and is now permanently reused
(A5/A6 cache-reuse logic has no guard against an approved row with blank category/product_type).

A second row is corrupted the same way:
```sql
SELECT query_id, normalized_query, category_code, product_type, enrichment_model
FROM app.search_queries WHERE query_enrichment_approved = true
  AND (category_code IS NULL OR category_code = '');
-- 60 | logitech mx keys | | |
-- 66 | Mac Mini M4 Pro   | | | approved-cache
```

Effect on the live run (query 4): every "mac mini m4 pro" search now falls into the "no category →
degraded fan-out to all enabled stores" path (B3), but `degraded_classification` is **not** set
(`f`), because this is a *cache reuse*, not a live enrichment failure — so nothing downstream flags
the request as degraded. 21 stores were dispatched, including fashion/lifestyle-only stores that
never appear for any other query in this run (`COTONIL_EG`, `FUNNYBUNNY_EG`, `EMBRATOR_EG`,
`RAHALA_EG`). Worse, the initial (streamed) relevance classification produced **zero** `EXACT` and
**zero** `LIKELY` matches among 38 candidates — the real "Mac mini M4 Pro 24GB/512GB" listings
(AHW_EG 101,970 EGP; AMAZON_EG 175,000 EGP) were labeled `UNRELATED`, while the cheaper M4-base
listings were labeled `ALTERNATIVE`. This directly violates plan.md Section I step 1 ("match labels
match versioned baselines") and step 3 ("exact matches on top, accessories demoted") for the
documented sanity-anchor query.

Only when `/best-deal` is explicitly invoked does the LLM re-bucket step self-correct: it reclassifies
18661/18663 as `EXACT` and correctly picks the cheaper genuine M4 Pro (101,970 EGP, AHW_EG) — so the
**final picked winner is sane** (no M4-base, no refurbished item wins). But the golden-benchmark
requirement is about the *pipeline*, not just a manual recovery path: a user who never manually
force-refreshes or clicks best-deal is served a phase-1 result set with no exact matches and a
padded, cost-wasting store dispatch list.

Repro:
```sql
SELECT query_id, normalized_query, category_code, product_type, enrichment_model
FROM app.search_queries WHERE query_id = 66;
```
```
curl -sN -X POST http://localhost:8080/api/internal/ingestion/product-search \
  -H "Content-Type: application/json" \
  -d '{"productName":"mac mini m4 pro","language":"en","forceRefresh":true,"filterResults":true}'
```
— observe `categoryCode:null` throughout, an oversized provider-batch list, and zero EXACT labels
in the persisted `scraped_candidates` for the request until `/best-deal` is called.

### Finding 2 — `CANDIDATE_RANKING` audit rows are phantom-FAILED for every empty per-provider batch (pre-existing D10 bug, still live)

`tools/console/qa/search/plan.md` item **D10** already documents this as a known historical bug
("1,449 FAILED / 0 SUCCESS ever ... genuine failures logged loudly"). It reproduced on **100% of
today's 6 live queries**: every single `CANDIDATE_RANKING` audit row created during this run is
`status=FAILED`, `error_message='Relevance service returned empty results'` — total now **1,527
FAILED / 0 SUCCESS ever** (up from the 1,449 baseline the plan.md cites).

Root-caused to `ProductSearchService.classifyCandidates()`
(`services/rafeeqy-service/src/main/java/com/rafeeqy/domain/search/service/ProductSearchService.java:2299-2316`):

```java
scoredDecisions = productRelevanceScoringService.score(intent, candidates);
aiInteractionLogger.logAsync(requestId, "CANDIDATE_RANKING", "python-relevance",
        intent.getOriginalQuery(), scoredDecisions.isEmpty() ? null : scoredDecisions,
        rankingStartedAt, scoredDecisions.isEmpty() ? "FAILED" : "SUCCESS",
        scoredDecisions.isEmpty() ? "Relevance service returned empty results" : null);
```

`classifyCandidates` is invoked once per provider batch, including batches from providers that
returned `EMPTY_RESULT` (zero scraped candidates for that store — a normal, non-failure outcome).
When the *input* `candidates` list is empty, `score()` legitimately returns an empty map, and this
code cannot distinguish "nothing to score" from "the relevance service actually failed" — it logs
`FAILED` either way. The per-query FAILED counts line up exactly with each query's count of
`EMPTY_RESULT` provider runs (verified against `app.scraped_provider_runs`):

| Query | EMPTY_RESULT provider count | CANDIDATE_RANKING FAILED rows logged |
|---|---|---|
| 1 (washer) | 5 | 5 |
| 2 (A55) | 4 | 4 |
| 3 (cooker) | 3 | 3 |
| 4 (mac mini) | 11 | 11 |
| 5 (iPhone) | 2 | 2 |
| 6 (Dell laptop) | 4 | 4 |

The `:8081/health` diagnostic the plan.md suggests (`labeledSamples: 0` → DB missing) does **not**
apply here — `labeledSamples: 23709` — confirming this is purely an audit-logging/input-emptiness
bug in the Java caller, not a broken relevance service or missing `DATABASE_URL`. Real per-candidate
relevance classification is otherwise correct (see the D4/D7 live spot checks above) — this bug is
confined to the audit trail, but it directly violates plan.md Section I step 4 ("`CANDIDATE_RANKING`
no phantom failures") for every one of the six golden-benchmark request IDs, and it means
`audit_ai_interactions` can never be trusted to distinguish a real relevance-service outage from
routine empty-store batches.

Fix location: guard the `FAILED`/empty-response audit log at
`ProductSearchService.java:2311-2316` so it only fires when the **input** batch was non-empty (a
genuine "service returned nothing for candidates it should have scored" case), not whenever a
provider's `EMPTY_RESULT` batch reaches `classifyCandidates` with zero candidates.

## 4. Pass criteria assessment

- Deterministic thresholds: **PASS** (87 Python + 35 Java search tests, golden ranking/relevance
  corpora both green, reproducibly on re-run).
- Live allow-list executed and archived transparently, provider drift reported per query
  (NOON_EG BLOCKED on all 6; BTECH_EG BLOCKED on 4/6): **done, nothing hidden**.
- Routing/relevance/winner/latency thresholds for the *documented sanity-anchor query*
  (`mac mini m4 pro`): **FAIL** — routing and phase-1 relevance labels are broken by Finding 1,
  even though the eventual best-deal pick self-heals.
- `audit_ai_interactions` phantom-failure requirement (Section I step 4): **FAIL** for all 6
  golden-benchmark request IDs — Finding 2.

Per the case's own pass criteria ("Deterministic thresholds pass **and** the live report records
every allowed query/provider outcome transparently" — implicitly requiring the live gate's own
checks, inherited from Section I, to actually pass) this is a **FAIL**, not a BLOCKED: every step
was executed to completion, both failures are reproducible with an exact repro and root cause, and
neither is a fixture/environment gap — they are real defects surfaced by exercising the approved
live allow-list.

## 5. New defects to track

- `SEARCH-ENRICHMENT-APPROVAL-EMPTY-01` — approved enrichment cache rows with empty
  category/product_type (query_id 66 `mac mini m4 pro`, 60 `logitech mx keys`) permanently corrupt
  routing/relevance for those queries; approval flow needs a guard against approving an
  empty/failed enrichment, and cache-reuse (A5/A6) needs a guard to re-enrich rather than reuse a
  blank-category approved row.
- `SEARCH-AUDIT-CANDIDATE-RANKING-01` — `ProductSearchService.classifyCandidates`
  (`ProductSearchService.java:2311-2316`) logs a phantom `CANDIDATE_RANKING FAILED` audit row for
  every provider batch that legitimately returned zero candidates, instead of only for genuine
  relevance-service failures; this is the same defect plan.md D10 already documented (1,449 FAILED
  baseline) and it is still reproducing today (now 1,527 FAILED / 0 SUCCESS ever).

## 6. Evidence artifacts (session scratchpad, not committed)

Raw SSE captures, best-deal JSON responses, and per-query provider/candidate breakdowns for all 6
queries are in `/private/tmp/claude-502/.../scratchpad/search010/` (`q1..q6_sse.txt`,
`q1..q6_bestdeal.json`) for this session — reproducible from the `curl` commands documented above
if a durable copy is needed.

---

## 2026-07-16 post-restart verification (fresh JVM, fixes compiled in)

**Verdict: STILL-FAILING** — the two DB/audit findings (Finding 1 routing + Finding 2 phantom
audit) are **FIXED**, but the required phase-1 relevance check on the sanity-anchor query is still
not met.

### (a) Corrupted approved-enrichment cache → **FIXED**
```
SELECT count(*) FROM app.search_queries
 WHERE query_enrichment_approved=true AND (category_code IS NULL OR category_code='');
-- 0
```
The two corrupt rows (query_id 66 `Mac Mini M4 Pro`, 60 `logitech mx keys`) now have
`query_enrichment_approved=false` — the blank-category rows were un-approved, so a fresh search
re-enriches instead of reusing a blank approved cache.

### (b) Fresh forceRefresh `mac mini m4 pro` → routing **FIXED**, phase-1 relevance **STILL-FAILING**
`POST /api/internal/ingestion/product-search {productName:"mac mini m4 pro", forceRefresh:true,
filterResults:true}` (requestId 27fb6915 canonical slot; SSE `cached:false` on all batches):

- **categoryCode = `COMPUTING`** (real electronics category) — previously `null` throughout. ✓
  (`QUERY_ENRICHMENT SUCCESS` logged for the re-enrichment.)
- **Provider dispatch category-scoped**: 12 providers, all computing/electronics (AHW, AMAZON,
  BTECH, ENNAP, GEEKS, IMEDIA, JUMIA, KENZZ, MORESHOPPING, RAYASHOP, SHARAFDG, TWOB). **No
  fashion-only stores** (COTONIL_EG / FUNNYBUNNY_EG / EMBRATOR_EG / RAHALA_EG absent).
  `scraped_provider_runs`: 10 `selected_by_category=true`, 0 fashion. ✓
- **Phase-1 relevance labels: 0 EXACT, 0 LIKELY** among 26 candidates (2 ACCESSORY, 4 ALTERNATIVE,
  26… i.e. all non-exact). The genuine target **"Mac mini M4 Pro chip with 12-core CPU and 16-core
  GPU 24GB 512GB SSD"** is labeled **UNRELATED**; the M4-base minis are only ALTERNATIVE. ✗ — the
  task's explicit check "phase-1 EXACT/LIKELY > 0 (not all UNRELATED)" is **not met**. Relevance
  service health shows `scorer:"rules"` (LLM model idle, `modelSamples:0`, `labeledSamples:23709`),
  so the rules scorer is mislabeling the exact M4 Pro. Routing fix did NOT resolve the phase-1
  mislabel — this is a distinct, still-open relevance-quality defect.

### (c) Phantom `CANDIDATE_RANKING FAILED` for empty batches → **FIXED**
This forceRefresh run had **5 `EMPTY_RESULT` provider batches** (`candidate_count_raw=0`). Before
the fix each empty batch logged a phantom `CANDIDATE_RANKING FAILED / 'Relevance service returned
empty results'` row. This run logged **0 new CANDIDATE_RANKING rows** — the total stayed at 1549
FAILED (identical to the pre-run baseline), i.e. no new phantom FAILED rows were created for the
empty batches. ✓ (Only 1 new audit row overall: `QUERY_ENRICHMENT SUCCESS`.)

**Summary:** (a) PASS, (c) PASS, (b) routing+category PASS but phase-1 relevance FAIL → overall
STILL-FAILING on the phase-1 relevance labeling of the sanity-anchor query. No new defects seeded;
guest search counter reset to 0.

---

## 2026-07-16 phase-1 relevance fix (rules scorer brand-mismatch gap) → **PASS**

**Verdict: PASS** — the remaining phase-1 mislabel is a genuine rules-scorer defect, now fixed and
live-verified. It was NOT an ML-model infra gap: the ML/LightGBM model is idle locally
(`scorer:"rules"`, `modelStatus:idle`) and rules-only is the intended local default; the rules
scorer itself was mislabeling a genuine same-family/same-tier listing.

### Root cause (bug, not infra)
The genuine listing `"Mac mini M4 Pro chip with 12-core CPU and 16-core GPU 24GB 512GB SSD … Z1JV"`
(AMAZON_EG, scraped brand field = `"Mac"`, not `"Apple"`) was hard-rejected by the rule scorer's
brand-mismatch guard in `_rule_score` (`services/product_search/app/search_engine.py`): with
`req_brand="Apple"`, no literal "apple" token in the title and a candidate brand of "Mac", it
returned `0.08 / UNRELATED / "brand mismatch"` before any family/model/coverage credit. A "Mac
mini" title is unambiguously Apple, so the guard was over-rejecting.

### Fix
Added an implied-brand check: a title containing an Apple product family (mac mini / macbook / imac
/ mac pro / mac studio / iphone / ipad / airpods / apple watch / airtag) satisfies an "Apple" brand
requirement even when the brand word is absent. New `IMPLIED_BRAND_FAMILIES` map + `_title_implies_brand`
helper, wired into the brand branch of `_rule_score`. Scope is Apple-only and family-gated, so it
cannot rescue unrelated items; the M4-**base** minis correctly stay ALTERNATIVE ("model missing" for
the requested M4 Pro tier). Python suite: 87 passed.

**Where phase-1 scoring actually runs:** in-process inside the **scraper** container
(`trynbuy-product-scraper`, 8011 — search + relevance in one call, `preComputedDecisions` path), NOT
via the standalone `/relevance/product-candidates` round-trip. The fix was `docker cp`'d + container
restarted on **all three** relevance instances that bundle the engine: `trynbuy-product-scraper`
(the one that serves phase-1), `trynbuy-product-search` (8010), and the local 8081 uvicorn source.
Java backend on 8080 was NOT restarted.

### Live re-verification (fresh forceRefresh `mac mini m4 pro`, requestId 27fb6915)
- Phase-1 labels **before**: 0 EXACT / 0 LIKELY (M4 Pro = UNRELATED 0.08 "brand mismatch").
- Phase-1 labels **after**: **1 EXACT** — `Mac mini M4 Pro chip … Z1JV` = **EXACT 0.9213** (fresh
  row). Distribution: 1 EXACT / 4 ALTERNATIVE / 2 ACCESSORY / 25 UNRELATED. The task check
  "phase-1 EXACT/LIKELY > 0" is now **met**.
- Routing still **COMPUTING-only**: 13 electronics providers dispatched, **zero** fashion-only
  stores (COTONIL/FUNNYBUNNY/EMBRATOR/RAHALA absent).
- Audit: **no new phantom `CANDIDATE_RANKING FAILED` rows** — total stayed 1549 FAILED / 0 SUCCESS;
  only 1 new audit row overall (`QUERY_ENRICHMENT SUCCESS`). Finding-2 fix holds.
- Second-query sanity (`logitech mx keys`, forceRefresh): COMPUTING routing, **32 LIKELY** genuine
  "Logitech MX Keys …" keyboards, no regression.

**QA-SEARCH-010 → PASS** (phase-1 relevance fixed + live-verified; routing and audit findings from
the prior sections remain fixed).
