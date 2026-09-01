# Mobile — Detailed Remaining QA Scenarios

[Mobile plan](../plan.md) · [Scenario inventory](../../scenario-inventory.md) ·
[Test-case template](../../templates/test-case-template.md)

## `QA-MOBILE-001` — Secure session restore and protected deep-link recovery

| Field | Value |
|---|---|
| Requirement/scenario | `MOBILE-A1`, `MOBILE-A2`, `MOBILE-A4`; planned `MOBILE-AUTH-01` |
| Priority | P1 |
| Type | Integration, security, navigation |
| Execution | Planned automation + device smoke |

### Objective

Verify cold-start authentication, expired-token recovery, and protected deep links without redirect
loops or exposure of protected content.

### Test data

| Run | Secure storage | Launch/deep link |
|---|---|---|
| Guest | Empty | `/` then `/favorites` |
| Valid | Valid JWT/user | `/plans/{ownedPlanId}` |
| Expired | Expired JWT/user | `/notifications` |

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Cold-start with empty storage | Public home renders; protected data is not requested as a user |
| 2 | Open `/favorites` | Sign-in appears and preserves a safe intended destination |
| 3 | Complete sign-in | Favorites opens once; no duplicate router transition |
| 4 | Restart with a valid session and owned-plan deep link | Session restores once and owned plan opens |
| 5 | Restart with expired session and notification deep link | One 401 recovery clears secure state and shows sign-in; protected content never flashes |
| 6 | Sign in again | Intended destination resumes if still authorized |

### Pass criteria

- Correct route and identity state for all three runs; no loop, stale token, or protected-data flash.

### Automation note

Control secure storage, repository responses, and router state; do not call a live auth provider.

## `QA-MOBILE-002` — Controlled Chat stream renders state/actions without internal signals

| Field | Value |
|---|---|
| Requirement/scenario | `MOBILE-B2`, `MOBILE-B3`; planned `MOBILE-CHAT-01` |
| Priority | P1 |
| Type | Widget integration, SSE, regression |
| Execution | Planned automation |

### Objective

Verify controlled Chat streams render ordered public state/actions while suppressing internal markers.

### Preconditions

1. Mock the Chat repository/stream at its network boundary.
2. Pump the real presenter/view-model and Chat widgets.

### Test data

| Stream | Events |
|---|---|
| Normal | greeting → token chunks → suggestion/action → state → done |
| Signal boundary | token chunks that would form `[SIGNAL=NEW_SEARCH]` one character at a time |
| Guest quota | `DAILY_CHAT_LIMIT_REACHED` |
| Failure | token then disconnect; unknown error code |

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Feed normal stream in small chunks | Text appears once in order; suggestions/actions/state render and persist |
| 2 | Feed the signal-boundary stream | No complete or partial internal marker renders; surrounding text remains correct |
| 3 | Feed authoritative replacement/done text | Final message equals authoritative content with no duplication |
| 4 | Feed guest quota | Friendly localized sign-in recovery appears; raw code/retry are absent |
| 5 | Feed disconnect and unknown error | Spinner clears, composer re-enables, recoverable error appears, and disposed widgets receive no update |

### Pass criteria

- Stream parsing, state, errors, lifecycle safety, and marker suppression all pass in EN and AR.

## `QA-MOBILE-003` — Search stream handles partial providers and one best-deal navigation

| Field | Value |
|---|---|
| Requirement/scenario | `MOBILE-B4`; planned `MOBILE-SEARCH-01` |
| Priority | P1 |
| Type | Widget integration, streaming, navigation |
| Execution | Planned automation |

### Objective

Verify incremental Search results survive a blocked provider and navigate to the selected best deal once.

### Test data

| Event | Fixture |
|---|---|
| Provider batch 1 | Two exact products from provider A |
| Provider batch 2 | One accessory and one exact product from provider B |
| Provider failure | Provider C marked `BLOCKED` |
| Completion | Best-deal id from provider B plus incomplete provider list |

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Start Search | Loading/progress state appears and only one request starts |
| 2 | Emit provider batch 1 | Products render incrementally without waiting for completion |
| 3 | Emit batch 2 and blocked-provider event | Results merge/dedupe; accessory is demoted; partial failure is disclosed without clearing healthy data |
| 4 | Emit completion | Best-deal badge applies to the correct product and loading ends |
| 5 | Tap best deal rapidly twice | Product detail navigation occurs once with correct id |
| 6 | Repeat under Arabic locale | RTL/layout/localized provider state are correct |

### Pass criteria

- Incremental rendering, partial failure, ranking, completion, and single navigation all pass.

## `QA-MOBILE-004` — Plan-detail parity flow completes against local integration stack

| Field | Value |
|---|---|
| Requirement/scenario | `MOBILE-C1` |
| Priority | P1 |
| Type | Live automated end-to-end |
| Execution | Existing opt-in automation |
| Existing automation | `integration_test/plan_detail_flow_test.dart` |

### Objective

Verify the maintained device flow completes plan-item search, comparison, notes, alerts, and state transitions.

### Preconditions

1. Backend and scraper stack are healthy.
2. Simulator/device is available and a disposable JWT is passed with `TEST_JWT`.
3. User has permission to create/delete plan fixtures.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Create fixture plan and open detail | Correct plan and add-item control render |
| 2 | Add a product item | Streaming search appears then settles with compare-stores action |
| 3 | Open comparison and track another offer when available | Tracking changes once and confirmation appears |
| 4 | Add two notes, pin one, delete one | Pinned note remains on card; deleted note disappears |
| 5 | Change alert threshold | Saved threshold chip reflects the change |
| 6 | Mark purchased then undo | Confetti/purchased state appear; undo returns to pending, never skipped |
| 7 | Skip then resume | Skipped state appears and clears correctly |

### Pass criteria

- Every marker in the existing integration test reaches its expected state within bounded polling.

### Cleanup

- Delete generated plan and related fixtures when the environment supports cleanup.

## `QA-MOBILE-005` — Invite and remote plan refresh reconcile safely

| Field | Value |
|---|---|
| Requirement/scenario | `MOBILE-C3`, `MOBILE-C4`; planned `MOBILE-PLAN-01` |
| Priority | P2 |
| Type | Integration, collaboration, navigation |
| Execution | Planned automation |

### Objective

Verify invite authentication and remote plan updates reconcile without authorization or data loss.

### Test data

| Case | Fixture |
|---|---|
| Invite | Valid, expired, unknown, already-used tokens |
| Refresh | Remote item/member/note change while detail is open |

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open valid invite signed out, then authenticate | Invite resumes and joins/opens the authorized plan once |
| 2 | Open expired, unknown, and used tokens | Localized non-sensitive error appears; foreign plan data is absent |
| 3 | Open owned/shared plan and make a local mutation | Mutation appears once and persists |
| 4 | Return a remote state change on refresh | State reconciles without duplicating the local item/note or dropping the remote change |
| 5 | Remove access remotely and refresh | Detail closes/denies cleanly; cached protected content is cleared |

### Pass criteria

- Invite security and concurrent reconciliation preserve authorization and data integrity.

## `QA-MOBILE-006` — Favorites and notification state recover from optimistic failures

| Field | Value |
|---|---|
| Requirement/scenario | `MOBILE-D1`, `MOBILE-D2`; planned `MOBILE-DATA-01` |
| Priority | P2 |
| Type | View-model/widget integration |
| Execution | Planned automation |

### Objective

Verify optimistic favorites and notification mutations converge on server truth and remain user-scoped.

### Preconditions and data

- Two authenticated user fixtures with different favorites and notification pages.
- Controlled success, failure, delayed, and retry repository responses.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Favorite a product with successful repository response | Icon/list update and persisted ids agree |
| 2 | Remove favorite while repository returns failure | Optimistic removal rolls back and recoverable feedback appears |
| 3 | Load two pages of notifications with unread items | Ordering, pagination, badge, and unread counts agree |
| 4 | Mark one/all read successfully | Row state and counts update once |
| 5 | Fail a mark-read call and then retry | State rolls back or remains truthfully pending; retry succeeds without negative count |
| 6 | Switch authenticated user fixture | Previous user's favorites/notifications disappear before new data renders |

### Pass criteria

- No cross-user cache leak and every optimistic mutation converges on server truth.

## `QA-MOBILE-007` — Push deep link works in all application states

| Field | Value |
|---|---|
| Requirement/scenario | `MOBILE-D3`, `MOBILE-D4` |
| Priority | P1 |
| Type | Manual device, push, lifecycle |
| Execution | Manual release case |

### Objective

Verify one safe push deep link works from foreground, background, and terminated application states.

### Preconditions

1. Real device or push-capable simulator, Firebase/VAPID setup, disposable signed-in user.
2. Known product/plan deep-link notification fixture.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Deliver/tap push while app is foregrounded | One notification handling path opens correct destination |
| 2 | Repeat while backgrounded | Existing app resumes and destination opens once |
| 3 | Repeat while terminated | App restores auth then opens destination without showing stale intermediate protected content |
| 4 | Deny permission and relaunch | App remains usable and does not repeatedly nag/crash |
| 5 | Re-enable permission in OS settings and reopen | Subscription recovers and later push works |

### Pass criteria

- Every lifecycle state opens the intended authorized destination once and permission recovery remains usable.

### Evidence to capture

- Device logs and screen recording for each lifecycle state.

## `QA-MOBILE-008` — Arabic, text scaling, offline, and resume remain usable

| Field | Value |
|---|---|
| Requirement/scenario | `MOBILE-B5`, `MOBILE-E1`–`E4` |
| Priority | P2 |
| Type | Localization, accessibility, resilience |
| Execution | Planned locale widgets + manual device cases |

### Objective

Verify core mobile screens remain localized, accessible, offline-aware, and lifecycle-safe.

### Preconditions and data

- EN/AR locale fixtures, small viewport, 1.5× text scale, cached/uncached data, and controllable network.
- Physical or simulated background/resume lifecycle support.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Pump core screens in English then Arabic | No missing keys; direction/back affordances/prices/numbers are correct |
| 2 | Use a small viewport at 1.5× text scale | Primary actions remain reachable; no horizontal clipping/overflow |
| 3 | Launch offline and open cached/uncached screens | Truthful offline/empty/retry states appear; app does not crash |
| 4 | Start a read and mutation on a slow connection, background, then resume | No disposed-state update or duplicate mutation; destination/state recover |
| 5 | Reconnect and retry | Data refreshes once and pending UI clears |

### Pass criteria

- Localization, accessibility, reconnect, and lifecycle cases remain functional on the target device set.
