# Backoffice — Pages Without a Case

[Backoffice plan](../plan.md) · [Coverage traceability](../../coverage-traceability.md) ·
[QA template](../../templates/test-case-template.md)

Nine `ActivePage` values shipped without a QA case: `home`, `support`, `click-stats`,
`barcode-scans`, `duplicate-queries`, `settings-plans`, `settings-payments`, `settings-try` and
`settings-rent`. (`mobile-app` is covered by `QA-STOREHUB-014`.)

The backoffice is desktop-only and English-only, so the locale/device matrix is `N/A` for every case
here and responsive checks are out of scope. What is in scope is that an admin acting on this data is
acting on the truth: these pages decide who gets paid, which product a barcode is, and which two
search queries become one.

## `QA-BACKOFFICE-024` — Home shows what needs an admin, and nothing else

| Field | Value |
|---|---|
| Requirement/scenario | Backoffice `home` |
| Lane | `Functional` |
| Priority | `P2` |
| Type | Functional / Integration |
| Locale/device matrix | `N/A` — desktop admin only |

### Objective

Prove the dashboard's queues are real counts that navigate to the work they describe.

### Preconditions and data

- A pending support message, a pending manual payment, a pending enrichment and a pending barcode scan.
- A second, clean state where all queues are empty.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open `home` as an admin | Each queue's count matches the number of open items on the page it links to |
| 2 | Click each queue | It opens that page, already filtered to the items counted |
| 3 | Clear one queue and return | Its count falls; no stale count survives a navigation |
| 4 | Open `home` with every queue empty | "Nothing needs you right now" is shown — not a grid of zeros |
| 5 | Open `home` as a non-admin role | The route lands on the role's own landing page, and admin counts are not fetched |
| 6 | Refuse one of the counting endpoints | That card degrades alone; the rest of the dashboard still renders |

### Pass criteria

- Every count equals the destination page's open-item count and navigates to it.

## `QA-BACKOFFICE-025` — Support inbox answers a real person

| Field | Value |
|---|---|
| Requirement/scenario | Backoffice `support`; `SupportMessageController`, `SupportMessageAdminController` |
| Lane | `Functional` |
| Priority | `P1` |
| Type | Functional / Integration / Security |
| Locale/device matrix | `N/A` — desktop admin only |

### Objective

Prove messages sent through Contact us arrive intact, are attributable, and can be resolved once.

### Preconditions and data

- One message sent as a guest and one as a signed-in user, each with Arabic text and an email address.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Send both messages from the storefront's Contact us | Both appear in the inbox, newest first |
| 2 | Read each | Body, sender contact and timestamp match exactly what was sent, Arabic included and not mojibake |
| 3 | Check the signed-in message | It is attributed to that account; the guest one is not attributed to anyone |
| 4 | Resolve a message twice quickly | It resolves once; no duplicate state change |
| 5 | Reload | Resolved messages stay resolved and leave the open list |
| 6 | Attempt to read the inbox as a non-admin role | Refused; no message content is returned |
| 7 | Send a message with a very long body and with script-like text | Stored and displayed as text; nothing is executed or truncated silently |

### Pass criteria

- Every sent message is readable verbatim, attributed correctly, and resolvable once.

## `QA-BACKOFFICE-026` — Click stats count real outbound clicks

| Field | Value |
|---|---|
| Requirement/scenario | Backoffice `click-stats`; `OutboundClickTrackController`, `OutboundClickAdminController` |
| Lane | `Business` |
| Priority | `P1` |
| Type | Integration / Regression |
| Locale/device matrix | `N/A` — desktop admin only |

### Objective

Prove the numbers an admin reads here are the clicks that happened — no double counting, no
attribution to the wrong product or query, and no gap that reads as zero.

### Preconditions and data

- A known date range with a known number of outbound clicks.
- The ability to click an outbound link from search, from a product page and from a deal card.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Record the current totals for the range | Recorded |
| 2 | Click one outbound link from each surface | Totals rise by exactly three, split across the right surfaces |
| 3 | Click one link twice in quick succession | The beacon is not counted twice for a single user action |
| 4 | Check product and query attribution | Each click is attributed to the product or query it came from; unattributed clicks appear under the stated empty lines rather than being dropped |
| 5 | Narrow the range to exclude the new clicks | "No clicks in this range." — not a zeroed chart implying data |
| 6 | Refuse the stats endpoint | "Failed to load click stats." appears; no chart of zeros is drawn |
| 7 | Compare "Clicks per day" against "Newest 50 in range" | The two views agree for a day inside the range |

### Pass criteria

- Counts move one-for-one with real clicks and every view of the same range agrees.

### Evidence to capture

- Totals before and after; the beacon requests for step 3.

## `QA-BACKOFFICE-027` — Barcode review never auto-approves a guess

| Field | Value |
|---|---|
| Requirement/scenario | Backoffice `barcode-scans`; `BarcodeReviewController` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Functional / Regression |
| Locale/device matrix | `N/A` — desktop admin only |

### Objective

Prove a cached barcode resolution is reviewable without pretending review gates the live scan:
agreement is auto-approved, disagreement stays pending for a human, and corrections change the
query future scans use.

### Preconditions and data

| Scan | Shape |
|---|---|
| S1 | AI and the independent database agree, high confidence |
| S2 | They disagree |
| S3 | No record in the independent database |
| S4 | Not checked yet |
| S5 | No photo on file |

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open the queue | All five scans are listed with their true state; the stated empty lines appear for S3 and S5 |
| 2 | Inspect S1 | Marked auto-approved with its confidence shown; the resolution names both sources |
| 3 | Inspect S2 | Marked as disagreeing and left for a human; it is **not** auto-approved on the AI's answer alone |
| 4 | Inspect S4 | Shown as not checked, distinct from "no record" |
| 5 | Correct S2's query and approve it manually | The corrected resolution leaves the pending queue and future scans use that query |
| 6 | Reject a scan | It leaves the queue; future scans return the raw digits without buying another AI lookup |
| 7 | Re-scan the same barcode after approval | The stored resolution is reused; the AI is not paid to answer twice |

### Pass criteria

- No disagreeing or unchecked scan is ever auto-approved; review changes one cached resolution and never claims to create a product.

## `QA-BACKOFFICE-028` — Merging duplicate queries is destructive and deliberate

| Field | Value |
|---|---|
| Requirement/scenario | Backoffice `duplicate-queries`; `SearchQueryMergeController` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Functional / Security / Regression |
| Locale/device matrix | `N/A` — desktop admin only |

### Objective

Prove a merge moves history onto the canonical query without losing rows, and that it cannot be
triggered by accident.

### Preconditions and data

- Two query rows known to be variants of one another, each with searches, results and popularity.
- Their row counts recorded before the merge.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open the queue | Candidates are listed with their enriched "understood as" value and their most-similar match |
| 2 | Open one candidate | Both queries' own text, category and type are shown side by side, so the admin merges on evidence |
| 3 | Merge | One confirmation is required; the merge is not a single stray click |
| 4 | Reconcile rows and counters afterwards | Requests and product provenance point at the canonical query; colliding request rows are deliberately coalesced, their counters summed, and their candidate/provider-run children removed rather than orphaned |
| 5 | Search the variant text again | It resolves to the canonical query; no second variant row is created |
| 6 | Open the queue with nothing to review | "Nothing to review 🎉" |
| 7 | Attempt a merge as a non-admin role | Refused; no rows move |

### Pass criteria

- Row counts before and after account for every row, and the merge needs an explicit confirmation.

### Evidence to capture

- Row counts for both queries before and after; the merge request.

### Cleanup

- Merges are destructive by design. Run this case only on disposable query rows.

## `QA-BACKOFFICE-029` — Settings tabs change the product, and say so truthfully

| Field | Value |
|---|---|
| Requirement/scenario | Backoffice `settings-plans`, `settings-payments`, `settings-try`, `settings-rent` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Functional / Integration / Regression |
| Locale/device matrix | `N/A` — desktop admin only |

### Objective

Prove each settings tab writes real configuration that the product reads, and that a disabled
feature is disabled everywhere a shopper can reach it.

### Preconditions and data

- A Free and a Pro account for observing plan limits.
- The current values of every setting to be changed, recorded for restoration.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open `settings-plans` | Tracked items, fresh searches per day, AI tools per day, price history and daily usage render the values currently in force |
| 2 | Lower a Free-tier daily limit and save | A Free account hits the new limit on the next request; a Pro account is unaffected |
| 3 | Open `/pricing` on the storefront | Its claims match the values just saved — no card claims a limit the config does not grant |
| 4 | Open `settings-payments` | The wallet destination and manual-billing settings render; changing the destination changes what `/upgrade` tells a shopper to pay |
| 5 | Approve a pending manual payment here | The account's tier changes and `/api/billing/status` agrees; approving twice does not grant twice |
| 6 | Disable Try in `settings-try` | `/try`, `/rent` and `/book/:id` short-circuit for shoppers; no booking can be created |
| 7 | Disable Rent in `settings-rent`, then re-enable both | Behaviour returns exactly; no setting is left half-applied |
| 8 | Save with the network refused | The failure is shown and the previous value is still in force; the form does not report success |

### Pass criteria

- Every saved setting is observable in the product within one request, and no storefront page claims
  something the live configuration does not grant.

### Evidence to capture

- Before/after values for each setting; the shopper-side observation for steps 2, 4, 6 and 7.

### Cleanup

- Restore every setting to the value recorded in the preconditions, and confirm the restore took
  effect on the shopper side.
