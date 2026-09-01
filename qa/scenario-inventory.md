# Scenario Inventory and Remaining Queue

This is the scenario-level review document. Full steps and expected results live in each surface plan;
this file answers three questions quickly:

1. What is already protected automatically?
2. What still needs deterministic automation?
3. What must be exercised live or manually before release?

Route/page/controller completeness and locale/device applicability are proven separately in the
[coverage traceability matrix](coverage-traceability.md). The current executable catalog contains
111 unique detailed cases: Chat 16, Search 12, Platform API + Web 36, Mobile 24, and Backoffice 23.

## Status model

| Status | Meaning | Default action |
|---|---|---|
| `AUTOMATED` | Deterministic evidence exists in the normal suite | Keep green; add regressions only when needed |
| `LIVE RETEST` | Fix and deterministic regression exist, deployed behavior not rechecked | Run before closing its issue |
| `PLANNED` | Valuable deterministic proof is missing | Implement in priority order below |
| `PARTIAL` | Backend/lower boundary is automated, UI/device journey remains | Include in the small release gate |
| `MANUAL` | Device, browser permission, live AI/store, or visual behavior | Do not force into the default suite |
| `EXPLORATORY` | Broad checklist for risky changes | Run only the affected group |

## Automated baseline

The named baseline is maintained in [strategy.md](strategy.md):

- `CHAT-01`–`CHAT-08`: greeting, wizard/search state, topic reset and signal suppression, plan action,
  quotas, and session isolation/resume.
- `SEARCH-01`–`SEARCH-12`: bilingual understanding/classification, routing, cache identity, partial
  provider failure, best-deal eligibility/persistence, and quota enforcement.
- `PLATFORM-01`–`PLATFORM-08`: security, catalog, favorites, plans, savings, price notifications,
  focused APIs, and storefront quality gates.
- Storefront Playwright smoke: rendered Chat, wizard transition, fresh-search minimize, quota UI,
  session resume/isolation, RTL, plan creation, and 375 px usability.
- Mobile: radial-menu interaction contract is deterministic; the plan-detail parity flow is executable
  live automation.

## Priority 1 — live regression retests

These scenarios already have deterministic regressions. They remain because the deployed integration
has not been rechecked.

Detailed execution steps: [Chat release regressions](chat/scenarios/release-regressions.md) and
[Search best-deal regression](search/scenarios/best-deal-regression.md).

| Scenario | Surface references | Live setup | Acceptance |
|---|---|---|---|
| Internal Chat markers never render | `CHAT-C8`, `CHAT-K1` | Trigger a real new-product topic switch and capture every SSE event | No complete or partial `[SIGNAL=…]` text appears; state still resets |
| AI cannot crown a non-new offer | `SEARCH-E5` | Search with a cheaper renewed/refurbished offer, then run best deal | Persisted winner and badge are new; non-new item is not a runner-up |
| Canonical quota handling | `CHAT-D5`, `CHAT-I1`, `CHAT-I2`, `SEARCH-H1`, `SEARCH-H2` | Exhaust guest and authenticated daily/monthly limits | Friendly client behavior; canonical code; no charge/scrape after denial |
| FAQ limits use current configuration | `CHAT-B4` | Ask free-plan limits after changing/restoring local tier config | Answer matches current config or safely avoids invented numbers |
| Chat config fetch is shared | `CHAT-A4` | Open both Chat surfaces and inspect network | One in-flight request per language; both consumers receive it |
| Fresh Search minimizes widget | `CHAT-D2`, `CHAT-K3` | Trigger a real uncached Chat search | Results route opens and widget minimizes once |

Issue ownership and closure evidence are in [issues.md](issues.md).

## Priority 2 — missing deterministic scenarios

### Platform and storefront

| Planned ID | Plan reference | Missing proof | Intended automation |
|---|---|---|---|
| `PLATFORM-UI-01` | `PLATFORM-F6` | Representative lazy routes load at runtime without chunk/error-boundary failures | One parameterized Playwright route matrix for pricing, coupons, plans, product/chart, and profile/map |
| `PLATFORM-PY-01` | `PLATFORM-F3` | FastAPI lifespan calls schema setup conditionally and always closes the pool | Focused `with TestClient(app)` lifecycle test |

See [platform/plan.md](platform/plan.md) for the matrix and
[platform/scenarios/remaining-cases.md](platform/scenarios/remaining-cases.md) for the focused queue,
[platform/scenarios/web-en-ar-cases.md](platform/scenarios/web-en-ar-cases.md) for Web routes, and
[platform/scenarios/api-gap-cases.md](platform/scenarios/api-gap-cases.md) for controller-family gaps.

### Mobile

| Planned ID | Plan references | Missing proof | Intended automation |
|---|---|---|---|
| `MOBILE-AUTH-01` | `MOBILE-A1`, `A2`, `A4` | Secure-session restore, protected deep-link resume, and single 401 recovery | Repository/router test with controlled secure storage and API responses |
| `MOBILE-CHAT-01` | `MOBILE-B2`, `B3` | SSE presentation, internal-marker suppression, quota/error recovery | Controlled parser/presenter widget test |
| `MOBILE-SEARCH-01` | `MOBILE-B4` | Provider batches, partial failure, best deal, completion, and one navigation | Controlled search integration/widget test |
| `MOBILE-PLAN-01` | `MOBILE-C2`, `C3`, `C4` | Plan list/create errors, invite links, and refresh reconciliation | Repository/view-model tests plus one router test |
| `MOBILE-DATA-01` | `MOBILE-D1`, `D2`, `E1` | Favorites/notifications optimistic state and EN/AR rendering | Focused view-model and locale widget cases |

See [mobile/plan.md](mobile/plan.md) and
[mobile/scenarios/remaining-cases.md](mobile/scenarios/remaining-cases.md). Complete route/device/locale
journeys are in [mobile/scenarios/en-ar-route-cases.md](mobile/scenarios/en-ar-route-cases.md). Do not
duplicate backend CRUD matrices in Flutter.

### Backoffice

| Planned ID | Plan references | Missing proof | Intended automation |
|---|---|---|---|
| `BACKOFFICE-AUTH-01` | `BACKOFFICE-A1`–`A3` | Bad/valid login, rentals-role restrictions, and concurrent 401 expiry | Controlled browser smoke |
| `BACKOFFICE-CONFIG-01` | `BACKOFFICE-B1`–`B4` | Save/reload and downstream propagation for each configuration family | Start with Chat config; add other families only after defects |
| `BACKOFFICE-NAV-01` | `BACKOFFICE-A4`, `C5`, `D4` | Direct URL, back/forward, heavy-page loading, and one mutation | Parameterized navigation/browser smoke |
| `BACKOFFICE-MOD-01` | `BACKOFFICE-C3` | Moderation decision leaves queue once and retry is idempotent | One controlled approve/reject test |

Backoffice automation should start only after the open lint and bundle findings in
[issues.md](issues.md) are addressed. See [backoffice/plan.md](backoffice/plan.md).
Detailed execution steps are in
[backoffice/scenarios/remaining-cases.md](backoffice/scenarios/remaining-cases.md); every page contract
is in [backoffice/scenarios/page-contract-cases.md](backoffice/scenarios/page-contract-cases.md).

## Priority 3 — partial user journeys

These have meaningful lower-boundary automation but still need a short browser/device pass.

### Platform/storefront

| Scenario | Plan ID | Release check |
|---|---|---|
| Sign-in/profile/address persistence | `PLATFORM-A5` | Sign in, edit, reload, sign out, confirm protected-route behavior |
| Favorite lifecycle in UI | `PLATFORM-B4` | Favorite product, reload `/favorites`, remove it |
| Direct plans UI | `PLATFORM-C5` | Open/create plan, mutate one item, reload without duplicate action |
| Try/Rent service modes | `PLATFORM-D2` | Verify disabled/coming-soon copy and absence of unusable booking CTA |
| Enabled booking | `PLATFORM-D3` | If enabled, complete one booking and open its detail |
| Notification deep link | `PLATFORM-E5` | Trigger price drop, open notification, follow link, mark read |

### Mobile

| Scenario | Plan ID | Execution class |
|---|---|---|
| Real Arabic Chat/Search | `MOBILE-B5` | `MANUAL` live AI/store/device |
| Plan-detail parity flow | `MOBILE-C1` | `LIVE AUTOMATED` with simulator, JWT, backend, and scraper |
| Push in foreground/background/terminated | `MOBILE-D3` | `MANUAL` Firebase/device state |
| Push permission denial/re-enable | `MOBILE-D4` | `MANUAL` operating-system settings |
| Small screen and text scaling | `MOBILE-E2` | `MANUAL` visual/accessibility |
| Offline/slow recovery | `MOBILE-E3` | `MANUAL` network conditioning |
| Background/resume interruption | `MOBILE-E4` | `MANUAL` lifecycle/device |

### Backoffice

| Scenario | Plan ID | Release check |
|---|---|---|
| Admin login/logout | `BACKOFFICE-A1` | Confirm real token restore and logout |
| Product/catalog mutation | `BACKOFFICE-C1` | Create/edit/delete a disposable fixture |
| Coupon/template mutation | `BACKOFFICE-C2` | Save, verify downstream visibility, clean up |
| Rental operation and role | `BACKOFFICE-C4` | Rentals user completes one allowed operation and sees no admin data |

## Exploratory matrices

The full plans remain the source of truth for broad scenarios. They are not all missing automated tests.
Run only affected groups unless doing a major release:

| Surface | Scenario groups | When to run |
|---|---|---|
| [Chat](chat/plan.md) | A–L: entry/config, FAQ, wizard, search/actions, plans, language, sessions, errors, feedback, UX, static audits | Prompt/protocol/config/client changes or major release |
| [Search](search/plan.md) | A–I: enrichment, routing, language, relevance, best deal, cache, blocked/deep search, quotas, golden benchmark | AI/scraper/provider/cache/ranking changes or major release |
| [Platform](platform/plan.md) | A–F: security, catalog, plans, rentals, notifications, usage/quality | Affected domain or release gate |
| [Mobile](mobile/plan.md) | A–E: auth, Chat/Search, plans, notifications, localization/resilience | Mobile feature or SDK/platform change |
| [Backoffice](backoffice/plan.md) | A–D: auth, config, operations, quality | Admin page/config/security change |

## Solo-developer execution order

1. Run the deterministic commands in [strategy.md](strategy.md).
2. Run tests for the changed surface and its direct dependency only.
3. Complete any matching `LIVE RETEST` scenario.
4. Run the small release gate from each changed surface plan.
5. Use exploratory groups only for high-risk or cross-cutting changes.
6. Record failures in [issues.md](issues.md); promote production defects into named regressions.
