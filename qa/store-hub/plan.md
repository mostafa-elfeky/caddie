# Store Hub — Scenario Matrix

[Test-flows README](../README.md) · [Coverage traceability](../coverage-traceability.md) ·
[Scenario inventory](../scenario-inventory.md) · [QA template](../templates/test-case-template.md)

Store Hub is the merchant-facing half of the product: a shop owner connects their Shopify store,
lays out its screens, previews it on their own phone, signs off, and shoppers then browse that shop
inside the Rafeeky app. It spans three codebases — the storefront's merchant portal, the shared
store-builder editor, and the Flutter store screens — over one backend document.

Nothing in this surface had a QA case before this matrix. The traceability verifier failed on it:
`Unrecognized Storefront dynamic route(s): merchant/stores/([A-Za-z0-9_-]+)(/design)?`.

## What this surface owns

| Area | Entry points | Source |
|---|---|---|
| Merchant portal | `/merchant`, `/merchant/stores/:code` | `apps/storefront/src/merchant/MerchantPage.tsx` |
| Design editor | `/merchant/stores/:code/design` | `apps/shared/store-builder/src/ui/StoreLayoutEditor.tsx` |
| Partner onboarding | `/partners`, `/partners/shopify-token` | `apps/storefront/src/App.tsx` |
| Merchant API | `/api/merchant/**` | `MerchantController`, `MerchantService` |
| Public hub API | `/api/store-hub/**` | `StoreHubController` |
| Pinned store page | `/store/{code}`, its manifest and icon | `StorePinController` |
| App store screens | `/store/:code` and its children, `/cart`, `/orders` | `apps/mobile/lib/features/store/` |
| Admin store hub | Backoffice `mobile-app` page | `apps/backoffice/src/pages/MobileAppPage.tsx`, `StoreHubAdminController` |

## Scenario groups

| ID | Scenario | Lane | Cases |
|---|---|---|---|
| `HUB-A1` | Connect a shop: validation, reachability, claim conflict | Business | `QA-STOREHUB-001` |
| `HUB-A2` | The Storefront token is write-only | Business | `QA-STOREHUB-002` |
| `HUB-A3` | Connect allowance per merchant and per host | Business | `QA-STOREHUB-003` |
| `HUB-A4` | One merchant cannot reach another merchant's store | Business | `QA-STOREHUB-004` |
| `HUB-B1` | DRAFT → PREVIEW → LIVE, and what each state shows a shopper | Business | `QA-STOREHUB-005` |
| `HUB-B2` | Sign-off pins a hash; editing after it un-matches | Business | `QA-STOREHUB-006` |
| `HUB-B3` | Pause closes the shop without leaving LIVE | Business | `QA-STOREHUB-007` |
| `HUB-C1` | The editor loads, edits, saves and re-reads one document | Functional | `QA-STOREHUB-008` |
| `HUB-C2` | A block offers only controls the app reads | Business | `QA-STOREHUB-009` |
| `HUB-C3` | The editor in Arabic is entirely Arabic | UX | `QA-STOREHUB-010` |
| `HUB-C4` | Text economy: the editor is controls, not prose | UX | `QA-STOREHUB-011` |
| `HUB-C5` | A suggested layout merges by job and never replaces | Business | `QA-STOREHUB-012` |
| `HUB-C6` | The phone preview matches what the app draws | UX | `QA-STOREHUB-013` |
| `HUB-D1` | Admin store list, publish and deep link | Functional | `QA-STOREHUB-014` |
| `HUB-E1` | Store home renders the document in order | Functional | `QA-STOREHUB-020` |
| `HUB-E2` | Collection screen: header, count, filter, empty | Functional | `QA-STOREHUB-021` |
| `HUB-E3` | Store search: idle, results, no results | Functional | `QA-STOREHUB-022` |
| `HUB-E4` | Product screen prices honestly | Business | `QA-STOREHUB-023` |
| `HUB-E5` | A shop with no cart still offers a way to buy | Business | `QA-STOREHUB-024` |
| `HUB-F1` | Cart lines: add, change, zero removes | Functional | `QA-STOREHUB-025` |
| `HUB-F2` | Checkout hands off to the merchant and keeps nothing | Business | `QA-STOREHUB-026` |
| `HUB-G1` | The merchant's own pages | Functional | `QA-STOREHUB-027` |
| `HUB-G2` | A preview token reaches every screen and no other store | Business | `QA-STOREHUB-028` |
| `HUB-G3` | Theme ETag, 304 and app-version vary | Functional | `QA-STOREHUB-029` |
| `HUB-G4` | Entering a store from outside the app | Functional | `QA-STOREHUB-030` |
| `HUB-G5` | The pinned home-screen page names the shop, not us | Business | `QA-STOREHUB-031` |
| `HUB-H1` | Arabic and large text across every store screen | UX | `QA-STOREHUB-032` |
| `HUB-H2` | A selected section that draws nothing | Business | `QA-STOREHUB-033` |

## Known state at authoring time

- `LOGO_BAR` is selectable and draws nothing — `_LogoHero.build` returns `SizedBox.shrink()` and
  `_willRender` excludes it. Two LIVE stores have it selected. `QA-STOREHUB-033` is expected to FAIL
  until that is fixed; it is written as the regression that proves the fix.
- No real Shopify store has `storefront_reads=true`, so `cartEnabled` is false everywhere in
  production and `QA-STOREHUB-024` is the case that says what should happen instead.
- `RAFEEQY_FIXTURE` is ours end to end. Destructive Store Hub steps use it and no other store.

## Cases

- [Merchant portal and design editor](scenarios/merchant-portal-cases.md) — `QA-STOREHUB-001`–`014`
- [App store screens](scenarios/app-store-cases.md) — `QA-STOREHUB-020`–`033`
