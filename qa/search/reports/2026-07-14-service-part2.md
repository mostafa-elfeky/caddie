# Search — Service report, pass 2

Date: 2026-07-14. Local deterministic/API checks; no paid or live-store request.

| Cases | Status | Observation |
|---|---|---|
| QA-SEARCH-002…010 | BLOCKED | Broad provider, failure, quota, persistence, concurrency, feedback, telemetry and live-gate matrices still lack complete controlled fixtures. `QA-SEARCH-010` live benchmark remains intentionally unrun. |
| QA-SEARCH-011 | FAIL | Reconfirmed: Python returns new for bare `Pre-Owned iPhone 15`, while Java treats bare `pre-owned` as not-new; parenthesized, Imported and Upgrade controls were also checked. |
| QA-SEARCH-012 | FAIL | EN/AR suggest and top-search endpoints were exercised (blank→empty, suggest≤5, top-search≤20, language-scoped). Source inspection shows `v_top_search_queries` still includes provider-scoped primary rows because its defining view lacks `scoped_provider_code IS NULL`, violating step 4. Category fallback remained corpus-blocked, but one required invariant definitively fails. |

New defect: `SEARCH-SCOPED-FEED-01`.
