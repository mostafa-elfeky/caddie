# Storefront — Guides, Account and Billing Routes

[Platform plan](../plan.md) · [Coverage traceability](../../coverage-traceability.md) ·
[QA template](../../templates/test-case-template.md)

Six routes shipped without a QA case: `/guides`, `/guides/:slug`, `/delete-account`, `/upgrade`,
`/partners` and `/partners/shopify-token`. Run every case once as `WEB-EN-DESKTOP` and once as
`WEB-AR-DESKTOP`; all of them also run at 375×812, because these are the pages an outsider reaches
from a search result or a store listing, usually on a phone.

## `QA-WEB-017` — The guides index lists every guide, and only real ones

| Field | Value |
|---|---|
| Requirement/scenario | `/guides`; `guides/registry.ts` |
| Lane | `Functional` |
| Priority | `P2` |
| Type | Functional / Localization / SEO |
| Locale/device matrix | EN/LTR and AR/RTL, desktop and 375×812 |

### Objective

Prove the index renders every registered guide with a working card, in both languages.

### Preconditions and data

- The five registered guides in `GUIDES`.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open `/guides` | Exactly five cards, in the registry's order |
| 2 | Read each card | Title, summary and updated date come from the guide's own copy for the current language |
| 3 | Check each updated date | Formatted for the locale (`ar-EG` in Arabic) and identical in meaning to the ISO value |
| 4 | Open each card | It lands on that guide's slug, not the index |
| 5 | Switch language on the index | Titles and summaries change; the order and count do not |
| 6 | View at 375×812 | Cards stack, nothing overflows horizontally, the page is not a narrow prose column |

### Pass criteria

- Card count equals the registry length in both languages, and every card navigates.

## `QA-WEB-018` — A guide page is complete, indexable and reachable

| Field | Value |
|---|---|
| Requirement/scenario | `/guides/:slug`; Article JSON-LD; `public/sitemap-static.xml` |
| Lane | `Functional` |
| Priority | `P2` |
| Type | Functional / SEO / Regression |
| Locale/device matrix | EN/LTR and AR/RTL, desktop and 375×812 |

### Objective

Prove each guide renders every section kind it declares, carries correct metadata, and is listed in
the sitemap — the one thing that does not update itself.

### Preconditions and data

- All five slugs. A guide using each of `paragraph`, `heading`, `list`, `callout`, `table` and `cta`.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open each of the five slugs | Title, standfirst and updated date render; no section renders as raw JSON or an empty block |
| 2 | Inspect a `table` section | Its provenance note is shown — when the figures were measured and from what |
| 3 | Click a linked table cell | It lands on the live comparison the figures came from |
| 4 | Click each `cta` | It goes somewhere in the product; no guide is a dead end |
| 5 | Read the page metadata | `<title>`, meta description and Article JSON-LD match the guide's copy for the current language, and the JSON-LD date matches `updated` |
| 6 | Compare `GUIDES` slugs against `public/sitemap-static.xml` | Every slug is listed; a registered guide missing from the sitemap is a FAIL |
| 7 | Open an unregistered slug such as `/guides/does-not-exist` | A not-found the reader can leave, not a blank article shell |
| 8 | Switch language mid-article | The same article renders in the other language at the same slug |

### Pass criteria

- Every section kind renders, metadata matches the copy, and slugs and sitemap agree exactly.

### Evidence to capture

- The JSON-LD block for one guide in each language; the slug/sitemap diff.

## `QA-WEB-019` — A guide's live figures are live, or they are not shown

| Field | Value |
|---|---|
| Requirement/scenario | `guides/liveData.ts`; `{ kind: "liveData" }` |
| Lane | `Business` |
| Priority | `P1` |
| Type | Integration / Regression |
| Locale/device matrix | EN/LTR and AR/RTL desktop |

### Objective

Prove a guide whose argument is "these are our real numbers" never displays a stale or invented one.

### Preconditions and data

- A guide with a `liveData` section (`planTemplate:gehaz`, `planTemplate:newHome`).
- Admin access to edit the underlying plan template.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open the guide and record every figure in the live block | Recorded |
| 2 | Compare each against the live endpoint's own response | The shares are the same arithmetic the product applies — weight over total weight |
| 3 | Edit the underlying template's weights in the backoffice, reload the guide | The figures move with it; nothing is hardcoded |
| 4 | Refuse the live endpoint and reload | The block shows a failure or is absent; **no stale or placeholder number is rendered** |
| 5 | Read the block in Arabic | Item and section names come from the Arabic columns; the template is still matched on its English name |
| 6 | Check the section total | The shares sum to the whole; no rounding leaves a visible gap |

### Pass criteria

- Every live figure matches the endpoint at view time, and a failed fetch shows no number at all.

### Evidence to capture

- The endpoint response beside the rendered block, before and after step 3.

### Cleanup

- Restore the template weights changed in step 3.

## `QA-WEB-020` — Account deletion is reachable, deliberate and honest

| Field | Value |
|---|---|
| Requirement/scenario | `/delete-account`; store-listing requirement |
| Lane | `Business` |
| Priority | `P0` |
| Type | Security / Functional / Compliance |
| Locale/device matrix | EN/LTR and AR/RTL, desktop and 375×812 |

### Objective

Prove the deletion route stays publicly reachable, states what is deleted, and cannot happen by
accident.

### Preconditions and data

- A disposable account with a plan, favourites and a tracked item.
- A signed-out browser.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open `/delete-account` signed out | The page renders and explains the process; it does not redirect to sign-in before saying anything |
| 2 | Start deletion signed out | Sign-in is offered and returns to `/delete-account` afterwards |
| 3 | Read the page signed in | It names what is removed and what is kept, in the reader's language |
| 4 | Attempt deletion without the explicit confirmation | Refused; nothing is deleted |
| 5 | Confirm the typed word and then the destructive dialog on the disposable account | The old account is gone and all of its existing tokens stop working; signing in again with a released identity may create a new, empty account, never restore the deleted one |
| 6 | Check the deleted user's plans, favourites and tracked items | Removed or anonymised as the page promised — no orphan row still naming them |
| 7 | Repeat step 1 in Arabic at 375×812 | Fully translated, no overflow |

### Pass criteria

- Publicly reachable, typed-word plus destructive-dialog confirmation, and the page's promise matches the database.

### Cleanup

- Use only the disposable account. Never run step 5 against a real user.

## `QA-WEB-021` — Upgrading states the price, takes the code, and never claims payment it has not seen

| Field | Value |
|---|---|
| Requirement/scenario | `/upgrade`; `/api/billing/manual/request`, `/confirm`, `/api/billing/status` |
| Lane | `Business` |
| Priority | `P0` |
| Type | Functional / Security / Integration |
| Locale/device matrix | EN/LTR and AR/RTL, desktop and 375×812 |

### Objective

Prove the manual wallet flow issues a reference, tells the shopper exactly what to send and where,
and grants nothing until an admin approves.

### Preconditions and data

- A Free-tier account; a backoffice admin able to approve a manual payment.
- The configured wallet destination.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open `/upgrade` on a Free account | Tiers and their real limits render from `/api/usage/tier-plans`; no claim appears that live config does not support |
| 2 | Request an upgrade | A reference code is issued and shown with the amount and the wallet number to send it to |
| 3 | Reload and re-open | The same pending request is shown, not a second code |
| 4 | Request again before approval | No duplicate open request is created |
| 5 | Check the account's entitlements before approval | Unchanged — still Free |
| 6 | Approve in the backoffice, then reload `/upgrade` | The tier changes and `/api/billing/status` agrees |
| 7 | Cancel the open request, then try to confirm payment | Refused because there is no open request; the cancelled reference is never reissued and no tier is granted |
| 8 | Read the whole page in Arabic | Amounts, tier names and the wallet number are correct and logically LTR where they are numbers |

### Pass criteria

- No entitlement is granted before approval; one open request per account; the page's claims match live config.

### Evidence to capture

- The request/confirm bodies; the account's tier before and after approval.

## `QA-WEB-022` — Partner onboarding explains itself and takes a token safely

| Field | Value |
|---|---|
| Requirement/scenario | `/partners`, `/partners/shopify-token` |
| Lane | `Business` |
| Priority | `P1` |
| Type | Functional / Security / Localization |
| Locale/device matrix | EN/LTR and AR/RTL, desktop and 375×812 |

### Objective

Prove a shop owner can understand the offer above the fold and follow the token instructions without
exposing the token anywhere it should not go.

### Preconditions and data

- A signed-out browser and a merchant account.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Open `/partners` at 1280×800 and at 375×812 | The offer is answered above the fold at both sizes; the page is full width, not a narrow prose column |
| 2 | Follow the call to action | It reaches the merchant portal or sign-in, and returns to the portal afterwards |
| 3 | Open `/partners/shopify-token` | The steps to create a Storefront API access token are complete and in order, with the permissions named |
| 4 | Check every outbound link | Each resolves to the documentation it claims |
| 5 | Look for any field on these pages that accepts a token | There is none — the token is only ever entered in the portal's connect form |
| 6 | Enter a token in the portal and inspect the URL and browser history | The token never appears in a URL, query string or history entry |
| 7 | Read both pages in Arabic | Fully translated; no mixed-direction instruction step and no reversed permission name |

### Pass criteria

- The offer is above the fold at both widths, the token never enters a URL, and both pages are fully bilingual.
