# Test Flows and Scenarios

Start with the [coverage traceability matrix](coverage-traceability.md), then the
[scenario inventory](scenario-inventory.md). Together they show every shipped route/page/controller,
its EN/AR/device variants, executable QA cases, current automation, remaining deterministic work,
and release-only checks.

The scenario inventory is the central review queue for
automated scenarios, missing deterministic tests, live retests, partial journeys, and intentionally
manual/exploratory coverage.

The surface `plan.md` files are coverage matrices. Executable QA cases—with preconditions, test data,
numbered steps, per-step expected results, pass criteria, evidence, and cleanup—live under each
surface's `scenarios/` folder. New cases use the [QA test-case template](templates/test-case-template.md).

Browse and record these cases on the [console](../README.md) — `tools/console/console`, then
http://localhost:7777/qa. Markdown stays the case definition; the console compiles it to `cases.json`
(and `cases.csv` for a spreadsheet) and writes verdicts to `runs/<run>.json` in this directory, so a
verdict travels in the same diff as the case it judges. `tools/console/console verify` proves every
shipped route, page and controller still has a case row.

## Directory structure

```text
qa/
├── README.md
├── strategy.md
├── coverage-traceability.md
├── scenario-inventory.md
├── issues.md
├── cases.json          # compiled from the markdown below; what the board and agents read
├── cases.csv           # the same catalogue flattened, for a spreadsheet
├── runs/               # one JSON file per run: the verdicts
├── templates/test-case-template.md
├── chat/
│   ├── plan.md
│   ├── scenarios/{release-regressions,full-journey-cases}.md
│   └── reports/2026-07-12-web.md
├── search/
│   ├── plan.md
│   └── scenarios/{best-deal-regression,full-journey-cases}.md
├── platform/
│   ├── plan.md
│   └── scenarios/{remaining-cases,web-en-ar-cases,api-gap-cases}.md
├── mobile/
│   ├── plan.md
│   └── scenarios/{remaining-cases,en-ar-route-cases,uncovered-route-cases}.md
├── backoffice/
│   ├── plan.md
│   └── scenarios/{remaining-cases,page-contract-cases,uncovered-pages-cases}.md
└── store-hub/
    ├── plan.md
    └── scenarios/{merchant-portal-cases,app-store-cases}.md
```

## Lanes

Every case declares a `Lane`, because business rules, UX and plain functionality fail in different
ways and an executor who is not told which one they are looking at will pass all three. See the
[template](templates/test-case-template.md) for what each lane demands — in short, a `Business` case
must name the input that is refused, and a `UX` case must name an observable trip-wire rather than a
judgment.

## Surface plans

| Surface | Scenarios | Full scenario matrix | Reports |
|---|---:|---|---|
| Chat (web) | 67 | [chat/plan.md](chat/plan.md) | [2026-07-12 web report](chat/reports/2026-07-12-web.md) |
| Search | 47 | [search/plan.md](search/plan.md) | — |
| Platform + storefront | 28 | [platform/plan.md](platform/plan.md) | — |
| Mobile | 27 | [mobile/plan.md](mobile/plan.md) | — |
| Backoffice | 17 | [backoffice/plan.md](backoffice/plan.md) | — |
| Store Hub | 28 | [store-hub/plan.md](store-hub/plan.md) | — |
| **Total** | **214** | | |

The catalog has **168 detailed executable QA cases**:

- [Chat release regressions](chat/scenarios/release-regressions.md)
- [Chat full journeys](chat/scenarios/full-journey-cases.md)
- [Search best-deal regression](search/scenarios/best-deal-regression.md)
- [Search full journeys](search/scenarios/full-journey-cases.md)
- [Platform/storefront remaining cases](platform/scenarios/remaining-cases.md)
- [Web EN/AR route cases](platform/scenarios/web-en-ar-cases.md)
- [Platform API contract gaps](platform/scenarios/api-gap-cases.md)
- [Mobile remaining cases](mobile/scenarios/remaining-cases.md)
- [Mobile EN/AR route cases](mobile/scenarios/en-ar-route-cases.md)
- [Mobile routes and regressions without a case](mobile/scenarios/uncovered-route-cases.md)
- [Backoffice remaining cases](backoffice/scenarios/remaining-cases.md)
- [Backoffice page contracts](backoffice/scenarios/page-contract-cases.md)
- [Backoffice pages without a case](backoffice/scenarios/uncovered-pages-cases.md)
- [Storefront guides, account and billing routes](platform/scenarios/guides-and-account-cases.md)
- [Platform API controllers without a case](platform/scenarios/api-uncovered-cases.md)
- [Store Hub merchant portal and design editor](store-hub/scenarios/merchant-portal-cases.md)
- [Store Hub app store screens](store-hub/scenarios/app-store-cases.md)

| Detailed-case surface | Count |
|---|---:|
| Chat | 16 |
| Search | 12 |
| Platform API + Web Storefront | 53 |
| Mobile | 30 |
| Backoffice | 29 |
| Store Hub | 28 |
| **Total** | **168** |

Maintained cross-surface artifacts:

- [Integration-first strategy](strategy.md) — what belongs in the small default suite.
- [Coverage traceability](coverage-traceability.md) — source routes/pages/controllers to QA cases and variants.
- [Scenario inventory](scenario-inventory.md) — scenario-level coverage status and execution order.
- [Issue queue](issues.md) — demonstrated product or verification problems.

## Conventions

- Every scenario has a stable surface-scoped ID such as `CHAT-C8`, `SEARCH-E5`, or `MOBILE-B2`.
- Detailed executable cases use stable QA IDs such as `QA-CHAT-001` and map back to one or more
  surface scenario IDs.
- A case existing means `CASE AUTHORED`, never `PASS`; the board stores a verdict per applicable
  locale/device environment, and an unexecuted variant is not a pass.
- Golden inputs stay in the relevant surface plan and double as release-gate fixtures.
- Record expected vs actual, relevant network/SSE traffic, DB rows, logs, and screenshots when visual.
- Put dated execution reports under `<surface>/reports/`; reports are historical and never replace the
  current scenario inventory or issue queue.
- `AUTOMATED` means named deterministic evidence runs in the default gate. `PLANNED` identifies a
  valuable missing test. `PARTIAL` means the lower boundary is automated but UI/live evidence remains.
- Do not automate every manual row. Promote a scenario into the deterministic suite when it protects a
  critical cross-boundary contract or becomes a regression.
