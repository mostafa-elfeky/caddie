# Rafeeqy Backoffice — Integration Test Plan

[Scenario inventory](../scenario-inventory.md) · [Strategy](../strategy.md) ·
[Coverage traceability](../coverage-traceability.md) ·
[Detailed remaining QA cases](scenarios/remaining-cases.md) ·
[Page contract cases](scenarios/page-contract-cases.md) · [Issues](../issues.md)

Canonical scenario IDs use the `BACKOFFICE-` prefix: table row `B1` is `BACKOFFICE-B1`.

Authoritative plan for `apps/backoffice`. The administrative surface changes production behavior, so
its highest-value tests prove authentication/roles and one round trip for each configuration family.
It should not duplicate every backend CRUD integration test.

## Environment

- Backoffice: `http://localhost:5174`; backend: `http://localhost:8080`.
- Use dedicated local admin and rentals-role accounts. Never use production data for destructive flows.
- Browser automation should intercept controlled API responses for the default suite. A small local/live
  pass verifies that mutations invalidate caches and affect the storefront/backend as intended.
- Record before/after values and restore changed configuration at the end of every live scenario.

Statuses:

- `PARTIAL` — backend authorization/API behavior is automated; the backoffice UI path is not.
- `PLANNED` — valuable automation is missing.
- `OPEN` — a currently failing verification/performance gate is tracked in
  [issues.md](../issues.md).

## A. Authentication, roles, and navigation

| ID | Status | Scenario | Steps | Expected |
|---|---|---|---|---|
| A1 | PARTIAL | Admin login/logout | Submit bad then valid credentials, reload, log out | Bad credentials stay signed out; valid token restores; logout clears it; server credential checks exist in `SecurityIntegrationTest` |
| A2 | PLANNED | Rentals-role restriction | Sign in as rentals role; directly visit `/products`, `/settings`, and `/rentals` | Only rentals navigation/data is available; forbidden paths fall back to rentals without a protected request |
| A3 | PLANNED | Expired session | Return 401 from a page request and from concurrent requests | Stored auth clears once and one login surface appears without notification storms |
| A4 | PLANNED | History/direct URLs | Navigate between pages, use back/forward, reload a nested product/rental URL | Active page and detail state match the URL; no blank shell or stale selection |

## B. Configuration round trips

| ID | Status | Scenario | Steps | Expected |
|---|---|---|---|---|
| B1 | PLANNED | Chat config propagation | Edit one EN and AR starter/clarification value, save, open storefront Chat, then restore | Mutation succeeds, server cache invalidates, each locale shows the new value once |
| B2 | PLANNED | Store/category routing | Disable a test store or change a category mapping, run a controlled Search, then restore | Provider planning reflects the saved config; unrelated providers are unchanged |
| B3 | PLANNED | AI model/settings policy | Change a plan-scoped model/timeout, invoke the controlled operation, then restore | Saved policy is used for the intended plan only and audit metadata names it |
| B4 | PLANNED | Tier and storefront settings | Change a harmless local tier/settings value, reload affected client, then restore | Validation holds and public/read-only settings update without exposing admin mutation APIs |

## C. Catalog, content, and operations

| ID | Status | Scenario | Steps | Expected |
|---|---|---|---|---|
| C1 | PARTIAL | Product/catalog CRUD | Create/edit/filter/delete a test product/category/tag | UI and API state agree; backend catalog/security tests own the lower-level contract |
| C2 | PARTIAL | Coupon/template CRUD | Create/edit/delete a test coupon and plan template | Storefront-visible data updates after save and disappears after cleanup |
| C3 | PLANNED | Moderation decisions | Approve/reject review, comparison, enrichment, and short fixtures | Item leaves the queue once; decision/audit fields persist; retries are idempotent |
| C4 | PARTIAL | Rental operations | Rentals-role user lists, filters, opens, and updates a request | Only allowed rental actions are shown and persisted; role cannot reach other admin data |
| C5 | PLANNED | Provider health/deals | Load health and deal pages under success, empty, partial failure, and retry | Partial provider failure is visible and does not blank healthy data |

## D. Quality gates

| ID | Status | Scenario | Steps | Expected |
|---|---|---|---|---|
| D1 | OPEN | ESLint gate | Run `pnpm --dir apps/backoffice lint` | Currently exits 2 because ESLint 9 has no flat config; `BACKOFFICE-LINT-01` |
| D2 | PARTIAL | Type/build gate | Run `pnpm --dir apps/backoffice build` | TypeScript and Vite succeed |
| D3 | OPEN | Bundle budget | Inspect production chunks | Current entry is 1,359.66 kB minified; split routes and enforce a budget under `BACKOFFICE-BUNDLE-01` |
| D4 | PLANNED | Critical browser smoke | Run controlled login → page mutation → session-expiry journey | No page/console errors; save fires once; 401 returns to login |

## Missing deterministic flows to add next

Add one Playwright suite with three high-value tests:

1. `BACKOFFICE-AUTH-01`: bad login, valid login, role-restricted navigation, concurrent 401 expiry.
2. `BACKOFFICE-CONFIG-01`: edit/save/reload one Chat configuration value with controlled APIs.
3. `BACKOFFICE-NAV-01`: direct URL plus back/forward across representative heavy pages.

Before adding broad UI coverage, restore the lint gate and route splitting. Backend integration tests
already cover API authorization and most CRUD invariants.

## Commands

```bash
pnpm --dir apps/backoffice lint
pnpm --dir apps/backoffice build
```

Add the browser command here once `BACKOFFICE-AUTH-01` exists.

## Small backoffice release gate

1. Sign in as admin and rentals role; confirm navigation restrictions and logout.
2. Edit and restore one Chat configuration value; verify it on the storefront.
3. Edit and restore one store/category mapping; verify one controlled Search dispatch.
4. Complete one representative product/content mutation and one rental operation.
5. Confirm no console errors and no unintended configuration remains changed.
