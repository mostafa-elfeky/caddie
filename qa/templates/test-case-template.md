# QA Test Case Template

Use one case for one independently pass/fail behavior. Keep setup shared only when it is genuinely
identical; never hide required data or environment state in another report.

## `QA-<SURFACE>-NNN` — Test-case title

| Field | Value |
|---|---|
| Requirement/scenario | `<SURFACE>-<group><number>` |
| Lane | `Business` / `UX` / `Functional` |
| Priority | `P0` / `P1` / `P2` / `P3` |
| Type | Functional / Integration / Regression / Security / UI / Performance / Compatibility |
| Execution | Automated / Planned automation / Manual / Live retest |
| Locale/device matrix | Applicable Web EN/AR desktop/mobile or Android/iOS EN/AR environments; `N/A` for API-only |

### Objective

One sentence describing the contract this case proves.

### Lane

Every case declares one lane, because the three fail in different ways and an executor who is
not told which one is looking at will pass all three.

- **`Business`** — a rule the product must not break, whoever is looking. State the rule *and its
  boundary*: the input that must be refused, the role that must get a 403, the number that must
  never be shown stale. The failing input is the case. A Business case with no refusal in its steps
  is a Functional case wearing the wrong label.
- **`UX`** — how the screen behaves for the person using it. Judgment is not a verdict, so a UX case
  must name an **observable trip-wire**: a measurable overlap, a clipped glyph, a control below the
  fold, an untranslated string, a tap target under 44pt, content under the home indicator. If the
  expected result cannot be decided from a screenshot or a measured value, it is not yet a case.
- **`Functional`** — the feature does what it says: the request is made once, the state advances,
  the list renders, the error recovers. This is the default lane and needs no special shape.

### Preconditions and data

- Required services, build, account role, feature mode, clean state, and configuration restoration.
- Stable inputs, account identities, and exact controlled or named live fixtures.

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Perform one observable action | One precise observable result |
| 2 | Perform the next action | API/UI/DB state is explicit |

### Pass criteria

- All expected results pass.
- No unexpected console error, failed request, duplicate mutation, or data leak occurs.
- Every applicable locale/device variant is recorded separately; an unexecuted variant is not PASS.

### Evidence to capture

- Request/response or SSE events.
- Relevant DB row/log line.
- Screenshot for visual behavior.

### Cleanup

- Restore modified configuration and delete disposable fixtures.

### Automation note

Name the existing test, or state the intended automation boundary without implementation detail.
