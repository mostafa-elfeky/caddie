# Product Coverage Traceability

This matrix is the completeness check between shipped entry points and executable QA cases. `CASE`
means a detailed case exists; it does **not** mean the case has been executed or passed. Execution
results belong in Kiwi TCMS and dated reports. Route/controller inventories were read from the current
application sources; update this file in the same change that adds or removes an entry point.

## Execution variants

| Code | Environment | Required use |
|---|---|---|
| `WEB-EN-DESKTOP` | Web, English/LTR, supported desktop browser | Every Storefront and Chat Web case |
| `WEB-AR-DESKTOP` | Web, Arabic/RTL, supported desktop browser | Every Storefront and Chat Web case |
| `WEB-EN-MOBILE` | Web, English/LTR, 375×812 | Responsive/cross-layout cases |
| `WEB-AR-MOBILE` | Web, Arabic/RTL, 375×812 | Responsive/cross-layout cases |
| `MOBILE-EN-ANDROID` | Android app, English/LTR | Every shipped mobile journey |
| `MOBILE-AR-ANDROID` | Android app, Arabic/RTL | Every shipped mobile journey |
| `MOBILE-EN-IOS` | iOS app, English/LTR | Every shipped mobile journey |
| `MOBILE-AR-IOS` | iOS app, Arabic/RTL | Every shipped mobile journey |

Stable IDs, URLs, store/model codes, email addresses, and phone numbers stay logically LTR inside RTL
content. Missing Arabic domain content uses the documented nonblank English fallback; missing UI copy,
validation, error, loading, or empty-state translation is a failure.

## Web Storefront routes

Source: `apps/storefront/src/App.tsx`. Every row runs EN and AR desktop; rows marked `Yes` also run at
375×812. Chat and Search boundary cases supplement the route journey case.

| Shipped route | Primary capability | Detailed QA case(s) | 375×812 | Coverage |
|---|---|---|---:|---|
| `/` | Locale, shell, Home, navigation | `QA-WEB-001` | Yes | CASE |
| `/rafeeqy` → `/rafeeky` | Full Chat, with the legacy spelling redirecting | `QA-CHAT-007`–`014` | Yes | CASE |
| `/search` | Direct/persisted streamed Search | `QA-WEB-004`, `QA-SEARCH-002`–`010` | Yes | CASE |
| `/product/:id` | Product aggregate and actions | `QA-WEB-005` | Yes | CASE |
| `/sign-in` | Authentication and return URL | `QA-WEB-002` | Yes | CASE |
| `/edit-profile` | Profile/address completion | `QA-WEB-002` | Yes | CASE |
| `/my-rentals` | User rental list | `QA-WEB-014` | Yes | CASE |
| `/rentals/:id` | Rental detail/lifecycle | `QA-WEB-014` | Yes | CASE |
| `/book/:id?type=TRY\|RENT` | Booking quote/create | `QA-WEB-014` | Yes | CASE |
| `/plans` | Plan list/create | `QA-WEB-008` | Yes | CASE |
| `/plans/templates` | Template selection | `QA-WEB-008` | Yes | CASE |
| `/plans/:id` | Plan detail/items | `QA-WEB-008`, `QA-WEB-009` | Yes | CASE |
| `/plans/invite/accept?token` | Collaboration invite | `QA-WEB-009` | Yes | CASE |
| `/registry/:slug` | Public registry/reservations | `QA-WEB-010` | Yes | CASE |
| `/u/:id` | Public user/registry profile | `QA-WEB-010` | Yes | CASE |
| `/contact-us` | Contact information/actions | `QA-WEB-013` | Yes | CASE |
| `/privacy-policy` | Privacy content | `QA-WEB-013` | Yes | CASE |
| `/terms-of-use` | Terms content | `QA-WEB-013` | Yes | CASE |
| `/reviews` | Review/short-video feed | `QA-WEB-007` | Yes | CASE |
| `/shorts` | Legacy review-feed alias | `QA-WEB-007` | Yes | CASE |
| `/discover` | Discovery feed | `QA-WEB-003` | Yes | CASE |
| `/category/:id` | Category discovery | `QA-WEB-003` | Yes | CASE |
| `/pricing` | Tier/pricing content and actions | `QA-WEB-013` | Yes | CASE |
| `/favorites` | Saved products | `QA-WEB-011` | Yes | CASE |
| `/compare` | Compare builder/direct query | `QA-WEB-006` | Yes | CASE |
| `/compare/:slug` | Saved comparison | `QA-WEB-006` | Yes | CASE |
| `/coupons` | Eligible coupons | `QA-WEB-003` | Yes | CASE |
| `/picks` | Rafeeqy picks | `QA-WEB-003` | Yes | CASE |
| `/notifications` | Notification/read/deep links | `QA-WEB-012` | Yes | CASE |
| `/try` | Try discovery/booking mode | `QA-WEB-014` | Yes | CASE |
| `/rent` | Rent discovery/booking mode | `QA-WEB-014` | Yes | CASE |
| `/try-rent` | Legacy Try/Rent compatibility route | `QA-WEB-014` | Yes | CASE |
| `/hot-deals` | Price-drop discovery | `QA-WEB-003` | Yes | CASE |
| `/guides` | Guide index | `QA-WEB-017` | Yes | CASE |
| `/guides/:slug` | Guide article, metadata and live figures | `QA-WEB-018`, `QA-WEB-019` | Yes | CASE |
| `/delete-account` | Account deletion | `QA-WEB-020` | Yes | CASE |
| `/upgrade` | Manual wallet upgrade | `QA-WEB-021` | Yes | CASE |
| `/partners` | Partner offer | `QA-WEB-022` | Yes | CASE |
| `/partners/shopify-token` | Storefront token instructions | `QA-WEB-022` | Yes | CASE |
| `/merchant` | Merchant store list and connect | `QA-STOREHUB-001`–`004` | Yes | CASE |
| `/merchant/stores/:code` | One store's lifecycle and settings | `QA-STOREHUB-005`–`007` | Yes | CASE |
| `/merchant/stores/:code/design` | Store design editor | `QA-STOREHUB-008`–`013` | Yes | CASE |
| Unknown/malformed path and parameters | Safe fallback/not-found | `QA-WEB-015` | Yes | CASE |
| All routes | Loading/empty/error/offline and accessibility | `QA-WEB-015`, `QA-WEB-016` | Yes | CASE |

## Mobile routes

Source: `apps/mobile/lib/core/router/app_router.dart`. Every functional row runs on Android and iOS,
in EN/LTR and AR/RTL. `QA-MOBILE-021/022` apply failure, route-stack, lifecycle, adaptive layout, and
accessibility expectations to every row.

| Shipped route | Primary capability | Detailed QA case(s) | Coverage |
|---|---|---|---|
| `/` | Startup, Home, shell | `QA-MOBILE-009` | CASE |
| `/sign-in` | Authentication | `QA-MOBILE-010` | CASE |
| `/profile/complete` | Required profile completion | `QA-MOBILE-010` | CASE |
| `/profile` | Account/profile | `QA-MOBILE-010` | CASE |
| `/profile/edit` | Profile editing | `QA-MOBILE-010` | CASE |
| `/search` | Streamed Search | `QA-MOBILE-013` | CASE |
| `/chat` | Full Chat | `QA-MOBILE-012` | CASE |
| `/products/:id` | Product detail/actions | `QA-MOBILE-014` | CASE |
| `/plans` | Plan list/create | `QA-MOBILE-017` | CASE |
| `/plans/templates` | Templates | `QA-MOBILE-017` | CASE |
| `/plans/:id` | Plan detail/collaboration | `QA-MOBILE-004`, `QA-MOBILE-005`, `QA-MOBILE-017` | CASE |
| `/plans/invite/accept` | Invite authentication/acceptance | `QA-MOBILE-017` | CASE |
| `/favorites` | Saved products | `QA-MOBILE-006`, `QA-MOBILE-019` | CASE |
| `/notifications` | Read state and deep links | `QA-MOBILE-006`, `QA-MOBILE-019` | CASE |
| `/compare` | Comparison | `QA-MOBILE-015` | CASE |
| `/coupons` | Coupon discovery | `QA-MOBILE-011` | CASE |
| `/browse` | Category/deal browsing | `QA-MOBILE-011` | CASE |
| `/price-drops` | Compatibility redirect to Browse | `QA-MOBILE-011` | CASE |
| `/hot-deals` | Compatibility redirect to Browse | `QA-MOBILE-011` | CASE |
| `/rafeeqy-picks` | Curated picks | `QA-MOBILE-011` | CASE |
| `/category/:id` | Compatibility redirect to Browse category | `QA-MOBILE-011` | CASE |
| `/shorts` | Short-video feed | `QA-MOBILE-016` | CASE |
| `/registry/:slug` | Public registry | `QA-MOBILE-018` | CASE |
| `/contact` | Contact content/actions | `QA-MOBILE-020` | CASE |
| `/pricing` | Pricing content/actions | `QA-MOBILE-020` | CASE |
| `/privacy` | Privacy content | `QA-MOBILE-020` | CASE |
| `/terms` | Terms content | `QA-MOBILE-020` | CASE |
| `/deals` | Price-drop tab over Browse | `QA-MOBILE-025` | CASE |
| `/plan` | Plan status and live allowances | `QA-MOBILE-026` | CASE |
| `/plans/templates/:id` | One template's detail | `QA-MOBILE-027` | CASE |
| Unknown/malformed route and parameters | Safe fallback/guard behavior | `QA-MOBILE-022` | CASE |
| Try/Rent list, booking, rental detail | Not shipped in mobile router | N/A — covered on Web by `QA-WEB-014` | N/A |

## Mobile Store Hub routes

Source: `apps/mobile/lib/features/store/routing/store_routes.dart`. These are mounted from
`app_router.dart` but declared in their own file, and are relative to the store root — `/store/:code`
in hub mode, `/` when the app is built as a single merchant's own app. They run on iOS in EN/LTR and
AR/RTL; Android is descoped for this surface.

| Shipped route | Primary capability | Detailed QA case(s) | Coverage |
|---|---|---|---|
| `/store/:code` | Store home, rendered from the merchant's document | `QA-STOREHUB-020` | CASE |
| `collection/:handle` | One collection, filtered and sorted | `QA-STOREHUB-021` | CASE |
| `products` | Every product in the shop | `QA-STOREHUB-021` | CASE |
| `search` | The shop's own search | `QA-STOREHUB-022` | CASE |
| `product/:handle` | Product detail and the purchase path | `QA-STOREHUB-023`, `QA-STOREHUB-024` | CASE |
| `page/:handle(.*)` | The merchant's own content pages | `QA-STOREHUB-027` | CASE |
| `web` | The merchant's site, opened in the app | `QA-STOREHUB-024` | CASE |
| `/cart` | Cross-store cart, grouped by store | `QA-STOREHUB-025` | CASE |
| `/orders` | What we can and cannot see of the merchant's orders | `QA-STOREHUB-026` | CASE |
| All store routes | Preview token, ETag, external entry, Arabic and text scale | `QA-STOREHUB-028`–`032` | CASE |
| `LOGO_BAR` section | Selectable in the editor, draws nothing in the app | `QA-STOREHUB-033` | CASE; OPEN DEFECT |


## Mobile global interaction surfaces

Source: `apps/mobile/lib/features/chat/presentation/widgets/`. These surfaces are mounted at the app root
(outside `app_router.dart`) and are reachable from every non-hidden route, so they cannot be traced by the
route table above. They run on Android and iOS in EN/LTR and AR/RTL.

| Shipped surface | Primary capability | Detailed QA case(s) | Coverage |
|---|---|---|---|
| Floating chat head + radial quick-actions | Tap→panel, long-press→5-action ring, edge snap, route hiding | `QA-MOBILE-023` | CASE |
| Compact chat panel + cross-route choreography | Panel continuity, expand/minimize, flight, results nudge, pick bubble | `QA-MOBILE-024` | CASE |
| Companion vs the shopping bar (`_navShellRoutes`) | Exactly one chat head on every bar-drawing route | `QA-MOBILE-028` | CASE |
| Images we host ourselves (`hostedFileUrl`) | A hosted path resolves rather than falling back to a monogram | `QA-MOBILE-029` | CASE |
| App's own screens in Arabic at the largest text size | Mirroring, clipping, safe area, translation | `QA-MOBILE-030` | CASE |

## Backoffice pages

Source: `apps/backoffice/src/App.tsx`. Backoffice is English-only today. Every row is covered for
admin direct URL/reload/history and role restriction by `QA-BACKOFFICE-019`, plus its page contract.

| `ActivePage` / URL | Page contract | Detailed QA case(s) | Coverage |
|---|---|---|---|
| `products` / `/products` | Catalog lifecycle | `QA-BACKOFFICE-009` | CASE |
| `shorts` / `/shorts` | Shorts Manager | `QA-BACKOFFICE-010` | CASE |
| `product-tags` / `/product-tags` | Product tags | `QA-BACKOFFICE-011` | CASE |
| `categories` / `/categories` | Categories/routing | `QA-BACKOFFICE-011` | CASE |
| `rentals` / `/rentals` | Try/Rent operations | `QA-BACKOFFICE-012` | CASE |
| `moderation` / `/moderation` | Review-video moderation | `QA-BACKOFFICE-013` | CASE |
| `catalog-health` / `/catalog-health` | Health/operations | `QA-BACKOFFICE-017` | CASE |
| `plan-templates` / `/plan-templates` | Nested templates | `QA-BACKOFFICE-014` | CASE |
| `users` / `/users` | Users/tier/billing/usage | `QA-BACKOFFICE-015` | CASE |
| `buy-deals` / `/buy-deals` | Buy-deal moderation | `QA-BACKOFFICE-013` | CASE |
| `stores` / `/stores` | Store routing | `QA-BACKOFFICE-011`, `QA-BACKOFFICE-022` | CASE |
| `coupons` / `/coupons` | Coupon configuration | `QA-BACKOFFICE-007`, `QA-API-010` | CASE |
| `comparisons` / `/comparisons` | Comparison moderation | `QA-BACKOFFICE-013` | CASE |
| `locations` / `/locations` | Rental locations | `QA-BACKOFFICE-012` | CASE |
| `enrichments` / `/enrichments` | Enrichment review | `QA-BACKOFFICE-013` | CASE |
| `ai` / `/ai` | AI/provider/training/relevance/cost | `QA-BACKOFFICE-016` | CASE |
| `chat-config` / `/chat-config` | Chat configuration | `QA-BACKOFFICE-002`, `QA-BACKOFFICE-019`, `QA-BACKOFFICE-023` | CASE; OPEN DEFECT |
| `settings` / `/settings` | Store/hours/Try pricing settings | `QA-BACKOFFICE-003`, `QA-BACKOFFICE-012` | CASE |
| `home` / `/home` | Admin dashboard queues | `QA-BACKOFFICE-024` | CASE |
| `support` / `/support` | Support inbox | `QA-BACKOFFICE-025` | CASE |
| `click-stats` / `/click-stats` | Outbound click reporting | `QA-BACKOFFICE-026` | CASE |
| `barcode-scans` / `/barcode-scans` | Barcode scan review | `QA-BACKOFFICE-027` | CASE |
| `duplicate-queries` / `/duplicate-queries` | Search query merge | `QA-BACKOFFICE-028` | CASE |
| `settings-plans` / `/settings-plans` | Tier plans and limits | `QA-BACKOFFICE-029` | CASE |
| `settings-payments` / `/settings-payments` | Manual wallet billing | `QA-BACKOFFICE-029` | CASE |
| `settings-try` / `/settings-try` | Try configuration | `QA-BACKOFFICE-029` | CASE |
| `settings-rent` / `/settings-rent` | Rent configuration | `QA-BACKOFFICE-029` | CASE |
| `mobile-app` / `/mobile-app` | Store Hub admin: list, publish, preview | `QA-STOREHUB-014` | CASE |
| All pages | Async errors/accessibility/responsive | `QA-BACKOFFICE-020`, `QA-BACKOFFICE-021` | CASE |

Current source evidence shows `chat-config` is an `ActivePage` and navigation item but is missing from
`ALL_PAGES`; direct `/chat-config` parsing therefore falls back to the admin default. Track this as
`BACKOFFICE-ROUTE-01` in [issues.md](issues.md); the case is authored but cannot PASS until fixed.

## Backend controller families

Source: Spring controllers under `services/rafeeqy-service/src/main`. Existing automated domain tests
remain the first line of defense. The detailed cases below close manual/integration contract gaps and
are automation candidates; they are not evidence of implementation or a passing run.

| Controller family (current classes) | Contract case(s) | Coverage |
|---|---|---|
| Auth: `AuthController` | `QA-API-001`, `QA-API-012` | CASE |
| AI: `AiSettingsAdminController`, `AiTrainingSamplesAdminController`, `RelevanceAdminController` | `QA-API-008`, `QA-BACKOFFICE-016` | CASE |
| Billing/tiers/users/usage: `BillingController`, `AdminBillingController`, `AdminTierPlanController`, `AdminUserTierController`, `AdminUsersController`, `UserUsageController` | `QA-API-006`, `QA-BACKOFFICE-015` | CASE |
| Chat/session/config: `ChatController`, `RafeeqySessionController`, `ChatConfigAdminController` | `QA-CHAT-007`–`014`, `QA-API-010` | CASE |
| Compare admin/public SEO: `CompareAdminController`, `CompareOgController` | `QA-WEB-006`, `QA-API-002`, `QA-API-010` | CASE |
| Coupons/favorites/notifications/push: `CouponController`, `UserFavoritesController`, `NotificationController`, `PushController` | `QA-WEB-003`, `QA-WEB-011`, `QA-WEB-012`, `QA-MOBILE-019`, `QA-API-010` | CASE |
| Files: `FileController` | `QA-API-007`, `QA-BACKOFFICE-018` | CASE |
| Home/feed/cache: `HomeController`, `StorefrontHomeController`, `StorefrontFeedController`, `AdminHomeCacheController` | `QA-API-002`, `QA-BACKOFFICE-017` | CASE |
| Ingestion/inspection/refresh: `InternalProductSearchController`, `PendingPriceRefreshController`, `SearchInspectionController`, `AdminPriceRefreshController`, `AdminProviderHealthController` | `QA-API-009`, `QA-SEARCH-012`, `QA-BACKOFFICE-017` | CASE |
| Plans/templates/registry/savings: `ShoppingPlanController`, `PlanItemLinkController`, `PlanTemplateController`, `AdminPlanTemplateController`, `RegistryController`, `RegistryOgController`, `SavingsController` | `QA-WEB-008`–`010`, `QA-MOBILE-017`–`018`, `QA-API-004`, `QA-API-010`, `QA-API-012` | CASE |
| Messaging/delivery: `SmsSender`/`TwilioSmsSender`, `EmailSender`/`LoggingEmailSender`, `PhoneNumbers` | `QA-API-012` | CASE |
| Pricing: `PriceSuggestionController`, `RentalDurationPricingController` | `QA-API-003`, `QA-API-005`, `QA-API-011` | CASE; OPEN DEFECT |
| Product/catalog/reviews/deals: `ProductController`, `BrandController`, `AdminProductTagController`, `ProductReviewAdminController`, `BuyDealAdminController` | `QA-API-002`, `QA-API-003`, `QA-API-010` | CASE |
| Rentals: `RentalController`, `RentalRequestController` | `QA-API-005`, `QA-WEB-014` | CASE |
| Search public/admin: `SearchCategoryController`, `SearchCategoryAdminController`, `ProductPreviewController`, `PublicBestDealController`, `VideoSearchController`, `EnrichmentReviewController` | `QA-SEARCH-002`–`010`, `QA-API-002`, `QA-API-003`, `QA-API-009`, `QA-API-010` | CASE |
| SEO: `ProductOgController`, `CompareOgController`, `SitemapController`, `RegistryOgController` | `QA-API-002` | CASE |
| Store/rental configuration: `LocationController`, `SettingsController`, `StoreConfigController`, `StoreHoursController`, `TryPricingController` | `QA-API-005`, `QA-API-010`, `QA-API-011`, `QA-BACKOFFICE-011`–`012`, `QA-BACKOFFICE-022` | CASE; OPEN DEFECT |
| Store Hub merchant/public/admin: `MerchantController`, `StoreHubController`, `StoreHubAdminController`, `StoreThemeAdminController`, `StorePinController` | `QA-STOREHUB-001`–`033` | CASE |
| Store configuration admin: `StoreConfigAdminController` | `QA-API-021`, `QA-BACKOFFICE-011` | CASE |
| Support: `SupportMessageController`, `SupportMessageAdminController` | `QA-BACKOFFICE-025` | CASE |
| Outbound clicks: `OutboundClickTrackController`, `OutboundClickAdminController` | `QA-BACKOFFICE-026` | CASE |
| Barcode: `BarcodeReviewController` | `QA-BACKOFFICE-027` | CASE |
| Query merge: `SearchQueryMergeController` | `QA-BACKOFFICE-028` | CASE |
| Image search: `ImageSearchController` | `QA-API-013` | CASE |
| Typeahead: `ProductTypeaheadController` | `QA-API-014` | CASE |
| Dupes: `DupeController` | `QA-API-015` | CASE |
| Running cost: `EnergyAdminController` | `QA-API-016` | CASE |
| Price verdict: `PriceVerdictController` | `QA-API-017` | CASE |
| Search refresh grants: `SearchRefreshGrantController` | `QA-API-018` | CASE |
| Comparison generation: `ComparisonPairCandidateController`, `ComparisonBackfillController` | `QA-API-019` | CASE |
| AI model catalogue: `AiModelAdminController` | `QA-API-020` | CASE |
| Tracking operations: `AdminPriceTrackingRunsController`, `AdminProductSourceQueryController` | `QA-API-022` | CASE |
| Stripe: `StripeWebhookController` | `QA-API-023` | CASE |

## Cross-cutting quality contracts

| Contract | Web | Mobile | Backoffice | API |
|---|---|---|---|---|
| Authentication, expiry, roles, isolation | `QA-WEB-002` | `QA-MOBILE-010` | `QA-BACKOFFICE-001`, `019` | `QA-API-001` |
| EN/AR content and direction | `QA-WEB-001`, `016` | `QA-MOBILE-009`, `022` | N/A — English-only | `QA-API-002`, `003`, `008` |
| Loading, empty, partial, errors, offline/retry | `QA-WEB-015` | `QA-MOBILE-021` | `QA-BACKOFFICE-020` | `QA-API-005`–`010` by domain |
| Accessibility, responsive layout, lifecycle | `QA-WEB-016`, `QA-CHAT-014` | `QA-MOBILE-022` | `QA-BACKOFFICE-021` | N/A |
| Unsafe URL/content and sensitive-data handling | `QA-WEB-002`, `005`, `006` | `QA-MOBILE-010`, `014` | `QA-BACKOFFICE-018` | `QA-API-001`, `002`, `007` |
| Concurrency, stale response, idempotent retry | `QA-WEB-001`, `008`–`012` | `QA-MOBILE-017`–`019`, `021` | `QA-BACKOFFICE-013`, `017`, `020` | `QA-API-004`–`010` |

## Completeness rule

A coverage review is complete only when:

1. every current Web route, mobile route, Backoffice `ActivePage`, and Spring controller appears above;
2. each shipped client route has EN/AR device variants where localization is supported;
3. every row maps to at least one detailed `QA-*` case or an explicit product-level N/A;
4. QA IDs are unique and every detailed case contains objective, preconditions/data, steps with expected
   results, and pass criteria;
5. all cases import idempotently into Kiwi; and
6. actual PASS/FAIL/BLOCKED results are recorded per applicable execution environment, never inferred
   from the existence of a case.
