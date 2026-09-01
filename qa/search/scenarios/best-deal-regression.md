# Search — Detailed QA Best-Deal Regression

[Search plan](../plan.md) · [Scenario inventory](../../scenario-inventory.md) ·
[Test-case template](../../templates/test-case-template.md)

## `QA-SEARCH-001` — AI-selected renewed offer cannot become best deal

| Field | Value |
|---|---|
| Requirement/scenario | `SEARCH-E5` |
| Priority | P1 |
| Type | Integration, regression, persistence |
| Execution | Automated + live retest |
| Existing automation | `SearchFlowIntegrationTest.aiCannotCrownExplicitlyNonNewCandidate`; `BestDealRankingTest.explicitlyNonNewCandidateCannotWinBestDeal` |

### Objective

Verify that shared best-deal eligibility overrides an AI response that explicitly selects a cheaper
renewed/refurbished offer.

### Preconditions

1. Use a disposable fresh Search request with automatic best deal disabled until candidates persist.
2. Candidate classification must mark both candidates EXACT/LIKELY for the same requested generation.
3. Capture request row, candidate rows, best-deal response, and storefront result rendering.

### Test data

| Candidate | Condition | Price | Match | AI decision |
|---|---|---:|---|---|
| A | `is_new=false`, title includes `Renewed` or `Refurbished` | 30,000 EGP | EXACT | Explicit `bestDealCandidateId` |
| B | `is_new=true`, ordinary new title | 45,000 EGP | EXACT | Included as exact match |

### Steps and expected results

| Step | Action | Expected result |
|---:|---|---|
| 1 | Run the Search and inspect persisted candidates | Candidate A is explicitly non-new; candidate B is new; both belong to the same request |
| 2 | Return an AI best-deal response selecting candidate A | Response is accepted structurally but A fails the shared eligibility invariant |
| 3 | Complete best-deal analysis | Candidate B becomes `bestDealCandidateId` despite its higher price |
| 4 | Inspect persisted request and any cached recomputation | B remains the persisted winner; recomputation does not restore A |
| 5 | Inspect runner-ups | A is absent from runner-ups |
| 6 | Open the storefront Search result | B alone receives the best-deal badge; A may remain visible as non-new but is never recommended |
| 7 | Repeat with a wrong-generation new candidate | Wrong-generation candidate is also ineligible; no invalid fallback winner is created |

### Pass criteria

- Every path—AI pick, deterministic fallback, persistence/recomputation, and runner-up sorting—uses the
  same condition and generation eligibility rule.

### Evidence to capture

- AI response fixture/audit row.
- Candidate and request DB rows before and after analysis.
- Best-deal API/SSE payload.
- Storefront screenshot.

### Cleanup

- Delete the disposable request/candidates or allow test transaction rollback.
