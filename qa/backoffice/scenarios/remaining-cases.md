# Backoffice — Detailed Remaining QA Scenarios

[Backoffice plan](../plan.md) · [Scenario inventory](../../scenario-inventory.md) ·
[Test-case template](../../templates/test-case-template.md)

## `QA-BACKOFFICE-001` — Authentication, rentals-role restriction, and session expiry

| Field | Value |
|---|---|
| Requirement/scenario | `BACKOFFICE-A1`–`A3`; planned `BACKOFFICE-AUTH-01` |
| Priority | P1 |
| Type | Security, browser integration |
| Execution | Planned automation + live role smoke |

### Objective

Verify login, stored-session restoration, least-privilege navigation, logout, and concurrent expiry.

### Preconditions

1. Controlled API fixtures for bad login, admin login, rentals-role login, and 401 responses.
2. Clean local storage before each identity case.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Submit invalid credentials | Login remains visible; generic invalid-credentials error appears; no auth state persists |
| 2 | Submit valid admin credentials and reload | Admin token/role restore and default Products page renders |
| 3 | Sign out and reload | Stored auth is removed and no admin data flashes |
| 4 | Sign in as rentals role | Only Try & Rent navigation is available |
| 5 | Directly visit `/products`, `/settings`, then `/rentals` | Forbidden pages fall back/deny before protected requests; Rentals succeeds |
| 6 | As admin, make multiple concurrent page requests return 401 | Auth clears once and one login surface appears without notification/navigation storm |

### Pass criteria

- Server-verified auth, role filtering, direct-route protection, logout, and concurrent expiry all pass.

## `QA-BACKOFFICE-002` — Chat configuration change propagates and restores

| Field | Value |
|---|---|
| Requirement/scenario | `BACKOFFICE-B1`; planned `BACKOFFICE-CONFIG-01` |
| Priority | P1 |
| Type | Cross-application integration, configuration |
| Execution | Planned controlled automation + live round trip |

### Objective

Verify one bilingual Chat configuration change persists, invalidates cache, reaches both clients, and restores.

### Preconditions

1. Admin account; storefront and backend running.
2. Record current English and Arabic starter/clarification values.

### Test data

| Locale | Temporary value |
|---|---|
| EN | `QA laptop starter <timestamp>` |
| AR | `اقتراح اختبار <timestamp>` |

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open `/chat-config` and edit EN/AR values | Dirty/save state appears; locale fields remain distinct |
| 2 | Save once, including a rapid second click | One mutation succeeds; duplicate save is suppressed |
| 3 | Reload backoffice page | Saved values persist from server |
| 4 | Open/reload storefront Chat in EN then AR | Each locale shows its temporary value; cache invalidated after mutation |
| 5 | Restore original values and save | Original values return on both surfaces |

### Pass criteria

- Save, persistence, cache invalidation, locale isolation, downstream propagation, and cleanup pass.

### Evidence to capture

- Mutation and config-read requests plus before/after screenshots.

## `QA-BACKOFFICE-003` — Store/category configuration controls provider routing

| Field | Value |
|---|---|
| Requirement/scenario | `BACKOFFICE-B2` |
| Priority | P1 |
| Type | Cross-application integration, Search configuration |
| Execution | Planned/live controlled case |

### Objective

Verify saved provider/category configuration controls subsequent Search dispatch without stale or unrelated effects.

### Preconditions

1. Choose a disposable/test provider mapping and record its full original configuration.
2. Use a controlled Search query/category and capture provider-run records.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Disable the chosen store and save | Backoffice reload shows disabled state |
| 2 | Run forced controlled Search | Disabled provider is not dispatched; healthy providers are unchanged |
| 3 | Re-enable but remove the target category and rerun | Provider is not selected for that category unless it is explicitly a general provider |
| 4 | Restore original mapping and rerun | Original routing returns |

### Pass criteria

- Provider planning follows saved configuration with no stale cache or unrelated change.

### Cleanup

- Restore every store/category field exactly.

## `QA-BACKOFFICE-004` — Plan-scoped AI/tier setting affects only intended policy

| Field | Value |
|---|---|
| Requirement/scenario | `BACKOFFICE-B3`, `BACKOFFICE-B4` |
| Priority | P2 |
| Type | Configuration, policy isolation |
| Execution | Planned/live controlled case |

### Objective

Verify plan-scoped AI and tier overrides affect only the intended policy and are safely reversible.

### Preconditions

1. Record global and plan-scoped AI/tier settings.
2. Use two disposable users/plans representing different policy tiers.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Change one plan-scoped model/timeout and save | Reload shows saved override; global/default value is unchanged |
| 2 | Invoke the controlled AI operation for matching plan | Audit metadata names the selected provider/model/setting |
| 3 | Invoke same operation for nonmatching plan | Default/other plan policy remains in effect |
| 4 | Change a harmless local tier limit and query public/user usage config | Public metadata and matching user's policy reflect the change; admin mutation endpoint remains protected |
| 5 | Restore all values | Both operations return to original policy |

### Pass criteria

- Scope isolation, audit trace, validation, authorization, propagation, and restoration pass.

## `QA-BACKOFFICE-005` — Moderation action leaves queue once and retry is idempotent

| Field | Value |
|---|---|
| Requirement/scenario | `BACKOFFICE-C3`; planned `BACKOFFICE-MOD-01` |
| Priority | P2 |
| Type | Functional integration, idempotency |
| Execution | Planned automation |

### Objective

Verify approve/reject mutations leave each moderation queue once and remain safe under retry/failure.

### Test data

| Queue | Decisions |
|---|---|
| Review/comparison/enrichment/short fixture | Approve and reject cases |

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Load queue with controlled pending fixture | Fixture appears once with correct detail/context |
| 2 | Approve fixture with one click | One mutation occurs; fixture leaves pending queue; decision/audit fields persist |
| 3 | Replay same response/retry action | No duplicate side effect or conflicting state occurs |
| 4 | Repeat with reject fixture and reason | Rejection/reason persist and fixture leaves queue once |
| 5 | Force mutation failure | Fixture remains actionable and truthful error/retry appears |

### Pass criteria

- Queue state and audit decision converge exactly once for success/retry/failure.

## `QA-BACKOFFICE-006` — Direct routes and browser history preserve heavy-page state

| Field | Value |
|---|---|
| Requirement/scenario | `BACKOFFICE-A4`, `BACKOFFICE-C5`, `BACKOFFICE-D4`; planned `BACKOFFICE-NAV-01` |
| Priority | P2 |
| Type | Browser navigation, runtime loading |
| Execution | Planned automation |

### Objective

Verify direct URLs, details, reload, browser history, and partial failures preserve the selected page state.

### Preconditions

1. Seed admin auth and controlled success/empty/partial-failure API responses.
2. Fail on page errors and failed JavaScript requests.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Directly load `/catalog-health` | Correct page/empty or data state renders; active navigation matches URL |
| 2 | Navigate to `/ai`, `/shorts`, `/products/{id}`, and rental detail | Each page/detail renders correct fixture without stale prior state |
| 3 | Use browser back then forward | URL, active nav, page state, and selected detail restore consistently |
| 4 | Return partial provider failure on health/deals page | Healthy data stays visible and failed provider is disclosed/retryable |
| 5 | Hard reload a detail URL | Same detail restores or returns explicit not-found; no blank shell |

### Pass criteria

- Direct URL/history/detail/loading/error behavior passes with no runtime error.

## `QA-BACKOFFICE-007` — Product, coupon/template, and rental mutations remain isolated

| Field | Value |
|---|---|
| Requirement/scenario | `BACKOFFICE-C1`, `C2`, `C4` |
| Priority | P2 |
| Type | Manual/live CRUD integration |
| Execution | Partial/manual release case |

### Objective

Verify representative product, coupon/template, and rental mutations persist and remain isolated by role/record.

### Preconditions

1. Disposable admin/rentals accounts and uniquely named fixtures.
2. Record any configuration touched and avoid production data.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Create/edit/filter a disposable product/category/tag | List/detail/API agree and validation blocks invalid input |
| 2 | Create/edit an active coupon and plan template | Storefront/public reads show correct fixture after refresh |
| 3 | Sign in as rentals role and update one rental request | Allowed mutation persists; other admin pages/data remain unavailable |
| 4 | Delete/archive disposable content | Downstream reads no longer expose it according to policy |

### Pass criteria

- Every mutation round-trips exactly once, obeys validation/roles, propagates intentionally, and cleans up.

### Cleanup

- Remove all disposable fixtures and verify no changed configuration remains.

## `QA-BACKOFFICE-008` — Static gate and bundle budget protect the admin surface

| Field | Value |
|---|---|
| Requirement/scenario | `BACKOFFICE-D1`–`D3` |
| Priority | P2 |
| Type | Static analysis, build, performance regression |
| Execution | Blocked by open issues |

### Objective

Turn backoffice lint and bundle size into executable pass/fail gates.

### Preconditions and data

- Install locked workspace dependencies and use the production Backoffice build configuration.
- Record the current lint policy, chunk budget, and open issue state before running the gate.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Run `pnpm --dir apps/backoffice lint` | After `BACKOFFICE-LINT-01`, command finds flat config and exits zero under an explicit warning policy |
| 2 | Run `pnpm --dir apps/backoffice build` | TypeScript/Vite build exits zero |
| 3 | Inspect production route/vendor chunks | Page modules are lazy where appropriate; initial entry is materially below current 1,359.66 kB |
| 4 | Exceed the configured chunk budget intentionally in a controlled check | Build/budget command fails with the oversized chunk name and size |

### Pass criteria

- Static correctness and size regression are enforceable, not advisory console output.
